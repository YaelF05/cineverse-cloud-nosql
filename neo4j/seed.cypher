CREATE CONSTRAINT user_id IF NOT EXISTS
FOR (u:User) REQUIRE u.id IS UNIQUE;

CREATE CONSTRAINT movie_id IF NOT EXISTS
FOR (m:Movie) REQUIRE m.id IS UNIQUE;

CREATE CONSTRAINT person_name IF NOT EXISTS
FOR (p:Person) REQUIRE p.name IS UNIQUE;

CREATE CONSTRAINT genre_name IF NOT EXISTS
FOR (g:Genre) REQUIRE g.name IS UNIQUE;

UNWIND [
  ['u01','Ana'], ['u02','Beto'], ['u03','Cora'],
  ['u04','Dani'], ['u05','Ema'], ['u06','Fede']
] AS row
MERGE (u:User {id: row[0]})
SET u.name = row[1];

UNWIND [
  ['m01','Umbral','Eva Sol',['Sci-Fi','Drama']],
  ['m02','La orilla','Leo Paz',['Drama']],
  ['m03','Órbita','Noa Luz',['Sci-Fi']],
  ['m04','Turno de noche','Iván Mar',['Suspenso']],
  ['m05','Sal de mar','Leo Paz',['Drama']],
  ['m06','Bajo cero','Eva Sol',['Suspenso']]
] AS row
MERGE (m:Movie {id: row[0]})
SET m.title = row[1]
MERGE (p:Person {name: row[2]})
MERGE (p)-[:DIRECTED]->(m)
WITH m, row
UNWIND row[3] AS genre
MERGE (g:Genre {name: genre})
MERGE (m)-[:IN_GENRE]->(g);

UNWIND [
  ['u01','u02'], ['u01','u03'], ['u02','u04'],
  ['u04','u05'], ['u05','u06']
] AS edge
MATCH (a:User {id: edge[0]}), (b:User {id: edge[1]})
MERGE (a)-[r:FOLLOWS]->(b)
SET r.since = date('2025-12-01');

UNWIND [
  ['u01','m01',4], ['u01','m02',5], ['u02','m01',5],
  ['u02','m03',5], ['u02','m04',3], ['u03','m03',4],
  ['u03','m05',4], ['u04','m06',5], ['u05','m04',4], ['u06','m06',4]
] AS row
MATCH (u:User {id: row[0]}), (m:Movie {id: row[1]})
MERGE (u)-[:WATCHED]->(m)
MERGE (u)-[r:RATED]->(m)
SET r.score = row[2];
