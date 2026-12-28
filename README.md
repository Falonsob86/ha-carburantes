# Carburantes para Home Assistant

Precios de carburantes de las gasolineras de España en Home Assistant, con los datos oficiales del Ministerio y un respaldo automático cuando el Ministerio falla.

English version: [README.en.md](README.en.md)

Eliges la provincia, el combustible y las gasolineras que te interesan, y la integración crea un sensor de precio por cada una, un sensor con la más barata y un sensor de tendencia con el histórico.

![Ejemplo de card](https://raw.githubusercontent.com/Falonsob86/ha-carburantes/main/docs/card.png)

*Ejemplo de mi panel. Esta card no viene incluida en la integración.*

## Qué ofrece

- **11 combustibles:** gasolina 95 (E5, E10, Premium, E85), gasolina 98 (E5, E10), gasóleo A, gasóleo Premium, GLP, GNC y AdBlue.
- **Cualquier provincia de España**, con buscador de municipios y de gasolineras en el asistente.
- **Un sensor de precio por gasolinera**, con la fecha de la última lectura y los indicadores de tendencia: cambio frente a ayer y a la semana pasada, mínimo y variación del mes, subidas, bajadas y días sin cambio.
- **Un sensor "más barata"** por entrada, con el precio medio, el ahorro frente a la media y un ranking ordenado, contando tus descuentos.
- **Descuentos por gasolinera:** céntimos por litro que se restan al precio para decidir cuál te sale más barata.
- **Histórico propio:** guarda un precio por día y gasolinera durante 400 días, también tras reiniciar Home Assistant, y un sensor de tendencia con la serie de los últimos 30 días para hacer gráficas.
- **Respaldo automático:** si el Ministerio no devuelve el precio de alguna gasolinera, se consulta el Geoportal de Gasolineras. Si tampoco responde, se mantiene el último precio bueno, también tras reiniciar Home Assistant. Cuando faltan datos, reintenta a los 5 minutos, hasta tres veces, antes de volver a la consulta de cada hora.
- **Reconfigurable:** añade o quita gasolineras sin borrar la entrada ni perder sus nombres.
- Interfaz en español e inglés.

## Requisitos

- Home Assistant 2026.3 o superior.
- Conexión a Internet. No necesita claves ni cuentas.

## Instalación

### Con el Marketplace de Home Assistant (antes HACS)

1. En Home Assistant, ve a **Ajustes, Marketplace** y pulsa **Añadir desde este enlace**.
2. En la ventana, escribe `https://github.com/Falonsob86/ha-carburantes` y pulsa **Añadir**.
3. Busca **Carburantes** e instálala. Si te lo pide, reinicia Home Assistant.

En versiones anteriores a Home Assistant 2026.11 se hace desde HACS: menú de los tres puntos, **Repositorios personalizados**, categoría **Integración**.

### A mano

1. Copia la carpeta `custom_components/carburantes` de este repositorio dentro de la carpeta `custom_components` de tu Home Assistant.
2. Reinicia Home Assistant.

## Configuración

1. Ajustes, Dispositivos y servicios, **Añadir integración**, **Carburantes**.
2. Elige la **provincia** (puedes escribir para buscarla) y el **combustible**.
3. Elige uno o varios **municipios**.
4. Elige las **gasolineras**. Solo salen las que venden el combustible elegido.
5. Ponle un **nombre corto** a cada una. Ese nombre forma parte del nombre del sensor.
6. Indica el **descuento** en céntimos por litro que tengas en cada gasolinera (0 si no tienes ninguno).

Cada combinación de provincia y combustible es una entrada distinta. Para seguir dos combustibles, añade la integración dos veces.

Para cambiar las gasolineras de una entrada: tres puntos de la entrada, **Reconfigurar**. Los sensores que mantienes conservan su identificador, y los que quitas se eliminan. Al reconfigurar también puedes cambiar los descuentos.

## Entidades

Por cada gasolinera elegida:

- `Gasolina 95 <nombre>` (el combustible y el nombre que le pusiste). Estado: precio de surtidor, sin descuento. Home Assistant guarda sus estadísticas a largo plazo. Atributos:
  - `descuento_cts`: tu descuento en esa gasolinera, en céntimos por litro (0 si no tienes).
  - `precio_con_descuento`: el precio de surtidor menos el descuento.
  - `ultima_lectura`: fecha y hora UTC de la última lectura buena de ese precio.
  - `horario`: el horario tal como lo publica el Ministerio.
  - `abierta`: `true` o `false` según ese horario y la hora de Home Assistant, revisado cada 5 minutos. Queda vacío si no hay horario o no se entiende. No tiene en cuenta los festivos.
  - `vs_ayer` y `vs_semana`: diferencia en céntimos con el precio de ayer y con el de hace siete días. Positivo si ha subido. Quedan vacíos si ese día no hay dato guardado.
  - `min_mes`: el precio más bajo del mes en curso, en la unidad del combustible.
  - `var_mes`: diferencia en céntimos entre el primer precio del mes y el actual.
  - `subidas_mes` y `bajadas_mes`: suma, en céntimos, de las subidas y de las bajadas del mes. Las bajadas salen en positivo.
  - `mayor_subida_mes` y `mayor_bajada_mes`: el mayor cambio de un solo día en el mes, en céntimos.
  - `racha_sin_cambio`: días seguidos sin cambio de precio, contados dentro del mes.

  Los atributos del mes (`var_mes`, `subidas_mes`, `bajadas_mes`, `mayor_subida_mes`, `mayor_bajada_mes` y `racha_sin_cambio`) aparecen cuando el mes tiene al menos dos precios, así que el día 1 de cada mes aún no están. Las tendencias y el histórico usan siempre el precio de surtidor.

Por cada entrada:

- `<Combustible> más barata`. Estado: el precio más bajo de las gasolineras de la entrada, ya con tu descuento aplicado. Atributos:
  - `gasolinera`: nombre de la más barata.
  - `id_estacion`: código oficial de esa estación.
  - `horario` y `abierta`: los de la más barata. Que esté cerrada no cambia cuál se elige.
  - `precio_surtidor`: precio de la más barata sin descuento.
  - `descuento_cts`: descuento de la más barata, en céntimos por litro.
  - `precio_medio`: media de los precios con descuento de las gasolineras con precio.
  - `ahorro_vs_media_cts`: diferencia con esa media, en céntimos.
  - `estaciones_con_precio`: cuántas gasolineras tienen precio ahora.
  - `ranking`: lista ordenada por precio con descuento. Cada línea trae `estacion`, `precio` (con descuento), `diferencia` respecto a la más barata, `precio_surtidor`, `descuento_cts` y `abierta`. No se guarda en el historial de Home Assistant.
  - `ultima_lectura`.
  - `sin_dato_reciente`: lista de gasolineras que no se tienen en cuenta porque su última lectura buena tiene más de 24 horas.
- `<Combustible> tendencia`. Estado: cuántos días hay guardados en el histórico. Atributos:
  - `dias_historial`: los mismos días, como atributo.
  - `serie`: datos de los últimos 30 días pensados para gráficas. `fechas` lleva los días con dato, `estaciones` los precios de cada fecha por id de gasolinera (vacío si falta) y `nombres` el nombre de cada id. No se guarda en el historial de Home Assistant.

Home Assistant genera los identificadores de entidad a partir del nombre del dispositivo y del sensor. Si prefieres otros más cortos, cámbialos en la ficha de cada entidad.

## Repostajes

La acción `carburantes.registrar_repostaje` suma un repostaje al ahorro del mes. Pide el sensor de precio de la gasolinera y los litros:

    action: carburantes.registrar_repostaje
    data:
      gasolinera: sensor.gasolina_95_mi_gasolinera
      litros: 40

El ahorro de cada repostaje es la diferencia entre el precio medio de surtidor de tus gasolineras y el precio que pagas, ya con tu descuento, multiplicada por los litros. Puede salir negativo. Las gasolineras con un dato de más de 24 horas no entran en la media.

Cada entrada tiene dos sensores, que se ponen a cero al empezar el mes (pueden tardar hasta una hora en mostrarlo):

- `<Combustible> ahorro del mes`, en euros.
- `<Combustible> repostajes del mes`.

La acción puede devolver una respuesta (`response_variable`) con `gasolinera`, `litros`, `precio_surtidor`, `precio_pagado`, `precio_medio`, `ahorro`, `ahorro_mes` y `repostajes_mes`.

También puedes registrarlo sin usar la acción: elige la gasolinera en `select.gasolina_95_gasolinera_repostaje`, pon los litros en `number.gasolina_95_litros_repostaje` y pulsa `button.gasolina_95_repostado`. Al hacerlo aparece una notificación con el resumen. Además, `sensor.gasolina_95_ultimo_dato_bueno` indica la lectura buena más antigua entre tus gasolineras. Los ejemplos son para gasolina 95.

## Combustibles y unidades

| Combustible | Unidad |
| --- | --- |
| Gasolina 95, 95 E10, 95 Premium, 95 E85 | €/L |
| Gasolina 98, 98 E10 | €/L |
| Gasóleo A, gasóleo Premium | €/L |
| GLP | €/L |
| AdBlue | €/L |
| GNC | €/kg |

## Ejemplos de tarjeta

Una tarjeta Markdown con el ranking, usando el sensor "más barata" de gasolina 95 (ajusta el identificador al tuyo):

    type: markdown
    content: |
      {% for e in state_attr('sensor.gasolina_95_mas_barata', 'ranking') %}
      - {{ e.estacion }}: **{{ e.precio }} €/L** (+{{ e.diferencia }})
      {% endfor %}

Otra con la tendencia de una gasolinera:

    type: markdown
    content: |
      {% set s = 'sensor.gasolina_95_mi_gasolinera' %}
      Hoy {{ states(s) }} €/L: {{ state_attr(s, 'vs_ayer') }} cts frente a ayer
      y {{ state_attr(s, 'vs_semana') }} cts frente a hace una semana.
      Mínimo del mes: {{ state_attr(s, 'min_mes') }} €/L.

## Ejemplos de automatización

Los identificadores de entidad son de muestra: cámbialos por los tuyos, y `notify.notify` por tu servicio de notificaciones.

Avisar cuando la más barata baje de un precio:

    alias: Carburantes - precio bajo
    triggers:
      - trigger: numeric_state
        entity_id: sensor.gasolina_95_mas_barata
        below: 1.40
    actions:
      - action: notify.notify
        data:
          message: >-
            La más barata es {{ state_attr('sensor.gasolina_95_mas_barata', 'gasolinera') }}
            a {{ states('sensor.gasolina_95_mas_barata') }} €/L.

Avisar cuando una gasolinera cambie más de 3 céntimos respecto a ayer:

    alias: Carburantes - cambio brusco
    triggers:
      - trigger: numeric_state
        entity_id: sensor.gasolina_95_mi_gasolinera
        attribute: vs_ayer
        below: -3
      - trigger: numeric_state
        entity_id: sensor.gasolina_95_mi_gasolinera
        attribute: vs_ayer
        above: 3
    actions:
      - action: notify.notify
        data:
          message: >-
            {{ trigger.to_state.name }}: {{ trigger.to_state.attributes.vs_ayer }} cts
            respecto a ayer ({{ trigger.to_state.state }} €/L).

Avisar cuando la más barata sea otra gasolinera:

    alias: Carburantes - nueva más barata
    triggers:
      - trigger: state
        entity_id: sensor.gasolina_95_mas_barata
        attribute: gasolinera
    conditions:
      - condition: template
        value_template: >-
          {{ trigger.from_state is not none
             and trigger.from_state.attributes.get('gasolinera') is not none
             and trigger.to_state.attributes.get('gasolinera') is not none }}
    actions:
      - action: notify.notify
        data:
          message: >-
            Ahora la más barata es {{ trigger.to_state.attributes.gasolinera }}
            ({{ trigger.to_state.state }} €/L). Antes: {{ trigger.from_state.attributes.gasolinera }}.

## Cómo funciona

- Cada hora consulta al Ministerio los precios de los municipios elegidos.
- Si alguna gasolinera no viene en la respuesta del Ministerio, hace una única consulta al Geoportal de Gasolineras solo para las que faltan.
- Si todavía falta algún dato, reintenta a los 5 minutos, hasta tres veces, y después vuelve a la consulta de cada hora.
- Si ninguna fuente tiene el dato, el sensor conserva el último precio bueno, y `ultima_lectura` indica de cuándo es.
- Si una gasolinera lleva más de 24 horas sin dato nuevo, deja de contar para el sensor "más barata" (aparece en `sin_dato_reciente`), y el histórico no anota su precio viejo como si fuera de hoy.
- Los precios se guardan en disco, así que un reinicio con las fuentes caídas no deja los sensores vacíos.
- Cada lectura buena actualiza el precio del día en el histórico, que se guarda en disco durante 400 días.

## Datos

Los precios proceden del servicio público de precios de carburantes del Ministerio para la Transición Ecológica y el Reto Demográfico y, como respaldo, del Geoportal de Gasolineras. Esta integración no está afiliada a ninguno de los dos.

## Problemas

Si algo no funciona, abre una incidencia en `https://github.com/Falonsob86/ha-carburantes/issues` indicando provincia, combustible y lo que ves en el registro de Home Assistant.

## Licencia

MIT. Consulta el fichero LICENSE.
