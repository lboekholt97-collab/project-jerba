"""Local Ollama provider: proposes one action as JSON text; the engine validates it again.

Only loopback endpoints are accepted and nothing is sent except one inhabitant's own
observation. Every failure raises ProviderError with a short reason code and never carries
model or server text, so it cannot reach an inhabitant. The caller falls back to waiting.
"""

import json
import math
from collections import Counter
from dataclasses import asdict, replace
from typing import Literal
from urllib.parse import urlsplit

import httpx
from pydantic import Field, field_validator, model_validator

from jerba.domain.items import TRANSFER_LIMIT
from jerba.engine.actions import Action
from jerba.engine.configuration import Boundary
from jerba.engine.observations import Observation
from jerba.engine.provider_guard import CallDetails

MAX_OUTPUT_CHARS = 4096
LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}

Reason = Literal[
    "timeout",
    "unreachable",
    "model_missing",
    "http_error",
    "bad_response",
    "empty",
    "too_long",
    "invalid_json",
    "invalid_action",
    "context",
]

SYSTEM = """You decide the next action for one fictional inhabitant of a small simulated world.
Use only the observation. Reply with exactly one JSON object matching the schema, nothing else.
The schema lists only the actions possible right now, with their allowed targets.
Hunger: 0 means full, 100 means very hungry. Energy: 0 means exhausted, 100 means rested.
Urgent hunger and exhaustion are handled for you before you are asked.
Eat only when you are hungry and sleep only when you are tired. Moving takes time: move for a
reason, such as a goal. If nothing is needed, wait, or talk to someone present.
Actions:
- wait, eat, sleep: no target. To eat or sleep somewhere else, move there first.
- move: one room from destinations.
- invite: one inhabitant from invitees. No text.
- accept, decline, end: the conversation_id of your current conversation.
- say: conversation_id plus text of 1 to 240 characters, only when next_speaker is you.
Claims are things people said; they are not verified facts. private_note is yours alone.
Optionally add goal {kind: visit|eat|rest, target}, never together with a conversation action."""

SYSTEM_M2A = """You decide the next action for one fictional inhabitant of a small simulated town.
Use only the summary and the observation. Reply with exactly one JSON object matching the schema,
nothing else. The schema lists only the actions possible right now, with their allowed values.
Hunger: 0 means full, 100 means very hungry. Energy: 0 means exhausted, 100 means rested.
Urgent hunger and exhaustion are handled for you before you are asked.
You can only eat food you carry, and only when hunger is at least eat_min_hunger. Food is kept
in containers: take some into your inventory first. The shop and the cafe restock over time.
Walking costs time and extra energy. routes maps every room you know to the neighboring room
to move to first; move one room at a time.
People in invitees are here and free to talk. A short conversation is a good way to spend free
time. You can also wait, store things you carry, or go somewhere for a reason.
Actions:
- wait, sleep: no target. Sleep only at home.
- eat: item from your inventory.
- take, put: target is a container here, plus item and quantity.
- move: one room from destinations.
- invite: one inhabitant ID from invitees. No text.
- accept, decline, end: the conversation_id of your current conversation.
- say: conversation_id plus text of 1 to 240 characters, only when next_speaker is you.
Claims are things people said; they are not verified facts. private_note is yours alone.
Optionally add goal {kind: visit|eat|rest, target}, never together with a conversation action."""


def summary(o: Observation) -> str:
    """Plain-language lead-in built only from this observation (M2a)."""

    def listing(views: tuple) -> str:
        return ", ".join(f"{v.quantity} {v.item}" for v in views) or "nothing"

    talk = set(o.invitees)
    people = [
        f"{name} ({pid}) is here and free to talk"
        if pid in talk
        else f"{name} ({pid}) is here but busy"
        for pid, name in o.people
    ]
    lines = [
        f"You are {o.name} in {o.room}. Hunger {o.hunger}, energy {o.energy}.",
        "; ".join(people) + "." if people else "Nobody else is here.",
        f"You carry {listing(o.inventory)} (room for {o.inventory_space} more).",
    ]
    for c in o.containers:
        owner = "public" if c.public else "private"
        if c.accessible:
            lines.append(f"{c.name} ({c.id}, {owner}) holds {listing(c.items)}.")
        else:
            lines.append(f"{c.name} ({c.id}) is not yours to open.")
    if o.conversation:
        c = o.conversation
        names = dict(o.people)
        other = next(p for p in c.participants if p != o.actor)
        who = f"{names.get(other, other)} ({other})"
        if c.status == "pending" and o.actor == c.participants[1]:
            lines.append(f"{who} invited you to talk: accept or decline.")
        elif c.status == "pending":
            lines.append(f"You invited {who}; waiting for an answer.")
        elif c.next_speaker == o.actor:
            lines.append(f"You are talking with {who}; it is your turn to say something.")
        else:
            lines.append(f"You are talking with {who}; wait for their reply.")
    return " ".join(lines)


