"""Dutch summary from the already permission-filtered observation."""

from jerba.engine.observations import Observation


def dutch_summary(o: Observation) -> str:
    def listing(views: tuple) -> str:
        return ", ".join(f"{v.quantity} {v.item}" for v in views) or "niets"

    lines = [f"Je bent {o.name} in {o.room}. Honger {o.hunger}, energie {o.energy}."]
    lines += [
        f"{name} ({pid}) is hier en " + ("kan praten." if pid in o.invitees else "is bezig.")
        for pid, name in o.people
    ]
    if not o.people:
        lines.append("Er is niemand anders hier.")
    lines.append(f"Je draagt {listing(o.inventory)} (ruimte voor {o.inventory_space} meer).")
    for c in o.containers:
        lines.append(
            f"{c.name} ({c.id}) bevat {listing(c.items)}."
            if c.accessible
            else f"{c.name} ({c.id}) mag je niet openen."
        )
    if o.conversation:
        c = o.conversation
        other = next(p for p in c.participants if p != o.actor)
        who = dict(o.people).get(other, other)
        if c.status == "pending":
            lines.append(
                f"{who} nodigt je uit: accepteer of weiger."
                if o.actor == c.participants[1]
                else f"Je wacht op het antwoord van {who} op je uitnodiging."
            )
        else:
            lines.append(
                f"Je praat met {who}; "
                + (
                    "jij bent aan de beurt."
                    if c.next_speaker == o.actor
                    else "wacht op het antwoord."
                )
            )
    if o.living_enabled:
        day, minute, period = o.time_of_day
        label = {"night": "nacht", "morning": "ochtend", "afternoon": "middag", "evening": "avond"}[
            period
        ]
        lines.append(
            f"Dag {day}, {minute // 60:02}:{minute % 60:02} ({label}). "
            f"Vrije tijd {o.leisure}/100; laag betekent behoefte aan ontspanning."
        )
        if o.creative_options:
            lines.append("Je kunt hier een werk maken: " + ", ".join(o.creative_options) + ".")
        if o.meal:
            lines.append(
                f"Maaltijduitnodiging {o.meal[0]} van {o.meal[1]} aan {o.meal[2]}; "
                "iedereen gebruikt eigen eten. Accepteer of weiger als jij bent uitgenodigd."
            )
    return " ".join(lines)
