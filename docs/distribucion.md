# Distribución de CineVerse Cloud

## Selección de shard key para `playback_sessions`

La colección recibe una escritura por sesión. En una hora de alta demanda, muchos usuarios del mismo país pueden iniciar una reproducción al mismo tiempo.

| Candidata | Comportamiento de escritura | Consecuencia para las consultas |
|---|---|---|
| `{ started_at: 1 }` | Los valores crecen con el tiempo. Las sesiones nuevas se concentran en el rango más reciente y el shard que lo posee concentra las escrituras. | Facilita localizar intervalos de tiempo. |
| `{ country: 1, user_id: "hashed" }` | El país permite delimitar zonas. Dentro de cada país, el hash distribuye usuarios diferentes entre rangos que pueden repartirse entre varios shards. | Una consulta con país y usuario puede dirigirse al rango correspondiente. Una consulta global por fecha puede alcanzar varios shards. |

**Elección.** Para la telemetría de reproducción usaría `{ country: 1, user_id: "hashed" }`. La carga procede de muchos usuarios activos y el principal riesgo es concentrar los estrenos en un único rango temporal. Configuraría las zonas geográficas y asignaría varios shards a las zonas de mayor tráfico. Si una zona tiene un solo shard, ese país sigue limitado por la capacidad de ese shard. Las sesiones de un mismo usuario también conservan el mismo valor de la clave. [Sharding por hash compuesto](https://www.mongodb.com/docs/manual/core/hashed-sharding/) · [Zonas de MongoDB](https://www.mongodb.com/docs/manual/core/zone-sharding/)

## Replica set de tres nodos

```text
                       Aplicación
                           |
                        escritura
                           v
                        Primario
                       /        \
                  oplog          oplog
                    v              v
              Secundario A    Secundario B
```

Los tres nodos almacenan datos y votan. El primario recibe las escrituras y los secundarios replican las operaciones del `oplog`. Con `writeConcern: { w: "majority" }`, la confirmación requiere una mayoría de los tres miembros, es decir, dos. Esto permite confirmar una escritura si uno de los secundarios está fuera de servicio y los otros dos miembros se mantienen comunicados. [Replicación](https://www.mongodb.com/docs/manual/replication/) · [Write concern](https://www.mongodb.com/docs/manual/reference/write-concern/)

Si cae el primario, un secundario elegible puede iniciar una elección. Con dos votos puede convertirse en el nuevo primario. Durante la elección hay una pausa en las escrituras. Si solo queda un nodo comunicado, ese nodo carece de mayoría para elegir un primario. En CineVerse, este diseño describe la arquitectura propuesta. La demo local usa una sola instancia de MongoDB. [Elecciones y replicación](https://www.mongodb.com/docs/manual/replication/)

## Matriz CAP

| Subsistema | Prioridad durante una partición de red | Comportamiento elegido |
|---|---|---|
| Catálogo y streaming de contenido ya autorizado | **AP**, con consistencia eventual y enfoque **BASE** | La región disponible sigue sirviendo el catálogo o una copia del contenido. Un cambio de portada o en el ranking puede tardar en propagarse. |
| Facturación y concesión de licencias | **CP**, con transacciones **ACID** | Si una región no puede confirmar de forma consistente un cobro o una licencia, aplaza la operación. Así evita confirmar cargos duplicados o conceder derechos incompatibles. |

CAP describe el compromiso entre disponibilidad y consistencia durante una partición. ACID describe propiedades de las transacciones. La elección se hace por operación: mostrar una portada atrasada es aceptable para el catálogo, mientras que confirmar dos veces un cobro afecta al usuario. [Gilbert y Lynch, fundamento del teorema CAP](https://groups.csail.mit.edu/tds/papers/Gilbert/Brewer6.pdf)
