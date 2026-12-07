# ADR 0002: M1b.1 memories and goals

Status: Accepted scope, 2026-12-07.

After confirming M1a worked and merging PR #1, the technical lead accepted the proposed next
increment with “lets go whatever u say” in response to the explicit M1b.1-only proposal.
Authorization covers bounded private episodic memory, retrieval and short persistent goals with
the mock provider. No conversations (M1b.2), real inference (M1c), publication or merge included.
The earlier push/PR authorization applied to M1a delivery, not a standing instruction to push.

Delivery follow-up, 2026-12-07: the technical lead explicitly authorized opening the M1b.1 PR,
approving it where GitHub permits, and merging it into main. This supersedes the earlier delivery
restriction for M1b.1 only. The next suggested increment is M1b.2 bounded mock conversations;
its concrete implementation contract remains to be established in the next chat.

Implementation choices within that scope:

- Engine-generated, structured memories reference actual event IDs. Witnesses are determined at
  event time from location and permissions; private goals/rejections are visible only to their actor.
  No model-created memories or retrospective copying of the global event history.
- At most 32 recent memories per inhabitant, at most 5 retrieved items per observation.
  Deterministic relevance and recency; no vector database or extra dependency.
- One goal at a time: visit a known permitted room, eat there, or rest at home. Provider proposes;
  engine validates. Completion requires an actual effect, with blocked/expired terminal states.
  Deadline is 32 simulation ticks. These bounds are fictional development rules, versioned together.
- Goals, memories, activities, clock and source events share the existing SQLite transaction.
  The bounded memory list is part of the JSON checkpoint; no relational schema change is needed.
- Opt-in configuration enables cognition in a new world. Existing M1a databases keep their
  original behavior, without fabricated historical memories. Physical effects are unchanged;
  new cognition worlds carry rules/cognition version m1b1-1 so older code rejects them safely.
  No in-place upgrade of a running M1a world in this slice.

Acceptance: isolated witnessed memory retrieval; multi-action persistent goals with independently
validated actions; bounded memory/context; deterministic replay; restart and commit-failure tests;
existing M1a and benchmark tests continue to pass without network, GPU or Ollama.
