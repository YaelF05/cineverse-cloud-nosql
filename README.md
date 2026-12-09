# CineVerse Cloud

Prototipo de persistencia políglota NoSQL para una plataforma de streaming.
Cada motor resuelve uno de los problemas del sistema relacional original:

| Problema | Motor | Qué hace en el proyecto |
|---|---|---|
| Metadatos XML heterogéneos de las distribuidoras | BaseX (XPath y XQuery) | Consulta el feed y lo transforma a JSON limpio. |
| Latencia en la ficha de películas y en la telemetría | MongoDB | Guarda el catálogo con reparto y pistas embebidos, y las sesiones de reproducción. |
| Recomendaciones sociales recursivas | Neo4j | Recomienda películas calificadas por amigos y calcula caminos entre usuarios. |
| Límite de escalabilidad horizontal | Análisis escrito | Propone shard key, replica set y matriz CAP. |

## Estructura del repositorio

```text
cineverse-cloud-nosql/
├── compose.yaml              # MongoDB 7.0 y Neo4j 5.26 en Docker
├── .env.example              # Variables de entorno de ejemplo
├── xml/
│   ├── syndication_feed.xml  # Feed de 12 películas de 5 distribuidoras
│   ├── consultas.xpath       # Las dos consultas XPath
│   └── catalogo.xq           # Transformación XQuery FLWOR a JSON
├── mongo/
│   ├── seed.js               # Carga de users, media_catalog y playback_sessions
│   ├── crud.js               # $elemMatch y $push con $each y $slice
│   ├── agregaciones.js       # Top 5 con $lookup y promedio por género con $unwind
│   └── indice.js             # Índice compuesto y explain("executionStats")
├── neo4j/
│   ├── seed.cypher           # Restricciones de unicidad y carga con MERGE
│   ├── recomendaciones.cypher  # Recomendación social colaborativa
│   └── camino.cypher         # Camino mínimo con shortestPath()
├── integration/
│   ├── requirements.txt
│   └── integrar.py           # Script de integración de extremo a extremo
├── docs/
│   ├── modelo-documental.md  # Embebido frente a referencia en MongoDB
│   └── analisis-tecnico.md   # Shard key, replica set y matriz CAP
└── evidencias/               # Salidas de explain y PROFILE
```

## Requisitos

- Docker Desktop con Compose v2.
- BaseX 12 con el comando `basex` disponible. En macOS: `brew install basex`.
- Bash o Zsh. Todos los comandos se ejecutan desde la raíz del repositorio.

## 1. Preparar el entorno

```bash
cp .env.example .env
```

Edita `.env` y cambia `NEO4J_PASSWORD` por una contraseña local de al menos
ocho caracteres antes del primer arranque. Las demás variables ya apuntan a los
puertos de `compose.yaml`.

```bash
mkdir -p build evidencias

set -a
. ./.env
set +a

docker compose up -d --wait
```

MongoDB queda en `localhost:27028` y Neo4j en `localhost:17687`, con Neo4j
Browser en `http://localhost:17474`. Estos puertos evitan conflictos con
instalaciones locales en los puertos habituales.

## 2. Módulo 1: XML, XPath y XQuery

```bash
basex -ixml/syndication_feed.xml xml/consultas.xpath
basex -ixml/syndication_feed.xml -obuild/catalogo.json xml/catalogo.xq
```

Resultados esperados de las consultas XPath:

| Consulta | Resultado |
|---|---|
| Títulos con versión 4K-HDR y audio es-MX | Umbral, Órbita, Señal de vuelta |
| Directores premiados en películas Sci-Fi | Eva Sol, Noa Luz |

*La orilla* tiene una pista 4K-HDR en inglés y otra HD en español. No aparece en
la primera consulta porque ambas condiciones deben cumplirse en la misma pista.

La XQuery filtra las películas con calificación crítica mayor a 7.5, las ordena
por año descendente y genera `build/catalogo.json` con 11 películas. *El límite*
queda fuera por tener exactamente 7.5. Dos distribuidoras envían el año como
elemento `<year>` y las demás como atributo; la transformación unifica ambos
formatos.

## 3. Módulo 2: MongoDB y MQL

