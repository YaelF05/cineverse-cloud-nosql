const cine = db.getSiblingDB("cineverse_db");
const movies = JSON.parse(require("fs").readFileSync("build/catalogo.json", "utf8"));

const names = ["Ana", "Beto", "Cora", "Dani", "Ema", "Fede", "Gala", "Hugo", "Inés", "Joel"];
const countries = ["MX", "CO", "AR"];
const pairs = [
  ["m01", "m02"], ["m01", "m03", "m04"], ["m03", "m05"], ["m06"],
  ["m04"], ["m06"], ["m07"], ["m08"], ["m09"], ["m10"]
];
const userId = i => "u" + String(i + 1).padStart(2, "0");

// La película m11 se incorporará durante la demostración.
for (const movie of movies.filter(m => m._id !== "m11")) {
  cine.media_catalog.replaceOne({ _id: movie._id }, movie, { upsert: true });
}

for (let i = 0; i < names.length; i++) {
  cine.users.updateOne(
    { _id: userId(i) },
    {
      $set: { name: names[i], country: countries[i % 3] },
      $setOnInsert: { searches: ["mar", "sol", "tren", "sur", "noche"] }
    },
    { upsert: true }
  );
}

const operations = [];
for (let n = 0; n < 1000; n++) {
  const i = n % names.length;
  const history = pairs[i];
  const session = {
    _id: "s" + n,
    user_id: userId(i),
    country: countries[i % 3],
    movie_id: history[Math.floor(n / names.length) % history.length],
    started_at: new Date(Date.UTC(2026, 0, 1, 0, n)),
    minutes: 20 + n % 71
  };

  operations.push({
    replaceOne: {
      filter: { _id: session._id },
      replacement: session,
      upsert: true
    }
  });
}
cine.playback_sessions.bulkWrite(operations);

printjson({
  users: cine.users.countDocuments(),
  movies: cine.media_catalog.countDocuments(),
  sessions: cine.playback_sessions.countDocuments()
});
