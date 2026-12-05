# Módulo 4. Distribución, escalabilidad y teorema CAP

## Introducción

El aumento de usuarios y sesiones simultáneas en Cineverse Cloud puede generar cuellos de botella en un servidor único. Se propone distribuir las sesiones de reproducción mediante sharding, conservar copias de los datos mediante replicación y adoptar diferentes políticas de consistencia según las necesidades de cada servicio.

El análisis describe una arquitectura futura. No requiere desplegar un clúster distribuido ni presenta mediciones de rendimiento del mismo.

## 1. Selección de Shard Key

El sharding permite repartir los documentos de una colección entre distintos fragmentos (shards) para ampliar la capacidad de almacenamiento y distribuir la carga de trabajo. La Shard Key determina cómo se distribuyen esos documentos.

### 1.1. Comparativa de candidatas

La colección `cineverse_db.playback_sessions` registra cada reproducción con `_id`, `user_id`, `country`, `movie_id`, `started_at` y `minutes`. El archivo `mongo/seed.js` genera 1,000 sesiones de 10 usuarios de MX, CO y AR. 

| Criterio | `{ started_at: 1 }` | `{ country: 1, user_id: "hashed" }` |
|---|---|---|
| Patrón de escritura | Las fechas crecientes concentran inserciones en el rango más reciente. | El hash dispersa valores de usuario dentro de cada país. |
| Cardinalidad en los datos de prueba | 1,000 fechas distintas. | 10 combinaciones distintas de país y usuario. |
| Riesgo de saturación | Alto en el shard que atiende el rango de fechas más nuevo. | Menor si hay suficientes usuarios y shards por zona. |
| Consultas | Favorece rangos temporales. | Favorece búsquedas por país y usuario; las consultas sin la clave pueden alcanzar varios shards. |
| Localidad geográfica | No está representada en la clave. | Permite definir zonas con rangos por país. |

### 1.2. Justificación de la clave seleccionada

Se propone la clave compuesta zonal **`{ country: 1, user_id: "hashed" }`**.

Con la clave por fecha, las nuevas sesiones suelen tener valores mayores que los anteriores, por lo que se concentran en el chunk que cubre el extremo superior del rango temporal. El shard que atiende ese rango se convierte en un cuello de botella de escritura, incluso si el balanceador redistribuye chunks.

Con la clave compuesta, dos usuarios mexicanos, por ejemplo `u01` y `u04`, pueden pertenecer a rangos distintos del hash y distribuir sus escrituras entre diferentes shards si la zona cuenta con suficientes shards y chunks. Esto reduce la concentración de escrituras de distintos usuarios. Las zonas deben configurarse explícitamente mediante rangos del prefijo `country`. Esta clave no garantiza una distribución uniforme: todas las sesiones de un mismo usuario y país conservan la misma clave. 

En el conjunto de prueba cada usuario registra 100 sesiones y conserva el mismo país, por lo que únicamente hay diez combinaciones distintas. Un usuario con mucha actividad todavía puede concentrar escrituras en un mismo chunk. La baja cardinalidad del conjunto de prueba no representa una carga de producción; deben evaluarse cardinalidad, frecuencia y distribución real antes de desplegar. 

El índice existente `{ user_id: 1, started_at: -1 }` cumple otro propósito: optimizar las consultas por usuario y fecha.

La distribución mediante hash también tiene una desventaja: las consultas globales por intervalos de fecha pueden requerir acceder a varios shards. Esta decisión debe evaluar tanto el equilibrio de escrituras como los patrones de consulta [1–3].

## 2. Replica Set de tres nodos

A diferencia del sharding, que reparte distintos documentos, un Replica Set mantiene copias de los mismos datos para mejorar la durabilidad y la disponibilidad ante fallas.

### 2.1. Diagrama de arquitectura

```mermaid
flowchart TD
    A[Aplicación Cineverse] -->|Escritura| P["MongoDB 1: Primario"]
    P -->|Replicación del oplog| S1["MongoDB 2: Secundario"]
    P -->|Replicación del oplog| S2["MongoDB 3: Secundario"]
```

*Figura 1. Replica Set conceptual de tres miembros con datos y derecho a voto.*

El primario atiende las escrituras y registra las operaciones en el oplog. Los dos secundarios replican esas operaciones de forma asíncrona y mantienen copias de los datos. Se propone que los miembros se encuentren en dominios de fallo independientes. Los secundarios pueden atender lecturas si se configura una preferencia adecuada, aunque sus datos pueden presentar retraso respecto al primario.

### 2.2. Confirmación de escrituras

La configuración propuesta es:

```javascript
{ writeConcern: { w: "majority" } }
```

En un Replica Set de tres miembros con datos y voto, una escritura necesita la confirmación del primario y al menos un secundario. En MongoDB 7.0, con la configuración habitual de journaling, esta confirmación exige que la operación alcance el registro persistente correspondiente. Esto mejora la durabilidad de la información, aunque puede aumentar la latencia de respuesta [4].

| Escenario | Comportamiento esperado |
|---|---|
| Tres nodos disponibles | Las escrituras se confirman cuando alcanzan dos miembros. |
| Un secundario fuera de servicio | El primario y el otro secundario pueden confirmar escrituras por mayoría. |
| Primario fuera de servicio | Los secundarios pueden elegir un nuevo primario elegible y posteriormente confirmar escrituras. |
| Solo un nodo disponible | No hay mayoría para elegir un primario ni para confirmar escrituras con `w: "majority"`. |

