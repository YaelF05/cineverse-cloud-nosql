const cine = db.getSiblingDB("cineverse_db");

printjson(cine.playback_sessions.aggregate([
  { $group: { _id: "$movie_id", minutes: { $sum: "$minutes" } } },
  { $sort: { minutes: -1, _id: 1 } },
  { $limit: 5 },
  { $lookup: {
    from: "media_catalog",
    localField: "_id",
    foreignField: "_id",
    as: "movie"
  } },
  { $unwind: "$movie" },
  { $project: { title: "$movie.title", minutes: 1 } },
  { $sort: { minutes: -1, _id: 1 } }
]).toArray());

printjson(cine.media_catalog.aggregate([
  { $unwind: "$genres" },
  { $group: {
    _id: "$genres",
    movies: { $sum: 1 },
    avgScore: { $avg: "$critic_score" }
  } },
  { $sort: { _id: 1 } }
]).toArray());
