# Fuel prices (Carburantes) for Home Assistant

Fuel prices for gas stations in Spain in Home Assistant, using the official Ministry data with an automatic fallback when the Ministry fails.

Pick your province, the fuel and the stations you care about, and the integration creates one price sensor per station, a sensor with the cheapest one and a trend sensor with the price history.

Versión en español: [README.md](README.md)

![Card example](https://raw.githubusercontent.com/Falonsob86/ha-carburantes/main/docs/card.png)

*Example from my dashboard. This card is not included in the integration.*

## Features

- **11 fuels:** gasoline 95 (E5, E10, Premium, E85), gasoline 98 (E5, E10), diesel A, premium diesel, LPG, CNG and AdBlue.
- **Any province in Spain**, with a municipality and station picker in the setup wizard.
- **One price sensor per station**, with the time of the last reading and trend indicators: change against yesterday and last week, lowest price and variation of the month, rises, falls and days without change.
- **A "cheapest" sensor** per entry, with the average price, the saving against the average and a sorted ranking, taking your discounts into account.
- **Discounts per station:** cents per litre subtracted from the price to decide which station is cheapest for you.
- **Its own price history:** it stores one price per day and station for 400 days, even after restarting Home Assistant, and a trend sensor with the series of the last 30 days for charts.
- **Automatic fallback:** if the Ministry does not return the price of a station, the Geoportal de Gasolineras is queried. If that fails too, the last good price is kept, even after restarting Home Assistant. When data is missing, it retries after 5 minutes, up to three times, before going back to the hourly query.
- **Reconfigurable:** add or remove stations without deleting the entry or losing your custom names.
- Interface in Spanish and English.

## Requirements

- Home Assistant 2026.3 or newer.
- Internet access. No keys or accounts needed.

## Installation

### With the Home Assistant Marketplace (formerly HACS)

1. In Home Assistant, go to **Settings, Marketplace** and press **Add from link**.
2. In the window, enter `https://github.com/Falonsob86/ha-carburantes` and press **Add**.
3. Search for **Carburantes** and install it. Restart Home Assistant if asked.

On Home Assistant older than 2026.11, do it from HACS instead: three-dots menu, **Custom repositories**, category **Integration**.

### Manually

1. Copy the `custom_components/carburantes` folder of this repository into the `custom_components` folder of your Home Assistant.
2. Restart Home Assistant.

## Setup

1. Settings, Devices & services, **Add integration**, **Carburantes**.
2. Choose the **province** (you can type to search) and the **fuel**.
3. Choose one or more **municipalities**.
4. Choose the **stations**. Only the ones that sell the chosen fuel are listed.
5. Give each one a **short name**. That name becomes part of the sensor name.
6. Enter the **discount** in cents per litre you get at each station (0 if none).

Each province and fuel combination is a separate entry. To follow two fuels, add the integration twice.

To change the stations of an entry: three dots on the entry, **Reconfigure**. The sensors you keep retain their entity ID, and the ones you remove are deleted. You can also change the discounts when reconfiguring.

## Entities

For each chosen station:

- `Gasolina 95 <name>` (the fuel and the name you gave it). State: pump price, without discount. Home Assistant keeps its long-term statistics. Attributes:
  - `descuento_cts`: your discount at that station, in cents per litre (0 if none).
  - `precio_con_descuento`: the pump price minus the discount.
  - `ultima_lectura`: UTC date and time of the last good reading of that price.
  - `horario`: opening hours as published by the Ministry.
  - `abierta` (open): `true` or `false` according to those hours and the Home Assistant time, checked every 5 minutes. Empty if there are no hours or they cannot be understood. Public holidays are not taken into account.
  - `vs_ayer` and `vs_semana`: difference in cents against yesterday's price and the price seven days ago. Positive if it went up. Empty if there is no stored data for that day.
  - `min_mes`: the lowest price of the current month, in the fuel's unit.
  - `var_mes`: difference in cents between the first price of the month and the current one.
  - `subidas_mes` and `bajadas_mes`: sum, in cents, of the rises and of the falls of the month. Falls are shown as positive numbers.
  - `mayor_subida_mes` and `mayor_bajada_mes`: the biggest change in a single day of the month, in cents.
  - `racha_sin_cambio`: days in a row without a price change, counted within the month.

  The month attributes (`var_mes`, `subidas_mes`, `bajadas_mes`, `mayor_subida_mes`, `mayor_bajada_mes` and `racha_sin_cambio`) appear once the month has at least two prices, so they are missing on the 1st of each month. Trends and history always use the pump price.

For each entry:

- `<Fuel> más barata` (cheapest). State: the lowest price among the stations of the entry, with your discount already applied. Attributes:
  - `gasolinera`: name of the cheapest station.
  - `id_estacion`: official code of that station.
  - `horario` and `abierta`: those of the cheapest station. Being closed does not change which one is chosen.
  - `precio_surtidor`: price of the cheapest station without discount.
  - `descuento_cts`: discount of the cheapest station, in cents per litre.
  - `precio_medio`: average of the discounted prices of the stations that currently have a price.
  - `ahorro_vs_media_cts`: difference against that average, in cents.
  - `estaciones_con_precio`: how many stations have a price right now.
  - `ranking`: list sorted by discounted price. Each row has `estacion`, `precio` (discounted), `diferencia` against the cheapest, `precio_surtidor`, `descuento_cts` and `abierta`. It is not stored in the Home Assistant history.
  - `ultima_lectura`.
  - `sin_dato_reciente`: list of stations left out because their last good reading is more than 24 hours old.
- `<Fuel> tendencia` (trend). State: how many days are stored in the history. Attributes:
  - `dias_historial`: the same number of days, as an attribute.
  - `serie`: data of the last 30 days, meant for charts. `fechas` holds the dates with data, `estaciones` the price on each date by station id (empty if missing) and `nombres` the name of each id. It is not stored in the Home Assistant history.

Note: sensor names and attribute names are in Spanish, whatever language Home Assistant uses. The fuel names are: Gasolina 95 (gasoline 95), Gasóleo A (diesel A), Gasóleo Premium (premium diesel), GLP (LPG), GNC (CNG).

Home Assistant builds entity IDs from the device name and the sensor name. If you prefer shorter ones, change them in each entity's settings.

## Refuels

The `carburantes.registrar_repostaje` action (register refuel) adds a refuel to the monthly saving. It takes the price sensor of the station and the litres:

    action: carburantes.registrar_repostaje
    data:
      gasolinera: sensor.gasolina_95_mi_gasolinera
      litros: 40

The saving of each refuel is the difference between the average pump price of your stations and the price you pay, with your discount applied, multiplied by the litres. It can be negative. Stations whose data is more than 24 hours old are left out of the average.

Each entry has two sensors, which go back to zero when a new month starts (it can take up to an hour to show):

- `<Fuel> ahorro del mes` (saving this month), in euros.
- `<Fuel> repostajes del mes` (refuels this month).

The action can return a response (`response_variable`) with `gasolinera`, `litros`, `precio_surtidor`, `precio_pagado`, `precio_medio`, `ahorro`, `ahorro_mes` and `repostajes_mes`.

You can also register it without the action: pick the station in `select.gasolina_95_gasolinera_repostaje`, enter the litres in `number.gasolina_95_litros_repostaje` and press `button.gasolina_95_repostado`. A notification with the summary appears. In addition, `sensor.gasolina_95_ultimo_dato_bueno` shows the oldest good reading among your stations. Entity names are in Spanish; the examples are for gasolina 95.

## Fuels and units

| Fuel | Unit |
| --- | --- |
| Gasoline 95, 95 E10, 95 Premium, 95 E85 | €/L |
| Gasoline 98, 98 E10 | €/L |
| Diesel A, premium diesel | €/L |
| LPG | €/L |
| AdBlue | €/L |
| CNG | €/kg |

## Card examples

A Markdown card with the ranking, using the "cheapest" sensor for gasoline 95 (adjust the entity ID to yours):

    type: markdown
    content: |
      {% for e in state_attr('sensor.gasolina_95_mas_barata', 'ranking') %}
      - {{ e.estacion }}: **{{ e.precio }} €/L** (+{{ e.diferencia }})
      {% endfor %}

Another one with the trend of a station:

    type: markdown
    content: |
      {% set s = 'sensor.gasolina_95_mi_gasolinera' %}
      Today {{ states(s) }} €/L: {{ state_attr(s, 'vs_ayer') }} cents against yesterday
      and {{ state_attr(s, 'vs_semana') }} cents against a week ago.
      Lowest of the month: {{ state_attr(s, 'min_mes') }} €/L.

## Automation examples

The entity IDs are samples: change them to yours, and change `notify.notify` to your own notification service.

Notify when the cheapest price drops below a value:

    alias: Carburantes - low price
    triggers:
      - trigger: numeric_state
        entity_id: sensor.gasolina_95_mas_barata
        below: 1.40
    actions:
      - action: notify.notify
        data:
          message: >-
            The cheapest is {{ state_attr('sensor.gasolina_95_mas_barata', 'gasolinera') }}
            at {{ states('sensor.gasolina_95_mas_barata') }} €/L.

Notify when a station changes by more than 3 cents against yesterday:

    alias: Carburantes - sharp change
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
            {{ trigger.to_state.name }}: {{ trigger.to_state.attributes.vs_ayer }} cents
            against yesterday ({{ trigger.to_state.state }} €/L).

Notify when a different station becomes the cheapest:

    alias: Carburantes - new cheapest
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
            The cheapest is now {{ trigger.to_state.attributes.gasolinera }}
            ({{ trigger.to_state.state }} €/L). Before: {{ trigger.from_state.attributes.gasolinera }}.

## How it works

- Every hour it asks the Ministry for the prices of the chosen municipalities.
- If a station is missing from the Ministry response, it makes a single query to the Geoportal de Gasolineras, only for the missing ones.
- If some data is still missing, it retries after 5 minutes, up to three times, and then goes back to the hourly query.
- If neither source has the data, the sensor keeps the last good price, and `ultima_lectura` tells you how old it is.
- If a station goes more than 24 hours without a new reading, it stops counting for the "cheapest" sensor (it is listed in `sin_dato_reciente`), and the history does not record its old price as today's.
- Prices are saved to disk, so a restart while the sources are down does not leave the sensors empty.
- Each good reading updates the price of the day in the history, which is kept on disk for 400 days.

## Data

Prices come from the public fuel price service of the Spanish Ministry for the Ecological Transition and the Demographic Challenge and, as a fallback, from the Geoportal de Gasolineras. This integration is not affiliated with either of them.

## Issues

If something does not work, open an issue at `https://github.com/Falonsob86/ha-carburantes/issues` with your province, fuel and what you see in the Home Assistant log.

## License

MIT. See the LICENSE file.