### 2.3. Elección automática ante la caída del primario

1. Los miembros intercambian mensajes periódicos de comprobación (*heartbeats*).
2. Si el primario deja de responder durante el tiempo configurado, un secundario elegible puede iniciar una elección.
3. Los dos miembros restantes pueden formar una mayoría de votos.
4. El candidato elegible que obtiene la mayoría se convierte en el nuevo primario.
5. La aplicación identifica el nuevo primario y puede reanudar las escrituras; debe gestionar errores transitorios y reintentos seguros.
6. Si el antiguo primario se recupera, normalmente se reincorpora como secundario y sincroniza la información.

```mermaid
flowchart TD
    A["Caída del primario"] --> B["Detección de la falla"]
    B --> C{"¿Mayoría disponible?"}
    C -->|Sí| D["Elección del nuevo primario"]
    C -->|No| E["Escrituras suspendidas"]
    D --> F["Reanudación de escrituras"]
```

*Figura 2. Proceso de elección automática ante una falla.*

Durante la elección pueden interrumpirse temporalmente las escrituras. Si no hay una mayoría de miembros comunicados, no se puede elegir un primario [5].

El `compose.yaml` actual contiene una sola instancia MongoDB y una Neo4j; el Replica Set de este apartado es una propuesta conceptual, no evidencia de despliegue.

## 3. Matriz CAP

El teorema CAP establece que un sistema distribuido no puede garantizar simultáneamente consistencia fuerte y disponibilidad completa ante una partición de red [6].

- **C (Consistency):** las operaciones se comportan como si existiera una única copia actualizada de los datos (consistencia fuerte o linealizable).
- **A (Availability):** cada solicitud dirigida a un nodo operativo obtiene una respuesta válida.
- **P (Partition tolerance):** el sistema tolera que grupos de nodos pierdan comunicación, manteniendo la garantía de consistencia o disponibilidad que haya priorizado.

| Criterio ante partición de red | Catálogo / Streaming | Facturación / Licencias |
|---|---|---|
| Consistencia | Se tolera desfase en metadatos no críticos. | Se prioriza coherencia de cobros y permisos. |
| Disponibilidad | Se procura responder con información disponible. | Se rechazan o posponen operaciones que no pueden validarse. |
| Tolerancia a particiones | Sí | Sí |
| Clasificación propuesta | AP | CP |
| Modelo asociado | BASE | ACID |
| Ejemplo | Una actualización del título puede tardar en propagarse. | No confirmar una compra si no puede verificarse su estado. |

### 3.1. Catálogo y streaming: AP / BASE

Se prioriza la disponibilidad de las consultas al catálogo y la continuidad de funciones no críticas, aunque temporalmente existan metadatos desactualizados. BASE significa *Basically Available* (disponibilidad básica), *Soft State* (estado flexible) y *Eventual Consistency* (consistencia eventual).

### 3.2. Facturación y licencias: CP / ACID

Se prioriza la consistencia de las operaciones de pago y autorización de licencias. Ante una partición, es preferible posponer o rechazar una operación que no pueda verificarse antes que confirmar un cobro o permiso incorrecto. ACID significa atomicidad, consistencia, aislamiento y durabilidad. Para prevenir cobros repetidos también serían necesarios controles de idempotencia.

CAP describe el compromiso entre consistencia y disponibilidad durante una partición. BASE y ACID describen otras propiedades de los sistemas de datos (por ejemplo, la consistencia de ACID se refiere al cumplimiento de reglas e invariantes de las transacciones); no son equivalencias formales de AP y CP. La propuesta AP aplica a metadatos y continuidad no crítica del servicio, no a la autorización de licencias. Facturación/licencias es un diseño futuro, no un módulo implementado en el repositorio.

## 4. Conclusión

La estrategia propuesta para Cineverse Cloud combina una Shard Key compuesta zonal para reducir la concentración de escrituras, un Replica Set de tres miembros para mejorar la recuperación ante fallas y políticas de consistencia diferenciadas según el servicio. El catálogo puede priorizar la disponibilidad de información no crítica, mientras que los pagos y las licencias requieren garantías más estrictas.

La propuesta responde a los problemas de escalabilidad del proyecto sin modificar el entorno local actual. Su eficacia deberá evaluarse en el futuro mediante una carga representativa de producción.

## Referencias técnicas

1. MongoDB. [Choose a Shard Key](https://www.mongodb.com/docs/manual/core/sharding-choose-a-shard-key/).
2. MongoDB. [Hashed Sharding](https://www.mongodb.com/docs/manual/core/hashed-sharding/).
3. MongoDB. [Zones](https://www.mongodb.com/docs/manual/core/zone-sharding/).
4. MongoDB. [Write Concern — MongoDB 7.0](https://www.mongodb.com/docs/v7.0/reference/write-concern/).
5. MongoDB. [Replica Set Elections](https://www.mongodb.com/docs/manual/core/replica-set-elections/).
6. Gilbert, S., & Lynch, N. (2002). Brewer's conjecture and the feasibility of consistent, available, partition-tolerant web services. *ACM SIGACT News, 33*(2), 51–59. [https://doi.org/10.1145/564585.564601](https://doi.org/10.1145/564585.564601).