def _branch(kind: str, required: tuple[str, ...] = (), **properties: dict) -> dict:
    return {
        "type": "object",
        "properties": {"kind": {"enum": [kind]}, **properties},
        "required": ["kind", *required],
        "additionalProperties": False,
    }


def action_schema(o: Observation) -> dict:
    """JSON schema of only the actions this observation makes possible.

    Built from the observation alone, so it reveals nothing the inhabitant cannot see. It makes
    malformed combinations (a target on eat, text on move) impossible to generate, but it is a
    convenience, not authority: the engine validates every proposal again against the world.
    """
    goal: dict = {}
    if o.cognition:
        rooms = list(dict.fromkeys([o.room, o.home, *o.destinations]))
        if o.items_enabled:
            rooms = [o.room, *(room for room, _ in o.routes)]
        goal["goal"] = {
            "type": "object",
            "properties": {
                "kind": {"enum": ["visit", "eat", "rest"]},
                "target": {"enum": rooms},
            },
            "required": ["kind", "target"],
            "additionalProperties": False,
        }
    branches = [_branch("wait", **goal)]
    if o.destinations:
        branches.append(_branch("move", ("target",), target={"enum": list(o.destinations)}, **goal))
    if o.items_enabled:
        branches += _item_branches(o, goal)
    elif o.food > 0 and o.hunger >= o.eat_min_hunger:
        branches.append(_branch("eat", **goal))
    if o.room == o.home:
        branches.append(_branch("sleep", **goal))
    c = o.conversation
    if o.conversations_enabled and not c and o.invitees:
        branches.append(_branch("invite", ("target",), target={"enum": list(o.invitees)}))
    if c:
        cid = {"conversation_id": {"enum": [c.id]}}
        if c.status == "pending" and o.actor == c.participants[1]:
            branches += [_branch("accept", ("conversation_id",), **cid)]
            branches += [_branch("decline", ("conversation_id",), **cid)]
        branches.append(_branch("end", ("conversation_id",), **cid))
        if c.status == "active" and c.next_speaker == o.actor:
            text = {"type": "string", "minLength": 1, "maxLength": 240}
            branches.append(_branch("say", ("conversation_id", "text"), text=text, **cid))
    return {"anyOf": branches}


def _item_branches(o: Observation, goal: dict) -> list[dict]:
    """M2a: eat from the inventory, take from and put into accessible containers here."""
    branches = []
    edible = [v.item for v in o.inventory if v.edible]
    if edible and o.hunger >= o.eat_min_hunger:
        branches.append(_branch("eat", ("item",), item={"enum": edible}, **goal))
    for c in o.containers:
        if not c.accessible:
            continue
        # One branch per item, so the quantity bound is exact for that item.
        for v in c.items:
            branches += _transfer("take", c.id, v.item, (v.quantity, o.inventory_space), goal)
        for v in o.inventory:
            branches += _transfer("put", c.id, v.item, (v.quantity, c.space), goal)
    return branches


def _transfer(kind: str, container: str, item: str, bounds: tuple[int, int], goal: dict) -> list:
    most = min(TRANSFER_LIMIT, *bounds)
    if most < 1:
        return []
    return [
        _branch(
            kind,
            ("target", "item", "quantity"),
            target={"enum": [container]},
            item={"enum": [item]},
            quantity={"type": "integer", "minimum": 1, "maximum": most},
            **goal,
        )
    ]


class ProviderError(Exception):
    """Failure with a reason code only; deliberately carries no model or server text."""

    def __init__(self, reason: Reason) -> None:
        super().__init__(reason)
        self.reason: Reason = reason


