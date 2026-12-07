"""Action proposals as an input boundary: strict shape, no authority over the world.

A valid Action only says what was proposed. Whether it is allowed is decided by the engine
against the current world (see simulation.legal).
"""

from typing import Literal

from pydantic import model_validator

from jerba.domain import conversations
from jerba.engine.configuration import Boundary, Identifier


class GoalProposal(Boundary):
    kind: Literal["visit", "eat", "rest"]
    target: Identifier


class Action(Boundary):
    kind: Literal["wait", "move", "eat", "sleep", "invite", "accept", "decline", "end", "say"]
    target: Identifier | None = None
    goal: GoalProposal | None = None
    conversation_id: str | None = None
    text: str | None = None

    @model_validator(mode="after")
    def target_shape(self) -> "Action":
        if (self.kind in {"move", "invite"}) != (self.target is not None):
            raise ValueError("Action target mismatch")
        if (self.kind in {"accept", "decline", "end", "say"}) != (self.conversation_id is not None):
            raise ValueError("Conversation ID mismatch")
        if (self.kind == "say") != (self.text is not None):
            raise ValueError("Text mismatch")
        if self.kind in conversations.SOCIAL_ACTIONS and self.goal is not None:
            raise ValueError("Social actions cannot propose goals")
        return self
