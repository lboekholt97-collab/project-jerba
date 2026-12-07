CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE checkpoint (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    state TEXT NOT NULL
);
CREATE TABLE decisions (
    action_id TEXT PRIMARY KEY,
    actor TEXT NOT NULL,
    proposal TEXT NOT NULL,
    outcome TEXT NOT NULL
);
CREATE TABLE events (
    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
    action_id TEXT NOT NULL REFERENCES decisions(action_id),
    actor TEXT NOT NULL,
    body TEXT NOT NULL
);
CREATE INDEX events_actor_sequence ON events(actor, sequence);
PRAGMA user_version = 1;