class OllamaSettings(Boundary):
    model: str = Field(default="qwen3:8b", min_length=1, max_length=100)
    base_url: str = "http://127.0.0.1:11434"
    connect_timeout: float = Field(default=5.0, gt=0, le=60)
    read_timeout: float = Field(default=30.0, gt=0, le=600)
    num_ctx: int = Field(default=4096, ge=512, le=32768)
    max_prompt_tokens: int = Field(default=3000, ge=256)
    max_output_tokens: int = Field(default=512, ge=16)
    # Fictional development default; repetition is measured in the soak, not assumed.
    temperature: float = Field(default=0.5, ge=0, le=2)
    keep_alive: str = Field(default="5m", pattern=r"^\d{1,4}[smh]$|^0$")
    # Off: with mmap on, the runner kept a ~5 GB copy of the weights in system RAM even though the
    # whole model sat in VRAM (measured 2026-12-07: 5235 MB vs 925 MB). Load time is unaffected.
    use_mmap: bool = False

    @field_validator("base_url")
    @classmethod
    def loopback_only(cls, value: str) -> str:
        parts = urlsplit(value)
        if parts.scheme != "http" or parts.hostname not in LOOPBACK_HOSTS:
            raise ValueError("Only a local loopback Ollama endpoint is allowed")
        if parts.username or parts.password or parts.path not in ("", "/") or parts.query:
            raise ValueError("Endpoint must be a plain host and port")
        return value.rstrip("/")

    @model_validator(mode="after")
    def fits_context(self) -> "OllamaSettings":
        if self.max_prompt_tokens + self.max_output_tokens > self.num_ctx:
            raise ValueError("Prompt and output budgets must fit in the context window")
        return self


M2A_FIELDS = (
    "eat_min_hunger",
    "inventory",
    "inventory_space",
    "containers",
    "routes",
    "people",
)


def estimate_tokens(text: str) -> int:
    """Conservative heuristic (3 characters per token); avoids a tokenizer dependency."""
    return math.ceil(len(text) / 3)


def build_messages(
    observation: Observation, settings: OllamaSettings
) -> tuple[list[dict[str, str]], int]:
    """Deterministic prompt from this observation only; returns messages and dropped items.

    Over budget, the oldest memory goes first, then the oldest claim. Items are only left out
    of the prompt, never deleted from storage.
    """
    memories = list(observation.memories)
    conversation = observation.conversation
    claims = list(conversation.claims) if conversation else []
    dropped = 0
    while True:
        view = replace(
            observation,
            memories=tuple(memories),
            conversation=replace(conversation, claims=tuple(claims)) if conversation else None,
        )
        data = asdict(view)
        data.pop("cognition")
        data.pop("conversations_enabled")
        system = SYSTEM
        if data.pop("items_enabled"):
            data.pop("present")  # people carries the same with IDs
            data.pop("food")  # M2a food lives in containers
            system = SYSTEM_M2A
            user = "Summary: " + summary(view) + "\nObservation: "
        else:
            for key in M2A_FIELDS:
                data.pop(key)  # M1 prompts stay exactly as they were
            user = ""
        user += json.dumps(data, ensure_ascii=False, sort_keys=True)
        if estimate_tokens(system) + estimate_tokens(user) <= settings.max_prompt_tokens:
            return (
                [{"role": "system", "content": system}, {"role": "user", "content": user}],
                dropped,
            )
        if memories:
            memories.pop(min(range(len(memories)), key=lambda i: memories[i].tick))
        elif claims:
            claims.pop(0)
        else:
            raise ProviderError("context")
        dropped += 1


