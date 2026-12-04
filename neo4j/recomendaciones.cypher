MATCH (me:User {id: $user_id})-[:FOLLOWS]->(friend:User)-[r:RATED]->(m:Movie)
WHERE r.score >= 4
  AND NOT EXISTS { MATCH (me)-[:WATCHED]->(m) }
RETURN m.id AS id,
       m.title AS title,
       count(DISTINCT friend) AS friends,
       avg(r.score) AS score
ORDER BY friends DESC, score DESC, id ASC;