```bash
mongo_file() {
  docker compose exec -T mongo mongosh --norc --quiet --file "$1"
}

mongo_file mongo/seed.js
mongo_file mongo/crud.js
mongo_file mongo/agregaciones.js
mongo_file mongo/indice.js > evidencias/mongo-explain.json
```

La carga crea la base `cineverse_db` con 10 usuarios, 10 películas y 1,000
sesiones. Los
identificadores son fijos, así que los scripts se pueden repetir sin duplicar
datos.

| Script | Resultado esperado |
|---|---|
| `crud.js` | `$elemMatch` devuelve Umbral y Órbita. Las búsquedas de Ana quedan en `tren, sur, noche, luna, órbita`. |
| `agregaciones.js` | Bajo cero encabeza el top 5 con 10,861 minutos. Drama tiene 5 películas con promedio 8.14. |
| `indice.js` | La consulta pasa de `COLLSCAN` con 1,000 documentos examinados a `IXSCAN` con 10. |

El índice `{ user_id: 1, started_at: -1 }` coloca primero el campo de igualdad y
después el de rango y orden. La justificación del modelo está en
`docs/modelo-documental.md`.

## 4. Módulo 3: Neo4j y Cypher

El grafo del proyecto se llama `cineverse_graph`. Neo4j no admite guiones bajos
en el nombre de una base, por lo que la base física se llama `cineverse-graph`.

```bash
cypher() {
  docker compose exec -T neo4j cypher-shell \
    -a bolt://localhost:7687 -u neo4j -p "$NEO4J_PASSWORD" \
    -d cineverse-graph --format verbose "$@"
}

cypher < neo4j/seed.cypher
cypher -P "{user_id:'u01'}" < neo4j/recomendaciones.cypher
cypher < neo4j/camino.cypher
```

El grafo contiene nodos `:User`, `:Movie`, `:Person` y `:Genre`, unidos por
`FOLLOWS`, `WATCHED`, `RATED {score}`, `DIRECTED` e `IN_GENRE`. Los
identificadores `u01` y `m01` representan al mismo usuario y película que en
MongoDB.

Ana (`u01`) recibe dos recomendaciones:

| Película | Amigos que la recomiendan | Promedio |
|---|---:|---:|
| Órbita | 2 | 4.5 |
| Sal de mar | 1 | 4.0 |

El camino mínimo de Ana a Fede es `u01 → u02 → u04 → u05 → u06`, con 4 saltos.

### Planes de ejecución con PROFILE

```bash
{ printf 'PROFILE '; cat neo4j/recomendaciones.cypher; } |
  cypher -P "{user_id:'u01'}" > evidencias/neo4j-recomendaciones.txt

{ printf 'PROFILE '; cat neo4j/camino.cypher; } |
  cypher > evidencias/neo4j-camino.txt
```

Para la captura visual, abre `http://localhost:17474`, conecta con
`bolt://localhost:17687`, usuario `neo4j` y la contraseña de `.env`, y selecciona
`cineverse-graph`. Ejecuta `:param user_id => 'u01'` y después la consulta de
`neo4j/recomendaciones.cypher` con `PROFILE` delante de `MATCH`. La captura del
plan está en `evidencias/neo4j-profile.png`.

## 5. Módulo 4: Distribución, escalabilidad y CAP

El análisis está en `docs/analisis-tecnico.md` y no requiere desplegar un
clúster. Cubre tres puntos:

- **Shard key:** compara `{ started_at: 1 }` con `{ country: 1, user_id: "hashed" }`
  y elige la segunda para evitar que las escrituras nuevas se concentren en un
  solo shard.
- **Replica set de tres nodos:** explica el papel de `writeConcern: { w: "majority" }`
  y la elección automática de un nuevo primario.
- **Matriz CAP:** catálogo y streaming como AP con BASE; facturación y licencias
  como CP con ACID.

## Evidencias

| Archivo | Contenido |
|---|---|
| `evidencias/mongo-explain.json` | Planes `before` y `after` del índice compuesto. |
| `evidencias/neo4j-recomendaciones.txt` | `PROFILE` de la recomendación social. |
| `evidencias/neo4j-camino.txt` | `PROFILE` del camino mínimo. |
| `evidencias/neo4j-profile.png` | Captura del plan en Neo4j Browser. |

Para detener los servicios y conservar los datos: `docker compose stop`.
