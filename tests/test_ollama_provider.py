import json
from dataclasses import replace
from pathlib import Path

import httpx
import pytest
from pydantic import ValidationError

from jerba.adapters.providers.ollama import (
    OllamaProvider,
    OllamaSettings,
    ProviderError,
    action_schema,
    build_messages,
)
from jerba.adapters.sqlite.store import Store
from jerba.engine.configuration import WorldConfig
from jerba.engine.observations import observe


@pytest.fixture
def config():
    return WorldConfig.model_validate_json(
        Path("tests/fixtures/m1b2.json").read_text(encoding="utf-8")
    )


def provider_for(handler, **settings):
    client = httpx.Client(transport=httpx.MockTransport(handler), trust_env=False)
    return OllamaProvider(OllamaSettings(**settings), client)


def reply(content, **extra):
    return httpx.Response(200, json={"message": {"content": content}, **extra})


def test_valid_response_and_request_shape(config):
    seen = []

    def handler(request):
        seen.append(request)
        return reply('{"kind":"wait"}', prompt_eval_count=400, eval_count=7)

    p = provider_for(handler)
    assert p.decide(observe(config.world(), "mira")) == '{"kind":"wait"}'
    (request,) = seen
    assert request.url.host == "127.0.0.1" and request.url.path == "/api/chat"
    body = json.loads(request.content)
    assert body["stream"] is False and body["model"] == "qwen3:8b"
    assert body["options"]["num_predict"] == 512 and body["options"]["num_ctx"] == 4096
    assert body["options"]["use_mmap"] is False  # no second copy of the weights in system RAM
    assert "tools" not in body and "format" in body
    assert p.stats["ok"] == 1 and p.stats["prompt_tokens"] == 400 and p.stats["output_tokens"] == 7


def test_prompt_contains_only_own_private_data(config):
    world = config.world()
    mira, sam = observe(world, "mira"), observe(world, "sam")
    own = json.dumps(build_messages(mira, OllamaSettings())[0], ensure_ascii=False)
    assert "blauw schrift" in own and "groene steen" not in own
    other = json.dumps(build_messages(sam, OllamaSettings())[0], ensure_ascii=False)
    assert "groene steen" in other and "blauw schrift" not in other


@pytest.mark.parametrize(
    ("response", "reason"),
    [
        (reply(""), "empty"),
        (reply("   "), "empty"),
        (reply("Ik kan dat niet doen."), "invalid_json"),
        (reply('{"kind":"fly"}'), "invalid_action"),
        (reply('{"kind":"wait","extra":1}'), "invalid_action"),
        (reply("x" * 4097), "too_long"),
        (reply(None), "bad_response"),
        (httpx.Response(200, text="not json"), "bad_response"),
        (httpx.Response(200, json={"nothing": 1}), "bad_response"),
        (httpx.Response(404, text="model secret-sentinel"), "model_missing"),
        (httpx.Response(500, text="server secret-sentinel"), "http_error"),
    ],
)
def test_bad_responses_have_reason_codes_without_server_text(config, response, reason):
    p = provider_for(lambda request: response)
    with pytest.raises(ProviderError) as caught:
        p.decide(observe(config.world(), "mira"))
    assert caught.value.reason == reason
    assert "sentinel" not in str(caught.value) and p.stats[reason] == 1
    assert p.last_error == reason


def test_timeout_and_unreachable(config):
    def timeout(request):
        raise httpx.ReadTimeout("slow secret-sentinel")

    def refused(request):
        raise httpx.ConnectError("refused secret-sentinel")

    for handler, reason in ((timeout, "timeout"), (refused, "unreachable")):
        p = provider_for(handler)
        with pytest.raises(ProviderError) as caught:
            p.decide(observe(config.world(), "mira"))
        assert caught.value.reason == reason and "sentinel" not in str(caught.value)
        assert p.stats["calls"] == 1  # no retries


