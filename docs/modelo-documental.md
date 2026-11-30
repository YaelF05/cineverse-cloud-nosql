# Modelo documental de CineVerse Cloud

La base `cineverse_db` contiene tres colecciones. MongoDB guarda los
documentos en BSON. El proceso de carga conserva el año y las calificaciones
como números, y las fechas de reproducción como fechas BSON.

| Colección | Identificador | Contenido |
|---|---|---|
| `users` | `_id`, por ejemplo `u01` | Nombre, país y últimas cinco búsquedas. |
| `media_catalog` | `_id`, por ejemplo `m01` | Título, año, distribuidora, director, géneros, calificación crítica, reparto y especificaciones técnicas. |
| `playback_sessions` | `_id`, por ejemplo `s0` | Usuario, película, país de la sesión, fecha de inicio y minutos reproducidos. |

## Embebido y referencias

La ficha de una película muestra el reparto y las versiones de audio y video.
Embeber `cast` y `technical.tracks` permite recuperar la ficha con una lectura.
Cada versión conserva juntas su resolución y su pista de audio.

Cada reproducción genera un documento en `playback_sessions`. Los campos
`user_id` y `movie_id` referencian al usuario y al catálogo. El historial
puede crecer de forma independiente y una corrección al título se realiza
en un único documento. El país queda registrado en la sesión para conservar
el contexto de la reproducción.

Las búsquedas recientes se embeben en el usuario porque la interfaz necesita
solo las últimas cinco. La actualización con `$slice: -5` mantiene ese límite.

`critic_score` utiliza una escala de 0 a 10. La relación social `RATED`
en Neo4j utiliza una escala de 1 a 5.
