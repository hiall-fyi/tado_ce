# Tado CE Features Guide

What Tado CE adds to Home Assistant, the settings that change it, and examples of using it.

> **Entity ID note:** Home Assistant keeps entity IDs across upgrades, so the examples on this page use the older style.
>
> - Existing installs: hub entities look like `sensor.tado_ce_api_usage`.
> - Fresh installs: hub entities start `sensor.tado_ce_hub_`, for example `sensor.tado_ce_hub_api_usage`.
> - Zone entities use the same `sensor.<zone>_<feature>` shape on both, for example `sensor.lounge_thermal_inertia`.
>
> [ENTITIES.md](ENTITIES.md) lists every entity with both IDs side by side. Check there before copying an example into your dashboard or automations.

## Table of Contents

1. [Glossary](#glossary)
   - [Quota & API Limits](#quota--api-limits)
   - [HomeKit Local Control](#homekit-terms)
   - [Smart Valve Control](#smart-valve-control-terms)
   - [Heating Circuit](#heating-circuit)
   - [Other Key Terms](#other-key-terms)
2. [What's New](#whats-new)
3. [Multi-Home Support](#multi-home-support)
4. [API Management](#api-management)
5. [Smart Polling](#smart-polling)
6. [API Write Optimization](#api-write-optimization)
7. [Thermal Analytics](#thermal-analytics)
8. [Smart Comfort Analytics](#smart-comfort-analytics)
9. [Enhanced Mold Risk Assessment](#enhanced-mold-risk-assessment)
10. [Heating Cycle Detection](#heating-cycle-detection)
11. [Enhanced Controls](#enhanced-controls)
12. [Bridge API Integration](#bridge-api-integration)
13. [HomeKit Local Control](#homekit-local-control)
14. [Weather Compensation](#weather-compensation)
15. [Smart Valve Control](#smart-valve-control)
16. [Optional Features](#optional-features)
17. [Automation Events](#automation-events)
18. [Multi-TRV Zones](#multi-trv-zones)
19. [Per-Zone Configuration](#per-zone-configuration)
20. [Per-Zone Entity Types](#per-zone-entity-types)
21. [Reset to Defaults](#reset-to-defaults)
22. [Configuration Scenarios](#configuration-scenarios)
23. [Actionable Insights](#actionable-insights)
24. [Settings Configured in the Tado App, Not Tado CE](#settings-configured-in-the-tado-app-not-tado-ce)
25. [Troubleshooting](#troubleshooting)

---

## Glossary

**Upgrading from v4.0.x?** See [ROADMAP - Upgrade Paths](ROADMAP.md#upgrade-paths) for version compatibility and migration steps.

### Quota & API Limits

**Definition:** Tado enforces a daily limit on API calls, and the limit depends on your Tado plan (100 calls a day on the free plan, more on paid plans). Tado CE reads your limit from Tado's own response, so it follows whatever plan you are on. The built-in Home Assistant Tado integration polls the cloud every 15–20 minutes, which uses up a small plan quickly.

**Why it matters:** Once you hit the limit, all API calls (including cloud reads) fail until the next day's reset.

**How Tado CE helps:**
- Exposes real-time quota usage (`sensor.tado_ce_api_usage`) so you see when approaching the limit
- Smart Polling adapts refresh intervals based on quota (slower polling = fewer calls)
- HomeKit local reads (if available) usually show a change about 2 seconds after it happens, and the reads themselves cost no API calls. HomeKit does not remove every cloud call, because the cloud is still polled about once per Cloud Data Refresh, plus the refresh of zone and device details and any optional sensors you turned on

### HomeKit terms

**Definition:** Pairing your Internet Bridge via HomeKit (in the Home app, not Tado app) lets Tado CE read temperature, humidity, and heating/cooling state directly from the bridge over your local network. These reads don't count against the Tado API quota.

**Prerequisites:**
- An Internet Bridge whose serial starts with `IB` (the serial is printed on the bridge)
- HomeKit enabled on the bridge (see [Tado's HomeKit article](https://support.tado.com/en/articles/3387324-how-do-i-set-up-tado-with-apple-homekit))
- Bridge not paired with Apple Home or another HomeKit controller (unpair it there first if it is). Tado CE does the pairing
- Tado CE configured to read HomeKit (automatic on setup; configurable per-zone in Settings → Configure)

**Why it matters:** On a nine-zone test home, daily API usage dropped from about 394 calls to under 80 once HomeKit local control was active. Temperature updates usually arrive about 2 seconds after the change (when the bridge is reachable on your network), against 15–20 minutes via cloud polling.

**Limitations:**
- HomeKit is LAN-only (must be on same network as bridge or have a home hub)
- An older bridge with a serial starting `GW` doesn't support HomeKit mode
- Heating/cooling state comes from HomeKit. Target-temperature and mode changes on heating rooms also go over HomeKit. The cloud handles a room that is off, and a hold other than Manual (a timer, or until the next Tado change). See the HomeKit local control section of the README

### Smart Valve Control terms

Smart Valve Control is a per-zone setting (Smart Valve Control Mode) for rooms where a radiator valve (TRV) reads warmer than the room, so the valve closes before the room reaches target temperature. It has three choices.

1. **Off** (default). Tado uses only the TRV sensor temperature.
2. **Offset Sync** (v4.0.0+). Tado CE tells Tado the room is 20°C when the valve reads 22°C, by writing a temperature offset. Tado's own heating logic then does the compensating.
3. **Valve Target** (v4.0.0+). Tado CE works out the target to send from your external room sensor. For example it asks for 25°C so the valve stays open, instead of the 20°C you want.

**When to use:**
- **Off:** If your TRV reads accurately or you don't have an external sensor
- **Offset Sync:** If you have an external sensor and trust Tado's own target logic
- **Valve Target:** If you want Tado CE to set the valve's target itself instead of correcting its reading. The target shown on the climate card is the one Tado CE sends, so it can differ from the temperature you asked for

### Heating Circuit

**Definition:** A boiler can heat multiple zones via separate circuits (e.g., "downstairs" circuit, "upstairs" circuit). Each room has a select that picks which boiler circuit heats it. Tado allows several rooms per circuit, or "No heating circuit" for a room that gets no heating of its own and only warms a little from the rooms next to it.

**Why it matters:**
- Zoning efficiency: only heat the zones you need
- Residual heat: close a zone's circuit but leave it occupied, it warms passively
- Boiler diagnostics: Tado CE exposes which circuits are active, correlates to energy use

**Related entity:** `select.<zone>_heating_circuit` (per zone, auto-created)

### Other Key Terms

- **Thermal Inertia:** Average minutes between heating starting and the room starting to warm. Tado CE calculates this to predict preheat start times.
- **Mold Risk Indicator:** Percentage (0–100%) representing mold risk based on humidity, room and outdoor temperature, and window type. It is always shown, and it rises when humidity stays high.
- **Dew Point:** Temperature at which air becomes saturated (relative humidity 100%). If room temp drops below dew point, condensation forms. Tado CE tracks this alongside absolute humidity.
- **Absolute Humidity:** Mass of water per volume (g/m³). Unlike relative humidity, it doesn't change with temperature, so it's more useful for mold risk assessment.
- **Weather Compensation (Boiler Flow Temp):** For boilers that take a flow temperature limit from the thermostat (OpenTherm), Tado CE sets the highest flow temperature your boiler may use, based on the outdoor temperature (colder outside, higher limit). It writes the limit into Tado's own Maximum flow temperature setting. It needs the Internet Bridge and an outdoor temperature, either from your own sensor or from Tado's weather data when Weather Data is turned on.
- **Actionable Insights:** Automated recommendations (e.g., "ventilate now, outside air is drier") based on current conditions.
- **Multi-Home Isolation:** Each home is added separately and keeps its own data, entities, polling and call count.

---

## What's New

New user-facing features and settings added since 4.0. Each links to its section below; bug fixes are in [CHANGELOG.md](CHANGELOG.md).

| Version | What you got | Where |
|---------|-------------|-------|
| v5.0.0-beta.2 | `tado_ce.set_climate_active_timetable` switches a room between its three Tado timetables, and heating and AC climates show the active one | [Switch the Active Timetable](#switch-the-active-timetable) |
| v5.0.0 | A Cloud Data Freshness diagnostic sensor shows how old the zone data from Tado is and why the last poll skipped a fetch | [API Management](#api-management) |
| v5.0.0 | A room heated by radiator valves, alone or with a wall thermostat, follows an off switched in the Tado app straight away, and the heating action follows a HomeKit target change at once | [HomeKit Local Control](#homekit-local-control) |
| v4.6.0 | Per-zone Send changes via (Automatic or Tado cloud) for heating zones, so a wall thermostat's display can follow changes made from Home Assistant | [Per-Zone Configuration](#per-zone-configuration) |
| v4.6.0 | The dropdown options in Zone Configuration and the hub Override duration select are translated; the hub select's state is now `manual`, `tado_mode` or `timer` | [Override duration](#override-duration) |
| v4.6.0 | Optional Share write timing setting (off by default), counting how long Tado takes to show a change | [Share write timing](#share-write-timing-optional) |
| v4.5.1 | HomeKit pairing logs a line once every zone is mapped, and the pairing code field is marked as a one-time code | [HomeKit Local Control](#homekit-local-control) |
| v4.5.0 | Absolute Humidity sensor, per zone (g/m³, alongside the existing Dew Point sensor) | [Enhanced Mold Risk Assessment](#enhanced-mold-risk-assessment) |
| v4.5.0 | Bind a third-party boiler flow-temperature sensor for homes without an Internet Bridge | [Boiler Flow Temperature](#boiler-flow-temperature) |
| v4.5.0 | Ventilation Opportunity insight, flags when a room's air is unusually wetter than outside | [Actionable Insights](#actionable-insights) |
| v4.4.0 | `tado_ce.refresh` gains a third option, Zone states, to fetch temperature, target and mode now, even if Tado CE would normally wait | [Force a Refresh](#11-force-a-refresh) |
| v4.3.3 | `tado_ce.set_climate_timer` shows the timer's temperature on the card with the write, rather than after Tado's next refresh | [Climate Timer Service](#3-climate-timer-service) |
| v4.3.0 | `tado_ce.refresh` service, to fetch presence now, even if Tado CE would normally wait | [Force a Refresh](#11-force-a-refresh) |
| v4.2.0 | Heating circuit control, per-zone boiler-circuit select, "No heating circuit" for residual-heat coasting | [Heating Circuit Control](#heating-circuit-control) |
| v4.2.0 | Heat and cold alerts for vulnerable occupants (elderly / infant / unwell) | [Smart Comfort Analytics](#smart-comfort-analytics) |
| v4.1.0 | Per-zone Temperature source (Automatic / HomeKit / Cloud) | [HomeKit Local Control](#homekit-local-control) |
| v4.1.0 | Per-device Identify button (flashes the TRV / thermostat LED) | [Per-Zone Entity Types](#per-zone-entity-types) |
| v4.1.0 | `tado_ce.set_climate_schedule_temperature`, set a target from automations without tripping Valve Target | [Smart Valve Control](#smart-valve-control) |
| v4.1.0 | Configurable refresh intervals for Home Presence, Weather, and Mobile Device Tracking | [Optional Features](#optional-features) |
| v4.1.0 | Override duration relabelled to match the Tado app (3 options, Timer cap up to 12 hours) | [Per-Zone Configuration](#per-zone-configuration) |
| v4.1.4 | Boiler diagnostic sensors renamed "Bridge …" → "Boiler …" (display names only) | [Bridge API Integration](#bridge-api-integration) |
| v4.0.1 | AC swing split into independent vertical and horizontal axes | [Enhanced Controls](#enhanced-controls) |
| v4.0.1 | Mold Risk % sensor renamed to Mold Risk Indicator | [Enhanced Mold Risk Assessment](#enhanced-mold-risk-assessment) |
| v4.0.0 | HomeKit local control, Weather Compensation and Smart Valve Control | [HomeKit Local Control](#homekit-local-control), [Weather Compensation](#weather-compensation), [Smart Valve Control](#smart-valve-control) |

---

## Multi-Home Support

**Requirement:** Multiple Tado homes/accounts | **Automatic**

Run multiple Tado accounts or homes in a single Home Assistant instance with full data isolation.

### Overview

Each home keeps its own data, entities and call count. Nothing is shared between homes.

### How It Works

1. Add a second Tado CE integration via **Settings → Devices & Services → Add Integration → Tado CE**
2. Authenticate with a different Tado account (or same account, different home). Tado CE then:
   1. shows a screen with a link to Tado, which you open
   2. signs you in to Tado there
   3. carries on by itself once Tado confirms, with no Submit to press

   If Tado refuses the sign-in or rate limits it, a Submit button lets you try again. If the code runs out, the setup stops with a timeout message.
3. Each home gets its own set of entities, data and polling schedule

### Data Isolation

Each home keeps its own call count and its own adaptive polling, so one busy home never slows another. Tado CE tracks the call count per home. Whether Tado counts the limit per home or per account is decided on Tado's side, and Tado CE can't see which.

---

## API Management

**Available:** v1.0.0+ | **Requirement:** None | **Always Enabled**

Real-time tracking of your Tado API usage, helping you avoid rate limiting and understand consumption patterns.

### Overview

Tado enforces a daily API call limit that depends on your plan. The built-in HA integration doesn't expose usage data. Tado CE solves this by:

- Reading the usage figures Tado sends back with each call
- Reading your daily limit from that same response, so it follows whatever plan you are on
- Tracking reset time, call history, and per-endpoint breakdown

**Computed by:** Both. Tado supplies the raw quota figures (calls used, limit, reset time) with each response. Tado CE turns them into the `api_status` shown below (above 80% used is a warning, 0 remaining is rate limited), keeps the call history and per-endpoint breakdown itself, and exposes all of it as sensors.

### Sensors

| Sensor | Friendly Name | Unit | Description |
|--------|--------------|------|-------------|
| `sensor.tado_ce_api_usage` | API Usage | calls | API calls used today |
| `sensor.tado_ce_api_limit` | API Limit | calls | Daily API call limit |
| `sensor.tado_ce_api_reset` | API Reset | timestamp | When your limit resets |
| `sensor.tado_ce_api_status` | API Status | text | API connection status |
| `sensor.tado_ce_token_status` | Token Status | text | Auth token health |
| `sensor.tado_ce_next_sync` | Next Sync | timestamp | Next scheduled API sync |
| `sensor.tado_ce_polling_interval` | Polling Interval | minutes | Current polling interval |
| `sensor.tado_ce_call_history` | Call History | calls | Number of API calls in the history Tado CE keeps (14 days by default), including retries and errors, with statistics in the attributes |
| `sensor.tado_ce_api_call_breakdown` | API Breakdown | text | Call breakdown by endpoint type |
| `sensor.tado_ce_hub_cloud_data_freshness` | Cloud Data Freshness (v5.0.0) | minutes | How old the zone data from Tado is. Attributes show when the zone states and the last full refresh were fetched, why the last poll skipped a fetch, and the calls made today by type |

### API Status States

| State | Meaning | When |
|-------|---------|------|
| `ok` | All good | Quota usage 80% or less |
| `warning` | High usage | Quota usage above 80% |
| `rate_limited` | Quota exhausted | Remaining = 0 |
| `error` | Connection issue | Failed to read rate limit data |
| `unavailable` | Sensor not ready | During HA restart/reload |

### Configuration

**API History Retention:**
1. Go to Settings → Devices & Services → Tado CE → Configure
2. Set "API History Retention" (0–365 days, default: 14)
3. Set to 0 to keep the call history without ever deleting old days. The setting only affects the call history, and the history is stored on disk

### Usage Scenarios

#### Scenario 1: Monitor API Usage to Avoid Rate Limiting

```yaml
automation:
  - alias: "Alert: API Usage High"
    trigger:
      - platform: state
        entity_id: sensor.tado_ce_api_status
        to: "warning"
    action:
      - service: notify.mobile_app
        data:
          title: "Tado API Usage High"
          message: >
            API status: {{ states('sensor.tado_ce_api_status') }}.
            Usage: {{ states('sensor.tado_ce_api_usage') }} / {{ states('sensor.tado_ce_api_limit') }}.
            Resets at {{ states('sensor.tado_ce_api_reset') }}.
```

#### Scenario 2: Dashboard Card

```yaml
type: entities
entities:
  - entity: sensor.tado_ce_api_usage
    name: "Calls Used Today"
  - entity: sensor.tado_ce_api_limit
    name: "Daily Limit"
  - entity: sensor.tado_ce_api_status
    name: "API Status"
  - entity: sensor.tado_ce_api_reset
    name: "Resets At"
```

---

## Smart Polling

**Available:** v1.0.0+ | **Requirement:** None | **Always Enabled**

Automatically adjusts API polling frequency based on time of day, remaining quota, and configuration.

### Overview

Smart Polling includes multiple strategies:

- **Day/Night Polling**: more frequent during day, less at night
- **Adaptive Polling**: auto-adjusts based on remaining quota, with a 5 min floor and a 120 min ceiling. The floor is 5 min on every plan, because a bigger quota doesn't make zone temperature change any faster. For faster than 5 min, set a Custom Interval
- **Per-Type Refresh**: slow-changing data (weather, presence, mobile locations) refreshes on its own schedule instead of riding the zone-state cadence, so a fast poll doesn't burn quota re-reading data that hasn't changed
- **Cloud Data Refresh (with HomeKit)**: when HomeKit local control is connected, scheduled cloud polls come no closer together than your Cloud Data Refresh setting, so the setting works as a minimum. Four things to know:
  - The gap grows when the quota maths asks for it.
  - At night the default gap is 120 minutes.
  - A fetch set off by an action, such as the check about 90 seconds after a HomeKit write, happens sooner.
  - A custom interval replaces this schedule in its own hours.

  Temperature and target from HomeKit are not slowed down by this
- **Quota Reserve Protection**: pauses polling before a poll would dip into the last 5 calls (or 5% of your daily limit if that is more), and resumes once the expected quota reset time has passed
- **Bootstrap Reserve**: with Quota Reserve Protection on, the last 3 API calls are kept so a recovery poll can still run after the reset, and manual actions are refused once only 3 calls are left, until the expected reset time has passed
- **Custom Intervals**: override with fixed intervals (1–1440 min)

**Computed by:** Tado CE. The adaptive interval, the day/night schedule, the pauses for the quota reserve and the shortest wait for each kind of data are all worked out by Tado CE on your Home Assistant. Tado only tells it how many calls are left today, and every scheduling decision is made by Tado CE.

### How often each data type refreshes

Different kinds of data change at different speeds, so Tado CE refreshes them at different rates. A fast zone-state cadence does not drag the slow-changing data along with it.

| Data | Refreshes | Why |
|------|-----------|-----|
| Zone temperature / mode | Your polling interval (adaptive 5–120 min, or custom 1–1440 min) | Changes minute-to-minute |
| Weather | Default every 30 min (configurable 15–120 min) | Outdoor weather moves slowly |
| Home presence (Home/Away) | Default every 5 min (configurable 1–60 min) | Changes only when the household arrives or leaves |
| Mobile device locations | Default every 5 min (configurable 1–60 min, when Frequent Mobile Sync is on) | Changes only when a phone arrives or leaves |
| Device firmware / battery / connection | About hourly, every 4 hours on the 100-call plan (see below) | Rarely changes |

The zone and device details refresh normally runs on the first poll at least an hour after the last one (4 hours on the 100-call plan). It runs later if the quota is nearly spent, and sooner at startup, when a room is added or removed, and when a room with its external sensor in place is switched to Valve Target.

When HomeKit local control is connected, these waits widen to your **Cloud Data Refresh** setting (Settings → Devices & Services → Tado CE → Configure → Advanced Settings → HomeKit, default 30 min, range 5–120 min) if that's slower.

#### Home presence vs mobile device locations

These two sound like the same thing and people often mix them up, so it's worth being clear about which is which. They're two separate Tado endpoints that answer two different questions:

- **Home presence** (the Home Presence toggle) answers *"is the home as a whole Home or Away right now?"* Tado works this out from everyone's phones together and gives you one Home/Away answer for the household. This is what drives the **Presence Mode** entity and Away Mode automations.
- **Mobile device locations** (Mobile Device Tracking) answers *"which individual phones are home right now?"* You get a `device_tracker` entity per phone, so you can tell who specifically is in or out, not just whether anyone is.

Think of the mobile locations as the raw input and home presence as the verdict Tado derives from them. They're separate toggles because you might want one without the other: just the household Home/Away verdict for heating automations (Home Presence alone), or per-person trackers as well (add Mobile Device Tracking). Each is an independent cloud call, which is why they're listed separately above, and each is worth turning on only if you use it.

### What each call costs, and how often

Every number below is a call to Tado's cloud, counted against your daily limit.

| What happens | Calls each time | How often (default, range) | More rooms, more calls? |
|--------------|-----------------|----------------------------|--------------------------|
| Zone poll | 1 for the whole home | Adaptive, 5 to 120 min, or your custom interval (1 to 1440 min). With HomeKit connected and no custom interval, a poll that lands inside your Cloud Data Refresh time makes no zone call; with a custom interval every poll makes it | No |
| Weather (Weather Data on) | 1 | Every 30 min (15 to 120) | No |
| Home presence (Home Presence on) | 1 | Every 5 min (1 to 60) | No |
| Mobile device locations (Mobile Device Tracking on) | 1 for all phones | Every 5 min (1 to 60) with Frequent Mobile Sync, otherwise inside the zone and device details refresh | No |
| Zone and device details | 2, plus 1 for mobile locations when Mobile Device Tracking is on without Frequent Mobile Sync, plus 1 and then 1 more per heating room with Heating Circuit Control on | About hourly, every 4 hours when your daily limit is 200 or less | Only with Heating Circuit Control on |
| Full offset read (Device Temperature Offsets on) | 1 per heating room that has a device | After setup or a restart, once after local midnight, and when a heating room is missing from what is stored | Yes, per heating room |
| Offset Sync drift refresh | 1 | At most every 30 min, one heating room each time, never when your daily limit is 100 or less | No |
| Offset Sync write | 1 per device in the room, plus 1 to read it back | When the offset changes, at most once per room every 5 min | Yes, per device |
| Temperature offset service | 1 write and 1 read back per device, then 1 zone poll | Each call | Yes, per device |
| A change sent over HomeKit | 0 | Each change | No |
| Cloud check after a HomeKit change | 1 zone poll, shared by changes made within 110 seconds | 90 seconds after the change | No |
| Refresh Schedule button | 2, 4 or 8 for a one-day, three-day or seven-day timetable | Each press | Yes, per room |
| Switching a room's timetable | 3, 5 or 9 (1 write plus the read above) when the room's schedule is stored, 1 when it is not, then 1 zone poll | Each switch | Yes, per room |

Once a home is set up, the number of rooms only changes the rows marked yes, and the details refresh when Heating Circuit Control is on. Everything else costs the same on a 2 room home as on a 12 room one.

![What each call to Tado's cloud costs against your daily limit, as a table of 13 actions. Blue rows are polling, green are optional sensors, grey are details and schedules, red are offsets. A zone poll costs 1 call for the whole home, or 0 on HomeKit inside Cloud Data Refresh unless you use a custom interval. A change sent over HomeKit costs 0 calls, and the cloud check 90 seconds later costs 1 zone poll, shared by changes made within 110 seconds. Weather, home presence and mobile locations cost 1 call per refresh. The zone and device details refresh costs 2 calls, about hourly or every 4 hours at a daily limit of 200 or less. The Refresh Schedule button costs 2, 4 or 8 calls, and switching a timetable costs 3, 5 or 9 calls (1 with no cached schedule), then 1 zone poll. The full offset read costs 1 call per heating room with a device, after setup or a restart and once after midnight. The Offset Sync drift refresh costs 1 call at most every 30 minutes and never at a limit of 100 or less, an Offset Sync write costs 1 call per device plus 1 to read it back, and the temperature offset service costs 1 write and 1 read back per device, then 1 zone poll. More rooms only add calls in the rows marked yes, and in the details refresh with heating circuits on.](docs/images/tado-ce-call-costs.png)

### What changed across versions, and what it saves you

The per-type floors came in with v4.0.2. Here's what a polling cycle costs in cloud calls, traced through each version, for a cloud-only setup with weather, home presence, and Frequent Mobile Sync all enabled. The ~960 figures below are 16 day hours at one poll a minute.

If your zones poll every 30 minutes or slower (a custom 30-minute interval, or HomeKit connected with the default Cloud Data Refresh of 30 minutes), your call count barely moves between versions, because the slow-changing data was already only fetched every 30 minutes at that cadence. Without HomeKit and without a custom interval, the automatic day interval is adaptive with a 5-minute floor (30 minutes is only the fallback before Tado CE has a quota reading), and the night is 120 minutes. With HomeKit connected, the day interval is the larger of Cloud Data Refresh and the adaptive value. The change matters when your zones poll **faster** than 30 minutes, either because you set a fast custom interval or, on v4.0.1 / v4.1.0-beta.2 with a large quota, because the adaptive logic dropped to 1-minute polling on its own.

At a **1-minute zone cadence**, the difference is large, because before v4.0.2 the weather, presence, and mobile-location calls all rode that same 1-minute cadence:

| Data type | pre-v4.0.2 (rode the zone cadence) | v4.0.2 (own floor) |
|-----------|-----------------------------------|--------------------|
| Weather | ~960 calls/day | ~36 calls/day (30-min floor) |
| Home presence | ~960 calls/day | ~196 calls/day (5-min floor) |
| Mobile locations | ~960 calls/day | ~196 calls/day (5-min floor) |
| **Total auxiliary calls** | **~2,900 calls/day** | **~430 calls/day** |

That's the change [#289](https://github.com/hiall-fyi/tado_ce/issues/289) was about: a home on a 1,000-call plan with HomeKit connected, where the zone temperatures came over HomeKit for free but the auxiliary calls kept firing every minute and drained the daily quota. Two things fixed it together. The auxiliary data now refreshes on its own slower floor regardless of how fast your zones poll, and the adaptive floor itself went back to a flat 5 minutes, so a healthy quota no longer pushes the cadence down to 1 minute in the first place. Zone temperatures, separately, have arrived locally over HomeKit since v4.0.0 if you've paired the bridge, which takes the single biggest call off the cycle entirely.

A day on v4.0.1 with the adaptive logic widening the interval as quota ran low landed below the ~960 figures, so read the table as a comparison between versions and not as a daily total.

### Configuration

**Day/Night Schedule:**

| Option | Default | Description |
|--------|---------|-------------|
| Day Start Hour | 7 | When "day" period starts (0–23) |
| Night Start Hour | 23 | When "night" period starts (0–23) |
| Custom Day Interval | Empty | Fixed interval during day (1–1440 min). It applies in the day window only: with HomeKit connected and no Custom Night Interval, the night still uses the adaptive night interval (120 minutes by default), not Cloud Data Refresh |
| Custom Night Interval | Empty | Fixed interval during night (1–1440 min). It applies in the night window only, so the day keeps the automatic schedule |

**Optional Sensors (affect API usage):**

| Option | Default | API Cost |
|--------|---------|----------|
| Weather Data | Off | ~1 call per refresh (default every 30 min, configurable in Advanced Settings → Polling, Delays & Defaults) |
| Mobile Device Tracking | Off | 1 call with each refresh of zone and device details (at startup, then normally on the first poll at least an hour after the last one, or 4 hours after on the 100-call plan); with Frequent Mobile Sync on, ~1 call per refresh instead (default every 5 min, configurable in Advanced Settings → Polling, Delays & Defaults) and that larger refresh doesn't repeat it |
| Home Presence (Home/Away) | Off | Needed only for the Presence Mode select. The Home sensor, the climate card, the Away and Home insights, Adaptive Preheat and the Preheat Advisor follow Tado's Home or Away answer without it. ~1 call per refresh (default every 5 min, configurable in Advanced Settings → Polling, Delays & Defaults) |

### How It Works

**Adaptive Polling:** Tado CE works out the interval in these steps.

1. Start with your remaining calls today.
2. Keep 10% back for manual calls and unexpected usage.
3. Take off the 5-call reserve.
4. Take off the calls the larger refresh of zone and device details will need before the reset. That includes 3 for each room Tado reports that Tado CE has no details for yet (2 for capabilities and 1 for early start).
5. Set aside the night's polls.
6. Divide what is left by the calls one poll costs, which is 1 for the whole home however many rooms it has, plus any optional data that is due.
7. Spread those polls over the day, and clamp the result between a 5-minute floor and a 120-minute ceiling.

The floor is 5 minutes whatever your daily call limit. The maths already widens the interval on its own when quota is tight, so the floor is just the fast end, the point past which a faster cadence buys you nothing because zone temperature doesn't change that quickly. A bigger quota doesn't lower the floor. For faster than 5 minutes, set a custom interval and it's honoured as long as your quota can sustain it. A 1-minute interval is 1,440 zone calls a day before any optional data, so check it against your plan first. You can change how often weather, presence and mobile locations refresh in Advanced Settings → Polling, Delays & Defaults, and each one only runs when its own toggle is on.

**Day/Night Aware:**
- Night period: 120 min interval by default to conserve quota (with HomeKit connected, never shorter than Cloud Data Refresh). It is shortened when a poll needs to land just after the expected quota reset, and a custom night interval replaces it
- Day period: Adaptive based on remaining quota after reserving night calls
- If Day Start and Night Start are the same hour, polling is adaptive all day, so there is no 120 minute night stretch, with or without HomeKit

**Quota Reserve:**
- Pauses polling when the next poll would leave you with no more than the reserve, which is the larger of 5 calls and 5% of your daily limit. Tado CE works out what that poll costs first, so polling stops one poll early instead of spending into the reserve. On the 100-call plan with a 1-call poll, polling stops when 6 or fewer calls remain
- A due refresh of zone and device details (normally due an hour after the last one, 4 hours on the 100-call plan) that wouldn't fit becomes a regular poll, and the refresh runs once the quota allows, at the latest after the reset. Battery and connection updates wait with it. The very first refresh on a new install runs regardless, because its cost isn't known yet
- A change you make by hand while polling is paused counts against the reserve straight away
- The refresh's price includes 3 calls for each room Tado reports that Tado CE has no details for yet, which is the most such a room can cost. What a room really costs to learn depends on its type.

  | Room type | Calls to learn it |
  |-----------|-------------------|
  | Heating | 1 to 3, depending on the Device Temperature Offsets and Heating Circuit Control settings |
  | Air conditioning | 1 |
  | Hot water | 1 |

  A room added while Home Assistant was down is not in that count on the first refresh after the restart, because the zone data saved before the restart doesn't show it, so that one refresh can spend up to 3 calls more than it was priced for
- Automatic cloud writes are held while Quota Reserve is on, at different points.

  | Writer | Held when calls left are at or below | Resumes |
  |--------|--------------------------------------|---------|
  | Valve Target write | The reserve plus 1 call | When the quota is expected to reset |
  | Adaptive Preheat start | The reserve plus 1 call | When the quota is expected to reset |
  | Offset Sync write | The reserve plus 1 per device in the zone plus 1 for the read-back | When the quota is expected to reset |
  | Handing a zone back to Tado | The last 3 calls (the Bootstrap Reserve) | Tried again after the expected reset |
- Keeps the last calls for manual operations (set temperature, change mode), see the Bootstrap Reserve below
- Auto-resumes when API reset time passes
- With HomeKit connected, your entities stay live on HomeKit during the pause, including when Home Assistant restarts during it (Tado CE starts on the data it saved before the restart). A change that goes over HomeKit is not a cloud call, so the last-3-calls reserve below does not stop it
- Without HomeKit, your entities stay available during the pause and keep the last values Tado CE fetched, so a change you make by hand still goes through until only 3 calls are left, and it stays on the card until polling resumes. Those values can be hours old, and mode, target and power are not hidden as they age (only the temperature and humidity of a device that was already offline are), so check the **Cloud Data Freshness** sensor to see how old they are. A change made by a service or button during the pause (Turn off all, Resume All Schedules, Restore) reaches Tado straight away and shows on the cards at once, and a room that Tado refuses goes back to what it was. If Home Assistant restarts during the pause there is nothing to show yet, so the entities are unavailable until the quota resets
- Toggle: `switch.tado_ce_hub_quota_reserve` (default on). When disabled, polling and manual actions continue until the quota is used up, and the Bootstrap Reserve below is off too. Turn it off only if your own intervals keep you under your plan's daily limit and you don't want polling to pause early.

**Bootstrap Reserve:**
- With Quota Reserve Protection on, the last 3 cloud API calls are held back from manual actions until the expected reset time has passed, as long as Tado CE knows your remaining calls and that reset time
- A change sent over HomeKit is not a cloud call, so this reserve does not stop it. A HomeKit change that has to be sent by the cloud instead at that point is refused, and the card shows Tado's value again
- A change made while Tado's cloud was down and still waiting to be sent (see [Writes while Tado's cloud is down](#writes-while-tados-cloud-is-down)) meets the same reserve as those automatic writers. Once your remaining calls are down to the reserve plus the 1 call it costs, it stays held and is tried again later, within its 24 hours
- When a manual action is refused at the last 3 calls, Tado CE shows a persistent notification titled "Tado CE: API Limit Reached". It starts "API limit reached (N calls remaining)." and tells you to use the Tado app for emergency changes
- Auto-dismisses when API reset detected

**Reset time detection:**

The reset time Tado reports often points at midnight UTC, which isn't when your quota actually rolls over, so the integration doesn't trust it on its own. It works out the real reset time from whatever evidence it has, in order of preference: it watches for the moment your remaining-calls count jumps back up and records that as the reset (a jump of more than 20 calls, or 5% of the limit on bigger plans, counts at any time, and from two hours before the expected reset time onwards (longer if the last reset was only spotted late) a rise of even one call counts, so a quiet day is caught too, at the price that a small wobble in the count just before the reset can be taken for it); failing that it reads your own sensor history for the usage drop, and uses it only when it shows a later reset than the one already recorded; then it extrapolates from your current usage rate and call history; and as a last resort it falls back to the time of your first call each day. The result is what `sensor.tado_ce_api_reset` shows, and it's what Quota Reserve waits for before resuming.

**Offset Sync drift refresh:**

Tado sometimes changes a device's temperature offset itself. When Device Temperature Offsets is on (Configure, General Settings, Tado Features), the integration runs a periodic drift refresh that reads the stored device offset back from Tado, so the displayed `offset_celsius` follows that change rather than freezing at the reading from startup. It runs as part of a poll and never more than once every 30 minutes, or once per Cloud Data Refresh when HomeKit is connected and that setting is longer (see HomeKit Local Control). It runs on the first poll at or after that wait.

| Setup | How often by day | How often at night |
|-------|------------------|--------------------|
| No HomeKit | The first poll 30 minutes or more after the last one | About every 120 minutes |
| HomeKit connected, default settings | Every 30 to 60 minutes | About every 120 minutes |
| HomeKit connected, Cloud Data Refresh at 60 minutes | Every 60 to 120 minutes | About every 120 minutes |
| A room on Valve Target with its external sensor in place | As above | Every 30 minutes, or Cloud Data Refresh if that is longer, unless you have set a custom night interval, which then applies |

From v5.0.0-beta.3 the hourly full refresh no longer re-reads every device offset. That full read happens after setup or a restart, once after local midnight, and whenever a heating room with a valve is missing from the stored offsets. In between, this drift refresh keeps each room's `offset_celsius` current, and Offset Sync works from the offset it last wrote. An offset you change in the Tado app can take a few hours to appear on a home with many rooms, because one room is re-read per cycle and a cycle is at most every 30 minutes. That is at best every 3 hours on a home with 6 heating rooms, longer at night or with a slower polling interval, and at the latest after the full read following local midnight.

A cycle here is a poll on which the drift refresh is due. The refresh visits **one zone per cycle** rather than every zone at once. Each zone still gets refreshed, just spread out: with N zones the cycle rotates through them, so any one zone is re-read every N cycles. That turns the old all-at-once burst into a steady **1 cloud call per cycle**, whatever your zone count.

Example daily totals with a cycle at most every 30 minutes (at most 48 cycles a day) on a 1,000-call or larger plan (the 100-call free plan is covered below):

- 4 zones: 48 calls/day, each zone refreshed every 2 hours
- 8 zones: 48 calls/day, each zone refreshed every 4 hours

Tado's own offset changes happen over hours to days, so a few hours between re-reads still catches them, and every write is still checked by reading it back from Tado the moment it happens. Widening Cloud Data Refresh to 60 minutes stretches both the cycle cadence and the per-zone interval further. With Quota Reserve on, the drift refresh is paused automatically when the remaining quota drops below 10% of your daily limit (never less than 100 calls), so it never eats the budget you keep for manual changes; with Quota Reserve off it keeps going below that line. On the 100-call free plan it never runs, whatever the Quota Reserve setting. Your device offsets are still re-read by the refresh of zone and device details, which runs at least 4 hours apart on that plan, and every write is still checked by reading it back.

With debug logging on, the refresh log line in `homeassistant.log` names the zone it refreshed (by its Tado zone number, not its name) and the call count, so you can audit it directly:

```
Offset Sync: drift refresh of zone 5 used 1 cloud call(s), 1 offset(s) obtained
```

### Usage Scenarios

#### Scenario 1: Low Quota (100 calls/day) Day/Night Setup

```
Day Start: 7, Night Start: 23
Custom Day Interval: 30 min, Custom Night Interval: 120 min
Weather: Off, Mobile Tracking: Off, Home Presence: Off

Expected: Day 32 polls × 1 call = 32, Night 4 polls × 1 call = 4, zone and device refresh (at least 4 h apart on this plan) at most 6 × 2 extra calls = 12 → up to ~48 calls/day
```

#### Scenario 2: High Quota (1000+) Adaptive

Leave custom intervals empty. Adaptive polling reads your remaining quota from what Tado sends back and picks an interval that fits the budget, down to the flat 5-minute floor when quota is healthy. The floor is the same on every plan: a bigger quota doesn't poll faster on its own, because your room temperature doesn't change any faster. Enable all optional sensors. Adaptive will widen the interval automatically if quota drops critically low, and if you genuinely want faster than 5 minutes, set a custom interval, which is honoured as long as your quota can sustain it. On a 20,000-call plan, you may also want to lower the presence and mobile minimum waits in Advanced Settings → Polling, Delays & Defaults, so Home and Away changes show up sooner.

#### Scenario 3: Disable Optional Sensors to Save Calls

- Weather off: saves up to about 36 calls/day at a 30 minute cadence (the refresh floor can't go below 15 minutes, so 96 a day at most)
- Mobile tracking off: saves 1 call per refresh of zone and device details (up to 24 a day, 6 when your limit is 200 or less), or up to about 196 a day with Frequent Mobile Sync on
- Home Presence off: saves 1 call per presence refresh (every 5 minutes by default, so up to about 196 a day when zones poll at the 5 minute floor)

---

## API Write Optimization

**Requirement:** None | **All Enabled by Default**

Reduces unnecessary API calls when you use climate controls. Fewer calls are sent for temperature changes, mode switches, device toggles and schedule resumes, so you use less of your daily limit.

### Overview

Every time you adjust a temperature slider, toggle a switch, or resume a schedule, Tado CE sends API calls to the Tado cloud. Without optimization, rapid interactions (dragging a slider, toggling multiple devices) can waste dozens of calls on intermediate or redundant values. API Write Optimization runs five checks before a change is sent. They are explained in detail below.

- Smart Actions debounce waits for you to stop moving the slider.
- Action Guard skips a change that would do nothing.
- Device Sync Queue sends device changes one at a time.
- Refresh Delay refreshes once after a burst of changes.
- Resume Guard skips a resume that isn't needed.

**Computed by:** Tado CE. All five checks run on your Home Assistant before any call leaves for Tado.

These layers cut calls. Heating and AC changes to one room are also sent to Tado one at a time in the order you made them, so a Resume Schedule can't overtake a temperature change that is still on its way. A heating change made while Tado's cloud is down is a separate case, see [Writes while Tado's cloud is down](#writes-while-tados-cloud-is-down).

![What happens before a change reaches Tado. A change to a zone's temperature, mode, fan, swing or preset first meets the Action Guard, which skips it with no call when the zone is already in that state and its data is fresh (under 1.5 times Cloud Data Refresh). Temperature changes then wait for the Temperature Slider Delay, 3 seconds by default, which restarts with each new change, so one write with the final value is sent. Child lock, early start and Offset Sync writes go through the Device Sync Queue, one at a time and 1 second apart by default, with up to 20 waiting, and each is sent in turn. Resume schedule from services, buttons or hot water meets the Resume Guard, which skips the call when the room is already on its schedule with no override, its data is fresh and nothing is waiting. After a change, a Refresh Delay of 15 seconds (1 to 60) restarts with each write, so 3 quick changes give 1 refresh. Smart Valve Control and Offset Sync keep their own fixed 3 second window.](docs/images/tado-ce-fewer-api-calls.png)

### How Much Does It Save?

The savings depend on how you use your system:

| Scenario | Without Optimization | With Optimization | Savings |
|----------|---------------------|-------------------|---------|
| Drag temperature slider from 18°C to 22°C | Up to ~8 API calls if every 0.5°C step were sent | 1 API call (final value only) | Up to ~87% |
| Set 22°C when already at 22°C | 1 API call | 0 API calls (skipped when the zone data is recent) | 100% |
| Toggle child lock + early start quickly | 2 calls sent at the same moment | 2 sequential calls with delay | Same number of calls, one at a time |
| Change temp + mode + fan in quick succession | 3 refreshes | 1 refresh after the delay | ~66% fewer refreshes |
| Resume schedule when already on schedule | 1 API call | 0 API calls (skipped when the zone data is recent) | 100% |

For example, an automation that repeats the same value every minute overnight sends about 10 to 11 changes a night per zone, not one for every minute. The saving is zero for writes that are all different and spaced out.

### Components

#### 1. Smart Actions Debounce

When you drag a temperature slider, each position fires a `set_temperature` call. Smart Actions (the wait-then-send step for temperature changes) waits for you to stop adjusting before sending the final value.

| Setting | Value |
|---------|-------|
| Default | 3 seconds |
| Range | 0–10 seconds |
| Disable | Set to 0 |

**Where to configure:** Settings → Devices & Services → Tado CE → Configure → Advanced Settings → Polling, Delays & Defaults. Raise the wait if one slider drag still sends more than one call. Set it to 0 if you want each change sent at once.

**How it works:** Each slider movement restarts a wait for that room (3 seconds by default). The call goes out when the wait finishes. If you drag from 18°C to 22°C over 2 seconds, only one call is made for 22°C.

This covers temperature changes on heating and AC zones. Smart Valve Control and Offset Sync have their own fixed 3-second window, which this setting doesn't change.

#### 2. Action Guard

Skips API calls when the requested state already matches the current state. If your zone is already at 22°C and you (or an automation) set it to 22°C again, the call is skipped while the zone data is recent (see the age rule below).

| Setting | Value |
|---------|-------|
| Behaviour | Always active |
| Covers | Temperature, HVAC mode, fan mode, vertical swing, horizontal swing, preset mode, hot water temperature and Off |

**Checked states on climate rooms:** temperature, HVAC mode, fan mode, vertical swing, horizontal swing, and preset mode (fan and swing on AC zones, preset on heating zones). Hot water is checked on its water heater entity, see below. Each is compared against the state the climate entity is showing, so the check needs no API call.

A call is skipped only while the zone data is recent, which depends on your **Cloud Data Refresh** setting (30 minutes by default).

| Condition | What happens |
|-----------|--------------|
| Zone data is less than 1.5 times Cloud Data Refresh old (45 minutes at the default) and the state matches | The call is skipped |
| The data is older, or there is no data yet | The call is sent, so repeating a value after a change made in the Tado app puts it back. The call then refreshes the zone, and the next identical request is skipped again |
| Preset mode, a repeat | Skipped whatever the age of the data |

Homes without HomeKit use the same window, so they send until the next refresh lands. Take an automation that repeats the same value every minute overnight. It sends about 10 to 11 changes a night per zone at the default, and about 64 with Cloud Data Refresh at 5. Each change sent is 1 call plus a zone refresh, which rooms writing within the same 15 seconds share.

Two cases are never skipped: a temperature or mode change made while an earlier change of yours is still waiting for Tado to confirm it, and switching to Auto on a zone that has a manual change on top of its schedule, since that is how you hand the zone back to its schedule.

**Hot water** is guarded more narrowly, because its shown target is the schedule's while the zone follows its schedule, and setting the same temperature then turns it into a manual hold.

| Request | Skipped when | Sent when |
|---------|--------------|-----------|
| Temperature | The zone is already on a manual hold at that temperature | The zone follows its schedule, or a timer or Tado mode hold is running |
| Off | The zone is already off on a manual hold | The zone is on a timed Off |
| Heat | Never | Always, because it starts a new hold |
| Timer | Never | Always, because it starts a new hold |

While polling is paused for the Quota Reserve, no guard skips anything, and Resume Schedule and Auto are always sent. The values Tado CE holds during a pause can be hours old, so a skip could drop a change you made elsewhere. Each such call costs one API call, and Quota Reserve still stops manual actions at the last 3 calls.

#### 3. Device Sync Queue

Device-level operations (child lock, early start, and the offset writes Offset Sync makes) are queued and executed one at a time, with a configurable delay between each.

- **Order:** the child lock and early start switches you flip run before the offset writes Offset Sync queued, so a switch waits only for the operation already running. Within each group the order is first in first out, and the first operation in a batch goes straight away.
- **Size:** at most 20 operations wait at once.
- **When it is full:** a new operation is refused with a warning in the log, and a switch goes back to its previous position.

| Setting | Value |
|---------|-------|
| Default delay | 1 second |
| Range | 0.5–5 seconds |
| Most operations waiting at once | 20 (a 21st is refused and the switch springs back) |

**Where to configure:** Settings → Devices & Services → Tado CE → Configure → Advanced Settings → Polling, Delays & Defaults

**Why it matters:** Toggling several device settings at once would otherwise send their calls to Tado at the same moment. The queue makes each operation finish before the next one starts, and one failing doesn't stop the rest.

**While Tado can't be reached:** when Tado is rate limiting you, blocking requests or unreachable, the queue refuses an operation at once instead of sending it. A Child Lock or Early Start switch goes back to its previous position straight away, and the log gets a warning. No error message shows on screen. With a sign-in problem the operation is still sent. Unloading Tado CE releases every operation still waiting in the queue, so no switch is left waiting for one that never starts.

#### 4. Refresh Delay After a Change

When multiple state changes happen in quick succession (e.g. changing temperature, mode, and fan within a few seconds), each change would normally trigger its own refresh of zone data. Tado CE instead waits for the **Refresh Delay After a Change** (15 seconds by default, 1 to 60 under Configure → Advanced Settings → Polling, Delays & Defaults) and then fetches fresh data once.

It only merges the refreshes. Each write still goes to Tado as its own call, so a mode change and a temperature change sent back to back from an automation are two separate calls to Tado. To send one, use a single `climate.set_temperature` call with `hvac_mode` set. The exception is turning a room on from off with Heat. That change is held for the Smart Actions wait, so a temperature change sent within it goes out in the same write, and sent further apart they are 2 cloud calls.

Each new write restarts the countdown, and the refresh only fires once it runs out with no new writes. So 3 rapid changes = 1 refresh instead of 3. A refresh is 1 call to Tado for the whole home, plus any optional data that is due.

Only changes to climate, switch, water heater and select entities trigger a refresh. It is skipped, and the next normal poll picks the change up, in two cases.

- The refresh would take your remaining calls into the quota reserve (with Quota Reserve on).
- Tado is rate limiting you, blocking requests or unreachable.

Two refreshes are also kept at least 2 seconds apart, and that gap doubles after each failed refresh, up to 5 minutes.

#### 5. Resume Guard

Skips the resume API call (`resume_climate_schedule` or `resume_water_heater_schedule`) if the zone is already following its schedule (no manual change on top of it) in zone data that is recent: less than 1.5 times your **Cloud Data Refresh** setting old (45 minutes at the default 30). Older data, or no data yet, is not trusted and the call is sent, so an override made in the Tado app overnight is still cleared. It reads the zone data Tado CE already holds, so the check costs no API call. It is always on. It applies to the Resume Schedule services and buttons and to hot water, not to switching a climate entity to Auto.

Useful when automations call `resume_climate_schedule` or `resume_water_heater_schedule` as a safety measure: if the zone is on schedule and the data is recent, the call is free. When the data is older, the first call for a room goes out, and the refresh it triggers makes the next call free again.

The call is never skipped while the card shows a change to that zone that Tado has not confirmed yet (a change that timed out, for example), because what Tado CE holds for the zone may be older than that change, so the resume goes out.

### Schedule Preview

Heating and AC climate entities include a `scheduled_target_temperature` attribute showing the current schedule target. This lets you see what temperature the zone would be at without a manual change, useful for dashboard cards and automations.

| Attribute | Description |
|-----------|-------------|
| `scheduled_target_temperature` | Target temperature from the active schedule block (°C), or `None` (null in the attribute list) if heating is OFF in the current block |

**Example automation, alert when the target is more than 3°C away from the schedule:**

```yaml
automation:
  - alias: "Alert: Large Schedule Override"
    trigger:
      - platform: template
        value_template: >
          {% set sched = state_attr('climate.living_room', 'scheduled_target_temperature') %}
          {% set current = state_attr('climate.living_room', 'temperature') %}
          {{ sched is not none and current is not none and (current - sched) | abs > 3 }}
    action:
      - service: notify.mobile_app
        data:
          message: >
            Living room is set to {{ state_attr('climate.living_room', 'temperature') }}°C
            but the schedule says {{ state_attr('climate.living_room', 'scheduled_target_temperature') }}°C
```

### Switch the Active Timetable

Every Tado heating and AC room has three timetables, each with its own time blocks, and one of them is active. Hot water has no timetable service. The Tado app calls them Mon-Sun, Mon-Fri / Sat / Sun, and each day separately. `tado_ce.set_climate_active_timetable` switches the active one from Home Assistant, for one or several heating or AC rooms in one call.

| `timetable` | Tado app name |
|-------------|---------------|
| `one_day` | Mon-Sun |
| `three_day` | Mon-Fri, Sat, Sun |
| `seven_day` | Each day separately |

Heating and AC climate entities show the active one in an `active_timetable` attribute (`one_day`, `three_day` or `seven_day`), once Tado CE has loaded that room's schedule (the Refresh Schedule button loads it).

If the room's schedule was already loaded, Tado CE reloads it from Tado after the switch, so `scheduled_target_temperature` and the next scheduled change come from the new timetable. If Tado refuses the switch, the room keeps its current timetable and the call fails with an error that names the room. If Tado does not answer, the service says it cannot tell whether the switch went through and reloads the room's schedule. Check the Tado app, or press Refresh Schedule.

The switch costs one cloud call per room, so more rooms mean proportionally more calls. When the room's schedule was already loaded, Tado CE reloads it after the switch, and the switch costs 3, 5 or 9 calls (for `one_day`, `three_day` or `seven_day`), including the write. With Quota Reserve on, the check prices the switch at 9 calls when the room's schedule is loaded (the reload is always priced as a seven-day schedule, whatever you switch to) and at 1 call when it isn't. The call is refused with a quota error when the remaining calls are at or below 3 plus that price minus 1, which is 11 or fewer with a loaded schedule and 3 or fewer without one.

**Example automation: use a spare timetable on public holidays:**

```yaml
automation:
  - alias: "Holiday timetable on"
    trigger:
      - platform: time
        at: "00:05:00"
    condition:
      - condition: state
        entity_id: calendar.public_holidays
        state: "on"
    action:
      - service: tado_ce.set_climate_active_timetable
        target:
          entity_id:
            - climate.living_room
            - climate.bedroom
        data:
          timetable: one_day
```

Switch back the next day with a second automation that sets the timetable you normally use. Set the spare timetable up in the Tado app first, because whether Tado accepts a timetable that was never set up is Tado's decision and Tado CE can't see it.

### Read and Change a Room's Schedule

`tado_ce.get_climate_schedule` returns the schedule Tado CE already holds for a room, in the result of the call: the timetable type (`ONE_DAY`, `THREE_DAY` or `SEVEN_DAY`, in capitals here, while `set_climate_active_timetable` takes lower case), the blocks of each day type, and the day types that could not be read. It makes no call to Tado. If Tado CE has not loaded that room's schedule yet, the service says so and returns nothing.

`tado_ce.set_climate_schedule_blocks` replaces one day type of the room's active timetable. It works on heating rooms only. Air conditioning and hot water rooms are refused. It takes two fields.

| Field | What it takes |
|-------|---------------|
| `day_type` | Has to belong to the room's active timetable. For a Mon-Sun timetable use `monday_to_sunday`. For a Mon-Fri, Sat, Sun timetable use `monday_to_friday`, `saturday` or `sunday`. For a timetable with each day separately use a single weekday |
| `blocks` | A list of blocks, each with `start` and `end` as `HH:MM`, a `temperature` that is a number or the text `"off"` (put it in quotes in YAML, because an unquoted `off` is read as false and refused), and an optional `geolocation_override` (true or false, false if you leave it out, passed to Tado as it is) |

**Rules.** Tado CE checks the blocks before it calls Tado.

- The first block has to start at `00:00` and the last has to end at `00:00`.
- Each block has to start where the one before it ended.
- Every time has to sit on a 15 minute step, and every block has to be at least 15 minutes long.
- A temperature has to be inside the room's minimum and maximum, in steps of 0.5.

A block that breaks a rule is refused with the reason and nothing is sent.

**Before it writes**, Tado CE reads the room's active timetable. If Tado does not answer that read, nothing is sent and the service says the schedule is unchanged. If the timetable was changed in the Tado app since Tado CE last read it, Tado CE refreshes its copy and checks the day type against the live timetable.

**If Tado refuses or does not answer.** If Tado rejects the day, the schedule stays as it was and the service reports that the change failed. If Tado does not answer the change itself, the service says it cannot tell whether the change went through and reloads the room's schedule, so the calendar shows what Tado holds. Check the calendar or press Refresh Schedule.

**After a change Tado accepts**, Tado CE reloads the room's schedule, so the calendar and the next scheduled change follow it. If that reload fails or comes back without the day you wrote, Tado CE keeps the blocks you sent for that day, the log says so, and the Refresh Schedule button loads Tado's copy. The service returns the blocks of that day in its result, in the format Tado stores them.

With Quota Reserve on, the change is refused with the quota error when the calls it needs would use up the reserve. The check reserves room for the worst case, 18 calls: the read of the active timetable, a second read of the room's schedule in case the timetable type changed in the Tado app since the last read, the write itself and the reload of the room's schedule, up to 8 calls for each schedule read. Most changes spend fewer. The day type is checked against the timetable Tado holds now, not the one Tado CE read last.

```yaml
action:
  - service: tado_ce.set_climate_schedule_blocks
    target:
      entity_id: climate.bedroom
    data:
      day_type: saturday
      blocks:
        - start: "00:00"
          end: "07:30"
          temperature: 17
        - start: "07:30"
          end: "22:30"
          temperature: 20.5
        - start: "22:30"
          end: "00:00"
          temperature: 17
```

### Configuration Summary

All settings are under **Settings → Devices & Services → Tado CE → Configure → Advanced Settings → Polling, Delays & Defaults**:

| Setting | Default | Range | Notes |
|---------|---------|-------|-------|
| Smart Actions debounce window | 3s | 0–10s | Set to 0 to disable |
| Action Guard | Always on | — | No setting of its own. How recent the zone data must be follows your Cloud Data Refresh setting |
| Device Sync delay | 1s | 0.5–5s | Lower sends queued changes to Tado sooner, higher leaves more time between them |
| Refresh Delay After a Change | 15s | 1–60s | How long to wait before fetching fresh data after a change |
| Resume Guard | Always on | — | No setting of its own. How recent the zone data must be follows your Cloud Data Refresh setting |

---

## Thermal Analytics

**Requirement:** Heating rooms that report how hard the heating is running (a radiator valve or Smart Thermostat) | **Toggle:** off by default on new installs, see Configuration below

Real-time analysis of heating system thermal performance based on complete heating cycles (see [Heating Cycle Detection](#heating-cycle-detection)). A complete cycle is a run from the heating starting to the room reaching its target.

### Sensors

| Sensor | Friendly Name | Unit | Description |
|--------|--------------|------|-------------|
| `sensor.{zone}_thermal_inertia` | Thermal Inertia | minutes | Average delay before the room starts to warm, over its heating runs that raised the room by at least 0.5°C |
| `sensor.{zone}_heating_rate` | Heating Rate | °C/h | How many degrees an hour the room typically gains while heating, from its median minutes per degree over heating runs that raised the room by at least 0.5°C |
| `sensor.{zone}_preheat_time` | Preheat Time | minutes | Minutes to reach the target from now, from the temperature gap and the room's typical minutes per degree |
| `sensor.{zone}_confidence` | Confidence | % | How close the preheat estimate came on the room's own recent heating cycles |
| `sensor.{zone}_heating_acceleration` | Heat Accel | °C/h² | How quickly the heating rate itself rises or falls during a run (last third of the readings against the first third). Positive means heating speeds up |
| `sensor.{zone}_approach_factor` | Approach Factor | % | The heating rate in the upper half of the rise compared with the rate in the lower half, so it shows how the heating eases off near the target |

### Sensor Interpretation

These bands are a rule of thumb for reading the numbers. Tado CE itself only acts on two thresholds, in the Poor Thermal Efficiency insight (see Actionable Insights), which fires on thermal inertia above 60 minutes or a heating rate below 0.5°C/h once the room has 5 cycles.

**Thermal Inertia**
- Under 30 min: heat reaches the room quickly, which may point to a small room or poor insulation
- 30 to under 60 min: typical for most rooms
- 60 min or more: good insulation or large thermal mass

**Heating Rate**
- Under 0.6°C/h: possible radiator, boiler or insulation issues
- 0.6 to 1.8°C/h: typical
- Over 1.8°C/h: small room or oversized radiator

**Analysis Confidence** is how often the preheat estimate was close when checked against the room's recent heating runs. It is 100 minus the average error in percent, and each run is predicted from the room's other runs.
- Unavailable means the room has no heating cycles yet
- Unknown means the room has some heating cycles but fewer than 5 usable ones so far. A usable cycle raised the room by at least 0.5°C, and a shorter top-up doesn't count
- Below 70% means the estimate has been off by more than 30% of the heating time on average, so treat Preheat Time as a rough guide
- 70% and above is adequate

**Approach Factor** is the heating rate in the upper half of the rise divided by the rate in the lower half, kept between 0 and 200%.
- Below 100%: Heating slows down near the setpoint (normal, controlled approach)
- Around 100%: Constant rate, so the room may overshoot
- Above 100%: Heating speeds up near the setpoint (unusual, may overshoot)

### Configuration

**Global Toggle:** Settings → Devices & Services → Tado CE → Configure → General Settings → Smart Automations → Thermal Analytics

**Per-Zone Control:** Configure → Advanced Settings → Thermal Analytics → Thermal Analytics Zones. All rooms that report heating power are enabled by default. Untick rooms with no heating of their own, so they don't get thermal sensors with no data.

**Supported rooms:** any room that reports a heating power. Tado CE doesn't check the device model.

**Analysis Tuning:** Configure → Advanced Settings → Thermal Analytics (same collapsed section as Thermal Analytics Zones)

| Setting | Default | Range | Description |
|---------|---------|-------|--------------|
| Heating Cycle History (days) | 7 | 1–30 | How many days of completed heating cycles feed the rolling analysis. Raise it for a room that rarely preheats, so it reaches the 5 cycles Confidence needs sooner (for example 14 days) |
| Minimum Heating Cycles | 3 | 1–10 | Completed cycles, short top-ups included, required before Thermal Inertia and Heating Rate are shown. Both values are then worked out from the cycles that raised the room by at least 0.5°C, so a room with two top-ups and one full cycle shows them from that one full cycle. A value above 5 keeps Confidence unknown and Preheat Time unavailable until the room has that many cycles |
| Inertia Threshold (°C) | 0.1 | 0.05–0.5 | The rise above the temperature at the start of heating that counts as the room starting to warm, for Thermal Inertia timing. A bigger value makes Thermal Inertia longer |

### Usage Scenarios

#### Scenario 1: Optimize Preheat Timing

Wait for `sensor.{zone}_confidence` to reach 70% or more before trusting preheat estimates. This automation starts heating at 17:30 only if the bedroom needs more than 20 minutes to warm.

```yaml
automation:
  - alias: "Bedroom Preheat"
    trigger:
      - platform: time
        at: "17:30:00"
    condition:
      - condition: numeric_state
        entity_id: sensor.bedroom_preheat_time
        above: 20
    action:
      - service: climate.set_temperature
        target:
          entity_id: climate.bedroom
        data:
          temperature: 21
```

**Computed by:** Tado CE, from complete heating cycles it detects itself. Tado supplies the raw heating power and temperature readings.

#### Scenario 2: Detect Insulation Issues

**Indicators:**
- Low thermal inertia (under 30 min), heat reaches the room quickly
- Low heating rate (under 0.6°C/h), the room struggles to heat
- Approach factor above 100%: heating speeds up near the setpoint, so the room may overshoot

**Action:** Check for drafts, check the radiator valve opens fully, check boiler flow temperature.

#### Scenario 3: Compare Room Performance

| Room | Thermal Inertia | Heating Rate | Confidence | Status |
|------|----------------|--------------|------------|--------|
| Living Room | 45 min | 1.2°C/h | 95% | Normal |
| Bedroom | 35 min | 1.5°C/h | 90% | Good |
| Bathroom | 15 min | 0.6°C/h | 85% | Poor insulation |
| Kitchen | 60 min | 0.8°C/h | 80% | High thermal mass |

#### Scenario 4: Detect Radiator/Boiler Problems

Compare the room's Heating Rate and Preheat Time with their own history on your dashboard. A heating rate well below that room's usual value, or a preheat time that keeps rising, points at the radiator, valve or boiler. Tado CE has no alert for a change over time. Check radiator valve, bleed radiators, check boiler flow temperature, verify TRV battery.

---

## Smart Comfort Analytics

**Available:** v1.9.0+ | **Requirement:** None | **Off until you turn it on in Configure**

Compares each room with its own recent history (the Temperature History setting, 7 days by default) and estimates when to start heating.

**Computed by:** Tado CE, on your Home Assistant. The schedule comes from Tado, the temperature history comes from Home Assistant's own recorder, and the deviation, preheat timing and comfort target are worked out by Tado CE. Smart Comfort makes no Tado calls of its own.

### Sensors

| Sensor | Friendly Name | Unit | Description |
|--------|--------------|------|-------------|
| `sensor.{zone}_historical_deviation` | Schedule Deviation | °C | How far the room is from its average at this time of day over the Temperature History days (7 by default, 1 to 30). Positive means warmer than usual |
| `sensor.{zone}_next_schedule_time` | Next Schedule | timestamp | When next schedule change occurs |
| `sensor.{zone}_next_schedule_temp` | Next Sched Temp | °C | Target for next schedule block |
| `sensor.{zone}_preheat_advisor` | Preheat Advisor | none | Recommended preheat start time as a clock time such as `06:15` or `Tomorrow 06:15`, or text such as `Ready`. The preheat length in minutes is the `duration_minutes` attribute |
| `sensor.{zone}_smart_comfort_target` | Comfort Target | °C | Recommended target temperature, worked out locally from the outdoor temperature (ASHRAE 55 adaptive comfort) or the season |

### Preheat Cooling Rate Prediction

When the room is above its target temperature, the Preheat Advisor estimates when it will drop below the target and gives a start time that avoids undershoot.

**How it works:**
1. It works out how many hours until the room cools to the target, from its current cooling rate
2. If the room is predicted to cross below the target, it calculates when to start preheating to prevent undershoot
3. The room's Thermal Inertia, plus extra minutes for underfloor heating (30 by default, set per room in Zone Configuration), decides how long preheat needs

**Preheat Advisor attributes (heating):**

| Attribute | Description |
|-----------|-------------|
| `duration_minutes` | Minutes of preheat the Advisor allows, including any underfloor buffer, at most 240 |
| `heating_rate` | Heating rate in °C/h behind those minutes. Normally the same as the Heating Rate sensor. With no estimate yet, it is the rate measured from the room's recent temperature readings |
| `confidence` | Low, medium or high from how many heating cycles the room has that raised it by at least 0.5°C (fewer than 3, 3 to 4, 5 or more). That is the label while the advice comes from the room's heating cycles. With the room off or already at its target it is high, a cooling prediction is medium, and the fallback from Smart Comfort counts heating readings instead of cycles. This attribute counts cycles, while the Confidence sensor scores how accurate the estimates were, so the two numbers differ |

**Preheat Advisor attributes (when cooling prediction active):**

| Attribute | Description |
|-----------|-------------|
| `cooling_rate` | Current cooling rate in °C/h (negative value) |
| `predicted_crossover_time` | Estimated time when temp will drop below target |
| `is_cooling_prediction` | `true` when cooling prediction is active |
| `summary` | Human-readable explanation of the prediction |

### Adaptive Preheat Passive Mode

Each room has three Adaptive Preheat modes, set under **Settings → Devices & Services → Tado CE → Configure → Zone Configuration**. Zone Configuration only shows when Per-Zone Configuration is on (General Settings, Advanced), and Adaptive Preheat itself needs Smart Comfort on:

| Mode | Behaviour |
|------|----------|
| Off | Preheat disabled for this zone |
| Active | Always triggers preheat before the next schedule change, except on a zone you've switched off in the Tado app |
| Passive | Only triggers when the zone is following its schedule. Skips preheat if the room has any manual change on top of its schedule, whether it came from HomeKit, the Tado app, Home Assistant or Tado CE |

A zone you've switched off in the Tado app is left off in both modes, and preheat starts nothing on it until you switch it on again. Passive mode is useful if you frequently change temperatures by hand, because Active would overwrite your manual setting when preheat starts.

**When Tado refuses the start:** Adaptive Preheat tries at most 3 times per preheat window, each retry after Tado's next zone update, then logs that the preheat is skipped. It sends one start request per zone at a time. A waiting start is cancelled if the room's manual setting changes type or setting after the start was held, for example a new timer, though a timer that was already running when the start was held doesn't cancel it as its time counts down. A start held back by the quota reserve, or by a pause while Tado is rate limiting you or unreachable, doesn't use up a try. A sign-in error on the start request asks you to sign in to Tado again, while a rate limit or block is only logged.

### Configuration

1. Settings → Devices & Services → Tado CE → Configure → **General Settings → Smart Automations**
2. Enable **Smart Comfort**
3. Set **Temperature History days** (1–30) under **Advanced Settings → Smart Comfort**
4. Optionally bind an **Outdoor Temperature Entity** under **Advanced Settings → External Data Sources**

**Heat and cold alerts for vulnerable occupants** live under Settings → Devices & Services → Tado CE → Configure → Advanced Settings, in their own Comfort & Safety section (you don't need Smart Comfort on to use them). For homes with elderly, infant, or unwell occupants, the option raises heat warnings one band earlier in the Heat Risk table below, since the same temperature carries more risk. Cold warnings are not moved up a band. Instead a cold alert is added when a room with the heating off drops into a health-risk range (high below 16°C, critical below 12°C). Without the option, a room with the heating off still raises a cold alert once it is 3°C or more below its target. Off by default.

### Usage Scenarios

#### Scenario 1: Detect Unusual Patterns

```yaml
automation:
  - alias: "Alert: Room Colder Than Usual"
    trigger:
      - platform: numeric_state
        entity_id: sensor.bedroom_historical_deviation
        below: -2.0
    action:
      - service: notify.mobile_app
        data:
          message: "Bedroom is more than 2°C colder than the same time over the last 7 days. Check for open windows"
```

#### Scenario 2: Automatic Preheat

```yaml
automation:
  - alias: "Smart Preheat Before Schedule"
    trigger:
      - platform: template
        value_template: >
          {{ now().timestamp() >= 
             (state_attr('sensor.bedroom_next_schedule_time', 'timestamp') - 
              (state_attr('sensor.bedroom_preheat_advisor', 'duration_minutes') | int(0) * 60)) }}
    action:
      - service: climate.set_temperature
        target:
          entity_id: climate.bedroom
        data:
          temperature: "{{ states('sensor.bedroom_next_schedule_temp') }}"
```

#### Scenario 3: Energy Optimization

```yaml
automation:
  - alias: "Reduce Heating When Warmer Than Usual"
    trigger:
      - platform: numeric_state
        entity_id: sensor.living_room_historical_deviation
        above: 1.0
    condition:
      - condition: state
        entity_id: climate.living_room
        state: "heat"
    action:
      - service: climate.set_temperature
        target:
          entity_id: climate.living_room
        data:
          temperature: >
            {{ state_attr('climate.living_room', 'temperature') - 0.5 }}
```

---

## Enhanced Mold Risk Assessment

**Requirement:** On for every room. Works without an outdoor temperature entity (it then uses the room's own temperature), but the wall-surface estimate needs one, see Configuration | **Always Enabled**

Estimates how cold the wall surface is and how likely mold is.

**Computed by:** Tado CE. Room temperature and humidity come from Tado (and outdoor temperature from a separate HA entity), and Tado CE works out the surface temperature, dew point, mold risk percentage, heat index and comfort level itself.

### Sensors

| Sensor | Friendly Name | Description |
|--------|--------------|-------------|
| `sensor.{zone}_mold_risk` | Mold Risk | Risk level (Low, Medium, High or Critical) from the margin between the wall surface and the dew point: under 3°C is Critical, under 5°C High, under 7°C Medium, otherwise Low |
| `sensor.{zone}_mold_risk_indicator` | Mold Risk Indicator | How damp the air at the coldest wall surface is, as surface relative humidity in %. Installs that predate the rename keep `sensor.{zone}_mold_risk_pct` |
| `sensor.{zone}_condensation_risk` | Condensation | Condensation risk (heating and AC rooms) |
| `sensor.{zone}_surface_temperature` | Surface Temp | Calculated surface temperature |
| `sensor.{zone}_dew_point` | Dew Point | Dew point temperature |
| `sensor.{zone}_absolute_humidity` | Absolute Humidity | Water vapour mass per air volume (g/m³) |
| `sensor.{zone}_comfort_level` | Comfort Level | One of Freezing, Cold, Cool, Comfortable, Warm, Hot or Sweltering, from the gap to the comfort target, with "Dry" or "Humid" added (for example `Comfortable Humid`) |

### Heat Index & Heat Risk

The Comfort Level sensor includes a "feels like" temperature when it's warm (26.7°C or more), using the US weather service's heat index formula, which factors in humidity. Risk levels appear in the sensor attributes and in comfort recommendations.

**Comfort Level extra attributes (when heat index is active):**

| Attribute | Description |
|-----------|-------------|
| `heat_index` | Calculated "feels like" temperature (°C) |
| `heat_risk_level` | NOAA risk level (see table below) |

**Heat Risk Levels:**

| Risk Level | Heat Index | Guidance |
|------------|-----------|----------|
| None | Below 27°C | No heat risk |
| Caution | 27°C to under 32°C | Fatigue possible with prolonged exposure |
| Extreme Caution | 32°C to under 39°C | Heat cramps and exhaustion possible |
| Danger | 39°C to under 51°C | Heat cramps/exhaustion likely, heatstroke possible |
| Extreme Danger | 51°C or more | Heatstroke highly likely |

When heat index is active, the Comfort Level sensor judges the room by the feels-like temperature rather than the thermometer reading.

### Window Type Settings

A lower U-value means the glass keeps the wall warmer, so there is less condensation. The Mold Risk column is only the starting point. The default Window Type is Double Pane.

| Window Type | U-Value (W/m²K) | Mold Risk |
|-------------|-----------------|-----------|
| Single Pane | 5.0 | High |
| Double Pane | 2.7 | Medium |
| Triple Pane | 1.0 | Low |
| Passive House | 0.8 | Very Low |

### Mold Risk Thresholds

The Mold Risk sensor sets its level from the margin between the temperature it uses (the wall-surface estimate, or the room temperature when there is no outdoor entity) and the dew point. The Mold Risk Indicator shows the surface relative humidity, and the sensor doesn't use it for the level.

| Risk Level | Margin over the dew point | Action |
|------------|-----------|--------|
| Low | 7°C or more | None, safe |
| Medium | 5°C to under 7°C | Monitor, increase ventilation |
| High | 3°C to under 5°C | Action needed, increase heating |
| Critical | Under 3°C | Urgent, mold growth likely |

### Configuration

1. Settings → Devices & Services → Tado CE → Configure → **Advanced Settings → Smart Comfort**
2. Set the default **Window Type** (applies to any zone that hasn't picked its own). It sits in the Advanced Settings → Smart Comfort section, which only appears while Smart Comfort is turned on under General Settings → Smart Automations. With Smart Comfort off the default keeps whatever it was last set to (Double Pane if you never changed it), and a per-zone Window Type still works
3. Set the **Outdoor Temperature Entity** (e.g., `weather.home`) under **Advanced Settings → External Data Sources**

**Per-Zone Window Type:** For per-zone overrides, enable **General Settings → Advanced → Per-Zone Configuration**, then open **Zone Configuration → (zone) → Comfort → Window Type**.

### Usage Scenarios

#### Scenario 1: Prevent Mold Growth

```yaml
automation:
  - alias: "Alert: High Mold Risk"
    trigger:
      - platform: numeric_state
        entity_id: sensor.bedroom_mold_risk_indicator
        above: 70
        for:
          minutes: 30
    action:
      - service: notify.mobile_app
        data:
          title: "High Mold Risk in Bedroom"
          message: >
            Mold risk: {{ states('sensor.bedroom_mold_risk_indicator') }}%
            Surface temp: {{ state_attr('sensor.bedroom_mold_risk', 'surface_temperature') }}°C
            Action: Increase heating or ventilate
```

#### Scenario 2: How Window Type Changes Surface Temperature

Each cell shows the wall surface temperature, with the surface relative humidity in brackets. The figures assume 50% relative humidity in the room. The surface temperature doesn't depend on humidity, but the surface relative humidity does.

| Scenario | Indoor | Outdoor | Single Pane | Double Pane | Triple Pane |
|----------|--------|---------|-------------|-------------|-------------|
| Winter | 20°C | 0°C | 12.3°C (82% RH) | 15.0°C (69% RH) | 17.8°C (57% RH) |
| Cold Day | 20°C | 5°C | 14.2°C (72% RH) | 16.2°C (63% RH) | 18.3°C (55% RH) |
| Mild Day | 20°C | 10°C | 16.2°C (64% RH) | 17.5°C (59% RH) | 18.9°C (54% RH) |

---

## Heating Cycle Detection

**Requirement:** Heating rooms that report how hard the heating is running | **Always Enabled**

Identifies complete heating cycles (heating ON → target reached → heating OFF) for accurate thermal analysis.

- Automatically detects complete heating cycles
- A cycle that runs longer than 6 hours is marked interrupted and left out of the analysis
- No configuration needed

A running cycle follows its room's current target. If you raise the target, the cycle keeps running toward the new one. If you lower it, the cycle aims at the lower target and ends at the first reading that reached it, unless you turned the room down by 1°C or more from where the cycle started, in which case the cycle is dropped. A target lowered to within 0.1°C of the cycle's starting temperature is ignored. A cycle's readings stop at the first reading that reached the target, so later readings don't stretch it. Turning a room off drops its running cycle, so it isn't counted, and when the room comes back on and is below its target, a fresh cycle starts. An air conditioning room that is off drops its cycle in the same way, as long as it still reports a room temperature.

**Monitor cycle health** via `sensor.{zone}_thermal_inertia` attributes:
- `cycle_count` and `completed_count` both show the number of completed cycles in the history window. Cycles that raised the room by under 0.5°C are counted but not used for the estimates

**Computed by:** Tado CE. Tado supplies the room temperature and heating power readings, and Tado CE identifies and stores the cycle boundaries (ON → target reached → OFF) itself.

---

## Enhanced Controls

**Available:** v1.0.0+ | **Requirement:** None | **Always Enabled**

Improved responsiveness and convenience features for climate control.

**Computed by:** Tado CE. Most of these actions send a change to Tado. Smart Boost lengths and saved room states are kept by Tado CE itself.

### Features

#### 1. Refresh After a Change

After a climate control action, Tado CE waits 15 seconds (1 to 60) after your last change and then refreshes the dashboard, so several quick changes cost one refresh. The setting is Refresh Delay After a Change, under Advanced Settings → Polling, Delays & Defaults. A refresh is 1 call to Tado for the whole home.

#### 2. Boost & Smart Boost

| Button | Friendly Name | Description |
|--------|--------------|-------------|
| `button.{zone}_boost` | Boost | Quick boost on heating rooms: 25°C (or the room's maximum if that is lower) for 30 min, like the Tado app's boost |
| `button.{zone}_smart_boost` | Smart Boost | Heating rooms only. Picks the boost length from how fast the room has heated before, between 15 and 180 minutes. It uses the heating rate from heating cycles, then Smart Comfort, then 1°C/h if neither has data, so it works without thermal data |

> Boost replicates the Tado app's boost feature. The built-in HA integration has no Boost button, only the `set_climate_timer` service.
> Smart Boost is only in Tado CE.

#### 3. Climate Timer Service

```yaml
# Timer mode: boost for specific duration
service: tado_ce.set_climate_timer
target:
  entity_id: climate.living_room
data:
  temperature: 22
  time_period: "01:00:00"

# Overlay mode: until next schedule change
service: tado_ce.set_climate_timer
target:
  entity_id: climate.living_room
data:
  temperature: 22
  overlay: next_time_block

# Overlay mode: indefinite
service: tado_ce.set_climate_timer
target:
  entity_id: climate.living_room
data:
  temperature: 22
  overlay: manual
```

> `time_period` is optional when `overlay` is specified, and if you give both, `time_period` is used. Supported: `next_time_block` (hold until the next schedule change) and `manual` (hold until you resume). Both Heating and AC zones.

#### 4. Enhanced Hot Water Timer

Control hot water with AUTO/HEAT/OFF modes. The Hot Water Timer Default (1–720 min, default 60, under Advanced Settings → Polling, Delays & Defaults) is used when you pick Heat with no timer, and a `time_period` in the service overrides it.

```yaml
service: tado_ce.set_water_heater_timer
target:
  entity_id: water_heater.hot_water
data:
  time_period: "01:00:00"
```

On a temperature-controlled tank (solar or cylinder systems, where you set a target rather than a plain on/off), switching to Heat comes back at the temperature you last set, say 52°C, rather than jumping to the tank's maximum. That target is kept even after the tank has been off overnight and across a Home Assistant restart. The temperature control also shows on the entity as soon as the tank reports that it can take a target temperature. On/off-only combi tanks don't take a target and are unaffected.

#### 5. Temperature Offset

Calibrate device temperature readings (range: -9.9°C to +10°C). If a valve reads 1°C warmer than a room thermometer, set -1.

```yaml
service: tado_ce.set_climate_temperature_offset
target:
  entity_id: climate.bedroom
data:
  offset: -0.5
```

The service takes a zone, a list of zones, or an area, device, floor or label like the other zone services, and writes the offset to each zone. Each TRV costs 1 write and 1 read-back, so the cost is zones × (2 × TRVs) Tado calls, counted against your daily limit, plus one zone refresh afterwards. An area of 8 zones with 2 TRVs each costs 8 × 4 = 32 calls plus the refresh. The zones are written at the same time, so the order isn't fixed. If one fails, the others keep the new offset and Home Assistant reports the first error. The Quota Reserve is checked for each zone, so a zone is refused with a quota error once the reserve runs out. `tado_ce.set_climate_away_configuration` works the same way, with one call per zone.

`tado_ce.get_climate_temperature_offset` shows the same target picker and answers for every zone it reaches, with the offset under the entity ID, for example `climate.living_room: {offset: 0.5}`. Read it in a script with `response_variable` (a Home Assistant script setting that keeps the answer).

Enable "Device Temperature Offsets" in Configure (General Settings, Tado Features) to add the `offset_celsius` attribute to heating climate entities, so you can see the offset on the card. It costs about 1 call per heating room a day for the full read, plus the drift refresh described under Smart Polling. AC rooms don't have it, and Tado CE doesn't read their offset.

#### 6. Climate Group Support

Target climate groups with Tado CE custom services. A group is treated as all the rooms in it. Home Assistant does this for any `group.*` entity, including groups made in the UI.

```yaml
# Define group
group:
  tado_group:
    name: Tado TVR
    entities:
      - climate.bedroom
      - climate.living_room

# Use with Tado CE services
service: tado_ce.set_climate_timer
data:
  entity_id: group.tado_group
  temperature: 22
  time_period: "01:30:00"

# Resume schedule for all heating and AC rooms in the group
service: tado_ce.resume_climate_schedule
data:
  entity_id: group.tado_group
```

Supported services: `set_climate_timer`, `set_climate_schedule_temperature`, `set_water_heater_timer`, `resume_climate_schedule`, `resume_water_heater_schedule`, `set_climate_active_timetable`, `set_climate_schedule_blocks`, `activate_climate_open_window`, `deactivate_climate_open_window`, `set_climate_open_window_mode`, `restore_climate_previous_state` and `restore_water_heater_previous_state`.

These services also take an area, a device, a floor or a label as the target, the same way Home Assistant's own services do:

```yaml
service: tado_ce.resume_climate_schedule
target:
  area_id: living_room
```

Only Tado CE zones of the type the service works on are used, so a climate entity from another integration in the same area is left alone, and `set_water_heater_timer` ignores the heating zones in the area. Entities you have hidden in Home Assistant are skipped when they are reached through an area, device, floor or label, and still used when you list them by `entity_id`. Members of a group are used even if they are hidden.

A target that is not a Tado CE zone of the right type, or a zone that is unavailable, disabled or still loading, is skipped with a line in the Home Assistant log, and the other zones in the call are still written. A call that reaches no zone at all writes nothing and logs the same line. `entity_id: all` reaches every loaded zone of that type in every home, and costs the per-room cost times the number of rooms it reaches. Members of a group that belong to another type (a light in a group of heaters) are left out.

The zones in one call are written at the same time, so the order is not defined, and the Quota Reserve is checked for each zone. If several zones fail, Home Assistant reports the first failure and the zones that worked keep their change.

##### Three kinds of Tado CE service

- **Zone services** work on one kind of zone and are named `<verb>_<kind of zone>_<thing>`: `climate` for heating and AC rooms, `water_heater` for hot water. Examples are `set_climate_timer`, `set_water_heater_timer`, `resume_climate_schedule` and `resume_water_heater_schedule`. They take a target, so everything above applies. Resume and restore each exist once for climate and once for hot water.
- **`turn_off_all_climate_zones`** takes no target. It turns off every heating and AC room of one home. There is no way to choose the home, so with more than one home set up it fails with an error that lists the homes. It costs one call per room plus one zone refresh, and the whole batch is refused if the reserve can't cover every room.
- **Home and device services** are `add_meter_reading`, `identify_device`, `get_flow_temperature_settings` and `refresh`. They work on the home or on a device, not on a zone, so they keep their plain names and have no zone target.

#### 7. Open Window Services

Three services for open window management, each serving a different purpose:

| Service | Purpose | When to Use |
|---------|---------|-------------|
| `tado_ce.activate_climate_open_window` | Confirm Tado's own detection | Use it when Tado's own detection (Tado's Auto-Assist) has already spotted an open window |
| `tado_ce.deactivate_climate_open_window` | Cancel Tado's *detected* open-window state | After `activate_climate_open_window`, or to clear an open window Tado detected itself. Does **not** clear `set_climate_open_window_mode` (see below) |
| `tado_ce.set_climate_open_window_mode` | Trigger from external sensors | Zigbee/Z-Wave contact sensors, no Tado detection needed. Clear it with `resume_climate_schedule` or `restore_climate_previous_state`, not `deactivate_climate_open_window` |

**Set Climate Open Window Mode** is the most useful for automations. On a heating room it drops the heating to 5°C (frost protection) until the timer ends. On an air conditioning room it turns the AC off, so there is no frost protection:

```yaml
# Basic: uses zone's Open Window Detection timeout, or 15 min default
service: tado_ce.set_climate_open_window_mode
target:
  entity_id: climate.bedroom

# Custom time period (hours:minutes:seconds, 1 minute to 1 hour, or 00:00:00 for no end)
service: tado_ce.set_climate_open_window_mode
target:
  entity_id: climate.bedroom
data:
  time_period: "00:30:00"

# Indefinite, stays until manually resumed
service: tado_ce.set_climate_open_window_mode
target:
  entity_id: climate.bedroom
data:
  time_period: "00:00:00"
```

Write `time_period` as text in quotes, the way the two timer services take it. A bare number such as `1800` or `90` is refused with an error, because it is easy to mistake for minutes. Use `"00:30:00"` for 30 minutes.

**Time period priority:** user-provided `time_period` > zone's `openWindowDetection.timeoutInSeconds` > 15 min default.

**Automation example (contact sensor triggers open window mode):**

```yaml
automation:
  - alias: "Open Window - Bedroom"
    trigger:
      - platform: state
        entity_id: binary_sensor.bedroom_window_contact
        to: "on"
    action:
      - service: tado_ce.set_climate_open_window_mode
        target:
          entity_id: climate.bedroom
        data:
          time_period: "00:00:00"  # indefinite until window closes

  - alias: "Close Window - Bedroom"
    trigger:
      - platform: state
        entity_id: binary_sensor.bedroom_window_contact
        to: "off"
    action:
      - service: tado_ce.resume_climate_schedule
        target:
          entity_id: climate.bedroom
```

`set_climate_open_window_mode` works by writing a frost-protection setting on top of the schedule, so you clear it the same way you clear any manual setting: `resume_climate_schedule` (back to the schedule) or `restore_climate_previous_state` (back to whatever the zone was doing before). Don't use `deactivate_climate_open_window` to end it. That service only cancels Tado's own detected open-window state (what `activate_climate_open_window` confirms), and it has nothing to act on after `set_climate_open_window_mode`.

#### 8. Restore Previous State

Puts a zone back to whatever it was doing before a change, or before the first of a run of changes. Works with heating, AC, and hot water.

State is saved automatically the moment an overlay action lands successfully (timers, temperature changes, open window mode, preheat, and `turn_off_all_climate_zones` for each heating and AC room). If Tado rejects the change or doesn't answer, nothing is saved, so a failed write doesn't leave a stale snapshot to replay later. If the zone already has a saved state, that one is kept, so a run of changes restores to the state before the first of them. If no state was ever saved for the zone, restore falls back to resuming the schedule. Saved state survives HA restarts and clears when the home as a whole goes from Away to Home, not when one person arrives.

```yaml
# Restore a single zone
service: tado_ce.restore_climate_previous_state
target:
  entity_id: climate.bedroom

# Restore multiple zones
service: tado_ce.restore_climate_previous_state
target:
  entity_id:
    - climate.bedroom
    - climate.living_room
```

**Pairs well with open window mode:**

```yaml
automation:
  - alias: "Close Window - Restore State"
    trigger:
      - platform: state
        entity_id: binary_sensor.bedroom_window_contact
        to: "off"
    action:
      - service: tado_ce.restore_climate_previous_state
        target:
          entity_id: climate.bedroom
```

> **Community Blueprint:** [@jeverley](https://github.com/jeverley) built a full [Window Mode Blueprint](https://raw.githubusercontent.com/jeverley/home-assistant-blueprints/refs/heads/main/blueprints/automation/tado_ce_window_mode_sensors.yaml) that handles multiple window/door sensors per zone with separate delays for nearby openings. [Import it directly](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fraw.githubusercontent.com%2Fjeverley%2Fhome-assistant-blueprints%2Frefs%2Fheads%2Fmain%2Fblueprints%2Fautomation%2Ftado_ce_window_mode_sensors.yaml) or use the examples above as a starting point for your own automation. The blueprint was written for the service names before 5.0.0-beta.2: it calls `set_open_window_mode` and `restore_previous_state` and passes `duration`, so from 5.0.0-beta.2 it fails with "action not found" until its author updates it. The examples above already use the new names.

#### 9. Submit Energy Meter Reading

Submit a gas or electricity meter reading to Tado's Energy IQ feature. Tado uses these readings to calculate consumption and report savings in the Tado app and via the cloud API.

```yaml
# Submit today's reading
service: tado_ce.add_meter_reading
data:
  reading: 12345

# Backdate a reading (ISO date)
service: tado_ce.add_meter_reading
data:
  reading: 12345
  date: "2026-01-17"
```

The `reading` is the meter value in your provider's billing units (m³ for gas, kWh for electricity); Tado stores it as a whole number and applies the unit configured in the Tado app. Send a whole number, because a decimal such as 12.7 is cut to 12 (not rounded) and the text "12.7" is refused. Omitting `date` records the reading against today. The service sends the reading once, and sends it again only if the connection failed before anything left Home Assistant. If Tado refuses the submission, the log says so and you can resubmit with a corrected date. If Tado does not answer, the service says it cannot tell whether the reading was saved, so check it in the Tado app before you submit it again.

**Automation example (monthly reading from a smart meter):**

```yaml
automation:
  - alias: "Tado - Submit Monthly Gas Reading"
    trigger:
      - platform: time
        at: "08:00:00"
    condition:
      - condition: template
        value_template: "{{ now().day == 1 }}"
    action:
      - service: tado_ce.add_meter_reading
        data:
          reading: "{{ states('sensor.gas_meter_total_m3') | int }}"
```

#### 10. Identify Device (Flash LED)

Flash the LED on a TRV, thermostat, or sensor so you can identify which physical device a serial number belongs to. Useful when a zone has multiple TRVs and you need to find the one that's offline or low on battery.

Each TRV and thermostat has its own **Identify** button on its zone card, so the easiest way is to just press it. The button flashes the LED locally over HomeKit when the bridge is connected (no cloud call) and falls back to the cloud otherwise. Multiple TRVs in a zone each get their own button, so there's no need to copy a serial anywhere.

The `identify_device` service flashes the same LED if you'd rather script it, and it works on TRVs and thermostats as well as the bridge:

```yaml
service: tado_ce.identify_device
data:
  device_serial: VA1234567890
```

The serial is the short serial visible on the back of the device (the `device_serial` attribute of `binary_sensor.{zone}_connection` shows only its first 6 characters). Unlike the button, the service never uses HomeKit. It always goes through the Tado cloud, costs no call against your daily limit, and is refused when only the last 3 calls are left with Quota Reserve on. If nothing happens after about 30 seconds (the cloud request timeout), the device is offline or the serial is wrong, so check the log for `identify_device failed`.

#### 11. Force a Refresh

Tado CE won't refresh presence data (home/away state and mobile-device locations) more often than a set interval, which protects your daily Tado call limit. The defaults are 5 minutes for presence and for mobile devices (1 to 60 minutes), and with HomeKit connected the wait is at least your Cloud Data Refresh setting. Zone data (temperature, target, mode) follows your polling interval. Weather isn't a value this service can force. The `tado_ce.refresh` service refreshes one of the three kinds of data once, now, for anyone who'd rather drive their own refresh cadence. `zone_states` is also the way to catch up a card that lags behind a change made outside Home Assistant (the Tado app, or the thermostat itself) while HomeKit's own reading is trusted over the cloud poll to save API calls.

| `data` | What it fetches | Calls |
|--------|-----------------|-------|
| `mobile_devices` | Where each phone is | 1 for the whole home |
| `home_state` | Whether the home as a whole is Home or Away | 1 for the whole home |
| `zone_states` | Temperature, target and mode of every room | 1 for the whole home, whatever the number of rooms |

```yaml
# Force a mobile-device presence fetch now
service: tado_ce.refresh
data:
  data: mobile_devices   # or: home_state, or: zone_states
```

**Automation example, pull presence every 30 seconds while someone's expected home.** Each trigger is 1 call, so every 30 seconds is 2,880 calls a day, far above a 100-call plan. On that plan with Quota Reserve on, the service is refused once 3 calls remain.

```yaml
automation:
  - alias: "Tado - Fast presence while arriving"
    trigger:
      - platform: time_pattern
        seconds: "/30"
    action:
      - service: tado_ce.refresh
        data:
          data: mobile_devices
```

The forced type is only fetched if its settings are on. `mobile_devices` needs both Mobile Device Tracking and Frequent Mobile Sync, and `home_state` needs Home Presence. If they are off, the call stops with an error that names the feature. `zone_states` has no such toggle, it's always available. If the forced fetch lands on a cycle that was already due a full sync, that data is fetched twice that cycle (once for the scheduled sync, once forced). A trigger every N minutes costs 1,440 divided by N calls a day, so work out the number against your plan before you pick the interval. It's a single-home service, and on a multi-home setup it fails with an error that lists the homes, because there is no way to choose one.

#### 12. Hub-level buttons

Two of these buttons live on the Tado CE Hub device (Settings → Devices & Services → Tado CE → the Hub entry) and act on the whole home. The third, Refresh Schedule, is per room.

| Button | What it does | When to press |
|--------|--------------|---------------|
| **Resume All Schedules** (`button.tado_ce_hub_resume_all_schedules`) | Clears the manual setting on every room in one press, returning all rooms to their Tado schedule. It costs one call for each room that isn't already on its schedule in recent zone data (a room with old data is sent too), plus one refresh. Each room's card shows Auto at once and goes back to what it was if Tado refuses the change for that room. Equivalent to calling `tado_ce.resume_climate_schedule` per heating or AC zone and `tado_ce.resume_water_heater_schedule` for hot water. | After a holiday-mode or wide automation override, when you want everything back on schedule at once. |
| **Refresh Zone Capabilities** (`button.tado_ce_hub_refresh_zone_capabilities`) | Costs one cloud call per AC or hot-water zone plus one per heating room. Re-fetches an AC or hot-water zone's supported modes and every heating room's Early Start setting from Tado's cloud. For AC and hot-water capabilities the integration does this for you automatically: it picks up an added or removed AC or hot-water zone, and it spots a controller re-pair or hardware swap by watching each zone's device serial and firmware version, refreshing the capabilities when either changes. The button is a manual override for the rare re-pair that keeps the same serial and firmware, so the change isn't visible to the integration. Early Start is read once and then kept, so the button is also the way to pick up an Early Start change made in the Tado app. Appears when the home has at least one heating, AC or hot-water zone. | After a re-pair or hardware swap that kept the same serial and firmware, when AC or hot-water capabilities look wrong in HA (e.g. the AC card showing only Off, or a temperature-capable tank showing as on/off only), or when an Early Start change made in the Tado app does not show on the switch. |
| **Refresh Schedule** (`button.lounge_refresh_schedule`, per heating and AC zone, substitute your own zone name) | Reads a single zone's schedule from Tado again and replaces what Tado CE has stored. Appears for every heating and AC zone, regardless of whether Schedule Calendar is enabled. Costs 2 to 8 cloud calls per zone: 2 for a one-day schedule (the same every day), 4 for three-day (Mon-Fri, Sat, Sun) and 8 for seven-day (each day separately). The quota reserve is checked for that whole cost before the button reads, so a press that would not fit is refused with the usual low-quota message, and a zone whose schedule type is not stored yet is checked as seven-day. If you changed the zone's schedule type in the Tado app since Tado CE last read it, the check uses the old type, so a press can spend up to 6 calls more than it was checked for. | After editing a schedule in the Tado app. A heating zone's schedule also fetches automatically once Schedule Calendar is enabled, or once that zone uses Smart Valve Control's Valve Target mode; an AC zone has no automatic fetch and relies on this button alone. Outside of those cases, only `set_climate_active_timetable` and `set_climate_schedule_blocks` re-fetch it, after a write, and nothing else does, so the calendar entity, the `scheduled_target_temperature` attribute and the target shown for a zone that is off can all keep showing an old schedule until you press this. |

These buttons are visible in the device page's Controls section. Their entity_ids stay the same after a reload, so a dashboard tile or automation that uses one keeps working.

#### 13. Child Lock and Early Start switches

Two TRV behaviour switches that show and change settings from the Tado app directly in HA.

**Child Lock**: per-device switch. Each TRV in a zone has its own switch, e.g. `switch.lounge_child_lock` (substitute your own zone name; the device serial identifies the TRV internally but doesn't appear in the entity_id). Locks the physical buttons on the device so accidental presses (typically by children) don't override the schedule. You can lock some TRVs in a zone and leave others unlocked, which is useful when one TRV is in a child's room but another is on a hallway. If Tado does not answer a change, the switch shows Unknown until the next refresh tells it what Tado holds. A change Tado refuses puts the switch back.

**Early Start**: per-zone switch, e.g. `switch.lounge_early_start` (substitute your own zone name). When enabled, Tado's controller starts heating the zone before the next schedule block's start time so the room reaches target temperature *at* the block boundary rather than starting from cold at that moment. Tado's controller manages the actual lead time based on the zone's heating profile. One switch per zone applies to every TRV in the zone (Early Start is a setting held by Tado, not by the valve). Tado CE reads each heating room's setting from Tado once and keeps it across restarts, so the switch shows the value Tado holds right after a restart, and shows unknown for a room it has not read yet. A change you make with the switch updates it at once; a change made in the Tado app shows here after you press **Refresh Zone Capabilities**, which reads Early Start again. The first sync that finds no stored Early Start setting costs one extra call for each heating room, and a newly added heating room costs one extra call.

Both surface as standard HA switches. Each toggle goes to Tado at once, and the Tado app shows it straight away. Tado CE checks the new state on its next refresh, so the switch may show the old value for a few seconds. If Tado refuses the change, the switch goes back.

**Early Start Active** is a read-only binary sensor for every heating room that has an Early Start switch, for example `binary_sensor.lounge_early_start_active`, or `binary_sensor.lounge_lounge_early_start_active` when the room's device sits in an area of the same name (from v5.0.0-beta.3). It is on while Tado reports that it is preheating the room and off otherwise, and its `end` attribute holds the time Tado gives for the end of the preheat. It shows what Tado reported at the last refresh, so it can lag a preheat by up to one refresh, and it is unavailable until the first refresh after a restart. Air conditioning and hot water rooms do not get one. It follows Tado's own preheat, so it is not the Preheat Now sensor, which is Tado CE's own advice on when to start heating.

#### 14. Event listeners for automation builders

Tado CE fires several HA events that automations can subscribe to. Tado CE sends these events itself, Tado doesn't push them. Some events can fire briefly by mistake, for example when Tado gives an incomplete answer, so if your automation changes a room in response to one, add the delay and check shown below.

| Event | Fires when | Defensive listener pattern |
|-------|-----------|---------------------------|
| `tado_ce_ready` | Fires once, after Tado CE first loads data and Home Assistant has finished starting, so your automation is already listening | Safe. No defence needed |
| `tado_ce_state_restoration_available` | A saved pre-overlay state becomes restorable (overlay timer expired or cleared) | Fires after the manual setting has been gone for two refreshes in a row, and only for a state saved from a change Tado confirmed, so a failed write never feeds this event. Still add the delay and check below if your automation writes back to Tado |
| `tado_ce_schedule_updated` | A zone's schedule re-fetched from Tado or stored after a schedule write you made, or a zone's cached schedule cleared after Tado reuses its zone ID for a different room or a room is removed | Safe on the re-fetch case. The reassignment case has no fetch behind it, and the payload's `zone_name` is blank, so use `zone_id` if your automation needs to identify the zone |

**Defensive listener pattern (recommended for `tado_ce_state_restoration_available` and any future edge-triggered event that writes back to Tado):**

The event payload carries `zone_id`, `zone_name`, `entity_type`, `captured_temperature`, `captured_hvac_mode`, and `source`. Use `zone_name` to derive the climate entity ID, and check `overlay_type` on that entity. If it still reads a value like `MANUAL`, a manual setting is in place and no restore is needed.

```yaml
automation:
  - alias: "Restore previous state - defensive"
    trigger:
      - platform: event
        event_type: tado_ce_state_restoration_available
    action:
      # Wait 30s before re-checking: gives the overlay-cleared signal
      # time to either hold steady or revert if it was transient
      - delay:
          seconds: 30
      # Confirm the overlay is gone (overlay_type reads the
      # text "None") before issuing the restore write. If overlay_type is
      # still set, the original overlay is in place and we skip.
      - condition: template
        value_template: >
          {% set zone = trigger.event.data.zone_name | slugify %}
          {{ state_attr('climate.' ~ zone, 'overlay_type') == 'None' }}
      - service: tado_ce.restore_climate_previous_state
        data:
          entity_id: "climate.{{ trigger.event.data.zone_name | slugify }}"
```

The 30s delay catches the case where Tado briefly answers with no manual setting during a quota reset or an incomplete answer, even though one is still active. The `overlay_type` re-check filters that out before any write reaches Tado. Without both, a listener can fire on the blip and revert the room's real state.

#### 15. Turn Off All Rooms (v4.0.1+)

Mirrors the Tado app's "Turn OFF all rooms" button. Calls `tado_ce.turn_off_all_climate_zones` with no parameters; every climate zone in the home (heating + AC) is set to Off in one service call, and each room's card shows Off at once, going back to what it was if Tado refuses the change for that room. If Tado does not answer for a room, the service still turns off the others, then reports that it cannot tell what that room holds, and the next refresh shows it. Hot water isn't turned off, because Tado's own button targets climate zones only. Use the water heater entity for hot water.

Rooms stay off and ignore their schedule until you resume each one. To restart all zones at once, use the **Resume All Schedules** hub button; for a single zone, call `tado_ce.resume_climate_schedule`, or press the Resume Schedule button of an air conditioning room.

```yaml
service: tado_ce.turn_off_all_climate_zones
```

Designed for "outside temperature above X, turn off everything" automations where the next schedule block would otherwise override the off state. Example:

```yaml
automation:
  - alias: "Turn off heating when warm outside"
    trigger:
      - platform: numeric_state
        entity_id: sensor.tado_ce_hub_outside_temp
        above: 15
        for:
          minutes: 30
    action:
      - service: tado_ce.turn_off_all_climate_zones
```

**Quota cost**: one cloud call per climate zone (heating + AC), plus one refresh afterwards. For a 4-zone heating-only home, that's 5 calls. For an 8-zone mixed home, it's 9. The Quota Reserve still protects the last 3 calls. If quota is too low for every room when you call this service, the entire batch is refused before any zone is touched, and Home Assistant shows an API quota critically low error. The offset services work differently, because they check each zone on its own.

**Multi-home installs**: there is no way to choose the home for this service, so with more than one home set up it fails with an error that lists the homes.

#### 16. Schedule Temperature (automation-friendly overrides, v4.1.0+)

Set a zone's target from an automation without Valve Target mode treating it as a manual change. Valve Target normally steps back when you change the target by hand, and a normal `climate.set_temperature` looks identical to you grabbing the slider. `set_climate_schedule_temperature` writes the same target but marks it as coming from an automation, so Valve Target keeps compensating towards the new target. With `overlay: next_time_block`, Tado goes back to your schedule at the next schedule change, and with `overlay: manual` the target holds until you resume. On a zone without Smart Valve Control it behaves as a plain write.

```yaml
service: tado_ce.set_climate_schedule_temperature
target:
  entity_id: climate.living_room
data:
  temperature: 21
  overlay: next_time_block   # or "manual" to hold until you resume the schedule
  force_override: false      # default, see below
```

The service always writes the temperature, and it gives no error either way. `force_override` (off by default) only decides what Valve Target does after it has stepped back because you changed the target by hand. With it off, Valve Target stays stepped back. With it on, it takes the new target on, which suits a holiday schedule that must win. The main use case (a holiday or one-off day automation) and a full example are in the [Smart Valve Control section](#smart-valve-control) under "Holiday or One-Off Day Automations".

#### 17. AC swing — separate vertical and horizontal axes (v4.0.1+)

AC zones expose a `Swing (vertical)` and a `Swing (horizontal)` dropdown, each showing the swing positions your AC unit supports, as Tado reports them. Pick a fixed louver position on either axis to stop oscillation there, useful in bedrooms where a constantly moving louver is disruptive. Simple `On / Off` units keep a two-value dropdown; units that report fine-grained positions (`UP`, `MID_DOWN`, `LEFT`, `MID_RIGHT`) expose them directly, shown in your Home Assistant language.

Each axis is controlled separately: use `climate.set_swing_mode` for the vertical axis and `climate.set_swing_horizontal_mode` for the horizontal axis. The old combined values (`vertical`, `horizontal`, `both`) no longer work.

#### 18. Read the Flow Temperature Setting (OpenTherm, v4.6.0+)

For a home whose boiler connects through OpenTherm (a boiler communication standard), Tado stores a maximum flow temperature setting in its cloud, and the Tado app reads and changes it there. `tado_ce.get_flow_temperature_settings` asks for that setting once each time you run it and returns what Tado answers. It changes nothing, uses one API call, and there is no entity and no polling behind it.

Run it from **Developer Tools → Actions** (YAML mode), or from a script that keeps the answer with `response_variable`:

```yaml
action: tado_ce.get_flow_temperature_settings
response_variable: flow
```

The response has a `status`, a `message` and the `settings` as Tado sent them. Every serial number in `settings` is cut to its first six characters, so you can share the output safely. The action does not take a target, so it works when one Tado home is set up. With two or more homes it stops with an error that lists their ids, because it has no way to pick one.

| `status` | Meaning |
|----------|---------|
| `ok` | Tado returned a flow temperature setting, shown in `settings` |
| `not_applicable` | Tado has no such setting for this home, which is normal without OpenTherm |
| `access_denied` | Tado refused the request for this home (HTTP 403, so your account may not be allowed to read this setting); nothing was changed |
| `unexpected_response` | Tado answered with something Tado CE doesn't recognise, shown as Tado sent it, with serial numbers shortened |
| `failed` | The request didn't get through, the Home Assistant log has the reason |

This action only reads the setting Tado keeps in its cloud. To change the flow temperature, use the Max Flow Temperature number described under Bridge API Integration.

---

## Bridge API Integration

**Requirement:** A Tado Internet Bridge whose serial starts with `IB`, with its serial and auth code | **Opt-in Configuration**

Direct communication with your Tado Internet Bridge for boiler flow temperature monitoring and control. A bridge problem never stops your normal Tado data.

### Overview

The serial number and auth code printed on the back of your Internet Bridge let Tado CE talk to the bridge directly. This is separate from your Tado account sign-in, which your rooms still use.

**Computed by:** Both. Boiler output temperature, wiring state and max output temperature are raw values from the bridge. Tado CE works out the bridge connectivity status (binary sensor) itself, by counting failed polls, and shows it as unavailable after 3 failed bridge polls in a row.

### Entities

| Entity | Friendly Name | Type | Description |
|--------|--------------|------|-------------|
| `binary_sensor.tado_ce_hub_bridge` | Bridge Connected | Binary Sensor | Whether the Internet Bridge is online (on / off), from the bridge's own reported status. Shows unavailable after 3 consecutive failed bridge polls |
| `sensor.tado_ce_hub_boiler_wiring_state` | Boiler Wiring State | Sensor | State of the boiler wiring installation (Ready, Installed, Not Installed, Installing or Failed), not the bridge's own status |
| `sensor.tado_ce_hub_boiler_output_temperature` | Boiler Output Temperature | Sensor | Real-time boiler output temperature (°C) |
| `number.tado_ce_hub_max_flow_temperature` | Max Flow Temperature | Number | Control max flow temperature (30–80°C, 0.5°C step). Created when your bridge reports a maximum output temperature. Some bridges report it only on a separate bridge endpoint, and Tado CE reads it there too. If you don't see this number, your bridge doesn't report it. The Boiler Max Output Temperature sensor shows the same value |

### Bridge Connected Sensor

The Bridge Connected binary sensor shows whether your Internet Bridge is online, read from the bridge's own status in Tado's response. Its on/off state tracks the bridge: switch the bridge off and the sensor goes off. Availability is separate. If the bridge can't be reached (a network drop, or Tado rejecting the call), the sensor shows unavailable rather than a stale reading, and it tolerates brief hiccups: it only goes unavailable after 3 consecutive failed bridge polls, so a single timeout won't flip it, and one successful poll brings it back. The `consecutive_failures`, `last_successful_poll` and `last_error` attributes show what's happening when it does.

**Attributes:**

| Attribute | Description |
|-----------|-------------|
| `response_time_ms` | Last response time, in milliseconds |
| `consecutive_failures` | Consecutive failure count |
| `last_successful_poll` | Timestamp of the last successful bridge poll |
| `last_error` | The last error the bridge poll returned |

### Wiring State Attributes

The Boiler Wiring State sensor itself only carries the extra attributes `source_path` and `value_type`. These values from the Bridge API response are separate diagnostic sensors, most of them disabled by default:

| Value | Description |
|-------|-------------|
| `bridge_connected` | Whether the bridge is online |
| `hot_water_zone_present` | Whether hot water zone is detected |
| `device_type` | Device wired to boiler (e.g. RU02, the wall thermostat) |
| `device_serial` | Serial number of the wired device |
| `therm_interface_type` | Connection type (OPENTHERM, eBUS, relay), worked out from which boiler fields the bridge reports |
| `device_connected` | Whether the wired device is connected |

### Configuration

1. Go to **Settings → Devices & Services → Tado CE → Configure → General Settings → Hardware Connections**
2. Enable the **Internet Bridge** toggle
3. Enter your **Bridge Serial Number** (starts with `IB`, printed on the back of your Internet Bridge)
4. Enter your **Bridge Auth Code** (the 4-digit code, also printed on the back)
5. Save. The credentials are checked against the Bridge API when you first enable the toggle. If you change them later in Advanced Settings (Internet Bridge section), a changed pair is checked again and an error is shown if it doesn't work.

Serials starting `IB` work. Older bridges with a `GW` serial aren't supported by the Bridge API. Turning off the Internet Bridge toggle removes the bridge entities, and any device left empty, on the next reload.

### How It Works

- Bridge data is read every 60 seconds by its own background task, separate from the cloud poll, and these calls aren't counted in Tado CE's API call count
- A bridge error never affects your normal Tado data and never asks you to sign in again
- Boiler Output Temperature is the bridge's own live reading
- Changing Max Flow Temperature sends one change to the bridge
- When the bridge doesn't list a maximum output temperature but does report an output temperature, Tado CE reads the maximum separately, once per bridge poll

### Bridge API vs Cloud API Boiler Sensors

| Sensor | Source | Requires |
|--------|--------|----------|
| Boiler Flow Temp | Tado's own flow temperature reading for your home, or a boiler temperature sensor you pick from another integration (for a home without a bridge) | Tado reporting a flow temperature for your home (whatever the boiler connection), or Advanced Settings → External Data Sources → Boiler Flow Temperature Entity |
| Boiler Output Temperature | The bridge's own reading of the boiler's output | Bridge credentials |
| Boiler Max Output Temperature | The maximum output temperature set on the boiler, read from the bridge | Bridge credentials |

You can use all three. Flow Temp is what Tado reports, and Output Temperature is what the bridge reads from the boiler. They come from different data sources.

### Heating Circuit Control

A room set to **No heating circuit** never starts the boiler on its own. Its radiator valves still open while the boiler runs for another room, so the room stays warm on spare heat. Pair that with an automation (by schedule, occupancy, or anything else) and a room can coast on that spare heat through the day, and only start its own boiler run when you decide it should.

That works whatever your setup, single boiler circuit or several. If you do have more than one circuit, the same per-zone select also moves a zone from one circuit to another in Tado's settings, which is one call. Tado CE can't see whether the boiler then behaves differently.

**Turning it on.** It's off by default. Enable **Heating Circuit Control** under Settings → Devices & Services → Tado CE → Configure → General Settings → Tado Features. Once Tado reports at least one boiler circuit for your home, each heating zone gets a `select.<zone>_heating_circuit` entity. Single-circuit homes get it too, so the "No heating circuit" option is available there as well. With no circuits reported there is no select.

**Cost.** The circuit list and each zone's current circuit are fetched only when you enable the option. Each refresh of zone and device details then costs 1 call for the circuit list plus 1 per heating room, so this one does grow with the number of heating rooms. That refresh runs about hourly (every 4 hours on the 100-call plan), not every poll, and there is no extra background polling. Changing a zone's circuit is one API call.

**Two things to know**
- The selection shows a change made in the Tado app after the next refresh of zone and device details (about hourly), not instantly. Changes you make from the select apply immediately.
- The option labels use the serial of the device that drives each circuit. If you re-pair that device, Tado gives it a new serial, so an automation that stored the old serial needs updating.

### Usage Scenarios

#### Scenario 1: Monitor Boiler Output Temperature

```yaml
type: entities
entities:
  - entity: sensor.tado_ce_hub_boiler_output_temperature
    name: "Boiler Output Temp"
  - entity: sensor.tado_ce_hub_boiler_wiring_state
    name: "Bridge Status"
  - entity: number.tado_ce_hub_max_flow_temperature
    name: "Max Flow Temp"
```

#### Scenario 2: Weather-Compensated Flow Temperature

Lower the boiler's water temperature when it is mild outside. The values 45 and 65 are examples, so check them with your installer, and nothing fires between 2°C and 12°C. `sensor.tado_ce_hub_outside_temp` is the Outside Temp sensor from Tado's weather data, so it needs Weather Data on. These automations write the same Max Flow Temperature setting as [Weather Compensation](#weather-compensation), so don't run both. Weather Compensation sends its own value again once the target moves by more than the hysteresis and 10 minutes have passed, which overwrites a value you set.

```yaml
automation:
  - alias: "Lower Flow Temp When Mild"
    trigger:
      - platform: numeric_state
        entity_id: sensor.tado_ce_hub_outside_temp
        above: 12
        for:
          hours: 2
    action:
      - service: number.set_value
        target:
          entity_id: number.tado_ce_hub_max_flow_temperature
        data:
          value: 45

  - alias: "Raise Flow Temp When Cold"
    trigger:
      - platform: numeric_state
        entity_id: sensor.tado_ce_hub_outside_temp
        below: 2
        for:
          hours: 1
    action:
      - service: number.set_value
        target:
          entity_id: number.tado_ce_hub_max_flow_temperature
        data:
          value: 65
```

---

## HomeKit Local Control

**Available:** v4.0.0+ | **Requirement:** An Internet Bridge whose serial starts with `IB` | **Opt-in Configuration**

Pair your Tado bridge via HomeKit to control heating zones directly on your local network. Smart AC Control units stay on the cloud API, since they pair with HomeKit separately from the bridge. Temperature updates arrive in real time instead of waiting for the next cloud poll (humidity still comes from the cloud, see "HomeKit humidity" below), and the local command itself doesn't count against your API quota (each change is followed by one cloud refresh to confirm it, see [Write Path](#write-path-climate-entities-and-valve-target)).

**Computed by:** Tado CE. It manages the HomeKit pairing, decides for each reading whether to use HomeKit or the cloud (HomeKit first, cloud as the fallback), tracks write attempts, successes and latency, and counts the API calls saved. The raw temperature comes from the HomeKit accessory or from Tado's cloud.

### What You Get

| Benefit | Description |
|---------|-------------|
| Faster controls | Temperature and mode changes go through your LAN (about 1 second once sent; a temperature change first waits out the Temperature Slider Delay, 3 seconds by default, under Advanced Settings → Polling, Delays & Defaults) instead of the cloud |
| Real-time temperature | Temperature pushes instantly via HomeKit events; humidity comes from the cloud unless it is missing |
| Fewer API calls | Scheduled cloud refreshes come no closer together than your Cloud Data Refresh setting (30 minutes by default) when HomeKit is connected, and the integration tracks the savings |
| Automatic fallback | If HomeKit becomes unavailable, the integration switches to cloud without interruption |
| Automatic reconnect | If the bridge drops, or is off when Home Assistant starts, Tado CE keeps retrying and switches back to local control when the bridge returns. You don't need to restart anything |

### How mode and temperature are sourced

Tado CE talks to your Tado two ways at once, and each reading follows the side that's right for it:

- **Room temperature follows HomeKit**: instant, the moment the TRV reports a change. The per-zone **Reading source (HomeKit or cloud)** setting (Configure → Zone Configuration → Temperature) lets you override this per zone. Automatic prefers the fast HomeKit reading and falls back to the cloud, HomeKit behaves the same way, and Cloud always shows Tado's. An external temperature sensor, if you've set one, still takes precedence on the climate card, and the zone's temperature and humidity sensors follow it too when Show External Readings in Zone Sensors is turned on. This only governs what the dashboard shows. [Smart Valve Control](#smart-valve-control) always uses its own reading.
- **HVAC mode follows the cloud**: the only side that knows you're following a schedule. A mode change you make in the Apple Home or Tado app shows up in Home Assistant on the next cloud poll (up to your polling interval). The one exception is switching a room off in the Tado app: for a room heated only by VA02 radiator valves or an RU02 wall thermostat, HomeKit shows that straight away, while switching it back on still waits for the next poll. The cloud-first rule is deliberate, not a shortfall: Home Assistant's built-in HomeKit Controller integration has no concept of a schedule at all (its "auto" is just heat/cool switching), and the built-in Tado integration has no fast local temperature. Tado CE gives you the fast temperature and still reflects an app-side mode change on the next poll.

### Where a write goes

A temperature or mode change on a heating zone goes over HomeKit when five checks pass: the bridge is connected, the room has a HomeKit target setting, the room's recent HomeKit writes have been healthy, the room was on (turning off skips this check) and the room's Override duration is Until you resume schedule (Manual) with Send changes via not set to Tado cloud. Otherwise it goes through the Tado cloud and costs one API call. When Tado's cloud is down, a heating change in a room with a working HomeKit link goes over HomeKit and is held until Tado is back, whatever the Override duration or Send changes via setting, except a zone set to Timer, which is refused while Tado's cloud is not answering (see Writes while Tado's cloud is down).

![Where a write from Home Assistant goes, for a heating zone. It goes over HomeKit, with no API call for the write itself, when five checks pass in this order: the bridge is connected, the room has a HomeKit target setting, the room's recent HomeKit writes are healthy (they fail the check after 3 failures in a row), the room was on (turning off skips this check), and Override duration is Manual and the change is not sent via the Tado cloud. If a check fails, the write goes to the Tado cloud as 1 API call. Between checks 3 and 4, a heating write made while Tado's cloud is not answering (an outage, rate limit, block or sign-in problem) is held over HomeKit instead: the room gets it now and Tado gets it when it answers again, with 3 tries 10 minutes apart and a drop after 24 hours. A HomeKit write that Tado has not confirmed after about 90 seconds is checked and, if needed, sent once through the cloud. Resume schedule, and timers while Tado answers, go to the cloud.](docs/images/tado-ce-where-writes-go.png)

The picture shows the usual route while Tado's cloud is answering. A heating zone takes a different route while it isn't, see [Writes while Tado's cloud is down](#writes-while-tados-cloud-is-down).

### Writes while Tado's cloud is down

When Tado's cloud isn't answering, a temperature, heat or off change on a heating zone is no longer refused. If the room has a working HomeKit link, Tado CE sends the change to the room over HomeKit and holds on to it until Tado is back. "Not answering" means any state other than OK in the `cloud_health` attribute of the API Usage sensor: an outage, a rate limit, a block or a sign-in problem. It applies whatever the zone's Send changes via setting says.

**What you see**
- The card shows the new setting. The Overlay sensor, the Target sensor and the room's Comfort Level sensor read a held switch-on as on, even while Tado still reports the room as off. After a restart or an outage a switch-on that is still waiting to reach Tado stays on the card and the Target sensor on every heating room with a working HomeKit link, including rooms with a wireless sensor or a Reading source set to Cloud.
- The climate entity has `write_held_locally: true` and `write_held_since` (the time the change was held) until the change is settled. Neither attribute is there otherwise.
- The change is saved, so it survives a Home Assistant restart. After a restart it is checked again once Tado is back. The save is written about 10 seconds after the change and a normal shutdown writes it straight away, so only a power cut or crash inside those 10 seconds loses it. Three cases drop it. A change that has been held for more than 24 hours is dropped when it is loaded, a saved change that cannot be read is dropped too, and so is one on a Home Assistant that starts during the outage with a clock set to a time before the change was held.

**When Tado answers again**, Tado CE looks at the room before it writes anything:
- If Tado already shows the held setting with the same ending, nothing more is sent.
- If someone changed the room in the Tado app, on the thermostat or in Apple Home after the held change, it is dropped and the newer change stands. One case is sent instead: a held switch-on while Tado still shows the room off but the thermostat reads the switch-on, because the bridge may not have told Tado yet. A switch-off made in the Tado app just before the thermostat updates can look the same, so it could be overwritten in that narrow case. A Heat tap after Tado answers, while a switch-on is still waiting, sends the target the room holds and keeps a newer target set in the Tado app or on the valve. A change is also dropped when the thermostat reads a different power or temperature than the held change, and when Tado shows the schedule but the thermostat can't be read, because Tado CE writes nothing on an unknown.
- Otherwise a change on the "Until next automatic change" ending is sent to Tado with that ending, or the schedule is resumed if the next schedule change has already passed. A change on the Manual ending needs nothing sent, because the room already holds it.
- If Tado doesn't take the change, it is tried again after 10 minutes, up to 3 tries in all, and then dropped. A refusal for the request limit, a block or a sign-in problem isn't counted as a try: the change is kept and tried again when Tado answers, no sooner than 10 minutes after the last try, until it is 24 hours old. A send held back because your remaining calls are down to the Quota Reserve keeps the change for a later try.
- Rooms that recover together are sent one after another, so they can't spend into the reserve of calls.

**Cost:** 1 call to refresh the rooms (one call for the whole home), 1 call per held room for each try, and 1 more refresh after each change that is applied. If Tado sends no zone update within 2 minutes of coming back, Tado CE asks for the zones again and then waits 10 minutes before the next round, for up to 3 rounds. After that it stops asking and judges the change at the next zone update. While Tado is unreachable (not for a rate limit or a block), Tado CE also asks for the zones again after 10 minutes, 30 minutes and an hour, then every 30 minutes, so it notices when Tado is back without waiting for the next poll.

**What ends a held change early:** pressing Auto or Resume Schedule on the room, Resume All Schedules, or any newer change you make to the room, whether or not Tado accepts it, including an Auto that Tado CE skips (see Action Guard) because the room already follows its schedule. Pressing Auto still needs Tado to be reachable to reach the room. A held change that is still undecided after 24 hours is dropped.

**Limits**
- Heating zones only. AC and hot water change as before, and fail while Tado is unreachable.
- A timer with a set duration is refused while Tado's cloud is not answering, and so is every change on a zone whose Override behaviour is Timer, because HomeKit can't carry an end time.
- There is no timer that ends a held change by itself. The room stays at the held setting until Tado is back, even past the end of a schedule block, and then the schedule is resumed if that block has changed.
- The first change after the internet drops without warning still fails and the card goes back, because Tado CE only learns Tado is unreachable from a failed call. The next change is held.
- If the bridge didn't confirm a change (the request timed out), the change is still held and shown as held. If the thermostat did not take it, it is dropped when Tado is back and is not sent again.
- The daily quota pause is not an outage. With the quota down to the reserve, changes go the way they did before.
- A room with no working HomeKit link (the bridge is not connected, the zone has no HomeKit accessory, or HomeKit writes to it are paused after repeated failures) can't hold the change, so the change fails as before.

### Known Limitations

| Limitation | Detail |
|------------|--------|
| HomeKit humidity (fallback only) | Humidity defaults to cloud data (0.1% precision, updates every poll cycle). HomeKit humidity is only used when the cloud has no humidity value, and it provides 1% resolution with infrequent updates due to bridge firmware behaviour. Temperature uses HomeKit first (accurate, real-time). This also applies when a zone's main device has been offline for hours and Tado's cloud humidity has stopped updating. |
| A dead sensor's last reading is hidden after four hours | When the device that supplies a zone's room temperature and humidity has been offline for four hours or more, Tado CE hides Tado's last reading instead of showing it as live, and uses the valve's HomeKit reading if there is one (a zone whose Reading source (HomeKit or cloud) is set to Cloud shows no temperature on its climate card or its temperature sensor instead). Tado CE finds out a device has gone offline when it next refreshes the device list, which is every hour (every 4 hours on the free 100-call plan) at the earliest, and later if the quota is nearly spent. It keeps applying the four-hour rule while polling is paused, and it trusts a returning device again as soon as Tado sends a reading stamped more than two hours after the device went offline. If you remove the dead device in the Tado app while Tado still holds its last reading, that reading shows as live again. |
| Cloud-only data | See What Stays Cloud-Only below. HomeKit provides the room temperature and target temperature locally on heating zones, plus an off switched in the Tado app for rooms heated only by radiator valves of the VA02 type or an RU02 wall thermostat. |
| Smart AC Control | Smart AC Control units have their own HomeKit pairing code, separate from the Internet Bridge. Tado CE doesn't pair with them, so they always use the cloud, whether or not the bridge is paired locally. Thanks to @MacrosorcH (Discussion #271) for the correction. |
| A TRV that goes quiet can hold a stale reading briefly | The bridge answers HomeKit on each TRV's behalf. If a TRV loses radio contact but the bridge keeps returning its last reading as if current, the room temperature can sit on that stale value for up to 5 minutes, because Tado CE only uses a HomeKit reading while it is under 5 minutes old, before it falls back to cloud. A genuine bridge disconnect falls back to cloud right away; this only applies to the bridge staying connected while one TRV stops reporting. HomeKit exposes no per-TRV "last heard from" signal for us to catch it sooner. |
| Wireless Temp Sensors | Standalone temperature sensors (ST01) don't appear as HomeKit accessories, so their data always comes from the cloud. |
| Single pairing | The bridge can only be paired with one HomeKit controller at a time. |
| External sensors don't control TRV valve | Per-zone external sensors change the displayed room temperature, but the TRV still uses its own sensor to control the valve. Enable **Smart Valve Control** (Offset Sync or Valve Target) in zone settings to automatically compensate, see [Smart Valve Control](#smart-valve-control). |
| No TRV LED feedback on local writes | When a temperature change goes through HomeKit, the TRV updates silently. There's no LED flash showing the new target the way there is when you change it in the Tado app, because HomeKit has no way to make the valve flash on a change. If you want a flash to confirm you're at the right device, press its Identify button or call `tado_ce.identify_device` after the write. See the workaround note below. |

### General Limitations

| Limitation | Detail |
|------------|--------|
| No GPS tracking | Device trackers only show home/not_home status from Tado's geofencing, with no GPS coordinates. |
| Token expiry | If your Tado token expires, HA will prompt you to re-authenticate. |
| Schedule changes | Tado CE shows schedules in the calendar entity and can change one day of a heating room's active timetable with `tado_ce.set_climate_schedule_blocks`. Creating or renaming timetables, and changing air conditioning or hot water schedules, is done in the Tado app. |
| Removing the integration | Deleting the last Tado CE entry of a home deletes what it saved for that home, including zone settings, Smart Comfort history, heating cycles, schedules, the HomeKit pairing and the `.json.migrated` files an old upgrade left behind. Old 3.x `.json` files that were never converted and the empty `tado_ce` folder in `.storage` stay. Reconfigure to another home deletes the old home's saved data the same way, once the reload has finished, unless another entry still uses that home. Adding the same home again starts empty, and a HomeKit bridge has to be paired again. Restarting, reloading and upgrading delete nothing, except that the saved write timing counts go at every start while Share write timing is off. |
| No historical data fetch | Tado CE doesn't pull historical data from Tado's servers, because that would use too many API calls. Use HA's built-in recorder for history. |

### Setup

1. Go to **Settings → Devices & Services → Tado CE → Configure → General Settings → Hardware Connections**
2. Enable **Local Control (HomeKit)**
3. Follow the pairing flow. You'll need the 8-digit HomeKit setup code from your bridge, in the format `123-45-678` (this is the setup code, not the 4-digit Bridge Auth Code you entered for the Internet Bridge). The code is checked before pairing, so a wrong format is caught straight away rather than failing mid-handshake.
4. Once paired, the integration connects automatically on every HA restart

> **Note:** Your bridge can only be paired with one HomeKit controller at a time. If you're using Apple Home, you'll need to unpair it first. You can re-expose climate entities to Apple Home via the HA HomeKit Bridge integration.

**If you factory-reset your bridge:** a reset issues a new HomeKit identity, so the stored pairing no longer matches. Tado CE detects this, stops retrying, and raises a Home Assistant Repairs notification telling you to re-pair. Go to **Settings → Devices & Services → Tado CE → Configure → Advanced Settings → HomeKit** and tick **Pair again**, which reopens the setup code prompt directly. Local control comes back on its own once the new code is accepted. (If a pairing attempt was interrupted and left HomeKit switched on but not connected, the same **Pair again** option gets you back to the code prompt without disabling and re-enabling.)

### Settings

| Setting | Location | Default | Description |
|---------|----------|---------|-------------|
| HomeKit Local Control | General Settings → Hardware Connections | Off | Enable/disable HomeKit pairing |
| Cloud Data Refresh | Advanced Settings → HomeKit | 30 min | The minimum time between scheduled cloud polls (humidity, heating power, overlays) while HomeKit is connected. Tado CE waits longer when the quota calls for it, and by default waits 120 minutes at night (30 minutes, or this setting if that is longer, when a room uses Smart Valve Control in Valve Target mode with its external sensor in place). Fetches set off by an action, such as the check after a HomeKit write, happen sooner. Temperature uses HomeKit locally. Zones with no HomeKit link, such as Smart AC Control units, and heating zones whose TRV could not be matched to a HomeKit accessory get all their data from the cloud on the same schedule, night included, so lower the setting for faster daytime updates if you rely on them. Each refresh of zone data costs one API call for the whole home. **Note:** If you set a custom polling interval in Polling, Delays & Defaults, all data refreshes at your custom rate instead during the hours it covers; this setting applies the rest of the time. |
| Unpair | Advanced Settings → HomeKit | — | Remove the HomeKit pairing without removing the integration |

### Entities

| Entity | Type | Description |
|--------|------|-------------|
| HomeKit | `binary_sensor` | Shows whether the HomeKit connection is active. Attributes include uptime, reconnect count, mapped/unmapped zones, and current write performance metrics. |
| HomeKit Reads Saved | `sensor` (disabled by default) | How many cloud read calls HomeKit local control has saved you since the last API quota reset. |
| HomeKit Writes Saved | `sensor` (disabled by default) | How many cloud write calls HomeKit local control has saved you since the last API quota reset. |

Reads Saved and Writes Saved are diagnostic sensors disabled by default. Enable them under **Settings → Devices → Tado CE Hub → "X entities not shown"** if you want history charts of HomeKit's API savings. The counters survive HA restarts and reset when your Tado API quota resets, which is about 24 hours after the last detected reset (the API Reset sensor shows it).

The HomeKit sensor's own attributes are connection state plus current-session write performance metrics:

**Connection state:**

| Attribute | Description |
|-----------|-------------|
| `last_connected` | When the bridge last connected (or `null` if never) |
| `last_disconnected` | When the bridge last disconnected (or `"Never"` if it hasn't since HA started) |
| `reconnect_count` | How many times the bridge has reconnected since the integration loaded |
| `uptime` | Time elapsed since the current connection established |
| `status` | `connected`, `disconnected`, or `not_configured` |
| `mapped_zones` | Climate zones (heating and AC) matched to a HomeKit accessory. A matched zone can still send a write through the cloud, see [Write Path](#write-path-climate-entities-and-valve-target) |
| `unmapped_zones` | Climate zones with no matching HomeKit accessory, which use the cloud (Smart AC Control zones are counted here) |

**Write performance metrics:**

| Attribute | Description |
|-----------|-------------|
| `write_attempts` | HomeKit write attempts since the last restart, API quota reset or HomeKit reconnect |
| `write_successes` | Successful HomeKit writes |
| `write_fallbacks` | Writes that failed locally and fell back to the cloud |
| `write_avg_latency_ms` | Average round-trip time for HomeKit writes (milliseconds) |

These start at zero after every HA restart, after an API quota reset, and after a HomeKit reconnect, so they describe current conditions and not yesterday's network.

> **Seeing all zeros?** That just means no one (and no automation) has changed a temperature or mode since the last restart. The counters only increment when a write actually happens.

### How Data Sources Work

When HomeKit is connected, climate entities show where their readings come from:

| Attribute | Values | Meaning |
|-----------|--------|---------|
| `temperature_source` | `cloud`, `homekit`, `external` | Where the current temperature reading comes from |
| `humidity_source` | `cloud`, `homekit`, `external` | Where the current humidity reading comes from |
| `last_write_source` | `cloud`, `homekit` | Whether the last temperature/mode change went through HomeKit or the cloud |
| `power_source` | `cloud`, `homekit` | Where the room's on or off state comes from: `homekit` when the bridge reported it after the last cloud refresh (or while Tado CE's own turn-on is still waiting for the cloud to show it), otherwise `cloud` |
| `temperature_updated_at` | a time, or empty | When the temperature last changed on its source: the bridge's last change for `homekit`, the last cloud refresh for `cloud`, empty for `external` |
| `humidity_updated_at` | a time, or empty | The same for the humidity reading |
| `homekit_target` | a number, or empty | The target the bridge holds when it differs from the card's target. Empty when the two agree, when HomeKit is not connected, when the room is off, or when Reading source is set to Cloud |

Priority for the temperature: external sensor override > HomeKit (if fresh) > cloud, and a zone whose Reading source is Cloud skips HomeKit. For humidity it is external sensor override > cloud > HomeKit.

The climate cards follow this priority and show the source in the attributes above. The room's temperature and humidity sensors show Tado's own reading unless you turn on Show External Readings in Zone Sensors for that room, and the mould risk sensor always reads Tado's own sensor data.

### What Stays Cloud-Only

Even with HomeKit connected, some data only comes from Tado's servers:

- Heating power percentage
- Battery status
- Schedules and overlays
- Hot water control
- Geofencing / presence detection
- Device firmware info
- Everything Smart AC Control V3+ does (those units are standalone HomeKit accessories Tado CE doesn't pair with, see Smart AC Control row above)

The integration handles this automatically; it fetches cloud-only data on the cloud schedule (by day no closer together than your Cloud Data Refresh, and at night every 120 minutes by default, or 30 for a room on Valve Target with its external sensor in place) while using HomeKit for temperature and target temperature on heating zones. Humidity comes from the cloud first, so at night it can be up to 120 minutes old; HomeKit humidity is only the fallback. A zone with no HomeKit link, such as a Smart AC Control unit, gets everything from the cloud on that same schedule, and so does a heating zone whose TRV Tado CE could not match to a HomeKit accessory.

### Workaround: TRV LED feedback after a local write

If you'd like the LED on the TRV to flash after a HomeKit-routed write (the way it does when you change the temperature in the Tado app), press the device's Identify button or call the `tado_ce.identify_device` service straight after the write:

```yaml
service: tado_ce.identify_device
data:
  device_serial: "VA1234567890"  # short serial of the TRV, printed on the back of the device
```

The Identify button flashes locally over HomeKit at no quota cost when the bridge is connected, and falls back to the cloud otherwise. The service always goes through the cloud, but it costs no call against your daily limit. The temperature change itself lands through HomeKit either way.

---

## Weather Compensation

**Requirement:** Internet Bridge enabled, and an outdoor temperature (your own sensor, or Tado's weather data) | **Opt-in Configuration**

Sets the highest flow temperature your boiler may use from the outdoor temperature, so your heating runs more efficiently in mild weather and the limit rises when it's cold.

### Overview

Weather compensation uses a heating curve (a line that turns outdoor temperature into a flow temperature) to work out, from the outdoor temperature, the highest flow temperature your boiler may use, and writes it to Tado's own Maximum flow temperature setting (the one the Tado app shows under Flow Temperature Optimization). When it's mild outside that limit is lower, so the boiler can't run as hot and uses less energy. When it's cold the limit rises. It is a ceiling and not a request: Tado and your boiler still decide how much heat to ask for below it, so the boiler can run cooler than the number, for example when no room is calling for heat.

Tado CE recalculates the limit on every refresh. It changes the setting at most once every 10 minutes, and it smooths the outdoor reading (EMA, which weights recent readings more, or a rolling average, or not at all) so brief changes don't move it. The outdoor reading comes from the outdoor temperature sensor you bound under Advanced Settings → External Data Sources, or from Tado's weather data if you haven't bound one.

**Computed by:** Tado CE. The outdoor temperature comes from the entity you bound, or from Tado's weather data if you haven't. Tado CE then applies the heating curve (plus the optional room-compensation offset and smoothing) to work out the maximum flow temperature it writes to Tado. The raw reading is Tado's, and the sensor value is a Tado CE calculation.

### Heating System Presets

Radiators (Standard), Radiators (Low Temperature) and Underfloor Heating all behave the same. Each works out the slope of the curve from your own Maximum Flow Temperature, Minimum Flow Temperature, Design Outdoor Temp and Shutoff Temp, and picking one doesn't fill those fields in for you. Custom is the only choice that changes anything: it uses the Slope you type in instead, or the Curved heating curve below if you pick that shape.

So set Maximum Flow Temperature to what your own system is designed for, whichever preset you pick. It is the flow temperature at the Design Outdoor Temp, the top of the curve, and your installer can tell you the figure.

### Configuration

1. Go to **Settings → Devices & Services → Tado CE → Configure → General Settings**
2. Under **Hardware Connections**, enable the **Internet Bridge** toggle (required for real-time flow temperature data)
3. Under **Smart Automations**, enable **Weather Compensation**. Without the Internet Bridge on, Tado CE asks you to tick **Also enable Internet Bridge**; if you don't, nothing is saved and General Settings opens again with a message
4. Save, then open **Advanced Settings → Weather Compensation** to pick a **Heating System Preset** (or choose Custom for full control)
5. Save again, and the engine starts adjusting on the next update cycle

**Parameters** (Slope, Heating Curve Shape and Curve Bend only apply when the preset is Custom, the rest apply to every preset):

| Parameter | Default | Range | Description |
|-----------|---------|-------|-------------|
| Slope | 1.5 | 0.3–3.0 | Heating curve steepness (Custom preset only, ignored when the shape is Curved) |
| Heating Curve Shape | Straight line | Straight line / Curved | Curved gives a little more flow in mild weather (Custom preset only, see [Curved heating curve](#curved-heating-curve-expert-option)) |
| Curve Bend | 0.02 | 0.005–0.10 | How much the Curved shape bends (Custom preset only) |
| Design Outdoor Temp | -5°C | -30 to 10°C | Coldest expected outdoor temperature |
| Max Flow Temp | 65°C | 30–80°C | Maximum boiler flow temperature |
| Min Flow Temp | 30°C | 30–60°C | Lowest flow temperature, also the value used once the outdoor temperature reaches the shutoff |
| Shutoff Temp | 18°C | 5–30°C | At or above this outdoor temperature the flow temperature is set to Min Flow Temp |
| Smoothing Method | EMA | None / EMA / Rolling Average | How outdoor temperature is smoothed |
| Smoothing Window | 60 min | 15–1440 min | Smoothing time window |
| Room Compensation | Off | On/Off | Adjust flow temp based on room temperature |
| Room Compensation Factor | 3.0 | 1.0–5.0 | How strongly room temp affects flow temp |
| Step Size | 1.0°C | 0.5–2.0°C | The flow temperature is rounded to this step |
| Hysteresis | 1.0°C | 0.5–3.0°C | A new value is only sent if it differs from the last one sent by more than this, and equal is not enough. With Step Size and Hysteresis both at 1.0, a 1°C change is never sent and a 2°C change is. Set Hysteresis below Step Size (the minimum is 0.5) to send every step |

### Sensors

| Entity | Name | Description |
|--------|------|-------------|
| `sensor.tado_ce_hub_ce_wc_target_flow_temp` | WC Target Flow Temp | Calculated target flow temperature (WC is Weather Compensation) |
| `sensor.tado_ce_hub_ce_wc_status` | WC Status | Engine status: active / paused / disabled |

**WC Target Flow Temp attributes:**

| Attribute | Description |
|-----------|-------------|
| `outdoor_temperature` | Smoothed outdoor temperature |
| `outdoor_temperature_raw` | Raw outdoor temperature reading |
| `heating_system_preset` | Active preset name |
| `room_compensation_offset` | Room feedback adjustment (°C) |
| `smoothing_method` | none, ema or rolling_average |
| `smoothing_window` | Smoothing window in minutes |
| `curve_shape` | The shape in use: `linear` or `exponential` (Curved). Always `linear` unless the preset is Custom |
| `curve_k` | The Curve Bend value in the settings |

### How the Heating Curve Works

![With the default settings, the target flow temperature falls in a straight line as the smoothed outdoor temperature rises: 65°C at the design temperature of -5°C, about 49.8°C at 5°C and about 42.2°C at 10°C (which the default 1°C step rounds to 50°C and 42°C), and 30°C at the shutoff temperature of 18°C, staying at 30°C for anything warmer. Each cycle smooths the outdoor reading, reads the flow temperature off the curve, adds an optional room offset, rounds to the step and keeps it within the minimum and maximum, then sends it to the Internet Bridge only if at least 10 minutes have passed since the last send and it is more than the hysteresis away from the last value sent. The three radiator and underfloor presets all use the same curve; only Custom changes it.](docs/images/tado-ce-heating-curve.png)

```
Target Flow Temp = Max Flow Temp - Slope × (Outdoor Temp - Design Outdoor Temp)
```

For every preset except Custom, the slope is calculated for you:
```
Auto Slope = (Max Flow - Min Flow) / (Shutoff Temp - Design Outdoor Temp)
```

This makes the curve reach exactly Min Flow Temp at the Shutoff Temp, so there is no flat stretch where outdoor changes have no effect.

Example with the default values (max 65°C, min 30°C, design -5°C, shutoff 18°C → auto-slope 1.52):
- Outdoor -5°C → Flow 65°C (the limit is 65°C)
- Outdoor 5°C → Flow 49.8°C
- Outdoor 10°C → Flow 42.2°C
- Outdoor 18°C or above → Flow 30°C (your Min Flow Temp, the value used from the shutoff upwards)

The curve values are 49.8°C and 42.2°C, and the default 1°C Step Size rounds what is sent to 50°C and 42°C.

Each cycle then goes through the same steps:

1. The outdoor reading is smoothed. If it goes missing, the last smoothed value is used for up to 30 minutes, and the status shows paused after that.
2. The curve gives the flow temperature. With Room Compensation on, the room offset is added (see below).
3. The result is rounded to the Step Size and kept between Min and Max Flow Temp (and within the 30 to 80°C range Tado reports for this setting). A Min or Max Flow Temp saved below 30 by an earlier version is raised to 30.
4. It is only sent to the bridge if at least 10 minutes have passed since the last one, and it differs from the last one sent by more than the Hysteresis. The sensor shows the latest target either way.
5. If the bridge call fails, the next cycle sends it again.

WC Status shows `active` while the engine is working, `paused` when the outdoor reading has been missing for more than 30 minutes (or after a restart inside a quota pause with Room Compensation on, see Scenario 3 below), and `disabled` when Weather Compensation is off.

**Room offset:** Factor × (average target − average room temperature), taken over the heating zones that are heating right now and have both readings. Positive when rooms are cold, negative when they are warm.

### Curved heating curve (Expert option)

The straight line is the default and what every preset uses. With the Custom preset you can pick **Curved** under Heating Curve Shape instead. A real radiator gives off a little more heat in mild weather than a straight line allows for, so the curved version runs a slightly higher flow temperature there. It still reaches your Maximum Flow Temperature at the Design Outdoor Temp and your Minimum Flow Temperature at the Shutoff Temp, so those two settings keep meaning what they say. Slope is ignored while the shape is Curved.

Curve Bend sets how much it bends. The default 0.02 suits radiators and convectors. Underfloor heating hardly bends at all, so Straight line is just as good there. A higher number gives more flow in mild weather. The range goes up to 0.10, but above about 0.03 the bend is more than the heating-curve tables behind the default support, so compare it with Straight line before you keep it.

Flow temperature in °C with max 65°C, min 30°C, design -5°C and shutoff 18°C:

| Curve Bend | -5°C | 0°C | 5°C | 10°C | 15°C | 18°C |
|------------|------|-----|-----|------|------|------|
| Straight line | 65.0 | 57.4 | 49.8 | 42.2 | 34.6 | 30.0 |
| 0.01 | 65.0 | 58.1 | 50.8 | 43.1 | 35.0 | 30.0 |
| 0.02 | 65.0 | 58.7 | 51.7 | 44.0 | 35.5 | 30.0 |
| 0.05 | 65.0 | 60.4 | 54.5 | 46.9 | 37.1 | 30.0 |
| 0.10 | 65.0 | 62.5 | 58.3 | 51.4 | 40.1 | 30.0 |

The default and the range come from a model of how radiators, convectors and underfloor heating give off heat, checked against published heating-curve tables. They haven't been measured on a real building yet, so treat Curved as new and compare it with the straight line in your own home.

### Usage Scenarios

#### Scenario 1: Standard Radiator Setup

Keep the default "Radiators (Standard)" preset and the default flow temperatures (65°C max, 30°C min). Watch the WC Target Flow Temp sensor for a few days to verify the curve matches your comfort needs.

#### Scenario 2: Underfloor Heating

Set Maximum Flow Temperature to what your underfloor system is designed for (ask your installer), and the curve's slope follows from it. The preset you pick makes no difference here. If your floors feel cold in very cold weather, switch to Custom and raise the slope slightly.

#### Scenario 3: Fine-Tuning with Room Compensation

Enable Room Compensation to let the engine adjust flow temperature based on actual room temperatures, using the zones that are heating at the moment. If those rooms are too warm, the engine reduces flow temp. If they are cold, it increases. The compensation factor controls how aggressively it responds. If Home Assistant restarts inside a quota pause with Room Compensation on, the status shows paused and no flow temperature is written until the first real fetch from Tado, because the saved data has no live room readings. With Room Compensation off nothing changes.

#### Scenario 4: Dashboard Card

```yaml
type: entities
entities:
  - entity: sensor.tado_ce_hub_ce_wc_target_flow_temp
    name: "Target Flow Temp"
  - entity: sensor.tado_ce_hub_ce_wc_status
    name: "WC Status"
  - entity: number.tado_ce_hub_max_flow_temperature
    name: "Current Max Flow Temp"
```

---

## Smart Valve Control

![Smart Valve Control compared with no compensation. Without it, the TRV on the radiator reads warm, so Tado thinks the room is already warm, closes the valve early and the room stays cooler than your target. Offset Sync (recommended) works the offset out from your external sensor and the TRV reading, in steps of 1.0°C or the minimum change if that is larger, within -9.9 to +10°C, and writes it to each TRV through the Tado cloud at most once per 5 minutes, then reads it back. It holds off outside your day hours, until the TRV has a fresh reading, for 5 minutes after an offset set by hand, and while the cloud is backing off or the quota is low, and it resumes by itself. Valve Target (advanced) switches on when the sensor is 0.3°C below the target (your override, else the schedule), sets the valve target to the TRV reading plus the gap and never above 30°C, and writes it over HomeKit first with the cloud as the fallback at 1 write per 5 minutes per zone. It steps aside when you change the temperature in the Tado app or on the TRV, resumes at the next schedule block or when the override clears, and hands the room back to Tado through the cloud at the target plus 0.3°C.](docs/images/tado-ce-smart-valve-control.png)

**Available:** v4.0.0+ | **Requirement:** Heating zone + external temperature sensor + HomeKit (recommended for Valve Target) | **Per-Zone Opt-in**

Automatically uses your external sensor to make the TRV heat your room correctly, instead of relying on the TRV's inaccurate built-in sensor.

### The Problem

Tado TRVs have a built-in temperature sensor that sits right on the radiator. It reads significantly higher than the actual room temperature (e.g. TRV reads 22°C while the room is only 17°C). The TRV thinks the room is warm and closes the valve, but you're still cold.

External sensors in Tado CE fix what you *see* in HA, but the TRV still uses its own sensor to control the valve.

### Two Modes — Pick One Per Zone

Smart Valve Control offers two approaches to solve this problem. You choose one per zone:

Valve Target needs to know the zone's Tado schedule to work out what target to hold. The integration fetches this for you automatically; you can also pull a fresh copy any time with that zone's Refresh Schedule button (see [Hub-level buttons](#12-hub-level-buttons)). Offset Sync doesn't read the schedule at all.

| | Offset Sync (recommended) | Valve Target (advanced) |
|---|---|---|
| **What it does** | Corrects the TRV's temperature reading so Tado sees the right number | Overrides the TRV's target temperature to force the valve open/closed |
| **How it works** | Writes a device offset, so the Tado app and Tado's own heating logic both use the corrected temperature | Calculates a boosted target and writes it directly to the TRV, bypassing Tado's logic |
| **Tado app shows** | Your external sensor's temperature (accurate) | An inflated target (e.g. 25°C when you want 20°C) |
| **Home Assistant shows** | Your external sensor's temperature on the climate card. The room's temperature and humidity sensors keep showing Tado's own reading unless you turn on Show External Readings in Zone Sensors | The same inflated target, once Tado's data catches up. `desired_target` carries yours |
| **Who decides when to heat** | Tado's built-in algorithm (using corrected data) | The integration (actively monitors and adjusts) |
| **Best for** | Most setups (TRV reads 1-5°C off, Tado's algorithm works fine with correct data) | Difficult rooms where Tado still undershoots even with correct temperature data |
| **API cost** | 1 write per TRV, plus 1 call to read the offset back | 0 (HomeKit) or 1 (cloud write, at most 1 per room per 5 minutes) |
| **Complexity** | Simple, just a number correction | More complex. It switches itself on when the room is cold and off when it is warm |

**Which should you choose?**

- **Start with Offset Sync** if you just want things to work correctly. It feeds Tado accurate temperature data and lets Tado's own modulation algorithm handle the rest. The Tado app stays accurate, and you don't need to understand what the integration is doing behind the scenes.

- **Use Valve Target** if you've tried Offset Sync and the room still doesn't reach temperature, for example a large room with poor insulation, a TRV in an awkward position, or a zone where Tado's own control keeps stopping short of the target. Valve Target takes full control and forces the valve open until your external sensor confirms the room is warm.

> **Important:** Don't run both modes on the same zone. They're mutually exclusive, because the mode selector only lets you pick one.

### Setup

1. Configure an **external temperature sensor** for the zone (any HA temperature sensor, such as Zigbee or Aqara)
2. Go to **Settings → Devices & Services → Tado CE → Configure → Zone Configuration, pick a room, then External Sensors and Valve Control**. Zone Configuration only shows when Per-Zone Configuration is on
3. Set **Smart Valve Control Mode** to **Offset Sync (recommended)** or **Valve Target (advanced)**

The mode selector only appears for heating zones that have an external temperature sensor configured.

---

### Offset Sync Mode

Offset Sync writes a device temperature offset to your TRV so that the Tado API (and app) displays your external sensor's reading. With accurate temperature data, Tado's own modulation algorithm works correctly without needing external compensation.

**Computed by:** Both. Tado supplies the TRV's reported temperature and stored device offset, and Tado CE works out the corrected offset and writes it back.

**How it works:**
```
desired_offset = external_sensor − (TRV_reported_temp − current_offset)
```

In words, the new offset is your sensor's reading minus the TRV's own reading without its current offset.

**Example:** Your external sensor reads 19.4°C, the TRV reports 19.8°C with a current offset of 0. The integration writes an offset of −0.4°C to the TRV. Now Tado sees 19.4°C and makes heating decisions based on the real room temperature.

**Key behaviours:**
- Updates automatically whenever your external sensor changes (debounced to avoid spamming)
- Rate-limited to one write per 5 minutes per device (Tado's API limit for device offsets)
- Offset is clamped to -9.9 to +10°C (Tado's hardware limit), see [When the clamp fires](#when-the-clamp-fires) below
- Only writes when the change reaches the **Offset Sync Minimum Change** setting (default 0.5°C, adjustable 0.5–3.0°C per zone, shown once Offset Sync is the mode)
- After each successful write, the integration reads the offset back from Tado and only keeps the new value when the read-back matches. After a failed write (rate limit, server error) it keeps the old value, so it never holds an offset the TRV didn't receive
- Periodic drift refresh: the integration re-reads one room's stored offset from Tado each time, 1 call, so it catches an offset that Tado changed itself or that was edited in the Tado app. It runs as part of a poll and never more than once every 30 minutes, or once per **Cloud Data Refresh** when HomeKit is connected and that setting is longer, and it never runs on the 100-call plan. Without it, a wrong stored offset would feed a wrong baseline into the next correction
- If your external sensor goes offline, the last offset is preserved (no sudden jump)
- With Quota Reserve on, a write waits once your remaining calls are down to the reserve plus its cost (1 call for each device in the zone plus 1 to read the offset back), until the quota is expected to reset; the offset stays as it is until the next sensor change
- Keeps correcting the device offset even while a zone is off, or your whole system is off for the season. It only recalibrates what temperature the TRV reports to Tado, so the app stays accurate for whenever heating resumes. The write goes to the TRV's temperature-offset setting, so it doesn't turn heating on or change your schedule, but a TRV can still react to a new offset with a short valve-motor movement, which is why corrections are held overnight (see below). A TRV updating its display during an off season is this working as intended
- Each correction depends on the TRV itself reporting a fresh reading. If a zone's been off long enough that the TRV stops reporting anything new, corrections pause rather than compute against a stale number. Resumes automatically the moment the TRV reports something different, which doesn't require heating to restart first
- Holds off a due correction outside your day window, so it can't move a valve overnight. Uses the same day/night hours **Smart Polling** already follows (Advanced Settings → Polling, Delays & Defaults), not a separate setting; set Day Start Hour and Night Start Hour to the same hour to turn this off, which also makes polling use its day interval all night. This applies to every held correction regardless of size, small or large, so an offset that's drifted a long way (after a battery swap or re-pairing, for example) waits for your day window just like a routine nudge would. Only affects Offset Sync's own device-offset write, never Valve Target's temperature control

**Offset Sync + the Tado app:**
The Tado app will show your external sensor's temperature as the room temperature. Schedules, geofencing, and Tado's own heating logic all use this corrected reading. You don't need to change anything in the Tado app.

> **Note:** If you previously had a manual offset set in the Tado app or via an automation, Offset Sync will overwrite it. That's intentional, because it keeps the offset in sync with your external sensor continuously.

> **Important:** If you switch from Offset Sync to Off or Valve Target, the last written offset remains on the device. Reset it manually in the Tado app if you want to return to the TRV's uncorrected reading.

#### When the clamp fires

Tado only accepts device offsets from -9.9°C to +10°C. When your external sensor and the TRV differ by more than that, Offset Sync writes the boundary value, but the physical gap remains uncorrected beyond that point.

The climate entity exposes two attributes so you can tell when this is happening:

- `offset_clamped`: `true` when the last write was clamped, `false` otherwise
- `offset_clamp_direction`: `"hit_max"` (required correction was larger than +10°C), `"hit_min"` (smaller than −9.9°C), or `"none"` (in range)

Both appear once Offset Sync has made a confirmed write since Home Assistant started. After a restart or a reload they are missing until its next write, which can take a while when the offset has not needed to change.

A warning line also appears in the log on each clamp event, naming the zone and the direction.

**What to do when you see `offset_clamped: true`:**

A gap that needs >10°C of correction almost always points to an environmental issue rather than a Tado fault. Common causes:

1. **Draught on the TRV**: an air current from a window, a door, or a nearby ventilation grille is cooling the TRV's temperature sensor below room temperature.
2. **Cold external wall behind the radiator**: the TRV is mounted on a wall that sits several degrees below the room air temperature (common with poorly insulated external walls in older homes).
3. **External sensor placed in a warmer pocket**: the sensor sits near a heat source (sun-exposed windowsill, above a fridge, adjacent to another heated zone) or high up in the room where warm air collects.
4. **Radiator cycling very hot**: the TRV body itself heats up when the valve opens, reading 2–3°C above the room for short periods. That is too small to cause a clamp alone, but it widens a gap caused by one of the above.

If none of those apply, open a [GitHub Discussion](https://github.com/hiall-fyi/tado_ce/discussions) with the climate entity's `offset_celsius`, `offset_clamped` and `offset_clamp_direction` values and your sensor placements. Clamps that persist for hours without an obvious environmental cause are rare enough to be worth looking at.

**Automations on `offset_clamped`:**

You can build an automation that notifies you when a zone has been saturated for a while, which is useful during commissioning to catch sensor-placement issues early:

```yaml
alias: Notify when Offset Sync clamps for 30 minutes
trigger:
  - platform: state
    entity_id: climate.office_tado
    attribute: offset_clamped
    to: true
    for:
      minutes: 30
action:
  - service: notify.persistent_notification
    data:
      title: "Offset Sync saturated in Office"
      message: "Required correction is beyond -9.9 to +10°C. Check TRV position or external sensor placement."
```

---

### Valve Target Mode

Valve Target calculates a proportional offset and writes an adjusted target directly to the TRV:

**Computed by:** Both. Tado supplies the TRV's current reading and what is set on the room, and Tado CE works out the valve target and writes it over HomeKit or the cloud.

```
valve_target = min(TRV_reading + (desired_target − external_sensor), 30°C)
```

**Example:** Schedule says 20°C, external sensor reads 17°C, TRV reads 22°C → controller writes `min(22 + (20 − 17), 30) = 25°C` to the TRV. The valve stays open until the room reaches 20°C.

The controller switches on when your external sensor is 0.3°C below the target and off once it is 0.3°C above, so it doesn't flip back and forth, and it doesn't change the valve target by less than 0.5°C.

### Setup (Valve Target)

> **Important:** If your TRV has a non-zero temperature offset (from a previous automation or manual setting in the Tado app), reset it to 0 before enabling Valve Target. The controller reads the offset-adjusted temperature from the TRV, so a fixed offset would cause double compensation and overshoot. The controller warns you on startup if it detects a non-zero offset.

> **The zone's schedule.** Valve Target reads the zone's Tado schedule to know
> what target to hold. The integration fetches it for any zone using Valve
> Target, whether or not Schedule Calendar is enabled, and then keeps what it
> fetched instead of polling for changes. If you edit a schedule in the Tado app,
> press that zone's Refresh Schedule button to bring the change in (see
> [Hub-level buttons](#12-hub-level-buttons)).
> Offset Sync doesn't read the schedule and is unaffected.

### Write Path (climate entities and Valve Target)

- **HomeKit first:** temperature and heat-mode changes go through the local bridge with no API call for the write itself, on zones that are on and use the Manual Override duration (Until you resume schedule). One cloud refresh follows to confirm the change, and several quick changes share it
- **Cloud for off zones:** a temperature or heat-mode change to a zone that is off goes through the cloud, because a HomeKit setpoint only stores the number without turning the thermostat on. Turning a zone off still goes over HomeKit on Manual
- **Cloud for other Override durations:** On heating zones, Until next automatic change and Timer always use the cloud, since HomeKit writes don't carry their termination. This includes zones that follow the hub's Override duration. A heating zone whose Send changes via is Tado cloud always uses the cloud, except for Valve Target writes (below), which do not check that setting
- **Valve Target** writes try HomeKit first on any zone where it is active, then fall back to the cloud, limited to one cloud write per zone per 5 minutes, and no cloud refresh follows them
- **Cloud fallback**: if HomeKit is unavailable, writes go through the Tado cloud API (Valve Target writes are limited to 1 per zone per 5 minutes to protect your quota)
- **Cloud down:** while Tado's cloud isn't answering, a temperature, heat or off change on a heating zone with a working HomeKit link goes over HomeKit and is held until Tado is back, whatever the Override duration or Send changes via setting, apart from timers (see [Writes while Tado's cloud is down](#writes-while-tados-cloud-is-down))
- Valve Target and Offset Sync writes that come within 3 seconds of each other are sent as a single write

### Climate Entity Attributes

When Offset Sync or Valve Target is set for a zone, the climate entity exposes additional attributes. `valve_control_active` appears in both modes, and Offset Sync also shows `valve_control_mode` as `offset_sync`. The other three attributes belong to Valve Target.

| Attribute | Value | Description |
|-----------|-------|-------------|
| `valve_control_active` | `true` / `false` | Whether the controller is actively adjusting the TRV |
| `valve_control_mode` | `offset_sync` | Offset Sync only |
| `valve_target` | e.g. `24.8` | Valve Target only, the actual temperature written to the TRV (only when active) |
| `desired_target` | e.g. `21.0` | Valve Target only, your desired temperature captured when the controller activated (only when active) |
| `valve_control_backed_off` | `true` | Valve Target only, shown when the controller has stood down because you changed the temperature yourself |

> **Note:** While the Valve Target controller is active, the climate card's target temperature shows the **valve target** (the inflated value written to the TRV), not your desired temperature. This is because Tado reports the temperature set on the valve, and the climate entity shows what Tado reports. Your actual desired temperature is available in the `desired_target` attribute. If you want to display the desired temperature on your dashboard, create a template sensor:
>
> ```yaml
> template:
>   - sensor:
>       - name: "Living Room Desired Temperature"
>         unit_of_measurement: "°C"
>         state: >
>           {% set desired = state_attr('climate.living_room', 'desired_target') %}
>           {% if desired is not none %}
>             {{ desired }}
>           {% else %}
>             {{ state_attr('climate.living_room', 'temperature') }}
>           {% endif %}
> ```

### How Valve Target Calculates

Valve Target changes what the TRV is aiming for, and leaves what the TRV reads alone. Offset Sync does the opposite and corrects the reading.

**The formula:**
```
valve_target = TRV_reading + (desired_target − external_sensor)
```

The `(desired_target − external_sensor)` part is the gap between where you want the room and where it actually is. Adding that gap to the TRV's own reading gives a target that keeps the valve open until the room reaches your desired temperature.

**Worked example (cold room, heating up):**

| Time | External Sensor | TRV Reading | Desired | Boost | Valve Target | TRV Action |
|------|----------------|-------------|---------|--------|-------------|------------|
| 08:00 | 17.0°C | 22.0°C | 20.0°C | +3.0 | 25.0°C | Valve open (22 < 25) |
| 08:30 | 18.5°C | 22.5°C | 20.0°C | +1.5 | 24.0°C | Valve open (22.5 < 24) |
| 09:00 | 19.5°C | 22.8°C | 20.0°C | +0.5 | 23.3°C | Valve open (22.8 < 23.3) |
| 09:15 | 20.0°C | 23.0°C | 20.0°C | 0.0 | 23.0°C | Valve closing (23 = 23) |
| 09:30 | 20.3°C | 23.0°C | 20.0°C | — | — | Controller deactivates (20.3 ≥ 20.3) |

As the room warms up, the boost shrinks and the valve target drops toward the TRV's own reading. When the external sensor reaches `desired + 0.3°C` (hysteresis), the controller deactivates and resumes the Tado schedule.

**What happens without Smart Valve Control (mode Off):**

At 08:00, the TRV reads 22°C and the schedule target is 20°C. The TRV thinks the room is already 2°C above target and closes the valve, so the room stays cooler than you want.

**Comparison with offset calibration (e.g. `set_climate_temperature_offset`):**

| | Valve Target | Offset Calibration (the service, and Offset Sync) |
|---|---|---|
| What changes | TRV's target temperature | TRV's internal temperature reading |
| TRV internal reading | Unchanged (still reads 22°C) | Corrected (reads 17°C after offset) |
| Climate card shows | Valve target (e.g. 25°C) | Your desired target (e.g. 20°C) |
| API cost per adjustment | 0 (HomeKit) or 1 (cloud) | 1 per TRV + 1 readback |
| Adjustment speed | Instant (target change takes effect immediately) | Depends on TRV firmware applying the offset |
| Works with HomeKit | Yes, with 0 calls for the write itself when HomeKit takes it | No, the offset is a device-level call to Tado |

Both approaches keep the valve open until the room reaches your desired temperature. Valve Target trades a less intuitive climate card display for zero API cost (when HomeKit takes the write) and instant adjustments.

### Usage Scenarios

#### Scenario 1: Single Room with External Sensor

You have a living room with one TRV and an Aqara temperature sensor on the bookshelf. The TRV reads 3–4°C higher than the room.

1. Add the Aqara sensor as the zone's external temperature sensor
2. Set **Smart Valve Control Mode** to **Valve Target** for the zone
3. The controller automatically compensates, so no automations are needed

Your climate card will show a higher target temperature while the controller is active (e.g. 24°C instead of 20°C). The `desired_target` attribute shows your actual target (20°C). When the room reaches temperature, the controller deactivates and the climate card returns to showing the schedule target.

#### Scenario 2: Large Room with Multiple TRVs

You have a living room with 3 radiators (3 TRVs in one Tado zone) and one external sensor. Valve Target sets one target for the whole room, and all 3 TRVs receive the same adjusted target. The TRV reading it uses is the room temperature Tado reports for the room, which comes from one device in the room that Tado chooses.

Valve Target needs no special configuration for multi-TRV zones. Offset Sync costs more per TRV, see [Multi-TRV Zones](#multi-trv-zones).

#### Scenario 3: Running Offset Automations Alongside Valve Target

If you have existing automations that call `set_climate_temperature_offset`, you should **disable them for zones where Valve Target mode is enabled**. Running both creates double compensation: Valve Target pushes the target up while the offset pulls the TRV reading down, causing the room to overshoot significantly.

> **Note:** If you want to keep your offset automations, use **Offset Sync** instead. It replaces your automation with a built-in equivalent that stays in sync automatically.

Pick one approach per zone:
- **Valve Target** has 0 calls for the write itself when HomeKit takes it, and it is automatic. Both the Tado app and the climate card show the inflated target, because that is what the valve is set to. Your own target stays available in `desired_target`.
- **Offset automations** cost 1 call per TRV plus 1 to read back, need an automation of your own, and the climate card shows your real target

#### Scenario 4: Monitoring Valve Target on Your Dashboard

Add a Markdown card to see what the controller is doing:

```yaml
type: markdown
content: >
  {% set c = 'climate.living_room' %}
  {% if state_attr(c, 'valve_control_active') %}
    Valve Target Active: valve target {{ state_attr(c, 'valve_target') }}°C,
    desired {{ state_attr(c, 'desired_target') }}°C
  {% elif state_attr(c, 'valve_control_backed_off') %}
    Valve Target Backed Off (manual override detected)
  {% else %}
    Valve Target Idle: room at temperature
  {% endif %}
```

#### Scenario 5: Night Mode with Reduced Heating

Your schedule drops to 16°C at night. The external sensor reads 18°C (room is still warm from the evening). Valve Target sees `external (18) > desired (16) + hysteresis (0.3)` and stays idle, no valve adjustment needed. The TRV follows the schedule normally.

Valve Target only activates when the room is **colder** than your desired temperature. It never fights against the schedule to cool a room down.

#### Scenario 6: Holiday or One-Off Day Automations

Tado's schedule is one weekly programme per zone, with no holiday support. The usual workaround is an automation that raises the target on a one-off day, say following a Sunday profile on a public holiday. The catch: with Valve Target on, a normal `climate.set_temperature` from that automation looks exactly like you grabbing the slider, so the controller backs off and stops compensating for the rest of the morning. The room stays cold on the one day you wanted it warm.

The `tado_ce.set_climate_schedule_temperature` service fixes this. It sets the target the same way, but Valve Target recognises it as a scheduled change rather than a manual override, keeps compensating towards it, and with `overlay: next_time_block` Tado goes back to your normal schedule at the next schedule change.

```yaml
automation:
  - alias: "Holiday heating"
    trigger:
      - platform: time
        at: "07:00:00"
    condition:
      - condition: state
        entity_id: binary_sensor.workday_sensor
        state: "off"
    action:
      - service: tado_ce.set_climate_schedule_temperature
        target:
          entity_id: climate.living_room
        data:
          temperature: 21
          overlay: next_time_block
```

The service always writes the temperature. With `force_override` off (the default), a Valve Target controller that has stepped back because you changed the target by hand stays stepped back, so the automation doesn't fight a change you made deliberately. Turn it on when Valve Target should take the new target on even then, for example a holiday schedule that must win regardless.

### Safety Features

These rows describe the Valve Target controller unless a row names Offset Sync.

| Scenario | Behaviour |
|----------|-----------|
| You manually change the temperature | Controller backs off until the schedule block changes, or the room's manual setting is set, edited or cleared |
| You switch the zone off in the Tado app | Controller leaves the zone alone and writes nothing until you switch it on again |
| External sensor goes offline while active | Hands the zone back to Tado (removes the override Valve Target set), transitions to idle |
| TRV reading unavailable | If Tado CE can't read the TRV, it sets the target to the room's maximum temperature (25°C by default) so the room keeps heating. The valve opens fully only while the room is below that target |
| Both sensors unavailable | Resumes schedule, stays idle |
| Valve target exceeds min/max bounds | Kept between the room's minimum and maximum temperature (Zone Configuration), and never above 30°C |
| HomeKit write followed by cloud check | After each of its own writes the controller waits for zone data fetched after the write and for 60 seconds before it checks for a manual change, so a lagging cloud reading doesn't cause a false back-off. A separate check at least 90 seconds after a HomeKit write confirms the change with Tado |
| HA crashes while controller is active | At the next startup, once the first fresh zone update from Tado has arrived, the controller hands the zone back, unless the zone now shows a setting that isn't its own. Whether the controller has a setting on the room is saved the moment that changes |
| Tado refuses or times out when the controller hands the zone back | Retries after 5 minutes, then waits twice as long after each further failure (10, 20, 40 minutes and so on), up to 6 hours. Each retry waits for the next zone update from Tado (with HomeKit connected, that is the cloud interval: at least your Cloud Data Refresh, and at night no longer than 30 minutes, or your setting if that is longer, while a room uses Valve Target with its external sensor in place). It never retries while Tado Cloud is backing off, and never deletes a setting that isn't the controller's. At the last 3 calls of the day (with Quota Reserve on) a hand-back waits for the expected quota reset instead, without counting as a failed try |
| Your remaining calls are down to the quota reserve | The controller's automatic valve-target writes wait until the quota is expected to reset (Offset Sync and Adaptive Preheat hold their cloud writes the same way). The log notes it once per quota day |
| A controller fails while starting or running | One warning per zone for each run of failures, the other zones carry on, and a controller that didn't start is tried again on the next poll. Offset Sync is built for a zone even while a Valve Target hand-back is still being retried there |
| You switch Valve Target off (to Off or Offset Sync), or clear its sensor, while Tado is refusing the hand-back | Keeps retrying on the same schedule, also after a restart, until the zone is back on its schedule or something else has set it. If you had already changed the zone yourself, nothing is touched |
| A write times out | Treated as possibly applied, so the controller hands the zone back as if it had landed |
| TRV has a non-zero temperature offset | Warning logged on startup, so reset the offset to 0 to avoid double compensation |
| All Tado schedule blocks are OFF | An active controller hands the room back to Tado's schedule and goes idle, with a one-time warning in the log. A controller that has backed off recovers when the schedule block changes or the room's manual setting is set, edited or cleared |

### State Persistence

Valve Target saves its controller state (active, idle or backed off, the last valve target, your desired target, and whether it has a setting on the room) and it survives HA restarts. Offset Sync saves its last offset too.

- On restart, the controller works out its target again before it writes, and hands back any setting it still had on a room from the previous session. A setting that isn't its own is left alone.
- It waits for the first fresh zone update from Tado before it hands anything back, retries, reads the room's target or checks whether you changed the room, because the zone data saved before the restart can't show what is on the room now. Offset Sync waits for that update too before it writes an offset. Until it arrives, the climate entity's `valve_control_active` attribute reads false.
- If Tado can't be reached, or polling is paused for the quota reserve after the restart, it waits until that has passed.
- Whether the controller has a setting on the room is saved the moment it changes. The other fields are saved after a short delay.
- If the controller was active but your desired target wasn't saved, for example after upgrading from an older version, it goes back to idle and captures a fresh desired target on the next heating cycle.

### Limitations

| Limitation | Detail |
|------------|--------|
| Heating zones only | AC and hot water zones are not supported |
| Valve Target schedule resume is cloud-only | Clearing a manual setting goes through the Tado cloud, because HomeKit has no equivalent |
| Valve Target precision | The valve target is rounded to 0.1°C before it is sent, over HomeKit or the cloud |

---

## Optional Features

**Requirement:** Each feature below says what it needs | **Opt-in Configuration**

### Schedule Calendar

Shows heating schedules as calendar events. Enable in Configure → General Settings → Tado Features → Schedule Calendar.

Pressing the Heat button on a zone that is off under a manual setting uses the zone's current schedule target when Tado CE has already read that zone's schedule, otherwise 20°C. Tado CE reads it when Schedule Calendar is on, when [Smart Valve Control](#smart-valve-control) is in Valve Target mode and the zone has an external temperature sensor, or when you press the zone's Refresh Schedule button.

| Entity | Friendly Name |
|--------|--------------|
| `calendar.heating_schedule_{zone}` | Heating Schedule {zone} |

Each room's calendar takes the room's name, for example "Heating Schedule Dining". A new install gets entity IDs like `calendar.heating_schedule_dining`. An install that already had the calendars keeps the IDs it has (`calendar.heating_schedule_schedule`, `calendar.heating_schedule_schedule_2` and so on); only the friendly names change.

**Computed by:** Both. Tado provides the weekly schedule, and Tado CE turns it into calendar events.

### Boiler Flow Temperature

Shows the boiler flow temperature. The sensor appears when Tado reports a flow temperature for your home, whatever the boiler connection. Tado CE doesn't check the connection type, so whether yours reports one is up to Tado. Homes without a Tado Internet Bridge can bind a third-party boiler-gateway sensor instead. See [Configuration](#boiler-flow-temperature-configuration) below.

| Entity | Friendly Name |
|--------|--------------|
| `sensor.tado_ce_boiler_flow_temperature` | Boiler Flow Temp |

**Computed by:** Both. Tado provides the raw boiler flow temperature when it has one for your home, and without one Tado CE reads the value from a sensor you bind yourself.

#### Boiler Flow Temperature Configuration

For homes without an Internet Bridge:

1. Settings → Devices & Services → Tado CE → Configure → **Advanced Settings → External Data Sources**
2. Set **Boiler Flow Temperature Entity** to your boiler gateway's flow-temperature sensor

Tested against ebusd, OpenTherm Gateway (OTGW), and myVaillant. The field only lists sensors that Home Assistant marks as temperature sensors, and all three of those integrations do. Live Tado cloud data always takes priority when a bridge is present; this binding is a fallback for homes without one.

### Device Tracking

Tracks mobile device presence (home/away). Enable "Mobile Device Tracking" in Configure.

| Entity | Friendly Name |
|--------|--------------|
| `device_tracker.tado_ce_{device_name}` | {device_name} |

API usage: 1 call for all phones together, not 1 per phone or per room. Without Frequent Mobile Sync it rides along with the refresh of zone and device details, which runs at startup and then normally on the first poll at least an hour after the last one (4 hours after on the 100-call plan). Enable "Frequent Mobile Sync" if you want device-tracker updates more often, which is useful for presence-driven automations. That costs 1 call every 5 minutes by default (1 to 60), so up to about 288 a day if your zones also poll every 5 minutes, and fewer when they poll more slowly. The larger refresh then doesn't repeat it.

**Computed by:** Tado. The home/away state of each phone comes from Tado.

### Home State Sync & Presence Mode

Syncs home/away presence state. Enable "Home Presence (Home/Away)" in Configure.

| Entity | Friendly Name | Description |
|--------|--------------|-------------|
| `select.tado_ce_presence_mode` | Presence Mode | Control: auto / home / away. If Tado does not answer a change, the select keeps the option you picked until a forced read of the home state arrives, then shows what Tado says, and the call reports that Tado did not answer |
| `binary_sensor.tado_ce_home` | Home | Read-only home/away status |

**Computed by:** Tado. The home/away state is read from Tado, and choosing Home or Away in the Presence Mode select sets a presence lock in Tado, while Auto removes it.

### Override duration

Controls how long a temperature change made from Home Assistant lasts before the schedule resumes. This is the default for every zone. A zone's own Override behaviour, set under [Per-Zone Configuration](#per-zone-configuration), wins over it.

| Entity | Friendly Name |
|--------|--------------|
| `select.tado_ce_hub_overlay_mode` | Override duration |
| `select.tado_ce_hub_overlay_timer` | Override timer |

**Options** (the same as in the Tado app):

| Option | Description |
|--------|-------------|
| Until you resume schedule | Stays until you resume the schedule (the default) |
| Until next automatic change | Reverts at the next automatic change in your Tado schedule |
| Timer | Reverts after the timer duration (15 minutes to 12 hours from the Override timer select or a room's Timer Length) |

In automations use `manual`, `tado_mode` or `timer`, which the screen shows as the labels above. `select.select_option` accepts only those values, and the on-screen label text is refused.

**Computed by:** Tado CE. The chosen option is saved in Tado CE with no call to Tado, and it is sent to Tado as the duration of each manual change you make from Home Assistant, which Tado then enforces.

### Understanding Geofencing vs Presence Mode

Geofencing is a Tado account-level setting configured in the Tado app, not in this integration.

| Scenario | "Auto" Mode Behaviour |
|----------|---------------------|
| Geofencing **enabled** | Tado auto-switches Home/Away based on mobile locations |
| Geofencing **disabled** | Stays in current state, with no automatic switching |

Pick Auto if you use Tado geofencing, and pick Home or Away only when you want to override it.

**How Presence Lock Works:**
- **"home" or "away"**: Creates a presence lock that overrides geofencing
- **"auto"**: Deletes the presence lock. If geofencing enabled, Tado resumes automatic control. If disabled, state stays as-is.

**Common Misconception (geofencing OFF):**
```
Home → Away → Auto = Back to Home?  WRONG
Home → Away → Auto = Stays Away     CORRECT
```

When geofencing is disabled, "Auto" just removes the lock, it doesn't change state. Use "Home"/"Away" directly, or use HA automations with other presence detection.

### Multi-Language

The config flow and options screens are available in English, German, Spanish, French, Italian, Dutch, Portuguese and Basque. Home Assistant picks the language from your system locale, and there is nothing to configure.

---

## Automation Events

**Requirement:** None | **Automatic**

Tado CE fires events at key moments, and you can use them as automation triggers without polling entity states.

**Computed by:** Tado CE. It sends these events itself, based on what it sees in its own data (load completion, manual settings ending, schedule refreshes). Tado does not push them.

### Startup Ready Event

Fires once after the integration finishes loading and all entities have real data from the Tado API. After a full Home Assistant restart the event is sent once Home Assistant has finished starting, so your automation is already listening when it arrives. Use it instead of a fixed delay after startup when your boot automations need to act on Tado CE entities.

| Event | When | Payload |
|-------|------|---------|
| `tado_ce_ready` | First API sync complete, all entities populated | `home_id` (your Tado home), `entry_id` (the Home Assistant entry), `zone_count` (every room of every type, heating, hot water and AC) |

This example turns every climate entity in the house off, not only Tado ones, so change the target before you copy it.

```yaml
# Example: align TRV states to boiler switch after boot
automation:
  - alias: "Tado CE Boot Sync"
    trigger:
      - platform: event
        event_type: tado_ce_ready
    condition:
      - condition: state
        entity_id: switch.boiler
        state: "off"
    action:
      - service: climate.set_hvac_mode
        target:
          entity_id: all
        data:
          hvac_mode: "off"
```

The event also fires after an integration reload, so your automations work correctly if you reconfigure Tado CE without restarting HA.

### State Restoration Event

Fires when a zone's previous state becomes available for restoration after a manual change. It goes with the Restore Previous State services, `tado_ce.restore_climate_previous_state` and `tado_ce.restore_water_heater_previous_state`.

| Event | When | Payload |
|-------|------|---------|
| `tado_ce_state_restoration_available` | Previous state captured and ready to restore | `zone_id`, `zone_name`, `entity_type`, `captured_temperature`, `captured_hvac_mode` |

### Schedule Updated Event

Fires in four cases.

- A zone's schedule is read from Tado again, for example after you press the Refresh Schedule button. The payload has the zone name.
- You set a schedule day with the service and Tado CE could not read it back, so it stores the blocks you sent. The payload has the zone name.
- Tado gives a room's ID to a different room, and Tado CE clears that zone's stored schedule. No fetch is behind this one, and the payload's `zone_name` is blank.
- A room is removed in Tado and Tado CE clears its stored schedule, and the payload's `zone_name` is blank here too.

| Event | When | Payload |
|-------|------|---------|
| `tado_ce_schedule_updated` | Schedule data refreshed or stored after a write you made, or cleared after a zone ID reassignment or after a room is removed | `zone_id`, `zone_name` |

---

## Multi-TRV Zones

**Available:** All versions | **Requirement:** Zone with 2+ TRVs (thermostatic radiator valves, the Tado radiator heads) | **Automatic**

If you have a room with multiple radiators, Tado lets you assign multiple TRVs to the same zone. Here's how each feature behaves.

**Computed by:** Both. Tado passes a room's target to all its valves and provides each valve's temperature. Tado CE sends one call per room for most changes, and one call per valve for offsets.

### What Works Automatically

| Feature | How It Works | Details |
|---------|-------------|---------|
| **Temperature & mode control** | Whole room | Setting a temperature or HVAC mode applies to all TRVs in the zone via a single API call. Tado's servers distribute the target to every device. |
| **Valve Target** | Whole room | Valve Target sets one target for the whole room, and every valve gets it. The room temperature it uses is the reading Tado reports for the room. |
| **HomeKit writes** | Whole room | Changing the temperature over HomeKit reaches one valve first, and the Tado bridge then passes it to the other valves in the room. |
| **HomeKit event subscription** | All devices | Temperature and humidity events from every TRV in the zone are received and processed. |
| **Temperature offset** | Each valve | The `set_climate_temperature_offset` service writes the same offset value to every TRV in the zone individually. A zone with 2 TRVs uses 2 API calls to write and 2 to read the offsets back, and each call counts against your daily limit (100 on the free plan). |
| **Child lock** | Each valve | Each TRV gets its own child lock switch, so you can lock some TRVs and leave others unlocked. |
| **Early start** | Whole room | One switch per zone, applies to all TRVs. |

### Things to Know

**Temperature offset checks every device.** After writing an offset to all TRVs, the integration checks the value of each device again to confirm it was applied, and it stops reading if Tado refuses one of the reads. The `offset_celsius` attribute on your climate entity is updated only when every device accepted the write and every readback agrees. If a device refused the write, the service reports that the offset is unchanged in Tado CE, and if a readback disagrees or is refused, `offset_celsius` keeps its old value until the next offset refresh. If a device did not answer the write, the service says Tado did not answer, reads the first device's offset from Tado and shows that value.

**HomeKit temperature shows the last reporting device.** When HomeKit is connected, temperature events from all TRVs in a zone feed one room value. If two TRVs report slightly different temperatures (common, because they're on different radiators), the displayed value is whichever TRV reported most recently, not an average. The difference is usually small since they're in the same room. The target works differently: each device is tracked on its own, so a target change on any one device shows as the room's target within one refresh. If two devices change to different targets in the same refresh, the room shows the target Tado reports instead.

**API cost scales with device count for offsets only.** Most operations (set temperature, set mode, resume schedule) are zone-level and cost 1 API call regardless of TRV count. The exception is `set_climate_temperature_offset`, which makes 1 write call and 1 readback call per TRV. For a zone with 3 TRVs, that's 6 API calls per offset write, each time the offset is written. The regular poll doesn't change with the number of rooms or valves, it is 1 call for the whole home (see What each call costs under Smart Polling).

### API Calls per Action by Number of Valves in the Room

| Operation | API Calls (1 TRV) | API Calls (2 TRVs) | API Calls (3 TRVs) |
|-----------|-------------------|--------------------|--------------------|
| Regular poll (whole home) | 1 | 1 | 1 |
| Set temperature | 1 | 1 | 1 |
| Set HVAC mode | 1 | 1 | 1 |
| Set Climate Temperature Offset | 2 (1 write + 1 readback) | 4 (2 writes + 2 readbacks) | 6 (3 writes + 3 readbacks) |
| Resume schedule | 1 | 1 | 1 |
| Valve Target write | 0 (HomeKit) or 1 (cloud) | 0 or 1 | 0 or 1 |

---

## Per-Zone Configuration

**Requirement:** None | **Configure menu**

Customize settings for each individual zone via **Settings → Devices & Services → Tado CE → Configure → Zone Configuration**. The entry only shows when Per-Zone Configuration is on (General Settings, Advanced).

> All per-zone settings are in the Tado CE Configure menu. They don't create extra entities.

### Adding or removing a room

Tado CE updates its room list on the next refresh of zone and device details (about hourly, every 4 hours on the 100-call plan) after Tado adds or removes a room, and with a nearly used quota that can wait until the quota resets. Until then Zone Configuration, Turn Off All and the device services work from the last known room list. A room added since then can't be configured until that refresh. A removed room drops out of Zone Configuration and Turn Off All as soon as Tado stops listing it in the zone data, unless Tado returns no rooms at all, in which case Tado CE keeps every room it already knows. Its entities stay on the entity page until two refreshes in a row confirm the room is gone (see below). A Smart Valve Control change for a room that isn't in the stored list is refused with a warning.

When Tado adds a heating, air conditioning or hot water room, Tado CE adds its entities in place after the refresh that first lists the new room, so nothing reloads and the entities you already have stay available. If building a room's entities fails, the next refresh builds that room again. A heating room whose schedule cannot be read yet, for lack of calls, gets no calendar until the next restart of Home Assistant, because reading its schedule takes calls Tado CE didn't have. Press Refresh Schedule to fill the room's schedule, and the calendar entity follows at the next restart. If a room still has no entities, reload Tado CE from its entry on the Devices & services page, or restart Home Assistant.

When a room is removed in Tado, Tado CE waits until two polls in a row show the room in neither the room list nor the zone data, then clears the data it held for that room, stops its Valve Target and Offset Sync controllers, and removes the room's entities and its device from Home Assistant. Your Zone Configuration settings and Smart Comfort history for the room are kept. If Tado lists the room again, Tado CE adds its entities again without a reload and starts its controllers again shortly after, and the data it cleared (schedules, offsets, heating cycles, saved room states) builds up again from fresh data.

When Tado re-uses a room's id for a different type of room, for example a heating room that becomes an air conditioning room or the other way round, Tado CE removes the old type's entities in the same refresh and reloads once, so the new entities take the freed entity IDs instead of numbered copies such as `climate.lounge_2`. Anything you set on an entity that only the old type had (area, name, icon) goes with it, and the new climate entity keeps the old entity ID but starts without those settings.

### Available Settings

Listed in the order they appear in the Configure menu: temperature limits first, heating hardware next, extra sensors, comfort settings, and manual override behaviour last.

**Computed by:** Tado CE. All settings in this table are stored in Home Assistant by Tado CE and applied by it. Nothing is sent to Tado.

| Setting | Description | Applies To |
|---------|-------------|------------|
| **Temperature** | | |
| Minimum Temperature | Minimum allowed temperature (5–25°C) | All zones |
| Maximum Temperature | Maximum allowed temperature (15–30°C) | All zones |
| Surface Temp Offset | Fine-tune the mold risk surface temperature estimate (-5 to +5°C). A positive offset gives a larger margin over the dew point and a lower mold risk, so the warning is less sensitive. A negative offset makes it more sensitive | All zones |
| Reading source (HomeKit or cloud) | Where this zone's room temperature, target and on/off state come from when HomeKit is connected (Automatic, HomeKit, Cloud). It changes what the card shows and doesn't change how many calls Tado CE makes | All zones |
| **Heating** | | |
| Heat Emitter Type | Radiator or Underfloor Heating | Heating zones |
| UFH Buffer | Extra preheat time for underfloor heating (UFH), 0–60 min | UFH zones |
| Adaptive Preheat Mode | Off, Active, or Passive (see [Adaptive Preheat Passive Mode](#adaptive-preheat-passive-mode)) | Heating zones |
| **External Sensors and Valve Control** | | |
| External Temperature Sensor | Use any HA sensor instead of Tado's built-in | All zones |
| External Humidity Sensor | Use any HA sensor instead of Tado's built-in | All zones |
| Show External Readings in Zone Sensors | Make the zone's temperature and humidity sensors show the external sensors, as the climate card does (off by default) | Heating and AC zones |
| Smart Valve Control Mode | Off, Offset Sync (recommended, keeps Tado's own thermostat but corrects it using your sensor) or Valve Target (advanced, Tado CE sets the valve target itself) | Heating zones (with external temp sensor) |
| Offset Sync Minimum Change | How much the offset must change before writing (0.5–3.0°C). A smaller number means more writes, and each write costs 1 call per valve plus 1 to read back | Offset Sync mode only |
| **Comfort** | | |
| Window Type | Window insulation type for the mold risk calculation: Single Pane, Double Pane (the default), Triple Pane or Passive House | All zones |
| **Manual Temperature Override** | | |
| Override behaviour | How long a temperature change made from Home Assistant lasts (Until you resume schedule, Until next automatic change, Timer). Clear it and the zone follows the Override duration select on the Tado CE Hub device | All zones |
| Timer Length (minutes) | Length of the timer when Override behaviour is Timer (15 minutes to 12 hours). Clear it to follow the Override timer select on the hub | All zones |
| Send changes via | Automatic (HomeKit when possible) or Tado cloud | Heating zones |

On AC zones, the Min/Max Temperature fields default to your AC's real hardware floor and ceiling instead of a fixed 5°C/25°C. Any value you set is limited to that hardware limit, so you can't type in a value your unit doesn't support. Heating zones are unaffected. The Minimum Temperature field takes 5 to 25°C and the Maximum Temperature field 15 to 30°C, and a heating room with nothing set uses a maximum of 25°C. Nothing caps it at 25°C if you set a higher value, although Tado CE can't tell whether Tado itself accepts it.

### Override duration options

The options are the same as for the hub's Override duration select, see [Override duration](#override-duration). A zone with no setting of its own follows the Override duration and Override timer selects on the Tado CE Hub device, which start on "Until you resume schedule", and that is the default for new zones. A setting you make here wins for that zone, and clearing the field makes the zone follow the hub again. Automations can still send `next_time_block`, which is treated as "Until next automatic change".

**Send changes via (heating zones).** A target written over HomeKit may not show on a wall thermostat's display (reported on the RU02 wall thermostat), while a write through the cloud does. Set the zone's **Send changes via** to **Tado cloud** and every temperature and mode change on that zone goes through the cloud, so each change costs 1 call, while readings still arrive over HomeKit. The default, **Automatic**, sends changes over HomeKit whenever the six checks under [Where a write goes](#where-a-write-goes) pass. Send changes via is independent of Override duration. Tado cloud with "Until you resume schedule" keeps a change until you resume the schedule, and a zone set to "Until next automatic change" or Timer always uses the cloud.

---

### Share write timing (optional)

**Share write timing** is under **General Settings → Advanced** and is off by default. It is for people who want to help tune the timing windows Tado CE uses after a change, which are currently set from very little data. Turn it on only if you plan to post the file.

When it is on, each time Tado reports on a zone after you changed it from Home Assistant, Tado CE adds one to a count of three things. The first is how long after your change that report started. The second is whether Tado already showed your change, showed something different, or the wait had run out. The third is how the change was sent (HomeKit or the Tado cloud) and the zone type (heating, air conditioning or hot water). The counts are saved in a file of their own, `/config/.storage/tado_ce/write_timing_<home_id>`. The file doesn't exist when you switch the setting on: it appears shortly after Tado CE counts the first change you make from Home Assistant, so change a zone once to start it.

What this does and does not hold:

- It holds no zone names, ids, temperatures or times of individual changes. It also holds the date counting started. The file name carries your Tado home ID, so post what is in the file and leave the path out. Check the file for your home ID and replace it before you post. Say which Tado CE and Home Assistant versions you run when you post it.
- Nothing leaves your system by itself. You decide whether to post the file, so read it before you share it.
- The counts are of Tado's reports, not of your changes: a change that several reports look at is counted once for each report, and "Tado showed something different" is rare on the default settings.
- The counts are kept in a small file in Home Assistant's storage so they survive a restart. Turning the setting off deletes them, and so does removing the integration.

---

## Per-Zone Entity Types

Each zone creates several entity types depending on the zone's capabilities and the features you've enabled. The integration creates them automatically. Most are always on, and one can be switched off in the Tado CE settings.

**Computed by:** Both. Zone Diagnostics (battery, connection, firmware) come from Tado's device information, and Environment Sensors (mold risk, comfort, condensation) and Thermal Analytics (inertia, heating rate, preheat time) are derived by Tado CE from that raw data.

| Entity group | Entities created | Controlled by |
|--------------|------------------|---------------|
| Zone Diagnostics | Battery, connection, heating power sensors | Always on |
| Device Controls | Child lock, early start switches | Always on |
| Boost Buttons | Boost, Smart Boost buttons | Always on |
| Environment Sensors | Mold risk, comfort level, condensation risk | Always on |
| Thermal Analytics | Thermal inertia, heating rate, preheat time sensors | **General Settings → Smart Automations → Thermal Analytics** toggle |

> To hide entities you don't use, **disable the entity in Home Assistant** (Settings → Devices & Services → Tado CE → entity → Disable). Disabling one doesn't change how many calls Tado CE makes, because the integration still works out the values.

**Device-state refresh cadence (Battery, Connection, Firmware version):** these sensors read from Tado's device information, which the integration refreshes on a periodic schedule and whenever it spots a change in your Tado setup. The cadence depends on your daily call limit. With a limit above 200 the refresh is about hourly, so a controller losing its internet connection (error E04, a power cut or a Wi-Fi drop) shows up within roughly the hour. With a limit of 200 or less (the 100-call plan) it is about every four hours to keep the periodic cost under roughly twelve per cent of the daily quota. A refresh runs on the first poll at least that long after the previous one, so with a slower polling interval it can land later: at a 30-minute interval, an hourly refresh can be up to about 90 minutes apart, because the age is only checked on a poll and a poll 30 minutes after the last refresh is just under an hour old. A re-pair or hardware swap triggers an immediate refresh on top of the periodic schedule.

**Low battery notice:** when any device in a room reports a low or critical battery, Tado CE adds one notice for that room under Settings → System → Repairs. It names the kind of device (radiator valve, thermostat) and says how soon to replace the batteries, and it goes away once no device in the room reports a low battery. It uses the same device-info refresh as the Battery sensor, so it can appear or clear up to one refresh after the reading changes. It is on for everyone, with no setting. A room whose valve has a low battery may not heat as it should, so replace the batteries rather than waiting for the notice to clear.

---

## Reset to Defaults

Located at **Settings → Devices & Services → Tado CE → Configure → Reset to Defaults**. Lets you revert tuning parameters without re-entering your Tado account or re-pairing hardware.

**Per-category reset**: resets only the tuning fields for that feature. The feature itself stays enabled so the entities don't disappear:

| Scope | What resets |
|-------|-------------|
| Smart Comfort | Feels-like toggle, window type default, history days |
| External Data Sources | Outdoor temperature entity, boiler flow temperature entity |
| Comfort & Safety | Heat and cold alerts for vulnerable occupants (back to off) |
| Thermal Analytics | Zones selection, history days, minimum cycles, inertia threshold |
| Weather Compensation | All the tuning values listed under [Weather Compensation](#weather-compensation) |
| Internet Bridge | Bridge serial and bridge auth code, and it turns the bridge and Weather Compensation off (re-enter the credentials and turn both back on to use them again). Reset Everything, below, keeps the credentials |
| HomeKit | Cloud Data Refresh (pairing credentials are preserved) |
| Polling, Delays & Defaults | Day/night start hours, custom intervals, presence/weather/mobile minimum waits, refresh delay, API history retention, smart actions debounce, device sync delay, frequent mobile sync, hot water timer default. Custom intervals go back to automatic, which can change how many calls Tado CE makes |

**Reset Everything** turns every feature toggle OFF except the Internet Bridge (which keeps its current setting while its serial and auth code are kept), so the entities of those features are removed on the next reload, then applies all default tuning values. **Preserves**:

- Your Tado account (refresh token, home ID)
- Internet Bridge credentials (if previously entered)
- HomeKit pairing credentials (if previously paired)

After resetting everything, you'll need to re-enable the features you want from General Settings, but you don't need to re-authenticate or re-pair.

### What's NOT covered

**Per-zone configuration** (external sensors, Smart Valve Control, override behaviour, temperature limits) is **not** included in the Reset to Defaults scope. Per-zone settings are kept because they take time to set up again. To reset a zone, open **Zone Configuration → (zone)** and change the values back manually.

### Safety behaviour

- Confirmation step: the final "Confirm Reset" screen describes exactly what will be wiped and what's preserved
- A per-category reset never switches a feature on or off
- HomeKit pairing credentials and your per-zone configuration are preserved

---

## Configuration Scenarios

### Scenario 1: Small Apartment (1–2 rooms, 100 calls/day)

The call count below is for the 100-call plan. At default settings it doesn't change between 1 and 2 rooms, because a poll is 1 call for the whole home.

```yaml
Adaptive Polling: Enabled (default)
Smart Comfort: Disabled (it makes no Tado calls either way)
Weather Sensors: Disabled (each weather refresh is 1 call)
Mold Risk: Enabled (important for small spaces)
Window Type: Double Pane

Expected: roughly 63 calls/day on the default settings (no HomeKit, nothing optional on), polling about every 14 to 33 minutes by day
```

### Scenario 2: Large House (5+ rooms, 1000+ calls/day)

The plan sets the range below, not the room count. Scenario 6 turns on more optional features and uses more.

```yaml
Adaptive Polling: Enabled
Smart Comfort: Enabled
Weather Sensors: Enabled
Mold Risk: Enabled
Window Type: Per-zone (mix of double/triple)
Outdoor Temp: a Home Assistant weather entity (Advanced Settings → External Data Sources)

Expected: ~300–800 calls/day, polling ~5–10 min
```

### Scenario 3: Energy Optimization Focus

```yaml
Smart Comfort: Enabled (for preheat advisor)
Thermal Analytics: On (General Settings → Smart Automations), watch Preheat Time and Heating Rate
Key sensors: _preheat_time, _historical_deviation, _heating_rate
Automations: Preheat before schedule, reduce when warmer than usual
```

### Scenario 4: Mold Prevention Focus

```yaml
Mold Risk: Enabled
Window Type: Accurate setting per zone
Outdoor Temp: recommended (the wall-surface estimate needs it)
Key sensors: _mold_risk, surface_temperature (attribute), _comfort_level
Automations: Alert when the Mold Risk Indicator is above 70%, auto-ventilation (the Mold Risk insight fires earlier, once the room air is within 7°C of the dew point)
```

### Scenario 5: Low Quota (100 calls/day) Detailed

The day and night hours and the custom intervals are under Advanced Settings → Polling, Delays & Defaults, and day runs from 07:00 to 23:00 by default.

```yaml
Day Start: 7, Night Start: 23
Custom Day Interval: 30 min
Custom Night Interval: 120 min
Weather: Off, Mobile Tracking: Off, Home Presence: Off
Smart Comfort: Off, Schedule Calendar: Off

Day (16h): 32 polls × 1 call = 32 calls
Night (8h): 4 polls × 1 call = 4 calls
Zone and device refresh (at least 4h apart): at most 6 × 2 extra calls = 12 calls
Total: ~48 calls/day (about half the quota left for manual changes)
```

### Scenario 6: High Quota (1000 calls a day) All Features

```yaml
Custom Intervals: Empty (use adaptive)
Weather: On, Mobile Tracking: On, Frequent Mobile Sync: On, Home Presence: On
Device Offsets: On, 5 heating rooms
History Days: 30

Each poll: 3 calls (zone states, home state, mobile devices), for the whole home and not per room, plus 1 weather call about every 30 minutes
Zone and device refresh (at most hourly): up to 24 × 2 calls = 48
Device Offsets: 5 calls for the daily read of 5 heating rooms, plus 1 drift call every 30 minutes, up to 48

Expected: roughly 630 to 730 calls/day, polling every 5 to 6 minutes by day on the 1000-call plan
```

The number of rooms changes only the offset reads here, and a poll costs the same on 2 rooms as on 12. The total is worked out from those figures and moves with the interval the adaptive polling picks, so it can't be exact. Turn Heating Circuit Control on as well and every refresh costs 1 call plus 1 per heating room (6 more calls per refresh with 5 heating rooms), so the adaptive polling stretches the interval to stay inside the same quota.

### Scenario 7: Mixed Zone Types (Heating + AC)

| Feature | Heating Zones | AC Zones |
|---------|---------------|----------|
| Thermal Analytics | Available | AC zones do not report heating power |
| Smart Comfort | Heating patterns | Cooling patterns |
| Condensation Risk | Indoor dew point against the window's inner surface | Outdoor dew point against the outer surface |
| Weather Impact | Moderate | High (solar gain) |

### Scenario 8: Boiler Flow Temperature (often OpenTherm)

The `sensor.tado_ce_boiler_flow_temperature` sensor appears when Tado reports a flow temperature for your home or you bind a flow temperature entity. Watch flow temp alongside zone heating rates to spot boiler issues. The 45°C below is an example, because boilers differ and condensing boilers run lower on purpose.

```yaml
automation:
  - alias: "Alert: Low Boiler Flow Temperature"
    trigger:
      - platform: numeric_state
        entity_id: sensor.tado_ce_boiler_flow_temperature
        below: 45
        for:
          minutes: 30
    condition:
      - condition: template
        value_template: "{{ states('climate.living_room') == 'heat' }}"
    action:
      - service: notify.mobile_app
        data:
          title: "Low Boiler Flow Temperature"
          message: "Flow temp: {{ states('sensor.tado_ce_boiler_flow_temperature') }}°C"
```

---

## Actionable Insights

**Requirement:** None | **Always Enabled**

Tado CE looks at your rooms and tells you what needs doing, such as low batteries, mold risk or a cold room.

### How Insights Are Grouped and Ranked

#### Summary
The Home insights sensor summarises by action, for example `"Replace batteries: Guest, Lounge — Mold risk: Bedroom"`, and not by a count such as "3 actions needed across 2 zones".

The top-priority insight drives the summary text, and actions are grouped by type across zones.

#### Correlation / Deduplication
Related insights within a zone are automatically merged into a single action:
- Mold risk + humidity trend + condensation → single "humidity problem" action
- The correlation groups are built into the integration and can't be changed in settings
- Cross-zone insights excluded from correlation

#### History & Trending
Persistent tracking of insight appearance/disappearance (survives HA restarts):
- Stored in `.storage/tado_ce/insight_history_{home_id}`
- Duration-aware messages appended to recommendations ("persisting for 3 days")
- The `weekly_digest` attribute is a short trend text that compares the last 7 days with the 7 days before, with how many insights there were, whether that is up or down, and which are new or resolved
- Entries older than 30 days are removed

#### Priority Escalation
Auto-escalation rules based on persistence duration:
- Battery low starts at high and becomes critical after 14 days; a critical battery is critical from the start
- Mold risk: high after 3 days, critical after 7 days
- Condensation: high after 3 days
- Device connection lost: critical after 2 days
- Heating anomaly: critical after 1 day
- Humidity trend: high after 5 days
- Heating off in a cold room: high after 2 days
- Frost risk: high after 1 day, critical after 3 days
- A warning only gets more serious, never less, and tops out at Critical
- The escalation rules are built into the integration and can't be changed in settings

#### Health Score
Numeric 0-100 score reflecting overall home health:
- It starts at 100 and takes off 25 for each Critical insight, 15 for each High, 8 for each Medium and 3 for each Low, and it never goes below 0
- Exposed as `insight_health_score` attribute on Home Insights sensor
- 100 = no active insights, lower = more/worse issues

### Home Insights Sensor

`sensor.tado_ce_home_insights` (hub-level aggregation):

- **State**: Number of action lines after related insights are grouped (integer)
- **Attributes**: `summary`, `top_priority`, `insight_health_score`, `actions_needed`, `persistent_insights`, `cross_zone_insights`, `weekly_digest`

### Zone Insights Sensor

`sensor.{zone}_insights` (per-zone insights):

- **State**: Number of active insights for this zone
- **Attributes**: `top_priority`, `top_recommendation`, `insight_types`, `recommendations`
- **Icon**: changes with the highest priority

### Insight Types

**Zone-level insights:**

| Insight | Priority | Trigger |
|---------|----------|---------|
| Mold Risk | Critical/High/Medium | The room air is less than 7°C above the dew point (Critical under 3°C, High under 5°C, Medium under 7°C). The wall-surface estimate drives the Mold Risk sensor, not this insight |
| Comfort Level | Critical/High/Medium | Room below 18°C or above 26°C (the hot side fires even with heating off). Heat priority follows the feels-like heat-index band: Danger = High, Extreme Danger = Critical, milder heat = Medium |
| Battery Low | High/Critical | Device battery LOW (High) or CRITICAL (Critical) |
| Device Offline | High | Connection lost |
| Preheat Timing | Medium | Preheat time exceeds schedule gap |
| Heating Anomaly | High | Heating power 80% or more but temperature change under 0.5°C for 60+ min |
| Condensation Risk | Medium/High/Critical | AC zone condensation detected |
| Heating Off Cold Room | High | Heating off and the room 3°C or more below its target |
| Poor Thermal Efficiency | Medium/High | The room has 5 or more heating cycles, and thermal inertia is above 60 min or the heating rate is below 0.5°C/h |
| Schedule Gap | Medium | The heating is off for 6 hours or more in the schedule |
| Humidity Trend | Medium | At least 6 readings with humidity 10 points or more above its recent average |

**Home-level insights (in `sensor.tado_ce_home_insights` only):**

| Insight | Priority | Trigger |
|---------|----------|---------|
| Cross-Zone Mold | High | 3+ zones with Medium+ mold risk |
| Cross-Zone Condensation | High | Multiple zones with condensation |
| Cross-Zone Efficiency | Low | 2 or more rooms, with the slowest heating rate under half the average |
| Temperature Imbalance | Low | 4°C or more between rooms |
| Humidity Imbalance | Medium | 15 points or more of humidity between rooms |
| Away Heating Active | High | Away mode but heating still active |
| Home All Off | Medium | The home is Home, every room is off and the coldest room is 2°C or more below its target |
| Frost Risk | Critical | Outdoor temperature at 3°C or below |
| Geofencing Offline | Medium | Mobile device for geofencing offline |
| API Usage Spike | Medium | This hour's calls are at least 2 times the hourly average |
| API Quota Planning | Medium/High | Your calls are on course to run out 6 hours or more before the daily reset (High at more than 12 hours) |
| Weather Impact | Medium | Outdoor temp >5°C below 7-day average |
| Boiler Flow Anomaly | Medium/High | Boiler flow temp above 60°C while no zone asks for more than 20% heat (Medium, skipped while hot water is on, since the hot water tank reheating looks the same), or below 30°C while a zone asks for more than 80% (High). Uses Tado's reading when a bridge reports it, otherwise a bound external entity |
| Ventilation Opportunity | Low | The wettest room's air holds clearly more water than the air outside, at least 2.0 g/m³ more than this home's usual gap (6 or more readings; requires an Outdoor Temperature Entity bound under Advanced Settings → External Data Sources) |

### Recommendation Attributes

These sensors include a `recommendation` attribute with advice:
- `sensor.{zone}_mold_risk`: specific humidity/temperature changes needed
- `sensor.{zone}_comfort_level`: context-aware (considers if HVAC is active)
- `sensor.{zone}_condensation_risk`: condensation prevention
- `sensor.{zone}_battery`: battery replacement reminders
- `binary_sensor.{zone}_connection`: device troubleshooting (also exposes `last_seen` and `offline_minutes` for offline-duration automations)
- `sensor.tado_ce_api_status`: quota management suggestions

The attribute is blank when there is nothing to do.

### Usage Scenarios

#### Example 1: Dashboard Overview

```yaml
type: entities
entities:
  - entity: sensor.tado_ce_home_insights
    name: "Active Insights"
  - type: attribute
    entity: sensor.tado_ce_home_insights
    attribute: top_priority
    name: "Top Priority"
  - type: attribute
    entity: sensor.tado_ce_home_insights
    attribute: summary
    name: "Summary"
```

#### Example 2: Alert on Critical Insights

```yaml
automation:
  - alias: "Alert: Critical Home Insight"
    trigger:
      - platform: state
        entity_id: sensor.tado_ce_home_insights
        attribute: top_priority
        to: "Critical"
    action:
      - service: notify.mobile_app
        data:
          title: "Critical Home Issue"
          message: >
            {{ state_attr('sensor.tado_ce_home_insights', 'summary') }}
```

---

## Settings Configured in the Tado App, Not Tado CE

Some settings that affect your heating system can only be changed in the Tado app. They are listed here because users commonly look for them in Home Assistant and cannot find them. Tado doesn't let other apps change most of them, and the two exceptions are marked in the table (schedule blocks and the device offset). Tado CE can read some of these values and use them internally, but cannot write them back.

| Setting | Where in the Tado app | What it controls |
|---|---|---|
| **Smart Schedule** (time blocks, setpoints, modes) | Rooms & Devices → [Room] → Schedule | Zone heating schedules. Tado CE can read and refresh schedule data, and for a heating room the `set_climate_schedule_blocks` service replaces the blocks of one day type of the active timetable. It cannot create a new timetable. |
| **Away temperature per zone** | Rooms & Devices → [Room] → Settings → Away temperature | The target temperature applied when the home switches to Away mode. Tado CE reads the resulting state but does not expose this as a writable field. |
| **Open Window Detection timeout** | Rooms & Devices → [Room] → Open Window Detection → Duration | Per-zone timeout (in seconds) used when Tado's own open-window detection triggers. Tado CE's `set_climate_open_window_mode` service uses this as the duration when your automation doesn't give one. The value itself is not writable via the integration. |
| **Open Window Detection sensitivity** | Rooms & Devices → [Room] → Open Window Detection → Sensitivity | How sensitive Tado's own open-window algorithm is. |
| **Hysteresis / Acceptance Range** | Rooms & Devices → [Room] → Settings → Acceptance range | How close to the target temperature the TRV must get before it stops heating. Tado manages this per zone, and Tado CE can neither read nor change it. Tado CE's Weather Compensation also has a Hysteresis setting, which is separate. |
| **Minimum On/Off Time** | Rooms & Devices → [Room] → Settings → Minimum run time | The minimum duration a heating cycle must run (or stay off) before switching state. Tado manages this server-side; it is not exposed to the integration. |
| **Early Start lead time** | Rooms & Devices → [Room] → Settings → Early Start | Early Start can be switched on or off in the Tado app, or with Tado CE's Early Start switch, which changes the same Tado setting. A change made in the Tado app shows in Tado CE after you press Refresh Zone Capabilities. The actual lead time (how many minutes ahead Tado begins heating) is computed by Tado's algorithm from the zone's heating profile and is not configurable or readable via Tado CE. |
| **Smart Schedule preheating level** | Rooms & Devices → [Room] → Schedule → [Time block] → Preheat | How aggressively Tado preheats before a scheduled block. Set per schedule block in the Tado app; not exposed via the API. |
| **Geofencing (auto home/away switching)** | Settings → Presence → Geofencing | Whether Tado switches the home between Home and Away based on registered device locations, and which devices participate. Tado CE can read the resulting presence state and lock/unlock it via the Presence Mode selector, but cannot configure geofencing itself. |
| **Device offset (TRV temperature calibration)** | Rooms & Devices → [Room] → [Device] → Offset | A fixed temperature offset stored on the TRV hardware (-9.9 to +10 °C). Tado CE can write the offset (Offset Sync, and `set_climate_temperature_offset`), and the Tado app can too. To clear or check the raw value before enabling Valve Target Mode, use the Tado app. Tado can also change this value itself. |
| **Energy IQ meter unit** | Energy IQ → Energy Settings → Meter unit | The billing unit (m³ for gas, kWh for electricity) applied to readings submitted via `tado_ce.add_meter_reading`. Tado applies this unit server-side; it can only be set in the Tado app. |
| **Zone name** | Rooms & Devices → [Room] → Settings → Room name | The display name of a zone. Tado CE reads this and uses it as the entity name; Tado CE has no way to rename it in Tado. You can rename the entity in Home Assistant, which doesn't change the name Tado holds. |
| **Room and device assignments** | Rooms & Devices | Which TRVs, sensors, and extension kits belong to which room. Zone membership is set during Tado device setup and cannot be changed via the integration. |

---

## Troubleshooting

### Thermal Analytics Shows "Unknown"

**Causes:** Zone doesn't report heating power, not enough cycles (3 by default for the metrics, 5 for Confidence), heating always on (no complete cycles).

**Solution:** Check `sensor.{zone}_heating` exists, wait 2–3 days, verify `cycle_count` attribute > 0, ensure heating turns on/off regularly.

### Inaccurate Thermal Analytics Values

**Causes:** Low confidence (below 70%), recent room changes, external heat sources.

**Solution:** Wait until the room has at least 5 usable heating cycles, when the Confidence sensor starts showing a value, and keep the heating schedule steady so the cycles are comparable. Avoid room changes during data collection.

### Heating Efficiency >200%

This is normal. It means free heat from solar gain, cooking, appliances, or people. No action needed, and you could reduce the target to save energy.

### Mold Risk Uses the Room Temperature Instead of a Wall Estimate

**Causes:** Outdoor temperature entity not configured, sensor unavailable, window type not set.

**Solution:** Configure outdoor temp entity, verify sensor works, set window type. Check the `temperature_source` attribute, which should show `surface_estimation` (it shows `room_average` while the outdoor entity is missing).

### Adaptive Polling Too Slow

**Causes:** Low remaining quota, custom interval too high, many zones consuming quota.

**Solution:** Check `sensor.tado_ce_api_usage` (`sensor.tado_ce_hub_api_usage` on a fresh install), disable custom interval for pure adaptive, disable optional features.

Rooms don't slow the regular poll, which is 1 call for the whole home. Each heating room adds calls only to the daily offset read (1 per heating room), to each offset write (1 per valve plus 1 to read back), and to the refresh of zone and device details when Heating Circuit Control is on. See What each call costs under Smart Polling.

### Smart Comfort Sensors Not Appearing

**Causes:** Not enabled, integration not restarted, not enough historical data.

**Solution:** Enable "Smart Comfort Analytics" in Configure, restart HA, wait 24–48 hours.

### API Rate Limit Exceeded

**Causes:** Too many manual actions, polling too short, too many optional features, multiple HA instances, or Tado's servers temporarily limiting requests during setup.

**Solution:** Increase polling intervals, disable optional features (Weather, Mobile Tracking), wait for reset (`sensor.tado_ce_api_reset`), ensure single HA instance. If you see "Tado's servers are temporarily limiting requests" during setup, wait a few minutes and try again. The integration retries automatically with backoff.

### Schedule Calendar Not Showing Events

**Causes:** Not enabled, no schedules in Tado app, or Tado CE didn't have the calls to read a room's schedule at setup.

**Solution:** Enable "Schedule Calendar", restart HA, verify schedules exist in Tado app.

### Boiler Flow Temperature Does Not Appear

**Causes:** Tado isn't reporting a flow temperature for your boiler connection, or there is no Internet Bridge to relay it to Tado's cloud.

**Solution:** Check the Tado app for flow temperature data. Without a bridge, bind your boiler gateway's own flow-temperature sensor instead: Advanced Settings → External Data Sources → Boiler Flow Temperature Entity.

### Bridge API Sensors Showing "Unknown"

**Causes:** Bridge credentials invalid, bridge offline.

**Solution:** Verify credentials in Configure → Advanced Settings → Internet Bridge, check bridge is online. Enable debug logging:

```yaml
logger:
  default: info
  logs:
    custom_components.tado_ce.bridge_api: debug
    custom_components.tado_ce.sensor_bridge: debug
    custom_components.tado_ce.coordinator: debug
```

Look for `Bridge API full response` in logs to verify the API is returning data.

### Device Tracking Not Working

**Causes:** Not enabled, geo-tracking not enabled in Tado app, no mobile devices registered.

**Solution:** Enable "Mobile Device Tracking", enable geo-tracking in Tado app, wait for the next refresh of zone and device details (normally an hour or more after the last one, 4 hours or more on the 100-call plan).

### Temperature Offset Not Applying

**Causes:** Offset attribute not enabled, value out of range, service call failed.

**Solution:** Enable "Device Temperature Offsets" in Configure (General Settings, Tado Features), verify offset within range (-9.9 to +10°C), check HA logs.

### Preheat Advisor Shows 0 Minutes

**Causes:** Already at target, heating rate unknown, next schedule temp same as current.

**Solution:** Check current vs next schedule temp, wait for thermal analytics data (3 cycles by default for the metrics, 5 for Confidence), and check that the Preheat Time sensor shows a value for the room, because the Advisor uses the same estimate.

---

## Related Documentation

- [ENTITIES.md](ENTITIES.md): Complete entity reference
- [README.md](README.md): Installation and setup
- [ROADMAP.md](ROADMAP.md): Planned features and ideas