@pytest.mark.parametrize(
    "url",
    [
        "http://example.com:11434",
        "https://127.0.0.1:11434",
        "http://127.0.0.1.evil.test:11434",
        "http://user:pw@127.0.0.1:11434",
        "http://127.0.0.1:11434/path",
    ],
)
def test_only_plain_loopback_endpoint_is_allowed(url):
    with pytest.raises(ValidationError):
        OllamaSettings(base_url=url)
    assert OllamaSettings(base_url="http://localhost:11434/").base_url == "http://localhost:11434"


def test_budgets_must_fit_context_window():
    with pytest.raises(ValidationError):
        OllamaSettings(num_ctx=1024, max_prompt_tokens=900, max_output_tokens=512)


def test_over_budget_drops_oldest_memories_then_claims_but_never_storage(config):
    world = config.world()
    from jerba.domain.world import Claim, Memory

    mems = tuple(Memory(f"e{i}", i, "mira", "completed", "wait", "square", None) for i in range(5))
    claims = tuple(
        Claim(f"c{i}", "conversation:x", i + 1, "sam", ("mira",), i, "tekst " * 20)
        for i in range(4)
    )
    base = observe(world, "mira")
    from jerba.engine.observations import ConversationView

    view = ConversationView("conversation:x", ("mira", "sam"), "active", 16, "mira", 4, claims)
    obs = replace(base, memories=mems, conversation=view)
    full, dropped = build_messages(obs, OllamaSettings())
    assert dropped == 0
    size = len(full[1]["content"])
    tight = OllamaSettings(max_prompt_tokens=(len(full[0]["content"]) + size) // 3 - 60)
    messages, dropped = build_messages(obs, tight)
    assert 0 < dropped <= 5  # memories go first, oldest tick first
    assert '"e0"' not in messages[1]["content"] and '"c3"' in messages[1]["content"]
    assert len(obs.memories) == 5 and len(obs.conversation.claims) == 4  # input untouched
    with pytest.raises(ProviderError) as caught:
        build_messages(obs, OllamaSettings(max_prompt_tokens=256, num_ctx=4096))
    assert caught.value.reason == "context"


def test_prompt_is_deterministic(config):
    obs = observe(config.world(), "mira")
    assert build_messages(obs, OllamaSettings()) == build_messages(obs, OllamaSettings())


def test_over_budget_prompt_tokens_are_counted(config):
    p = provider_for(lambda request: reply('{"kind":"wait"}', prompt_eval_count=3500))
    p.decide(observe(config.world(), "mira"))
    assert p.stats["over_budget"] == 1 and p.stats["max_prompt_tokens"] == 3500


def test_probe_returns_version_and_digest_or_reason():
    def handler(request):
        if request.url.path == "/api/version":
            return httpx.Response(200, json={"version": "0.99.0"})
        return httpx.Response(200, json={"models": [{"name": "qwen3:8b", "digest": "abc123"}]})

    assert provider_for(handler).probe() == {
        "ollama": "0.99.0",
        "model": "qwen3:8b",
        "digest": "abc123",
    }
    with pytest.raises(ProviderError) as caught:
        provider_for(handler, model="other:1b").probe()
    assert caught.value.reason == "model_missing"

    def down(request):
        raise httpx.ConnectError("no")

    with pytest.raises(ProviderError) as caught:
        provider_for(down).probe()
    assert caught.value.reason == "unreachable"


def test_failing_ollama_degrades_to_one_wait_per_opportunity(config, tmp_path):
    calls = []

    def handler(request):
        calls.append(request)
        raise httpx.ConnectError("refused secret-sentinel")

    p = provider_for(handler)
    with Store(tmp_path / "w.sqlite3", config) as store:
        outcomes = [store.step(p) for _ in range(3)]
        events = store.connection.execute("SELECT body FROM events").fetchall()
    assert [o.accepted for o in outcomes] == [False] * 3
    assert all(o.action == "wait" for o in outcomes)
    assert len(calls) == 3  # exactly one call per opportunity, no retries
    assert "sentinel" not in json.dumps([o.message for o in outcomes] + [list(e) for e in events])


# --- per-observation action schema (found in the first rehearsal: eat + target was rejected) ---


def branches(observation):
    return {b["properties"]["kind"]["enum"][0]: b for b in action_schema(observation)["anyOf"]}


def minimal(branch):
    """Smallest instance the schema allows for this branch."""
    out = {}
    for name in branch["required"]:
        spec = branch["properties"][name]
        out[name] = spec["enum"][0] if "enum" in spec else "hallo"
    return out


def opened(config, accept=True):
    from jerba.engine.simulation import apply

    world = config.world()
    world.inhabitants["mira"].activity = None
    apply(world, "mira", "decision:0", '{"kind":"invite","target":"sam"}')
    if accept:
        cid = next(iter(world.conversations))
        world.inhabitants["sam"].activity = None
        apply(world, "sam", "decision:1", json.dumps({"kind": "accept", "conversation_id": cid}))
    return world


def test_schema_only_offers_possible_actions_without_targets_on_eat(config):
    square = branches(observe(config.world(), "mira"))
    assert set(square) == {"wait", "move", "eat", "invite"}  # not at home: no sleep
    assert "target" not in square["eat"]["properties"]  # the rehearsal's rejected shape
    assert square["move"]["properties"]["target"] == {"enum": ["mira_home"]}
    assert square["invite"]["properties"]["target"] == {"enum": ["sam"]}
    assert square["wait"]["additionalProperties"] is False

    world = config.world()
    world.inhabitants["mira"].room = "mira_home"
    home = branches(observe(world, "mira"))
    assert "sleep" in home and set(home["move"]["properties"]["target"]["enum"]) == {"square"}

    world.rooms["mira_home"].food = 0
    assert "eat" not in branches(observe(world, "mira"))


def test_every_schema_branch_is_accepted_by_the_engine_shape(config):
    from jerba.engine.actions import Action

    observations = [observe(config.world(), "mira")]
    pending = opened(config, accept=False)
    observations += [observe(pending, "sam"), observe(pending, "mira")]
    active = opened(config)
    observations += [observe(active, "mira"), observe(active, "sam")]
    for obs in observations:
        for kind, branch in branches(obs).items():
            assert Action.model_validate(minimal(branch)).kind == kind


def test_schema_follows_conversation_role_and_turn(config):
    pending = opened(config, accept=False)
    assert set(branches(observe(pending, "sam"))) >= {"accept", "decline", "end"}
    assert set(branches(observe(pending, "mira"))) & {"accept", "decline", "say"} == set()
    assert "end" in branches(observe(pending, "mira"))
    active = opened(config)
    mira, sam = branches(observe(active, "mira")), branches(observe(active, "sam"))
    assert "say" in mira and "say" not in sam and "end" in sam  # initiator speaks first
    say = mira["say"]["properties"]
    assert say["text"] == {"type": "string", "minLength": 1, "maxLength": 240}
    assert "invite" not in mira  # no second conversation while one is open


def test_schema_reveals_only_values_the_observation_already_holds(config):
    obs = observe(opened(config), "mira")
    blob = json.dumps(action_schema(obs), ensure_ascii=False)
    assert "groene steen" not in blob and "blauw schrift" not in blob
    for room in ("square", "mira_home", "sam_home"):
        # Rooms appear only if the observation lists them (own room, home, destinations).
        assert (room in blob) == (room in {obs.room, obs.home, *obs.destinations})


def test_request_uses_the_observation_schema_and_eat_with_target_still_fails(config):
    seen = []

    def handler(request):
        seen.append(json.loads(request.content))
        return reply('{"kind":"eat","target":"mira_home"}')

    p = provider_for(handler)
    obs = observe(config.world(), "mira")
    with pytest.raises(ProviderError) as caught:
        p.decide(obs)
    assert caught.value.reason == "invalid_action"  # the engine-side rule is unchanged
    assert seen[0]["format"] == action_schema(obs) and "anyOf" in seen[0]["format"]
