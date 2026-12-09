"""Action proposals as an input boundary: strict shape, no authority over the world.

A valid Action only says what was proposed. Whether it is allowed is decided by the engine
against the current world (see simulation.legal).
"""

from typing import Annotated, Literal

from pydantic import Field, model_validator

from jerba.domain import conversations
from jerba.domain.items import TRANSFER_LIMIT
from jerba.engine.configuration import Boundary, Identifier
from jerba.engine.creative import CreativeContent

TRANSFERS = frozenset({"take", "put"})


class GoalProposal(Boundary):
    kind: Literal["visit", "eat", "rest"]
    target: Identifier


class Action(Boundary):
    kind: Literal[
        "wait",
        "move",
        "step",
        "go",
        "eat",
        "sleep",
        "take",
        "put",
        "invite",
        "accept",
        "decline",
        "end",
        "say",
        "give",
        "leisure",
        "create",
        "meal_invite",
        "meal_accept",
        "meal_decline",
    ]
    target: Identifier | None = None
    goal: GoalProposal | None = None
    conversation_id: str | None = None
    text: str | None = None
    item: Identifier | None = None
    quantity: Annotated[int, Field(ge=1, le=TRANSFER_LIMIT)] | None = None
    hobby: Literal["draw", "beat", "craft", "read"] | None = None
    content: CreativeContent | None = None
    meal_id: str | None = None

    @model_validator(mode="after")
    def target_shape(self) -> "Action":
        if (self.kind in {"move", "step", "go", "invite", "give", "meal_invite"} | TRANSFERS) != (
            self.target is not None
        ):
            raise ValueError("Action target mismatch")
        if (self.kind in {"accept", "decline", "end", "say"}) != (self.conversation_id is not None):
            raise ValueError("Conversation ID mismatch")
        if (self.kind == "say") != (self.text is not None):
            raise ValueError("Text mismatch")
        if (self.kind in TRANSFERS | {"give"}) != (self.quantity is not None):
            raise ValueError("Quantity mismatch")
        if self.kind in TRANSFERS | {"give"} and self.item is None:
            raise ValueError("Item missing")
        if self.item is not None and self.kind not in TRANSFERS | {"eat", "give"}:
            raise ValueError("Item not allowed")
        if self.kind in conversations.SOCIAL_ACTIONS and self.goal is not None:
            raise ValueError("Social actions cannot propose goals")
        if (self.kind in {"create", "leisure"}) != (self.hobby is not None):
            raise ValueError("Hobby mismatch")
        if self.content is not None and (
            self.kind != "create" or self.content.medium != self.hobby
        ):
            raise ValueError("Creative content mismatch")
        if (self.kind in {"meal_accept", "meal_decline"}) != (self.meal_id is not None):
            raise ValueError("Meal ID mismatch")
        if (
            self.kind in {"create", "leisure", "give", "meal_invite", "meal_accept", "meal_decline"}
            and self.goal
        ):
            raise ValueError("New activities cannot propose a goal")
        return self
