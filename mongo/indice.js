const sessions = db.getSiblingDB("cineverse_db").playback_sessions;
const name = "user_started_desc";

// Restablece únicamente el índice de esta prueba en la base de demostración.
if (sessions.getIndexes().some(index => index.name === name)) {
  sessions.dropIndex(name);
}

function plan() {
  return sessions.find({
    user_id: "u01",
    started_at: { $gte: ISODate("2026-01-01T15:00:00Z") }
  }).sort({ started_at: -1 }).explain("executionStats");
}

const before = plan();
sessions.createIndex({ user_id: 1, started_at: -1 }, { name });
const after = plan();

print(EJSON.stringify({ before, after }, null, 2));
