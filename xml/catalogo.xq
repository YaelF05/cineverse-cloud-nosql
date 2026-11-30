xquery version "3.1";
declare option output:method "json";
declare variable $id as xs:string external := "";

array {
  for $m in /feed/movie
  let $year := xs:integer(($m/@year, $m/year)[1])
  let $score := xs:decimal($m/@score)
  where $score gt 7.5 and ($id = "" or $m/@id = $id)
  order by $year descending, string($m/@id)
  return map {
    "_id": string($m/@id),
    "title": string($m/@title),
    "distributor": string($m/@studio),
    "year": $year,
    "critic_score": $score,
    "director": string($m/director),
    "genres": array { $m/genre/string() },
    "cast": array {
      for $a in $m/actor
      return map { "name": string($a), "role": string($a/@role) }
    },
    "technical": map {
      "tracks": array {
        for $t in $m/track
        return map { "resolution": string($t/@res), "lang": string($t/@lang) }
      }
    }
  }
}
