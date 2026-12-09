
import os
import xml.etree.ElementTree as ET
from pathlib import Path

from dotenv import load_dotenv
from pymongo import MongoClient
from neo4j import GraphDatabase


ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

MOVIE_ID = "m11"
USER_ID = "u01"
FRIEND_ID = "u02"


def leer_xml():
    """Extrae una película del archivo XML."""

    archivo = ROOT / "xml" / "syndication_feed.xml"
    raiz = ET.parse(archivo).getroot()

    movie = raiz.find(f"./movie[@id='{MOVIE_ID}']")

    if movie is None:
        raise ValueError("No se encontró la película")

    pelicula = {
        "_id": movie.get("id"),
        "title": movie.get("title"),
        "distributor": movie.get("studio"),
        "year": int(
            movie.get("year") or movie.findtext("year")
        ),
        "critic_score": float(movie.get("score")),
        "director": movie.findtext("director"),
        "genres": [
            g.text for g in movie.findall("genre")
        ],
        "cast": [
            {
                "name": a.text,
                "role": a.get("role")
            }
            for a in movie.findall("actor")
        ],
        "technical": {
            "tracks": [
                {
                    "resolution": t.get("res"),
                    "lang": t.get("lang")
                }
                for t in movie.findall("track")
            ]
        }
    }

    print("\n[1] Lectura del XML")
    print("Película:", pelicula["title"])
    print("Identificador:", pelicula["_id"])
    print("Director:", pelicula["director"])

    return pelicula


def insertar_mongo(cliente, pelicula):
    """Almacena la ficha documental en MongoDB."""

    db = cliente[
        os.getenv("MONGO_DATABASE", "cineverse_db")
    ]

    resultado = db.media_catalog.replace_one(
        {"_id": pelicula["_id"]},
        pelicula,
        upsert=True
    )

    print("\n[2] MongoDB")

    if resultado.upserted_id is not None:
        print("Película insertada correctamente.")
    else:
        print("Película existente actualizada.")

    print(
        "Total de películas:",
        db.media_catalog.count_documents({})
    )


def insertar_neo4j(driver, database, pelicula):
    """Crea el nodo y las relaciones de la película."""

    consulta = """
    MERGE (m:Movie {id: $movie_id})
    SET m.title = $title,
        m.year = $year

    MERGE (p:Person {name: $director})
    MERGE (p)-[:DIRECTED]->(m)

    WITH m
    UNWIND $genres AS genre

    MERGE (g:Genre {name: genre})
    MERGE (m)-[:IN_GENRE]->(g)
    """

    driver.execute_query(
        consulta,
        movie_id=pelicula["_id"],
        title=pelicula["title"],
        year=pelicula["year"],
        director=pelicula["director"],
        genres=pelicula["genres"],
        database_=database
    )

    print("\n[3] Neo4j")
    print("Nodo Movie creado o actualizado.")
    print("Relaciones DIRECTED e IN_GENRE creadas.")


def registrar_interaccion(driver, database):
    """Simula una interacción social para la demostración."""

    consulta = """
    MATCH (u:User {id: $friend_id})
    MATCH (m:Movie {id: $movie_id})

    MERGE (u)-[:WATCHED]->(m)
    MERGE (u)-[r:RATED]->(m)
    SET r.score = 5

    RETURN u.name AS usuario
    """

    registros, _, _ = driver.execute_query(
        consulta,
        friend_id=FRIEND_ID,
        movie_id=MOVIE_ID,
        database_=database
    )

    if not registros:
        raise RuntimeError(
            "No se pudo registrar la interacción. "
            "Comprueba la carga inicial de Neo4j."
        )

    print("\n[4] Interacción social de prueba")
    print(registros[0]["usuario"], "calificó la película con 5.")


def recomendar(driver, database, momento):
    """Ejecuta la consulta Cypher del módulo 3."""

    archivo = ROOT / "neo4j" / "recomendaciones.cypher"
    consulta = archivo.read_text(encoding="utf-8")

    registros, _, _ = driver.execute_query(
        consulta,
        user_id=USER_ID,
        database_=database
    )

    print(f"\nRECOMENDACIONES PARA ANA - {momento}")
    print("-" * 55)

    for registro in registros:
        print(
            f"{registro['id']} | "
            f"{registro['title']} | "
            f"Amigos: {registro['friends']} | "
            f"Promedio: {registro['score']:.1f}"
        )

    return [registro["id"] for registro in registros]


def main():

    print("=" * 55)
    print("CINEVERSE CLOUD - MODULO 5")
    print("INTEGRACION END-TO-END")
    print("=" * 55)

    database = os.getenv(
        "NEO4J_DATABASE", "cineverse-graph"
    )

    with MongoClient(
        os.getenv(
            "MONGO_URI", "mongodb://localhost:27028"
        ),
        serverSelectionTimeoutMS=5000
    ) as mongo, GraphDatabase.driver(
        os.getenv(
            "NEO4J_URI", "bolt://localhost:17687"
        ),
        auth=(
            os.getenv("NEO4J_USER", "neo4j"),
            os.environ["NEO4J_PASSWORD"]
        )
    ) as neo:

        mongo.admin.command("ping")
        neo.verify_connectivity()

        print("\nConexión con MongoDB y Neo4j exitosa.")

        # Verificar que existe la relación social inicial.
        registros, _, _ = neo.execute_query(
            """
            MATCH (a:User {id: $user_id})
                  -[:FOLLOWS]->
                  (b:User {id: $friend_id})
            RETURN a.id AS usuario
            """,
            user_id=USER_ID,
            friend_id=FRIEND_ID,
            database_=database
        )

        if not registros:
            raise RuntimeError(
                "Faltan los usuarios o relaciones iniciales."
            )

        recomendar(neo, database, "ANTES")

        pelicula = leer_xml()

        insertar_mongo(mongo, pelicula)
        insertar_neo4j(neo, database, pelicula)
        registrar_interaccion(neo, database)

        ids = recomendar(neo, database, "DESPUÉS")

        if MOVIE_ID not in ids:
            raise RuntimeError(
                "La película no aparece en las recomendaciones."
            )

    print("\n" + "=" * 55)
    print("INTEGRACION COMPLETADA CORRECTAMENTE")
    print("=" * 55)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        raise SystemExit(f"\n[ERROR] {error}")
