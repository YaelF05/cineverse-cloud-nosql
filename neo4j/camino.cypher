MATCH (a:User {id: 'u01'}), (b:User {id: 'u06'})
MATCH p = shortestPath((a)-[:FOLLOWS*]->(b))
RETURN [n IN nodes(p) | n.id] AS path,
       length(p) AS hops;