class OllamaProvider:
    def __init__(
        self, settings: OllamaSettings | None = None, client: httpx.Client | None = None
    ) -> None:
        self.settings = settings or OllamaSettings()
        # trust_env=False: proxy variables must never redirect inhabitant data off the machine.
        self.client = client or httpx.Client(trust_env=False)
        self.stats: Counter[str] = Counter()
        self.last_error: Reason | None = None
        self.last_call = CallDetails()

    def _timeout(self) -> httpx.Timeout:
        s = self.settings
        return httpx.Timeout(s.read_timeout, connect=s.connect_timeout)

    def _get(self, path: str) -> dict:
        try:
            response = self.client.get(self.settings.base_url + path, timeout=self._timeout())
            response.raise_for_status()
            body = response.json()
        except httpx.TimeoutException:
            raise ProviderError("timeout") from None
        except httpx.HTTPStatusError:
            raise ProviderError("http_error") from None
        except httpx.HTTPError:
            raise ProviderError("unreachable") from None
        except ValueError:
            raise ProviderError("bad_response") from None
        if not isinstance(body, dict):
            raise ProviderError("bad_response")
        return body

    def probe(self) -> dict[str, str]:
        """Version and digest of the configured model, for the run record."""
        version = self._get("/api/version").get("version")
        models = self._get("/api/tags").get("models")
        if not isinstance(version, str) or not isinstance(models, list):
            raise ProviderError("bad_response")
        for entry in models:
            if isinstance(entry, dict) and entry.get("name") == self.settings.model:
                digest = entry.get("digest")
                if isinstance(digest, str):
                    return {"ollama": version, "model": self.settings.model, "digest": digest}
        raise ProviderError("model_missing")

    def decide(self, observation: Observation) -> str:
        self.stats["calls"] += 1
        self.last_call = CallDetails()
        try:
            raw = self._propose(observation)
        except ProviderError as error:
            self.stats[error.reason] += 1
            self.last_error = error.reason
            raise
        self.stats["ok"] += 1
        return raw

    def _propose(self, observation: Observation) -> str:
        s = self.settings
        messages, dropped = build_messages(observation, s)
        self.stats["dropped_items"] += dropped
        body = {
            "model": s.model,
            "stream": False,
            "think": False,
            "messages": messages,
            "format": action_schema(observation),
            "options": {
                "num_ctx": s.num_ctx,
                "num_predict": s.max_output_tokens,
                "temperature": s.temperature,
                "use_mmap": s.use_mmap,
            },
            "keep_alive": s.keep_alive,
        }
        try:
            response = self.client.post(
                s.base_url + "/api/chat", json=body, timeout=self._timeout()
            )
        except httpx.TimeoutException:
            raise ProviderError("timeout") from None
        except httpx.HTTPError:
            raise ProviderError("unreachable") from None
        if response.status_code == 404:
            raise ProviderError("model_missing")
        if response.status_code != 200:
            raise ProviderError("http_error")
        try:
            answer = response.json()
            content = answer["message"]["content"]
        except ValueError, KeyError, TypeError:
            raise ProviderError("bad_response") from None
        if not isinstance(content, str):
            raise ProviderError("bad_response")
        self._count_tokens(answer)
        self.last_call.raw = content[:MAX_OUTPUT_CHARS]  # kept for admin diagnosis on failure
        if not content.strip():
            raise ProviderError("empty")
        if len(content) > MAX_OUTPUT_CHARS:
            raise ProviderError("too_long")
        try:
            json.loads(content)
        except ValueError:
            raise ProviderError("invalid_json") from None
        try:
            Action.model_validate_json(content)
        except ValueError:
            # Only classifies for statistics; the engine validates again independently.
            raise ProviderError("invalid_action") from None
        self.last_call.raw = None  # accepted output is recorded as the decision itself
        return content

    def _count_tokens(self, answer: dict) -> None:
        prompt, output = answer.get("prompt_eval_count"), answer.get("eval_count")
        if isinstance(prompt, int) and not isinstance(prompt, bool):
            self.last_call.prompt_tokens = prompt
            self.stats["prompt_tokens"] += prompt
            self.stats["max_prompt_tokens"] = max(self.stats["max_prompt_tokens"], prompt)
            if prompt > self.settings.max_prompt_tokens:
                self.stats["over_budget"] += 1
        if isinstance(output, int) and not isinstance(output, bool):
            self.last_call.output_tokens = output
            self.stats["output_tokens"] += output

    def unload(self) -> None:
        """Ask Ollama to free the model's RAM/VRAM now (keep_alive 0)."""
        body = {"model": self.settings.model, "keep_alive": 0}
        try:
            response = self.client.post(
                self.settings.base_url + "/api/generate", json=body, timeout=self._timeout()
            )
        except httpx.TimeoutException:
            raise ProviderError("timeout") from None
        except httpx.HTTPError:
            raise ProviderError("unreachable") from None
        if response.status_code != 200:
            raise ProviderError("http_error")
