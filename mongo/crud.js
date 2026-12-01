const cine = db.getSiblingDB("cineverse_db");

printjson(cine.media_catalog.find({
  "technical.tracks": {
    $elemMatch: { resolution: "4K-HDR", lang: "es-MX" }
  }
}, { _id: 1, title: 1 }).sort({ _id: 1 }).toArray());

cine.users.findOneAndUpdate(
  { _id: "u01", searches: { $ne: "órbita" } },
  { $push: { searches: { $each: ["luna", "órbita"], $slice: -5 } } },
  { returnDocument: "after" }
);

printjson(cine.users.findOne({ _id: "u01" }, { searches: 1 }));
