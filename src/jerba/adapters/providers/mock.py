"""Pure deterministic mock: no GPU, SDK, network, host tools, or mutable context."""

from jerba.adapters.providers.examples import example_content
from jerba.engine.actions import Action, GoalProposal
from jerba.engine.observations import Observation


class MockProvider:
    def decide(self, observation: Observation) -> str:
        from jerba.engine.needs import reach

        return reach(observation, self._decide(observation))

    def _decide(self, observation: Observation) -> str:
        o = observation
        if o.living_enabled:
            from jerba.engine.needs import urgent_action

            urgent = urgent_action(o)
            if urgent:
                return urgent
            if o.meal:
                if o.meal[2] == o.actor:
                    kind = (
                        "meal_accept"
                        if o.hunger >= o.eat_min_hunger and any(v.edible for v in o.inventory)
                        else "meal_decline"
                    )
                    return Action(kind=kind, meal_id=o.meal[0]).model_dump_json()
                return Action(kind="wait").model_dump_json()
            if o.meal_invitees and o.decision % 3 == 0:
                return Action(kind="meal_invite", target=o.meal_invitees[0]).model_dump_json()
            if o.leisure <= 55 and o.creative_options:
                hobby = o.creative_options[o.decision % len(o.creative_options)]
                return Action(
                    kind="create", hobby=hobby, content=example_content(hobby)
                ).model_dump_json()
            if o.leisure <= min(35, o.leisure_start_max) and "read" in o.hobbies:
                return Action(kind="leisure", hobby="read").model_dump_json()
        if o.conversations_enabled:
            seats = [s.id for s in o.spots if "sit" in s.uses and not s.here]
            if seats and not o.conversation and o.decision % 4 == 1:
                return Action(kind="go", target=seats[0]).model_dump_json()
            if o.floor_steps and not o.conversation and o.decision % 4 == 1:
                direction = o.floor_steps[(o.decision // 4) % len(o.floor_steps)]
                return Action(kind="step", target=direction).model_dump_json()
            social = self._social(o)
            if social is not None:
                return social.model_dump_json()
        if o.items_enabled:
            supplies = self._supplies(o)
            if supplies is not None:
                return supplies.model_dump_json()
        if o.cognition:
            return self._cognitive(o).model_dump_json()
        if o.energy <= 30 and o.room == o.home:
            action = Action(kind="sleep")
        elif o.energy <= 30 and o.home in o.destinations:
            action = Action(kind="move", target=o.home)
        elif o.hunger >= 35 and o.food:
            action = Action(kind="eat")
        elif o.destinations and o.decision % 3 == 0:
            action = Action(kind="move", target=o.destinations[o.decision % len(o.destinations)])
        else:
            action = Action(kind="wait")
        return action.model_dump_json()

    @staticmethod
    def _social(o: Observation) -> Action | None:
        c = o.conversation
        urgent = o.energy <= 30 or o.hunger >= 70
        if c:
            if urgent:
                kind = (
                    "decline" if c.status == "pending" and o.actor == c.participants[1] else "end"
                )
                return Action(kind=kind, conversation_id=c.id)
            if c.status == "pending":
                if o.actor == c.participants[1]:
                    return Action(kind="accept", conversation_id=c.id)
                return Action(kind="wait")
            if c.next_speaker == o.actor:
                lines = (
                    "Ik vind het hier rustig.",
                    "Dat klinkt prettig.",
                    "Ik neem straks weer wat tijd voor mezelf.",
                    "Prima, dat doe ik ook.",
                    "Fijn dat we even konden praten.",
                    "Tot later!",
                )
                return Action(kind="say", conversation_id=c.id, text=lines[c.turns])
            return Action(kind="wait")
        if not urgent and o.invitees:
            return Action(kind="invite", target=o.invitees[0])
        return None

    @staticmethod
    def _supplies(o: Observation) -> Action | None:
        """M2a: eat when hungry, stock up from public supply, store surplus at home."""
        edible = [v.item for v in o.inventory if v.edible]
        if o.hunger >= max(35, o.eat_min_hunger) and edible:
            return Action(kind="eat", item=edible[0])
        carried = sum(v.quantity for v in o.inventory)
        for c in o.containers:
            food = [v.item for v in c.items if v.edible]
            if not c.accessible or not food or not o.inventory_space:
                continue
            if o.hunger >= 35 or (c.public and carried < 2):
                amount = min(
                    2, o.inventory_space, next(v.quantity for v in c.items if v.item == food[0])
                )
                return Action(kind="take", target=c.id, item=food[0], quantity=amount)
        if carried >= 2:
            for c in o.containers:
                if c.accessible and not c.public and c.space:
                    return Action(kind="put", target=c.id, item=o.inventory[0].item, quantity=1)
        return None

    @staticmethod
    def _cognitive(o: Observation) -> Action:
        proposal = None
        if o.goal and o.goal.status == "active":
            kind, target = o.goal.kind, o.goal.target
        else:
            if o.energy <= 30:
                kind, target = "rest", o.home
            elif o.hunger >= 35 and o.food:
                kind, target = "eat", o.room
            elif o.destinations:
                # Prefer a destination not recently visited in this actor's retrieved memories.
                # M2a knows the whole reachable map; M1 only the neighbors.
                candidates = [room for room, _ in o.routes] or list(o.destinations)
                visits = {
                    room: max(
                        (
                            m.tick
                            for m in o.memories
                            if m.actor == o.actor
                            and m.action == "move"
                            and m.kind == "completed"
                            and m.room == room
                        ),
                        default=-1,
                    )
                    for room in candidates
                }
                # Ties rotate with the decision count so unvisited rooms all get a turn.
                turn = {
                    room: (i - o.decision) % len(candidates) for i, room in enumerate(candidates)
                }
                kind, target = "visit", min(candidates, key=lambda room: (visits[room], turn[room]))
            else:
                return Action(kind="wait")
            proposal = GoalProposal(kind=kind, target=target)
        if o.energy <= 15 and o.room == o.home:
            action = Action(kind="sleep")
        elif o.hunger >= 70 and o.food:
            action = Action(kind="eat")
        elif target != o.room and (step := dict(o.routes).get(target, target)) in o.destinations:
            action = Action(kind="move", target=step)
        elif target == o.room and kind == "rest":
            action = Action(kind="sleep")
        elif target == o.room and kind == "eat" and o.food:
            action = Action(kind="eat")
        else:
            action = Action(kind="wait")
        return action.model_copy(update={"goal": proposal})
