# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).


## [5.0.0-beta.3] - 2026-12-12

What is different from 5.0.0-beta.2, most important first.

### Breaking changes

- **Removing the integration now deletes what it saved for that home (breaking).** Until now, removing Tado CE left its saved data on disk, so adding the same home again brought back old heating cycles, schedules, zone settings and the HomeKit pairing. Deleting the entry now removes all of it, including the `.json.migrated` files that a 3.x to 4.x upgrade left behind (if two entries use the same home, the saved data and the repair notices stay until the last one is deleted; if one saved file cannot be deleted, the others are still deleted and the log names the file that failed), and the next setup starts empty and rebuilds from Tado. Old 3.x `.json` files that were never converted, and the empty `tado_ce` folder in `.storage`, stay. Reconfigure to another home deletes the old home's saved data the same way, once the reload has finished, unless another entry still uses that home or the old entry is still running after a reload that did not complete. If you use HomeKit, pair the bridge again after adding the home back. Restarting, reloading and upgrading delete nothing, except that the saved write timing counts go at every start while Share write timing is off. The two leftover files that belong to no single home go when no other Tado CE entry is left, which includes Reconfigure to another home on the only entry.

### What behaves differently

- **Signing in to Tado now carries on by itself once you approve.** Adding the integration, signing in again and Reconfigure used to show a link and a Submit button, and you had to press Submit after approving in Tado. They now show a progress screen that waits for Tado and moves on as soon as you approve, and it gives up when the sign-in code runs out. If Tado does not confirm, you get a Submit button to try again. That retry starts a new sign-in, so approve the new link once more.
- **Device Temperature Offsets now reads every room's offset once a day instead of every hour** ([#417](https://github.com/hiall-fyi/tado_ce/issues/417) - @apilone) — The hourly full refresh used to ask Tado for each room's valve offset, one call per heating room. It now does that after setup or a restart, once after local midnight, and whenever a room's offset is missing. In between, the refresh that checks one room every 30 minutes keeps `offset_celsius` current, and Offset Sync works from the value it last wrote. A home with 10 heating rooms saves about 200 calls a day on a plan above 200 calls a day, where the full refresh ran every hour, and about 50 calls a day on the 100 call plan, where it ran every 4 hours. A home with one room sees no change. An offset changed in the Tado app can take longer to show, a few hours on a home with many rooms and at the latest until midnight. The automatic polling interval no longer reserves calls for an hourly offset read, so on the 100 and 1,000 call plans with Device Temperature Offsets on it can be shorter.
- **The Confidence sensor now says how accurate the room's preheat estimate has been, and Preheat Time uses a steadier estimate.** Confidence used to mix the number of heating cycles with how much their timing varied, so a room with plenty of cycles could score lower than one with a few. It now predicts each recent heating cycle from the room's other cycles and shows how close those predictions were to what the room did, so 100% means the estimate matched every time. Below 5 usable heating cycles the sensor reads unknown. A heating cycle that raises the room by less than 0.5°C is a top-up and doesn't count, so a room that mostly tops up a fraction of a degree reads unknown until it has 5 real cycles. Its advice text no longer says that more cycles will raise it, and when the score stays low it suggests checking the room's radiator valves, for example the lockshield valve, and the water flow. Preheat Time is now the temperature gap times the room's typical minutes per degree, taken as the median of its recent cycles so one unusually slow cycle no longer drags it. On the home this was tested on, Confidence came out between about 50 and 90% rather than near 100%, and a room with fewer than 5 such cycles read unknown. Thermal Inertia and Heating Rate now count only those heating cycles too, see the next bullet. A room with no heating cycle that raised it by at least 0.5°C has no Preheat Time estimate, so its Preheat Time, Heating Rate and Thermal Inertia show as unavailable, and Preheat Time no longer adds the room's inertia time. The `confidence_score` attribute of those three sensors is now empty instead of 0 when there is nothing to base it on, and the `cycle_count` and `completed_count` attributes still count every stored cycle, top-ups included.
- **The Refresh Schedule button now checks your remaining calls for the whole schedule read.** A press reads the room's active timetable and one block per day type, so it spends 2, 4 or 8 calls for a one-day, three-day or seven-day timetable, but the quota reserve was checked for one call. With only a few calls above the reserve, a press could go ahead and spend into it; it now stops with the usual low-quota message when the read would not fit. A room whose timetable type Tado CE has not stored yet is checked as seven-day, so it can be refused a few calls earlier than a one-day room would be.
- **A room you add in Tado now gets its entities without reloading Tado CE.** When Tado listed a new room, or a room you had removed came back, Tado CE reloaded itself once so that room's entities could be built, which restarted every entity of the integration. The new room's climate card or water heater, sensors, binary sensors, buttons, switches and heating circuit select are now added in place at the next refresh. A room that was moved to a different room or changed type in Tado still reloads once, because its existing entities have to be replaced. If building or adding a room's entities fails, the next refresh builds that room again with its buttons and sensors, including when Tado CE's first build of the room's sensors failed at start-up. An entity that Home Assistant itself fails to add, for example because its setup raises, is logged by Home Assistant and is not built again until the next restart. A room whose schedule cannot be read yet, for lack of calls, still waits for the next restart to get its calendar. If Tado has no Internet Bridge when Home Assistant starts and one appears later, its Bridge connected sensor is now added together with the next new room instead of waiting for a restart, and so is a boiler flow temperature sensor that Tado had no flow data for at setup. The log no longer promises that thermal analytics sensors will be created on the next reload for a room whose heating cycle tracking is not running; it says no thermal analytics sensors are created for it.
- **The Preheat Advisor now works out its preheat minutes the same way as Preheat Time.** It used to divide the temperature gap by the room's average heating speed, so it could show a different start time from the Preheat Time sensor in the same room. It now uses the same estimate (the gap times the room's usual minutes per degree), still adds the underfloor buffer and still stops at 4 hours. A room that has an estimate now gets an Advisor time even when its average heating speed is too low to divide by, and a room without enough heating history keeps the old calculation. The Advisor's `heating_rate` attribute now shows the rate that gives those minutes, and its `confidence` counts only heating cycles that raised the room by at least 0.5°C. Preheat Now and Adaptive Preheat follow the Advisor's start time, so they start earlier or later with it.
- **The Heating Rate and the Thermal Inertia now count only heating runs that raised the room by at least half a degree** ([Discussion 422](https://github.com/hiall-fyi/tado_ce/discussions/422) - @kamilvanbuuren) — Short top-up runs of a fraction of a degree used to be averaged in, so a room could show 20 °C/h next to a Preheat Time that assumed a few degrees an hour. The Heating Rate is now 60 divided by the room's median minutes per degree, the same figure Preheat Time uses, and the Thermal Inertia averages the time to the first rise of those runs that have one. Rooms that showed an inflated rate now show a lower one, so the Smart Boost buttons run longer for them and the slow heating insight can appear. A room with only short top-ups and no full run shows the Heating Rate and Thermal Inertia as unavailable until one full run is stored.
- **The poor thermal efficiency insight no longer waits for the Confidence sensor.** It appears once the room has 5 heating cycles in its cycle history (7 days by default) and its inertia or heating rate looks poor, instead of being held back while the old Confidence score was under 50%.

### Features

- **Two new services read and change a heating room's schedule.** `tado_ce.get_climate_schedule` returns the schedule Tado CE already holds for the room, without calling Tado, and both services refuse with "press Refresh Schedule and try again" when none is held yet. `tado_ce.set_climate_schedule_blocks` replaces one day of the room's active timetable with the blocks you give it, after checking them. The blocks must run from midnight to midnight with no gaps, each at least 15 minutes long and on a 15 minute grid, with temperatures inside the room's minimum and maximum in steps of 0.5, or `off`. The service reads the room's active timetable first, and if Tado does not answer that read it sends nothing and says the schedule is unchanged. If Tado does not answer the change itself, the service says it cannot tell whether it went through and reloads the room's schedule. After a change Tado accepts, the calendar and the features that follow the schedule use the blocks you wrote even when the reload that follows fails, and the service answers with that day in the format Tado stores it. Air conditioning and hot water rooms are refused for now. A change checks the quota reserve once, for the worst case of 18 calls: the timetable read, a second read of the schedule in case the timetable type was changed in the Tado app, the write and the reload of the schedule.
- **A zone option makes the room's temperature and humidity sensors show the external sensors.** Turn on Show External Readings in Zone Sensors in the zone's External Sensors and Valve Control options. With an external temperature or humidity sensor set for the zone, the matching sensor then shows that reading, as the climate card does, and its `data_source` attribute says `external`, while `last_homekit_update` is left empty because the reading did not come from HomeKit. The option is off by default and is available for heating and air conditioning rooms. Smart Valve Control, Offset Sync and the mould risk, dew point and comfort sensors still use Tado's own reading, and if the external sensor becomes unavailable the zone sensor keeps its last value until the next refresh.
- **Air conditioning rooms get their own Resume Schedule button.** Press it to hand that room back to its Tado schedule without using Resume All Schedules or a service call. Heating and hot water rooms do not get one.
- **Each heating room has an Early Start Active sensor that is on while Tado preheats the room** ([#405](https://github.com/hiall-fyi/tado_ce/issues/405) - @oscahie) — The built-in Tado integration has an Early start binary sensor for this and Tado CE had nothing to match it, so a dashboard icon that lit up during a preheat could not be moved over. `binary_sensor.<room>_early_start_active` (the room name can appear twice, as in `binary_sensor.lounge_lounge_early_start_active`, when the room's device sits in an area of the same name) is on while Tado reports that it is preheating the room, and its `end` attribute holds the time Tado gives for the end of the preheat. It is built for every heating room that has an Early Start switch, so air conditioning and hot water rooms do not get one. It shows what Tado reported at the last refresh, so it can lag a preheat by up to one refresh, and it is unavailable until the first refresh after a restart. It is not the Preheat Now sensor, which is Tado CE's own advice on when to start heating. It was checked on two heating rooms of one home, a thermostat-led room and a valve-only room, and both showed the same data while preheating.
- **Tado CE is now translated into Basque** ([#435](https://github.com/hiall-fyi/tado_ce/pull/435) - @jokinzengotita) — A Home Assistant set to Basque (Euskara) can now show the setup and options screens, the entity and service names, the selector options, the error messages and the repair texts in Basque. The translation covers every string of this release.

### Bug fixes

#### Services and automations

- **Services that change something in Tado now say when Tado did not answer.** The away configuration, deactivate open window, temperature offset and turn off all climate zones services, the climate card's preset and the Presence Mode select used to report "the cloud rejected the call" or "failed" when the answer never came, although Tado may have applied the change. They now say Tado did not answer in time and that they cannot tell, and the services do not keep the value they tried to write. The preset card goes back and asks Tado for the current state. The Presence Mode select and the child lock switch keep your choice on screen and read from Tado straight away, so the next refresh shows what Tado holds. The offset service reads the first thermostat's offset again. Turn off all climate zones reports the rooms that did not answer even when the other rooms switched off. A change Tado refuses keeps its own message.
- **A temperature offset that only some of a room's thermostats took is no longer reported as done.** If one thermostat of a room accepted the offset and another refused it or did not answer, the service reported success and the room could show an offset that one thermostat did not hold. The service now reports that the offset is unchanged in Tado CE and keeps the old `offset_celsius`, and it updates `offset_celsius` only when every thermostat accepted the write and the readbacks it got agree to within 0.05°C. After a refusal it stops reading back further thermostats. If one thermostat did not answer, the service reads the first thermostat's offset from Tado and shows that. A room with two thermostats now costs 4 calls for an offset write and a room with three costs 6.
- **A request that may have reached Tado is no longer sent a second time, and the meter reading service says when it cannot tell.** When Tado did not answer a `POST` (the meter reading, identify device, open window), Tado CE sent it again, up to three attempts in total, so a reading that had been saved could be submitted again. Only a connection that failed before anything was sent is retried now. If the answer to `add_meter_reading` gets lost, the service says it cannot tell whether the reading was saved, so check it in the Tado app before you submit it again, and the open window service says the same about the window state. A single lost answer to a request that is not sent again no longer marks Tado as unreachable.
- **The schedule block service checks the day type against the timetable Tado holds now, and reserves calls for the worst case.** After you switched a room to a seven day timetable in the Tado app, `tado_ce.set_climate_schedule_blocks` with a `monday` block was refused with the name of the old timetable. It now reads the live timetable first and checks the day type against it. With Quota Reserve on, it reserves 18 calls and the timetable switch service 9, which is what they can spend when the timetable changed in the Tado app, where they used to reserve less and could spend into the calls kept for manual changes. The turn off all climate zones error no longer says "rejected every call" when a room simply did not answer.
- **The open window mode, restore previous state and resume schedule services now show the new state on the card straight away.** Until now the card kept showing the old state for up to about 15 seconds after one of these services ran, because the card only changed once the next refresh had read the result back. The card now shows the new mode and target at once, and goes back to the old state if Tado rejects the change. When one of these services fails, you now get the same "The change may not have reached Tado" message the card uses, and it no longer names the zone. The open window mode and restore previous state services also drop a temperature change from the card that is still waiting to be sent, and end a change held over HomeKit for that room, so neither can overwrite what the service writes.
- **The Resume All button and the turn off all climate zones service now show the new state on the cards straight away.** Until now each room's card kept its old state for up to about 15 seconds after you pressed Resume All or called turn off all, because the card only changed once the next refresh had read the result back. Each room now shows Auto (or Off for turn off all) at once, and goes back to what it was if Tado refuses the change for that room. On a room whose climate entity is not loaded, Resume All now treats any lost connection to Tado like a timeout, checks what Tado holds and counts that room as not resumed.
- **Switching a room's timetable no longer says the room kept its old one when Tado did not answer.** If Tado took too long or the connection dropped, the service said the room kept its current timetable, although Tado may already have switched it. It now says the outcome is unknown and reloads the room's schedule, so the calendar shows what Tado holds.

#### Home and Away

- **With Home State Sync off, State Restore now notices Tado going from Away back to Home.** It only looked at the answer Home State Sync fetches, which is empty when the setting is off, so a return detected by the Tado app or by geofencing never cleared the states captured before Away. Those captures could then be restored over the Home schedule. It now reads the same Home or Away answer as the rest of the integration.
- **Choosing Auto on the Presence Mode select no longer shows an old Away you set from Home Assistant.** With Home State Sync off, the card carried over the last answer set from Home Assistant, so after Tado had gone back to Home it could still show Away until the next refresh. Auto now shows the Home or Away that Tado reports for your rooms, and keeps the old behaviour only when the rooms report none. The select itself also reads the rooms when there is no home state to read, so with Home State Sync off it shows Home or Away when your rooms report a manual override and Auto otherwise, instead of keeping what it showed before.

#### Messages, languages and logs

- **Log lines that Home Assistant cannot format now have tokens and personal details masked too.** A line with a mismatched format, for example a missing argument, used to skip the masking, so its message and any traceback went to the log as written. The message, every argument, the traceback and the stack are now masked like any other line.
- **The log now says when a heating cycle was ended at startup because its last reading was too old.** If the running cycle's last reading was more than 30 minutes old when Home Assistant started, the cycle is ended instead of resumed. That used to be logged at debug level only, so it never appeared in a normal log. It is now logged at info level.
- **Home Assistant 2026.12 no longer logs a deprecation warning for the room devices, the Heating Schedule device, the Tado CE hub and the Internet Bridge.** Tado CE built those devices by unpacking one of Home Assistant's device objects, which 2026.12 deprecates and warned about in the log. They are now built from plain values, with the same names, identifiers and parent devices, so nothing changes on the device pages.
- **The Dutch text is revised across the whole file** ([#430](https://github.com/hiall-fyi/tado_ce/pull/430) - @JelleKoster) — A review of the whole Dutch translation and of the v5.0.0 strings. The target temperature reads `Doeltemperatuur` everywhere, refreshing reads `verversen` (the sign-in texts keep `vernieuwd` and `Vernieuwingstoken`, because there a login is renewed), the device attributes read `Apparaat serienummer`, `Apparaat type` and `Verbinding tijdstempel`, the Tado mode is `Tado-modus`, the hot water Power sensor is `Aan/uit` and triple glazing is `Triple glas`. Most of his changes are taken as he wrote them, and his commit is in the history.

#### Rooms, reloads and saved data

- **A schedule block that covers the whole day now shows in the room's calendar.** A block written as 00:00 to 00:00, which is how Tado stores a day with a single block, was left out of the calendar, so that day looked empty. It now shows as an event from 00:00 to 23:59:59, and a whole-day off block counts as 24 hours in the schedule gap insight instead of none.
- **A room whose timetable switch could not be read back no longer keeps an empty calendar, and the card keeps the preset you tapped.** When Tado accepted a timetable switch but the new schedule could not be read straight afterwards, the room's calendar stayed empty at every restart until you pressed Refresh Schedule. The schedule is now fetched again at the next restart, and a room that already has a calendar keeps it if that fetch is skipped for lack of calls or fails. Separately, a refresh that landed while you were tapping a preset on the climate card could flip the card back to the old preset for a moment; it now keeps the preset you tapped until Tado answers.
- **A schedule block without a start or end time no longer breaks a room's calendar.** If Tado sent a block whose start or end time was not a readable time, the calendar raised an error each time the room's state was written. That block is now skipped and the rest of the day still shows. A block with no start or end at all is read as midnight.
- **A refused schedule read at start-up no longer leaves the later rooms without a calendar.** When Tado refused the schedule read for one room, the calendar stopped there, so rooms after it got no calendar until the next restart even if their schedule was already saved. They are now added from the saved schedule, and only the refused room waits for the next restart.
- **A schedule block with no readable start time no longer breaks the schedule readings.** If Tado sent a block whose start was not a time, the next schedule change and the current schedule target could fail for that room once its day had two blocks. Such a block is now ignored and the rest of the day is read as usual, and a block with no start at all is read as starting at midnight. The next schedule change and the next schedule temperature never read a block's end time, so a block whose end cannot be read is still used by them, and the schedule gap insight skips malformed schedule entries instead of failing.
- **A schedule that Tado sends in an unexpected shape no longer breaks the calendar or the schedule readings, and a block with no temperature is no longer shown as 0°C.** If a block's setting or temperature, a day's list of blocks, or the whole set of blocks was not the expected shape, the calendar, the next schedule change, the current schedule target and the next comfort schedule change could fail each time the room's state was written. Those entries are now skipped and the rest of the schedule still shows. The calendar used to show a block whose temperature had no number as 0°C, and it now leaves that block out.
- **A thermostat that Tado lists under two rooms no longer logs a duplicate Child Lock switch error.** Tado CE tried to add the Child Lock switch once for each room that listed the thermostat. Home Assistant refused the second one because both had the same unique ID, so you saw one switch and an error line in the log. The switch is now added once.
- **The `tado_ce_schedule_updated` event now fires after the new schedule is saved.** It used to fire for each room before the schedule was stored, so an automation, or the room's calendar, that read the schedule when the event arrived could still see the old one. It now fires for each room after the save.

#### Signing in

- **A sign-in that was approved but could not load your homes can now be retried without approving again.** If Tado approved the sign-in and the list of homes then failed to load (a rate limit or a Tado outage), pressing Submit again went back to Tado's approval check instead of the home list, so the setup could not finish. It now retries only the home list, and a new sign-in always starts without the tokens of the previous one.

#### Changes you make from Home Assistant

- **The 30, 60 and 90 minute water heater timer buttons now tell you when the water heater is unavailable.** Pressing one while the water heater showed as unavailable did nothing and gave no message, because Home Assistant skips an unavailable device. The press now fails with "Water heater `<entity>` is unavailable right now, so the timer was not set." in each language the integration ships, and nothing is sent to Tado.
- **Turning Early Start on or off now tells you when Tado did not answer.** Before, the switch snapped back to its old position and only the log said anything. It now says it cannot tell whether the change went through, reads the room's Early Start setting from Tado and shows what Tado holds. Offset Sync, the Smart Valve hand-back and Adaptive Preheat now log that Tado gave no answer instead of saying the change failed or was rejected.
- **Changing the heating circuit or the child lock no longer says Tado refused it when Tado simply did not answer.** If Tado does not answer in time, the heating circuit select and the child lock switch now say they cannot tell whether the change went through, keep what you chose on screen and ask Tado for the real value at the next refresh. They used to snap back to the old value and report a refusal, even when Tado had applied the change.
- **A heating change made just after the internet to Tado drops fails at first, and a later one is held over HomeKit.** In two tests on a live home the first two changes each failed after about 13 seconds and the card went back, and the third was held over HomeKit about 4 seconds after it was made. While a change is held, Tado CE checks whether Tado is back, waiting 10 minutes after the last held change for the first check, 20 more for the second and 30 between the rest, and sends the change at the first check that works. That took between 6 and 9 minutes after the connection returned in the first test and about 21 in the second. This is for a heating room with a working HomeKit link and any Override duration except Timer, which is refused while Tado is not answering.

#### Heating, AC and hot water behaviour

- **An air conditioning room no longer counts a heating cycle when the unit is not heating.** Every rise in an air conditioning room's temperature was counted as a heating cycle, even when the unit was cooling or switched off, or the room had just warmed by itself. Those cycles fed the room's preheat estimate and the thermal efficiency insights. A cycle now counts only while the unit is on in heat mode, so a unit that is idle at its setpoint adds none. Cycles already stored are kept.
- **A heating cycle now follows a changed target, and turning a room off ends its cycle.** A cycle keeps running when you raise the target. When you lower it, the cycle follows the new target if that is still more than 0.1°C above where the cycle started, keeps its old target if the new one is lower than that but less than 1°C below the start, and is dropped when the new target is 1°C or more below the start. A cycle now ends at the first reading that reached its target and later readings are dropped, where before it ended when Tado CE ran its check, so the length of a cycle, and the Heating Rate, Preheat Time and Confidence worked out from it, can shift. A room that is turned off no longer carries its cycle over, so when it comes back on and its first reading is below the target, a new cycle starts at once instead of joining the old one in the cycle counts and Confidence. An air conditioning room that is off ends its cycle too, even when it reports no room temperature.
- **The climate cards keep the held overlay while a write is waiting for Tado.** After a held write such as Resume All, Restore or turn off all during a quota pause, the card showed the new mode next to the overlay of the old state until Tado confirmed. The overlay now changes together with the mode, as the water heater already did.
- **Offset Sync no longer records a write as done when one valve of a room did not take it.** In a room with more than one valve, Offset Sync could note the new offset as written when only the first valve had it, for example when another valve's write was dropped because the write queue was full. It now checks every valve and keeps the old offset, so the next sensor change writes again. When some valves of a room got no answer and the others answered, were refused or were dropped, the log now says how many valves got no answer. When no valve of a room answered, Offset Sync now reads the offset back from every valve of the room and records the new offset only if all of them report it, and the log says which valve reported something else.
- **A held change that is put back after a failed revert shows its source on the card again.** When a held change was put back after a failed revert, the card showed no source for it. It now shows the source of that change again.
- **A room's schedule calendar now shows tomorrow's first heating block once today's last one has ended.** The calendar's event only looked at today, so after the day's last block it showed nothing until the next refresh after midnight. It now looks at today and tomorrow, so the next block is already there, and the calendar's state stays off until that block starts and then turns on.

### Under the hood

- **Two error texts that nothing raised are gone.** `no_matching_zones` and `zone_not_available` were deleted from `strings.json` and every translation. Beta.2 had no code that raised either of them.
- **A dead check and two dead parameters are removed.** The fetch planner no longer has an input check that only fired on malformed input, and the confidence recommendation no longer takes the two parameters that the new Confidence stopped reading. Nothing a user can see changes.
- **The package went from about 2,900 code comments and 2,200 docstrings to about 1,400 and 1,500.** What is left says why the code does something that is not obvious, and every broad `except Exception` has a one line reason. Comments and docstrings that had become wrong after the beta.1 and beta.2 changes were corrected.
- **The Features Guide says which of Offset Sync and Valve Target a sentence is about, and has a table of what each call costs.** Some sentences named Smart Valve Control where only Valve Target was meant, and the comparison table named the whole feature instead of its two modes. The Smart Polling section now lists the calls each action costs and how often it runs, with the table also drawn as a picture, and the nine pictures in the README and the guide are redrawn from how the code works now.

## [5.0.0-beta.2] - 2026-11-28

What is different from 5.0.0-beta.1, most important first.

**In short:** you can switch a room's timetable from Home Assistant and aim the Tado CE services at an area, device, floor or label, the climate card and Adaptive Preheat follow Tado going Away with Home State Sync off, a change Tado refuses is no longer reported as done, the Early Start switches show the value Tado holds instead of starting Off after every restart, a room you remove in Tado now leaves Home Assistant too, a heating room that warms up without heating no longer records heating cycles, Tado CE's log masks home IDs, serial numbers, tokens and emails, the zone services are renamed to say which kind of zone they work on (so automations need the new names), and `set_climate_open_window_mode` now takes a `time_period` instead of `duration`.

### Breaking changes

- **The zone services have new names (breaking).** Each name now says which kind of zone the service works on, and the old names are gone with no deprecation window: an automation or script that still calls one fails with "action not found" until you change the name. Home Assistant lets one service name serve one kind of entity, so the two services that covered heating, AC and hot water are split in two, and a call that targeted a heating room together with the hot water zone now needs two calls. Old name, then new name:
  - `resume_schedule` becomes `resume_climate_schedule` (heating and AC rooms) and `resume_water_heater_schedule` (hot water).
  - `restore_previous_state` becomes `restore_climate_previous_state` and `restore_water_heater_previous_state`.
  - `set_schedule_temperature` becomes `set_climate_schedule_temperature`.
  - `get_temperature_offset` becomes `get_climate_temperature_offset`, and its answer uses the key `offset` instead of `offset_celsius` (the `offset_celsius` attribute on the climate entities is unchanged).
  - `set_away_configuration` becomes `set_climate_away_configuration`.
  - `activate_open_window`, `deactivate_open_window` and `set_open_window_mode` become `activate_climate_open_window`, `deactivate_climate_open_window` and `set_climate_open_window_mode`.
  - `turn_off_all_zones` becomes `turn_off_all_climate_zones`.

  `set_climate_timer`, `set_water_heater_timer` and `set_climate_temperature_offset` keep their names. `add_meter_reading`, `identify_device`, `get_flow_temperature_settings` and `refresh` also keep theirs: they work on the home or a device, not on a zone, so they stay a separate group without a zone target.
- **The zone services follow Home Assistant's standard rules for targets (breaking).** The zone services now use Home Assistant's own target handling, so they behave like other integrations' services, and a few things differ from before:
  - An entity ID that is not a Tado CE zone of the right type, or a zone that is unavailable, is skipped with a line in the Home Assistant log, and the other zones in the call are still written. A call that reaches no zone at all writes nothing and shows no error (`get_climate_temperature_offset` is the exception: it fails with Home Assistant's own "did not match any entities" message); when it names entity IDs, the same line is logged, and when it targets an area, device, floor or label, Home Assistant may log nothing.
  - `entity_id: all` reaches every loaded zone of that kind in every home you have set up.
  - The zones in one call are written side by side, so their order is not defined.
  - The quota reserve is checked for each zone and not once for the whole call.
  - If several zones fail, Home Assistant reports the first failure; the zones that worked keep their change.
  - `get_climate_temperature_offset` answers for every zone it reaches, with the offset under the entity ID, for example `climate.living_room: {offset: 0.5}`.
  - `turn_off_all_climate_zones` takes no target and still needs a single home.
- **One duration field for the timed services (breaking).** `set_climate_open_window_mode` now takes `time_period` as text like the two timer services, instead of `duration` in seconds, and the `capture_state` option is gone (the zone's state is always saved first, so Restore Previous State always has something to restore). A bare number is refused on all three services, because `time_period: 90` used to mean 90 seconds and is easy to read as minutes. Before and after:
  - `duration: 1800` becomes `time_period: "00:30:00"`.
  - `duration: 0` (until you resume) becomes `time_period: "00:00:00"`.
  - `time_period: 90` becomes `time_period: "00:01:30"` (write the value in quotes; an unquoted `1:00:00` is read by YAML as a number).
  - A template that produces a number, such as `"{{ mins * 60 }}"`, has to produce `HH:MM:SS` text instead.
  - `capture_state:` can simply be removed.

  On the two timers, `00:00:00` now says the time period must be at least 1 minute, and together with `overlay` it is refused too (it used to be ignored). There is no deprecation window: an automation that still uses the old form gets an error when it runs.
- **The old combined swing values no longer work on `climate.set_swing_mode` (breaking, already so in beta.1).** On an air conditioner `climate.set_swing_mode` sets the vertical swing only, with a value the card lists for it (for example `up`, `mid_down` or `on`), and `off` switches off the vertical swing only. The combined values `vertical`, `horizontal` and `both` are refused by Home Assistant because the AC does not offer them, as the 4.x notes said they would be at 5.0.0. Set the horizontal swing with `climate.set_swing_horizontal_mode`.
- **`set_climate_timer` and `set_climate_schedule_temperature` refuse a temperature the room does not accept (breaking).** The temperature is now checked against each targeted room's own range, the one its card shows, before anything is sent. An air conditioner with a 16°C minimum called with 10 used to come back as "API call failed", sometimes after other rooms of the same call had already been written. Now the room that does not accept the value is not written and the error names the room, the value and its range; the other rooms in the call that do accept it are still written. A heating room without a Maximum Temperature set in its options is held to 25°C, so a call with 26 to 30 that used to go through needs that option raised for the room (up to 30°C).
- **An `overlay` value Tado CE does not know is refused on the same two services (breaking).** `overlay` has to be `next_time_block`, `tado_mode` or `manual`, in any capitals. A typo such as `next_tiem_block` used to be accepted and quietly fell back to the room's default ending; it now fails before anything is sent.
- **A quoted number is refused as a `time_period` too.** `time_period: "90"` used to pass and mean 90 seconds. It is refused now with a message that shows the form to use (for example `"00:30:00"`), and an unquoted `1:30` or `1:00:00`, which YAML turns into a plain number before Tado CE sees it, gets the same message, so put the value in quotes.

### Features

- **Switch a room's timetable from Home Assistant** ([#414](https://github.com/hiall-fyi/tado_ce/issues/414) - @apilone) — The new `tado_ce.set_climate_active_timetable` service switches a heating or AC room between its three Tado timetables: `one_day` (Mon-Sun), `three_day` (Mon-Fri, Sat, Sun) and `seven_day` (each day separately), for one or several rooms in one call. The heating and AC climate entities show the active one in an `active_timetable` attribute. If the room's schedule was already loaded, Tado CE reloads it from Tado after the switch, so the next scheduled change comes from the new timetable. If Tado doesn't confirm the switch, the room keeps its current timetable and the service reports an error. It costs one cloud call per room, or 3, 5 or 9 for a one-day, three-day or seven-day timetable when the room's schedule was already loaded, and with Quota Reserve on it is refused when it would leave fewer than 3 calls for the day.
- **Target an area, device, floor or label from the Tado CE services.** The zone services (the timers, the schedule temperature, resume, restore, the timetable and the open window services) showed the area and device pickers in the service UI but refused the call with an error. They now accept an area, device, floor or label like any other Home Assistant service, and only the Tado CE zones of the right type in it are used (a hot water service ignores the heating zones in the area). Calls that name entities or a group work as before.
- **Set a temperature offset or away configuration for several zones in one call.** `set_climate_temperature_offset` and `set_climate_away_configuration` used to take a single entity in a plain field. They now show the same target picker as the other zone services and accept one or more zones, or an area, device, floor or label. If a zone fails, the zones that worked keep the new value and the call reports the first failure. `get_climate_temperature_offset` accepts the same targets and answers for every zone it reaches, with the offset under the entity ID.

### Bug fixes

#### Services and automations

- **A change the Tado cloud refused still looked successful to the automation.** `set_climate_away_configuration`, `add_meter_reading`, `identify_device`, `activate_climate_open_window`, `deactivate_climate_open_window` and `set_climate_open_window_mode` only logged a warning when Tado refused the request, so the call returned normally and the automation carried on. They now show a "Tado cloud write failed" error. `get_climate_temperature_offset` raises instead of returning an error in its response when the quota reserve blocks it or Tado returns nothing, and `refresh` shows an error when you ask for a data type whose feature is switched off. The error also appears when Tado doesn't answer within 10 seconds, even though the change may still have gone through, so check before repeating a meter reading. Add `continue_on_error: true` to the call to keep the old behaviour.
- **Most Tado CE services disappeared while the integration reloaded.** With one home set up, reloading the integration (or saving a setting that reloads it) removed most Tado CE services until the home had finished setting up again, so an automation that fired in that gap failed with a "service not found" error. The services now stay registered. A call to `refresh` or another service for the home made while no home is loaded is refused with a message saying so. A zone service called in that gap finds no zone, so it writes nothing and shows no error (`get_climate_temperature_offset` fails with Home Assistant's own "did not match any entities" message), and `identify_device` with a thermostat or valve serial says the device was not found. If you disable the integration, its services also stay listed under Actions until Home Assistant restarts.

#### Changes you make from Home Assistant

- **Resume All and the resume actions could skip a room that still had an override.** Tado CE skips a resume for a room it believes is already on its schedule, and overnight that belief can be up to two hours old (30 minutes with Smart Valve Control), so an override made in the Tado app could stay in place. Resume All, `resume_climate_schedule`, `resume_water_heater_schedule`, the restore actions and the hot water Auto request now skip only when the room data is less than 1.5 times your Cloud Data Refresh setting old (45 minutes at the default), and send the resume otherwise. A room that really is on its schedule then costs one extra call, and the next resume skips it again once the refresh that call triggers has landed. Homes without HomeKit use the same window, so overnight they send until a fresh refresh lands.
- **Repeating a value from Home Assistant didn't correct a change made in the Tado app.** Tado CE skips a temperature, mode, fan, swing or hot water request that matches what it believes the room is already set to, and overnight that belief can be hours old, so setting the same value again did nothing after someone changed the room in the Tado app. These requests are now skipped only when the room data is less than 1.5 times your Cloud Data Refresh setting old (45 minutes at the default), and sent otherwise. The call refreshes the room, so the next identical request is skipped again. An automation that repeats the same value every minute overnight sends roughly 10 extra calls a night per room at the default, and roughly 60 with Cloud Data Refresh at 5.
- **Signing in again with a Tado account that does not own your home no longer swaps the saved login.** If you signed in again with a different Tado account, Tado CE saved that login against the original home anyway. It now stops with a message saying the login does not include the home set up in Tado CE, and asks you to sign in with the account that owns it or use Reconfigure to switch homes. A login that lists the home and an entry with no saved home go through as before.
- **A refresh that follows a change you made now skips what it can't reach.** After you changed a room from Home Assistant, the refreshes that came next treated a lost connection as an error and ended early, instead of skipping the one item they couldn't fetch (the weather, for example) and carrying on as a refresh does at any other time. Refreshes started after a change now behave like every other refresh. The change itself was never affected: it still reports a lost connection the way it did.
- **Turn Off All Climate Zones could leave the cards on the old state with HomeKit connected.** With HomeKit connected, scheduled Tado refreshes come no closer together than your Cloud Data Refresh setting, and the refresh after Turn Off All Climate Zones followed that spacing, so the cards could keep showing the old state until the next one. The action now asks for a fresh read of the zones before its refresh.
- **The Quota Reserve switch showed Off on a fresh install.** Quota Reserve protection is on by default, but the switch only showed On once you had turned it on yourself. It now shows On straight away.
- **Opening HomeKit pairing while Tado CE was not loaded threw away the options you had just changed.** If you enabled HomeKit in the same settings visit that you changed other options, and Tado CE was still starting or reloading, the pairing page just closed and those edits were lost. They are saved now, with HomeKit left off until you pair it.
- **The warning about feature clean-up no longer promises a retry that never happens.** When you switch a feature off while Tado CE is not loaded, its entities are not removed on their own. The log lines used to say the entities might linger until the next reload (the next successful reload, for a HomeKit unpair), as if a reload would clear them. They now say they will not clean up on their own and what to do about it.
- **Changing the Internet Bridge serial or auth code in Advanced Settings now checks it, like first-time setup does.** A serial that doesn't start with IB, or an auth code the bridge doesn't accept, used to be saved as typed with no check. It now refuses the save with the same message first-time setup shows, so you can correct it. Leaving both fields as they were still saves without contacting the bridge.
- **A bridge check that can't reach Tado now says so instead of calling the serial or auth code invalid.** If Home Assistant could not connect to Tado at all while you saved the Internet Bridge details, in Advanced Settings or in first-time setup, the form said the serial or auth code was invalid. An error reply from Tado still shows that message. It now says Tado could not be reached and asks you to check that Home Assistant is online, so you don't retype details that were right.

#### Home and Away

- **Adaptive Preheat and the Preheat Advisor ignored Tado going Away with Home State Sync off.** Both only looked at the answer Home State Sync fetches, which is empty when it is off, so an empty house was still preheated and the advisor kept showing a start time. They now follow Tado's own Home or Away answer from the room data Tado CE already fetches, so they need no extra calls and hold off while Tado is Away, as they already did with Home State Sync on.
- **With Home State Sync off, a room's climate card didn't follow Tado going Away.** Home State Sync is off by default, and without it the card stayed on Home when Tado went to Away, so Set Preset Home was skipped as "already home" and sent nothing. The card now follows Tado's Home or Away answer from the room data Tado CE already fetches, the same way the Home sensor does, so it needs no extra calls. With Home State Sync on, Tado's own Home or Away answer is still used first.
- **Home or Away set from Home Assistant stayed on screen after you changed it in the Tado app.** Setting Home or Away from a room's preset or from the presence select makes Tado CE show your answer straight away, and that answer was kept until the next time you changed it from Home Assistant, so a change made in the Tado app never showed. The answer now lasts only for the short wait Tado CE already allows for a change to arrive, and from the first regular room refresh after that (not straight away) the Home sensor and the climate card follow Tado again.
- **A Home/Away or Presence Mode change that gets no answer now checks what Tado holds.** When the connection dropped or timed out during the change, the card went back to the old value even if Tado had applied it, and it stayed wrong until Tado CE next read the home's presence. Tado CE now puts the card back and asks Tado for the current presence straight away, and the Presence Mode select stops waiting after 10 seconds.
- **The Away Heating Active and Home All Off insights never appeared with Home State Sync off.** They were only produced when Home State Sync was on, even though the Home sensor, the climate card and Adaptive Preheat already followed Tado's Home or Away answer without it. They now use the same answer from the room data Tado CE already fetches, so they need no extra calls and show whenever Tado is Away with heating on, or Home with every room off.

#### State Restore

- **The `tado_ce_state_restoration_available` event never fired, and the saved state stayed for good.** After a timer or override ends, Tado CE waits for two refreshes in a row without it and then sends the event and drops the state it saved before the override. Since 4.0.1 the count was reset after every refresh and never reached two, so the event was never sent and the saved state was never dropped. The next override then kept the old saved state, and the restore actions put the room back to a stale setting. The event now fires once for each override that ended, and the saved state is dropped, also after a restart when the override ended while Home Assistant was down. If you have an automation that listens to this event, it will start to run.
- **`restore_climate_previous_state` found nothing after `turn_off_all_climate_zones`.** The action saved each room's state under a key that the restore action never looks up, so restoring afterwards had nothing to put back and the room went back to its schedule instead. It now saves a heating room under `climate_heating` and an AC room under `climate_ac`, the same as every other change, so restoring afterwards puts each room back to what it was doing before. If a room already had a saved state, that earlier one is kept. The restoration event also names the real type now.

#### Messages, languages and logs

- **Your full home ID showed in a few more log lines.** The start-up migration, the entity clean-up lines, the rate limit debug lines and the errors Home Assistant writes for the heating cycle checker included your whole Tado home ID. They now show the first three digits, the way the rest of the log already does.
- **The error for a change Tado didn't confirm no longer says it was rejected.** "Tado cloud write failed" said the cloud rejected the request, but the same error also appears when Tado simply doesn't answer in time, and the change may still have gone through. It now says the change may not have reached Tado and to check the zone in the Tado app before repeating it, which matters most for `add_meter_reading`: a repeat after a timeout can submit the reading twice.
- **The timetable service and the new service errors read wrongly in six languages.** The German, Spanish, French, Italian, Dutch and Portuguese text for `set_climate_active_timetable`, for the open window time period and for the new service errors came out of machine translation with the wrong meaning: the timetable read as a school or bus timetable, "resume" as "reactivate the zone", an article sat in front of an entity ID, and Spanish, Italian and Dutch used the informal "you". They are corrected by hand and the English text is unchanged. The word chosen for "timetable" in each language is new, so if one reads oddly to you, say so in the beta discussion.
- **A saved flow temperature limit below 30°C is now logged.** Weather Compensation raises a saved minimum or maximum flow temperature below 30°C to 30°C, and did it without a word. Tado CE now writes one info line per value saying which setting was raised.
- **The sign-in repair no longer says your Tado login expired when it may not have.** Tado CE said "Authentication expired" and "the refresh token has expired" whatever had gone wrong with the sign-in, including a login that had been revoked or one that Tado rejected. The repair now says the saved sign-in no longer works, lists those causes, and still points you to Reconfigure. It is translated in all seven languages.
- **The low battery notice in Repairs now reads in your language and says how urgent it is.** The advice in it was English whichever language you used. It is now translated into all seven languages and comes in three versions: a low battery says to replace the batteries within 1 to 2 weeks, a critical one says to replace them today, and a device that has been offline since a date says so and asks you to check it reconnects. The notice also names the cells the device takes, for example 2x AA.
- **The log repeats itself less.** Opening Advanced Settings no longer logs a range warning for a stored Weather Compensation flow temperature, a low battery repair that keeps failing for a room warns once instead of on every refresh, and a HomeKit reading that keeps failing for an hour now warns once an hour instead of only showing at debug level.
- **Two help texts in the options now say what they do.** The Slope help text said the flow stays at Max Flow whatever the slope when it is colder than your Design Outdoor Temp, but Room Compensation can still lower it when the rooms that are heating are warmer than their targets, and it now says so. The Reset to Defaults confirmation now says that choosing Internet Bridge also turns Weather Compensation off. Both are in all seven languages.
- **A room's schedule calendar now shows its current or next heating block.** The calendar's state stayed off even while a block was running, because the entity never refreshed that value. It now follows the cached schedule each time its state is written, and a block whose time cannot be read leaves the calendar without an event instead of breaking it. The event looks at today's blocks only.
- **A climate entity that fails to be added no longer leaves its external temperature sensor listeners behind.** The listeners are now released through Home Assistant's own removal step, so removing a room and an add that is aborted part way both clean up.
- **Five API Usage sensor attributes now have names in all seven languages.** "Rate limited until", "Cloud health" and the three "last fetched" ages (weather, presence, mobile devices) had no translated name. They now read in English, German, Spanish, French, Italian, Dutch and Portuguese.

#### Heating, AC and hot water behaviour

- **After a restart, a Fahrenheit install could show the wrong target until Tado's first refresh.** Home Assistant saves a target in your display unit and Tado CE read it back as Celsius, so a hot water target of 131°F came back as 268°F and a room target of 68°F as 154°F. The saved target is now converted from the unit it was saved in. Installs set to Celsius are not affected.
- **One room that gave no offset reading could stop the other rooms' offsets being refreshed.** Tado CE re-reads the offset of one room per refresh, in turn, and a room that returned nothing was asked again every time, so the rooms after it never got their turn. It now moves on to the next room and comes back to the silent one on the next round.
- **The Early Start switches now show the value Tado holds instead of starting Off after every restart.** The switch took its starting value from the room list, which does not carry the setting, so every switch read Off after a restart whatever the room was set to. Tado CE now asks Tado for each heating room's Early Start once and keeps the answer across restarts. It updates when you change the switch here, and shows unknown for a room it has not read yet instead of Off. A change made in the Tado app shows here after you press Refresh Zone Capabilities, which now reads Early Start again too and now also appears in a home with only heating rooms. The first sync after updating costs one extra call for each heating room (nine calls for nine rooms), and a newly added heating room costs one extra call.
- **Air-conditioning rooms no longer cost a call to read an offset nothing displays.** With Device Temperature Offsets on, every full refresh read the offset of each AC room, and the offset refresh spent turns on them, but only heating rooms show or use it. Both now skip AC rooms, so a home with AC rooms makes one call fewer per AC room on each full refresh.
- **A heating room could read Idle for a couple of refreshes after you changed its target over HomeKit.** If the valve was already open and the room was within 0.5°C below the new target, it kept showing Idle until the second Tado refresh after the change, while the valve was open and heating. It now shows Heating straight away; a room at or above the new target still shows Idle.
- **Boost and Smart Boost now tell you when Tado didn't take the change.** A boost that Tado refused, or that could not be sent while Tado was unreachable, left the button press looking successful and only wrote a line to the log. Home Assistant now shows an error.
- **Boost no longer goes above a room's own maximum.** Boost always asked for 25°C, even in a room whose maximum you had set lower. It now uses the lower of 25°C and the room's maximum, and the fallback target of Smart Boost (room temperature plus 3°C, used when the schedule gives no target) follows the same limit.
- **The Refresh Zone Capabilities and Refresh Schedule buttons now show Tado's errors.** When Tado answered with a rate limit, a block or an expired sign-in, these two buttons logged it and still looked successful. Home Assistant now shows the error, and an expired sign-in starts re-authentication. Any other failure is still only logged.
- **A humidity sensor reading just over 100% is now used.** An external humidity sensor or weather entity that reported 100.1 to 105% was ignored, so the outdoor humidity counted as unavailable. Tado CE now reads it as 100%; anything above 105% is still ignored.
- **A heating room's cycles now come from one source, and a burst shorter than 3 minutes no longer counts as a cycle.** A heating room's cycle detector was fed by two paths, the room's climate entity and the cloud refresh. It now takes the climate entity only, so a room whose climate entity is turned off in Home Assistant records no cycles. A burst of heat under 3 minutes closes a fraction of a degree, which says little about how fast the room heats, so it no longer feeds the heating rate, thermal inertia, preheat time or Smart Comfort figures. Cycles of 3 minutes or more count as before.
- **A room whose schedule target rose while its heating stayed off no longer records a heating cycle.** A cycle started when the target went up and ended when the room reached it, whether or not the heating ran, so a room that warmed up on its own still logged cycles that fed its heating rate, thermal inertia, preheat time and Confidence. A heating room's cycle now counts only if its heating power or heating action showed heating while it ran (air conditioning rooms are not checked this way). A manual Heat room whose heating power stays at 0 while the target is more than 0.5°C above the room can still show a heating action, and its cycle then counts.
- **A room with no heating cycle in the last 7 days now reads as having no cycle data.** The six thermal sensors (thermal inertia, heating rate, preheat time, acceleration, approach factor and Confidence) used to show a record built from zero cycles, with Confidence at 0, once a room's last cycles had aged out of the 7-day window. They now read unavailable, like a room that never had a cycle. A room whose last cycle ages out while Home Assistant keeps running switches over at the next restart or the next completed cycle.
- **A sign-in refresh that keeps failing now warns once, and tells you when it works again.** Every failed refresh used to log its own warning, so a Tado outage repeated the same line on every poll. Tado CE now warns on the first failure, logs the repeats at debug, and logs one info line when a refresh works again, with the number of failed attempts. The first time Tado rotates the refresh token is also logged at info, and the log line about a Tado cloud problem now also appears when the cloud moves from one problem to another, for example from unreachable to sign-in rejected. Rate limits, blocks and other rejections from Tado keep their own warnings.
- **Tado CE's log lines are scrubbed of home IDs, serial numbers, tokens, emails and bridge keys.** A filter on Tado CE's own logger masks them in the line and in any traceback before Home Assistant writes it, so a log you paste into an issue carries less to hide. It covers Tado CE's log lines only, not other integrations or libraries, and an email address with a name part longer than 64 characters is only masked from its last 64 characters. The masking works by pattern, so a value that does not look like an ID, serial number or token is left as it is.
- **A room that Tado re-uses for another type of room now has its old entities removed.** When a room id comes back as a different type, for example a heating room that becomes an air conditioning room, the entities of the old type used to stay in Home Assistant and the new ones were created with numbered names such as `climate.lounge_2`. The old entities are now removed in the same refresh and the new ones take the freed names. Anything you set on an entity that only the old type had (area, name, icon) goes with it, and the new climate entity takes the freed default entity ID but starts without those settings; entities that both types have keep theirs.
- **Entity icons now come from the integration's icons file instead of its code.** The icons of 33 sensors, 5 buttons, the schedule calendar and one number are now read from `icons.json`, and so are the switches, selects and sensors whose icon depends on their state (Presence Mode, Child Lock, the token status and so on), each with the same icon in every state as before. Two differences to know about: an unavailable switch, select or sensor of those shows its default icon instead of the icon of its last state, and these entities no longer carry an `icon` attribute, so a template or card that reads `state_attr(entity, 'icon')` gets nothing (an icon you set yourself in the entity's settings still wins, and brings the attribute back). The timer and identify buttons keep their icons in code, and so do the battery, mold risk and condensation risk sensors, because their states are capitalised words that the icons file does not accept as keys.
- **Temperature sensors whose unit is written ℃, ℉, ºC or ºF are now read.** Tado CE did not recognise those four spellings, so a sensor that published one of them was ignored with only a line in the debug log.

#### Rooms, reloads and saved data

- **Reloading or removing Tado CE while it was connecting to a HomeKit bridge could leave the connection running.** With HomeKit connected, a reload that landed while Tado CE was still subscribing to the bridge's events let the subscription finish afterwards, leaving an event listener and a background read loop running for an entry that no longer existed, and a subscription that failed because of the shutdown could ask for a reconnect. The subscription now stops as soon as the unload happens, and one that starts while the old connection is closing does nothing.
- **Picking a new Tado home in Reconfigure now removes the old home's entities and devices.** When your old home has left your Tado account and you pick a new one in Reconfigure, Tado CE kept every entity and device of the old home, so the new home's entities came up as `climate.lounge_2` and the like while your dashboards still pointed at the dead ones. It now removes the old home's entities and devices before it loads the new home, so the new entities get the original IDs, and it saves the new home as the integration's identity. The names, areas and labels you gave the old entities go with them. Reconfigure also refuses a home that another Tado CE entry already uses.
- **The Bridge connected sensor no longer starts as connected after a restart.** Tado CE saved the sensor's last connected state and restored it on start, so after a restart the sensor stayed available through the first two failed bridge checks (up to about two minutes) even when the bridge was down. It no longer saves that value, so the sensor reads unavailable until a bridge check succeeds, which for a working bridge is the first one at start-up. The last-seen time, the last error and the failure count are still kept, and nothing needs doing when you upgrade.
- **Each room's schedule calendar now has its own name.** Every calendar was called "Heating Schedule Schedule", so a home with several rooms had several identical names and Home Assistant numbered the entity IDs `_2`, `_3` and so on. A calendar now takes its room's name, for example "Heating Schedule Dining". Existing entity IDs do not change, so automations and dashboards keep working, but anything that finds a calendar by its name instead of its entity ID sees the new name. A new install gets IDs like `calendar.heating_schedule_dining`.
- **A saved change that falls outside 5 to 30°C is dropped on start.** When Tado can't be reached, Tado CE holds a HomeKit change and saves it so it survives a restart. On start it now checks the saved temperature and the way the change ends, and drops one that doesn't fit with a mention in the log, instead of sending it to Tado.
- **Nine Internet Bridge sensors got new internal IDs, and Tado CE re-keys them on the first start.** This already happened in beta.1: the Boiler Flow Temperature and its time, the Boiler Output Temperature Time, Hot Water Present, the four Boiler Device sensors and one more bridge reading moved to one naming shape. The first start renames them in place, so the entities, their IDs and their history carry over.
- **A heating cycle that was running when Home Assistant restarted is picked up again.** Tado CE kept a cycle only once it had finished, so a restart threw away the one in progress and its readings. It now stores the running cycle as it goes and carries on with it after a restart, as long as its last reading is no more than 30 minutes old. After a longer stop the cycle is closed as interrupted and a new one starts, so a long gap never ends up inside a single cycle's heating rate. The start-up log line now says it found that many active cycles, where it used to say it was resuming them, because some of them may be closed instead.
- **The Weekly digest could never say an issue was resolved.** An insight was dropped from the history an hour after it went away, so last week's side of the comparison was always empty. Insights that have ended are now kept for 30 days, which lets the digest report them as resolved and count them in last week's total.
- **A damaged record in the Smart Comfort history or the heating cycle history no longer stops the whole load.** If one saved zone record or heating cycle was not a proper entry (a hand-edited one, say), loading it failed instead of skipping it. Tado CE now skips just that record with a warning in the log and loads the rest, and a heating cycle record it can't read is removed from the saved history so the warning doesn't come back.
- **Bridge and service errors no longer show your full serial number or Bridge key.** When a request to the Internet Bridge failed, the error text could carry the Bridge serial number and the key from the request address, and a service error named the device serial in full. Both now show a shortened serial, and the key is replaced.
- **The integration's log name no longer carries your full Tado home ID.** Home Assistant logs this integration under a name that included the home ID. It now shows the shortened ID, like the rest of the logs.
- **Resume All Schedules no longer sends a request for a room you removed in Tado.** The button went through every room Tado CE had ever saved, so a room deleted in Tado still got a resume request and was counted as already on schedule. It now goes through the rooms Tado still lists.
- **A reload no longer lets a late Smart Valve, Offset Sync or Adaptive Preheat action start.** A room sensor change or a temperature change that arrived while Tado CE was unloading could still queue a write after the queue had been cleared, and a preheat start begun by switching Adaptive Preheat on for a room was not waited for. Tado CE now refuses new queued writes once the unload begins and waits for that preheat start to finish.
- **A room you remove in Tado now has its entities and device removed from Home Assistant.** They used to stay behind until you deleted them by hand. Once two refreshes in a row confirm the room is gone, Tado CE removes the room's entities and its device, and a room that comes back later is set up again with one reload.

### Under the hood

- **Sixteen unused cleanup group tags are gone from always-on entities.** Sixteen entities in four groups (environment 7, zone diagnostics 5, boost buttons 2, device controls 2) carried a cleanup group tag that nothing reads, because no switch in Advanced Settings turns those groups on or off. Removing the tags changes no entity and no cleanup; it only stops the registry claiming a toggle that does not exist.

## [5.0.0-beta.1] - 2026-11-14

What is different from 4.6.0, most important first. Update Home Assistant to 2026.11 or newer before you install it.

**In short:** HomeKit rooms keep working through a Tado outage or a used-up quota, a failed change puts the card back to what Tado really holds, Tado CE tells a Tado outage from an expired sign-in, and Weather Compensation gets an optional curved heating curve.

### Breaking changes

- **Home Assistant 2026.11 or newer is required.** Coming from 2026.11 or newer, there is nothing to do. On 2026.10 or older, update Home Assistant first: 2026.11 renamed the temperature fields a climate entity reports, this release uses the new names, and it needs version 4.0.0 or later of the HomeKit library (`aiohomekit`). HACS may still offer the download on an older Home Assistant, so don't rely on it to stop you. 4.6.0 keeps working on 2025.11 and newer.
- **On 4.0.x or older, install 4.1.0 or later first and start Home Assistant once.** That run brings your saved settings up to the format this release reads. Without it the integration won't load and a repair notice tells you what to install; nothing is deleted, so going back recovers the install. From 4.1.0 or later there is nothing to do.
- **The Window Predicted sensor is removed.** `binary_sensor.<zone>_window_predicted` is gone, announced for retirement in 4.3.0, and Tado CE removes its entry on the first start. Take it off any dashboard card. The events `tado_ce_window_predicted` and `tado_ce_window_predicted_cleared` no longer fire (an automation using them still loads and never runs, so check yours), Window Detection Mode and Sensitivity are gone from Zone Configuration, and the two open-window insights no longer appear. Tado's own open-window detection and `tado_ce.set_open_window_mode` stay, and so does Window Type, which feeds the mold risk calculation. Your saved values and a small `window_detection_<home id>` file stay behind unread, so going back loses nothing.
- **The Download diagnostics button is removed**, as the 4.6.0 notes said. Attach a debug log to bug reports instead. The **Share write timing** setting stays, and from this release the file you post (`/config/.storage/tado_ce/write_timing_<home_id>`) no longer has your home ID inside it (the `key` line reads `tado_ce/write_timing_REDACTED`). The file name still has your home ID, so post the contents and leave the path out. The counts start again because HomeKit changes are now checked differently, and the first save replaces the 4.6.0 file; if you have been collecting counts, post the file before you update and replace your home ID in the `key` line (`tado_ce/write_timing_<home id>`) first.
- **Refresh AC Capabilities is now Refresh Zone Capabilities**, because it has covered AC and hot water zones since 4.1.4. On an existing install the friendly name and icon change and the `entity_id` stays; a new install gets `button.tado_ce_hub_refresh_zone_capabilities`. No automation needs updating.

### What behaves differently

- **With HomeKit connected, cloud-only readings refresh up to every 120 minutes at night.** On the default day and night hours, humidity, heating power, overlays and rooms with no HomeKit link, such as Smart AC Control, used to refresh at your **Cloud Data Refresh** setting all night (30 minutes by default). That setting is now the shortest gap rather than the only one, and by day the wait can grow when the quota is tight. Temperatures still arrive over HomeKit. If any room is on Smart Valve Control's Valve Target with its external sensor in place, the night wait for the whole home is capped at 30 minutes, or at your Cloud Data Refresh if that is longer. A custom night interval under **Polling, Delays & Defaults** is used as you set it unless your quota cannot sustain it.
- **The Weather Compensation minimum flow temperature is now 30°C, so the three heating-system presets run a little hotter in mild weather.** Tado reports 30°C as the lowest boiler flow setting, and Tado CE allowed 25. On the defaults the flow temperature at 0°C outside goes from 56 to 57°C, at 5°C from 48 to 50°C, at 10°C from 39 to 42°C and at 15°C from 30 to 35°C, and from the shutoff upwards from 25 to 30°C. A Min or Max Flow Temp saved below 30 is raised to 30, and Custom with your own slope only changes where the flow used to be under 30. The Weather Compensation blueprint now uses 30 too, so import it again or set the minimum in your automation to 30.
- **A heating zone that is off shows 5°C.** A zone off under its schedule or Away mode showed a number taken from your schedule (19.5°C, 20°C) on the card and nothing on the Target sensor, while the Tado app showed Anti freeze. Card and sensor now show the 5°C frost temperature a manual off already used. Pressing Heat on an off zone still goes to your schedule temperature when Tado CE has it, otherwise 20°C. Heating zones only.
- **Names.** The hub's Overlay Timer select is now **Override timer** and two Internet Bridge sensors lost a doubled "Bridge" (Capabilities, Schema Version). Existing entity IDs, history and customisations stay as they are; a new install gets IDs from the new names. The other six languages use their own word for Override in both places.
- **Debug logger names.** The debug lines of the shared heating and AC logic moved to `custom_components.tado_ce.climate_base` and `custom_components.tado_ce.zone_entity`. If you turned on debug logging for `climate_heating`, `climate_ac` or `water_heater` only, add those two.

### Bug fixes

#### Keys and IDs in messages

- **Full home IDs and device serials could appear in log lines about failed changes.** When a change to a room, a service call or Smart Valve Control hit a lost connection, the warning in the log included the request address with your home ID and the device serial. They are now shortened the way the rest of the log already shortens them, and Smart Valve Control's two warnings no longer print the technical traceback. The error you get when you have several Tado homes also shortens the home IDs.
- **The bridge access key could end up in an error message.** If the Internet Bridge answered with something that wasn't JSON, the error text included the request address with your access key in it, and Tado CE kept that text in the Connection sensor's `last_error` attribute, in the saved bridge health data and in the log. The key is now replaced and the bridge serial shortened in those messages, a traceback no longer carries the original text, and a reply that isn't JSON is reported as a bridge failure at once instead of being retried first. Home Assistant's history can still hold earlier values of that attribute until it is purged, so if you have posted that attribute or a bridge error in an issue, check it for the key.

#### Changes made while Tado can't be reached

- **A heating change made while Tado can't be reached now goes to the room over HomeKit** ([#384](https://github.com/hiall-fyi/tado_ce/issues/384) - @driagi) — During a cloud outage, rate limit, block or sign-in problem, a temperature, heat or off change used to fail even with a working HomeKit link. It now goes to the room and Tado CE holds on to it: the card shows the new setting, the climate entity gets `write_held_locally: true` and `write_held_since`, and the held change survives a Home Assistant restart. When Tado answers again, a change on "Until next automatic change" is sent with that ending, or the schedule is resumed if the next schedule change has passed. A change Tado doesn't take is tried up to 3 times, 10 minutes apart; a refusal for the request limit, a block or a sign-in problem isn't counted as a try, and a change is dropped after 24 hours. Anything changed in the Tado app, on the thermostat or in Apple Home after the held change wins. While Tado is unreachable Tado CE asks again 10, 30 and 60 minutes in, then every 30 minutes. Limits: heating zones only (AC and hot water change as before), a timer with a set duration, or a zone whose Override duration is set to Timer, is refused because HomeKit can't carry an end time, Auto and Resume Schedule still need Tado, the first change after the internet drops without warning still fails, and a paused poll for the daily quota isn't an outage. A switch-off made in the Tado app at the same moment as a held switch-on could be overwritten, and that case still needs confirming on a real home.
- **A low quota no longer makes every entity unavailable on a setup without HomeKit.** When your remaining calls reached the reserve, the climate, hot water and switch entities became unavailable and a set-temperature call was dropped without an error, although the reserve exists to keep manual actions working. They now stay available with the last values Tado CE fetched (check the **Cloud Data Freshness** sensor, they can be hours old), and a change you make stays on the card until polling resumes. Manual actions still stop at the last 3 calls.
- **HomeKit changes were refused when only 3 cloud calls were left**, although a HomeKit change costs no cloud call. It now goes through. A change that has to fall back to the cloud is still refused and the card goes back to what Tado holds.
- **Your entities went unavailable when the Tado sign-in expired**, and a start with Tado unreachable did not finish until Tado answered. With HomeKit connected they now stay available on their last data, the sign-in notice still appears, and a start without the cloud begins from the readings saved last time and asks Tado again about a minute later. Signing in again with Reconfigure now reloads Tado CE so cloud polling picks up straight away. Without HomeKit you are still asked to sign in again.
- **A Tado outage, block or rate limit was handled like an expired sign-in** ([#384](https://github.com/hiall-fyi/tado_ce/issues/384) - @driagi) — A login answer of 403 sent you to sign in again, and a network error only logged that re-authentication might be needed. Tado CE now tells them apart. When Tado can't be reached, HomeKit entities stay available and each poll makes a single test call until Tado answers. When Tado keeps refusing with 403 you are not asked to sign in again; after 3 refused attempts or 60 minutes a Repairs notice, **Tado CE: Tado is blocking requests**, appears and clears itself. After a rate limit the next poll comes when Tado's wait ends (at least a minute). The API Usage sensor shows the state in a new `cloud_health` attribute.
- **A sign-in error during a background step now starts the sign-in repair instead of leaving the integration stuck.** It happened while refreshing a zone's capabilities or while Smart Valve Control or Offset Sync updated a zone, and on a setup with HomeKit nothing ever asked you to sign in again.
- **A rate limit or sign-in refusal on some writes showed no message or only "API call failed".** Resume All Schedules, Identify, the Presence and Heating Circuit selects, the Child Lock and Early Start switches and hot water, AC and heating preset changes now show the rate-limit or sign-in message and run the usual back-off or sign-in repair. The Child Lock and Early Start switches also no longer hang for up to about 90 seconds while Tado is unreachable or blocking: they go back straight away with a warning in the log.
- **Resume All Schedules never reported a failure.** A delete Tado refused counted as "already on schedule" and the button only logged a warning. It now reports an error when every room that needed resuming failed, and stops at the first room Tado rate-limits or refuses to sign in, leaving the rest untried.
- **Repeated "slow down" answers from Tado now back off longer once your daily quota is used up.** From the second 429 in a row with no calls left, the wait doubles each time and stops growing around the next quota reset (24 hours if Tado hasn't reported one). While you still have calls left nothing changes.
- **After the daily quota reset, polling could stay slow for up to two hours.** The wait after a poll was worked out from the quota figures of the poll before. It is now worked out from the figures just received and cut so the next poll lands about two minutes after the expected reset. If the reset comes later than expected, Tado CE polls at least every 15 minutes (or your Cloud Data Refresh with HomeKit, if longer) for up to two hours. A custom polling interval is left as you set it unless the day's quota needs it widened.
- **A refresh that failed part-way was treated as done, or the refresh you asked for was lost.** Weather, home state, mobile devices, zone and device details and offsets that came back empty were recorded as fetched and waited out the full gap, and a zone refresh requested by an action was lost if the poll carrying it failed. A failed poll now puts its refreshes back, and an empty part is retried after one poll interval and then at doubling gaps.
- **Actions that make several calls now check the quota against all of them**, and a refresh after a change is refused less often. Resume All Schedules, Turn Off All Rooms, Set Climate Timer, Set Water Heater Timer, Restore Previous State and Set Climate Temperature Offset used to be checked as if they made one call. A refresh after a change used to be refused once 90 percent of the day's calls were used; for the quota it is now refused only when the poll it would start would itself pause.

#### Changes that fail, time out or arrive out of order

- **A change that fails no longer undoes a newer one, and the card goes back to what Tado actually holds.** If you changed a zone twice in quick succession and the first change was rejected, the card snapped back to the value from before the first change, or to a tap Tado never received. It now keeps the newer value, or goes back to the last value Tado accepted (or the value the thermostat itself holds if it moved just before the failure). Heating, AC and hot water.
- **An unexpected error while sending a change now puts the card back.** Heating and hot water cards kept the new value on screen and showed raw error text when a change failed in a way Tado CE did not expect. They now go back to what Tado holds and show a normal failure message.
- **A change that timed out is now checked instead of forgotten.** After a timeout a following Auto or Resume Schedule could be skipped on out-of-date data as if the zone were already on its schedule. The zone is now read again from Tado straight after the timeout, and Auto or Resume Schedule is not skipped until that read has arrived.
- **A schedule resume could overtake a change that was still being sent.** Heating and AC changes to one room are now sent to Tado one at a time in the order you made them, so Resume Schedule can no longer go out ahead of a temperature change still on its way.
- **A change sent again after Tado never confirmed it could overwrite something you did in the Tado app.** When Tado did not confirm a change made over HomeKit, Tado CE sent it again through the cloud even if you had switched the room off, resumed its schedule or set another temperature meanwhile. It now checks the room first and sends nothing over your change. A resend Tado refuses for the request limit or a block is kept and tried again once Tado answers, up to three tries.
- **A change sent over HomeKit was checked before Tado's cloud could show it** ([#377](https://github.com/hiall-fyi/tado_ce/discussions/377) - @moggy83) — The check ran about 17 seconds after the change, too soon for the cloud, so a change that had worked could be sent twice. It now waits until about 90 seconds after your last change, and only a refresh that started after that decides. When Tado is rate limiting, unreachable or blocking, the resend is held until Tado answers. With the quota at its last calls it is held until the daily limit resets. It is dropped if the room changed meanwhile or Home Assistant restarts first.
- **A change sent over HomeKit that Tado never confirmed could stay on the card until the next cloud refresh, which can be an hour or more away.** The card now goes back to Tado's last reported value after about 3½ minutes with the default settings. While polling is paused for the quota the card keeps the pending change.
- **One room's failing HomeKit writes paused HomeKit writes for every room** ([#377](https://github.com/hiall-fyi/tado_ce/discussions/377) - @moggy83) — After three failed HomeKit writes Tado CE sent changes through the cloud for five minutes, for the whole home. Each room now has its own pause, and an AC zone or any zone with no HomeKit accessory is no longer counted as a failed write. When the bridge reconnects, HomeKit is tried again straight away, but the failure count is kept, so one more failure sends that room back to the cloud.
- **After you changed a zone from Home Assistant, the next refresh could be ignored and the card kept its old values** ([#387](https://github.com/hiall-fyi/tado_ce/issues/387) - @owillems) — A refresh that started after your change was skipped for that zone, so the card could keep showing old values. That refresh is now used, a new change no longer inherits the expected target or mode of the one before, and pressing Auto is confirmed once Tado shows the manual setting gone.
- **A target changed in the Tado app could flip back and forth on the card** ([#406](https://github.com/hiall-fyi/tado_ce/issues/406) - @driagi) — With HomeKit connected, Tado's cloud data can be up to 30 minutes old by default, and a refresh in that gap put the old target back until the next HomeKit update, as often as once a minute. A change from HomeKit newer than the last cloud refresh now stays on the card.
- **Some quick successive changes were sent twice or held back.** Turning a room on and then setting its temperature within the **Temperature Slider Delay** (3 seconds by default) now sends one write, and an Off or Auto that follows cancels the pending turn-on. Services that change no target (offset, meter reading, identify, away configuration, open window) no longer hold back a target you changed in the Tado app for three minutes. A refresh requested while a poll is still running no longer cancels that poll.
- **A change Tado accepted could flip back, and one it rejected could stay on screen.** The Child Lock switch and the Heating Circuit select could return to the old value at the next refresh although Tado had taken the change, a failed Heating Circuit write stayed on screen, and an AC fan or swing change Tado ignored flickered back at the next poll. A failed AC or hot water write now puts back only what it changed.
- **Two quick preset changes that fail or finish out of order could leave the wrong preset on the card.** Tapping Away and then Home within a few seconds, with one or both failing, could leave the card on Away while Tado was on Home. The card now ends on the preset Tado accepted last.
- **A hot water mode change that fails is no longer sent three times.** A rejection used to cost three calls and a server error nine; a rejection now costs one call and a server error three, and the error no longer says "after 3 attempts".

#### Heating, AC and hot water behaviour

- **Picking "Off" for vertical AC swing no longer switches horizontal swing off too.** Each axis stays independent.
- **A heating write no longer shows Heating when the room has no temperature reading.** The card now shows Idle, unless Tado already reports the valve open.
- **Smart Valve Control could turn a zone back on after you switched it off in the Tado app.** When the room was colder than the target it wrote a heating temperature to the zone. It now leaves a zone alone while it is switched off in the Tado app and takes it on again once you switch it on.
- **Adaptive Preheat in Active mode could start heating a zone you had switched off in the Tado app.** It now skips such a zone in both modes.
- **A rate limit on the offset services left Offset Sync correcting the wrong offset.** If reading the offset back hit a rate limit or sign-in refusal, the service stopped before Offset Sync was paused, so Offset Sync could counter-correct the offset you had just set. The write now counts as done, Offset Sync stays paused and the usual back-off or sign-in recovery starts.
- **A temperature sensor in Fahrenheit or Kelvin was read as Celsius.** An external temperature sensor and the outdoor and boiler flow readings used the number as it came, so 68 °F counted as 68 °C. The unit is now read and converted, and a temperature outside -60 to 130 °C or a humidity outside 0 to 100 percent is ignored.
- **The zone temperature sensor now follows the zone's Reading source (HomeKit or cloud) setting.** A zone set to Cloud could show the valve's HomeKit temperature labelled "cloud".
- **The Max Flow Temperature number now appears on BR02 OpenTherm bridges** ([#187](https://github.com/hiall-fyi/tado_ce/issues/187) - @oscahie, @Sven-kilian) — These bridges don't list the maximum output temperature in the wiring state Tado CE was reading, so the number was never created. Tado CE now reads the bridge's `boilerMaxOutputTemperature` endpoint too and creates the number (30 to 80°C, 0.5°C step) and the Boiler Max Output Temperature sensor (off by default). It costs one extra call to your bridge per bridge poll, which isn't part of Tado CE's API call count. A bridge reply that isn't valid JSON now counts as an ordinary bridge failure and is tried again at the next bridge update.
- **The API Status sensor showed a question mark even when the status was OK or Rate Limited.** The icon now follows the status.

#### Rooms, reloads and saved data

- **Adaptive Preheat and the Smart Comfort history now work for a room you renamed in Home Assistant.** Both guessed a room's entity IDs from its name in Tado, so if you had renamed the room or its entities, Adaptive Preheat listened for a Preheat Now sensor that did not exist and never started, and Smart Comfort loaded no history for that room. They now look the entities up in Home Assistant, and only guess from the name when no matching entity exists.
- **A room that Tado added or reused could leave entities missing or carry over the old room's data.** A room added in Tado makes Tado CE reload once, after the refresh that first lists it, so the room gets its entities (every Tado CE entity goes unavailable briefly). A room gets Adaptive Preheat and its Smart Valve Control and Offset Sync controllers once Tado lists it, and a room is dropped only after two refreshes in a row no longer list it. When Tado reuses an id for a different room, the old room's heating cycles, Smart Comfort history and capabilities are cleared first, so the new room does not inherit them.
- **Reloading or removing Tado CE could leave things behind.** `turn_off_all_zones` and `set_schedule_temperature` stayed registered after the last entry was unloaded, and a failed history save skipped the rest of the unload. All are fixed.
- **A refresh could overwrite capabilities saved while it was running.** Each refresh now keeps what was saved meanwhile.
- **Smart Comfort rates after a restart used the time of the last mode change.** They now use the time each climate reading was last updated in the recorder, and a reading that repeats the one before it (same temperature and heating state within 5 minutes) is dropped.

#### Smaller fixes

- **With a low quota, the night calls Tado CE keeps back now follow your custom night interval.** They were counted as if you polled at the 120 minute maximum, so too few calls were kept back and daytime polling could run the quota short overnight.
- **The Offset Sync clamp attribute no longer disappears at the next poll.** When Offset Sync wanted an offset beyond Tado's limit (-9.9 to +10°C) the climate entity showed which limit it hit (`hit_max` or `hit_min`), and the next poll dropped it until Offset Sync wrote again.
- **Advanced Settings saved together with a HomeKit pair or unpair now remove the entities they switch off.** Clearing the Boiler Flow Temperature entity while ticking Pair again, for example, saved the setting but left the boiler flow sensor behind.
- **Home Assistant 2026.10 and newer logged a deprecation warning about how Tado CE finds the Tado CE entry for a device.** Tado CE 4.6.0 used a device field that Home Assistant is retiring, in two places: the clean-up that runs after you switch a feature off and the identify-device action. Home Assistant 2026.10 started logging a warning for it and removes the field in 2027.10, when both would have stopped working. Both now use the field that replaces it.
- **The Polling Interval sensor now knows it is daytime when the day window runs past midnight.**
- **Reloading or removing Tado CE while the HomeKit bridge was reconnecting could leave a HomeKit read loop running in the background until Home Assistant restarted.** The reconnect ignored the request to stop and started that loop while Tado CE was shutting down.

### Improvements

#### Weather Compensation and the boiler

- **Weather Compensation can follow a curved heating curve** ([#187](https://github.com/hiall-fyi/tado_ce/issues/187) - @driagi) — Pick **Heating Curve Shape → Curved** under Advanced Settings → Weather Compensation (Custom heating system only) and the flow temperature runs a little higher in mild weather, the way real radiators behave, while Maximum Flow Temperature is still reached at the Design Outdoor Temperature and Minimum at the Heating Shutoff Temperature. **Curve Bend** (default 0.02, 0.005 to 0.10) sets how much it bends. The straight line stays the default and every preset keeps it. The default suits radiators and convectors; underfloor heating hardly bends, so Straight line is just as good there. It comes from a model, not from a measured home, so compare it with the straight line before keeping it. The Weather Compensation Target sensor shows `curve_shape` and `curve_k`.
- **Weather Compensation can no longer be turned on without an Internet Bridge.** It needs the bridge to read and set the boiler flow temperature. Turning it on with the bridge off asks you to tick Also enable Internet Bridge, and if you don't, General Settings opens again and nothing is saved (before, it was saved and stayed idle). Turning it off is never blocked, and resetting the Internet Bridge in Reset to Defaults turns Weather Compensation off with it.

#### Diagnostics and notices

- **A low battery now raises a Repair notice for the room.** The advice used to appear only on the device's battery sensor and in the Insights, so a radiator valve could sit on a low battery for weeks unnoticed. Tado CE adds one notice per room under Settings → System → Repairs while any device in that room reports a low or critical battery. It needs no setting and goes away once the batteries report normal.
- **A Cloud Data Freshness sensor, and more detail in the attributes.** The new diagnostic sensor shows how old the zone data from Tado is, when the zone states and last full refresh were fetched, why the last poll skipped a fetch, and the calls that count against your daily limit today, by type. Climate cards gain `temperature_updated_at` and `humidity_updated_at`. The call history now also records devices, offsets, child lock, heating circuit and Tado app interface calls, so totals are not comparable with earlier versions.
- **Replies from Tado that are the wrong shape are now spotted instead of stored.** A reply of the wrong shape, such as an error message where your zones, devices or room state should be, is ignored, your last good data stays, and one warning in the log names the kind of data affected (never its contents).
- **Routine log lines are quieter.** Lines that only help while debugging or repeat on every retry now log at debug level instead of warning or info. Switch on debug logging and they are all there.

#### Polling, HomeKit and hot water

- **When the HomeKit bridge drops, and again when it reconnects, Tado CE asks for one zone refresh**, so the cards catch up with changes made meanwhile. Those refreshes are skipped when a zone fetch or an earlier such request ran in the last ten minutes, and a bridge that keeps failing asks only on its first reconnect, so a flapping bridge does not use up the daily quota.
- **A room heated by radiator valves (VA02), alone or with a wall thermostat (RU02), follows an off switched in the Tado app straight away.** With HomeKit connected the card showed the off at the next cloud refresh; it now reads off as soon as the bridge reports it, and the heating action follows a target changed over HomeKit at once. A new `power_source` attribute on the heating card says whether the on or off came from HomeKit or the cloud. Rooms with other device types, AC and hot water keep the cloud value, and so does a zone whose Reading source is set to Cloud.
- **A repeated hot water temperature or Off request that changes nothing is skipped.** A temperature is skipped only when the zone is already on a manual hold at that temperature, and Off only when it is already off on a manual hold, not on a timer, not on "until next automatic change" and not just because its schedule has an off block. A temperature set while the zone follows its schedule or runs a timer still goes through.
- **Refresh Zone Capabilities now appears on hot-water-only homes.** The button used to need an AC zone; it now appears for any home with an AC zone, a hot-water zone, or both.
- **Adaptive Preheat starts at its recommended time** instead of when a poll next noticed it, and the timer is cancelled when the zone is removed, the feature is turned off or Tado CE unloads.
- **The Child Lock and Early Start switches no longer wait behind Offset Sync.** A flipped switch used to wait for every queued offset write, up to about 19 seconds at the default delay between device writes. It now runs right after the write in progress, and the number of calls is unchanged.

#### Removed settings

- **The Smart Comfort Mode setting is gone**, in Advanced Settings and per zone in Zone Configuration. It never changed any heat-up estimate or target temperature. Smart Comfort works as before and the Outdoor Temperature Entity is still used.

### A note on old storage files, if you're upgrading from Tado CE 3.x

If you ran Tado CE 3.x at some point, `.storage/tado_ce/` may still hold a few `.json` and `.json.migrated` files left over from that version's storage format. Nothing reads them any more, so they're safe to delete. If you started on 4.x, you won't have any.

**Leave the rest of that folder alone.** Almost everything else in `.storage/tado_ce/` is live data Home Assistant is actively using, including your HomeKit pairing and your per-zone settings. A few files from older versions (such as the `window_detection_` one above) are no longer read, but they sit among the live ones, so only delete a file you know is on that list. Deleting the folder itself, rather than just the old `.json` files, would wipe those out.

Separately, the capability cache behind the Refresh Zone Capabilities button starts empty right after you upgrade and refills itself on your first sync, at a cost of one cloud call per AC or hot-water zone. That's expected, not a migration that got missed.

## [4.6.0] - 2026-11-01

### Heads-up before you update

- **`select.tado_ce_hub_overlay_mode` (`select.tado_ce_hub_override_duration` on a fresh install) now reports `manual`, `tado_mode` or `timer`** instead of the English label. An automation, template or dashboard that compares its state with the old label text needs the new value. A call to `select.select_option` has to use `manual`, `tado_mode` or `timer` too: Home Assistant rejects the old label text.
- **Timers longer than 12 hours are now rejected.** `set_climate_timer` and `set_water_heater_timer` used to accept up to 24 hours and quietly cut anything over 12 hours down to 12. They now stop with an error that states the 12 hour (720 minute) limit, so change any automation that sends a longer `time_period`.
- **A zone you haven't given an Override behaviour now follows the hub.** Changing Override duration or Overlay Timer on the hub used to do nothing for such a zone. With the hub on "Until next automatic change" or Timer, those zones send their changes through the Tado cloud instead of HomeKit, which uses API calls. A zone you have set up yourself keeps its own setting, with one change: a zone set to "Until next automatic change" now ends at the next automatic change (see the fix below).
- **Coming in v5.0.0: Download Diagnostics goes, the write timing counts stay.** The Download diagnostics button on the Tado CE entry will be removed in v5.0.0. A debug log shows what happened over time, which a snapshot of one moment cannot, and the list of values it had to hide was a privacy risk to keep up to date. Nothing you script against changes. If you attach it to bug reports, attach a debug log instead. The Share write timing setting added in this release stays. Its counts are kept in `/config/.storage/tado_ce/write_timing_<home_id>`, and that file is what you post. v5.0.0 starts the counts again, so post the file before you update if you have been collecting them.
- **Coming in v5.0.0: Home Assistant 2026.8 or newer.** Tado CE v4.6.0 still works on Home Assistant 2025.11 and newer, and it is the last release for those versions. v5.0.0 needs 2026.8 or newer, as v4.5.1 announced, so if your Home Assistant is older, stay on v4.6.0 until you update it.

### Bug fixes

#### Setup and timers

- **Tado CE failed to set up on Home Assistant 2026.6 and older** ([#385](https://github.com/hiall-fyi/tado_ce/issues/385) - @4af67267) — v4.5.0 and v4.5.1 stopped at startup on those versions, with `cannot import name 'UnitOfDensity'` in the log and no Tado CE entities. The new Absolute Humidity sensor asked Home Assistant for a unit it only gained in 2026.7. It now uses the plain `g/m³` unit, which is the same unit as before. If you went back to v4.4.1 because of this, you can update again.
- **A timer on a heat pump that was off or following its schedule always started it cooling** — Calling `set_climate_timer` on an air conditioner that can both heat and cool, while it was switched off or on its schedule, sent Cool even when you asked for a temperature above the room. It now picks Heat in that case, the same way setting a temperature already does. A unit that can only cool still gets Cool.
- **A timer shorter than 15 minutes ran for 15** ([#388](https://github.com/hiall-fyi/tado_ce/issues/388) - @mpartington) — `set_climate_timer` and the other timer actions raised any duration under 15 minutes to 15 before sending it, so a 5 minute timer ran for a quarter of an hour. Timers now go out as you set them, from 1 to 720 minutes. The Timer Length dropdown in a zone's settings and the hub's Overlay Timer select still start at 15 minutes. A duration above 720 is rejected with an error instead of being cut to 12 hours without a word, and a saved timer duration above 720, such as a hot water default saved when the limit was 24 hours, is brought down to 720. The hint next to the hot water default timer now gives the same range.

#### Cards and sensors

- **Weather Compensation kept using an old outdoor temperature after the outdoor sensor went quiet** — When the outdoor temperature entity stopped reporting, Weather Compensation carried on with the last smoothed value for 30 minutes, but each carry-on counted as a new reading and started the 30 minutes again, so it never ran out and kept working from a frozen number. It now pauses after 30 minutes without a real reading and picks up again when the sensor reports. After a restart it uses the saved value once, and the 30 minutes start from there.
- **Changing one swing setting reset the other on an air conditioner** ([#398](https://github.com/hiall-fyi/tado_ce/issues/398) - @zetoun13) — Setting the vertical swing put the horizontal swing back to its default, and the other way round. Tado CE sent only the swing you changed, so Tado reset the one that was left out. Every change to an air conditioner (swing, temperature, fan, mode and timers) now sends both swing settings at the values the card shows, so both stay where you set them.
- **Lowering a heating zone's target below the room temperature showed it as heating until the next refresh** ([#396](https://github.com/hiall-fyi/tado_ce/issues/396) - @apilone, [#387](https://github.com/hiall-fyi/tado_ce/issues/387) - @owillems) — Setting a target below the room temperature switched the card to "heating" straight away, and it stayed there for a whole refresh even though the valve was closed. Anything that counts heating time or opens a zone valve from that state saw demand that wasn't there. The card now shows heating only when the new target is more than 0.5 °C above the room, when the room temperature is unknown, or when the valve is already open and the room is still below the new target. The refresh that confirms your change also takes the heating state from Tado's data instead of the one Tado CE expected.
- **Switching a room off over HomeKit could leave its card on Heat until the next refresh** ([#377](https://github.com/hiall-fyi/tado_ce/discussions/377) - @moggy83) — When Tado had not caught up with the change in time, Tado CE sent it to Tado again, but then set the card back to Tado's old mode, so a room that was switched off showed Heat. Nothing corrected the card until the next regular refresh, which was 30 minutes later in the report. The card now stays on Off while the second request goes through.
- **An air conditioner's overlay type stayed out of date while it was off** ([#395](https://github.com/hiall-fyi/tado_ce/issues/395) - @maxjoos) — The climate card only read the overlay type while the unit was on. When a timer ended into a schedule block that was off, it kept showing "Until you resume schedule" until the AC next switched on, and after a restart an AC switched off by hand showed no overlay type. An automation that reads it could skip an off command it needed to send. It now follows what Tado reports whether the unit is on or off.
- **The Boost and Smart Boost buttons now update the climate card at once** ([#389](https://github.com/hiall-fyi/tado_ce/issues/389) - @bobbinz) — After you pressed Boost or Smart Boost the radiator started and the Tado app changed, but the climate card kept its old state until the next refresh. The card now shows the boost straight away, the way a temperature change already does, and goes back to its previous state if Tado turns the request down. A rate limit or sign-in refusal during a heating or air conditioning timer, Boost or Smart Boost now shows its own message again instead of a plain failure.
- **Changing the preset left a heating zone's mode as unknown for a few seconds** (a comment on [#387](https://github.com/hiall-fyi/tado_ce/issues/387) - @jfrigger) — After you switched a heating zone between Home and Away, its climate card showed the mode as unknown for up to 17 seconds with the default settings, although the temperature and the preset were right, and a refresh that arrived in that time was ignored. A preset change no longer holds the card back like that, so the mode stays as it was.
- **Downloading diagnostics for a Tado CE entry that had failed to set up gave an error** — On an entry stuck in a setup error or retrying, the diagnostics download failed, which is the moment you need it for a bug report. It now returns the entry's state and its settings with credentials and identifiers redacted, and no coordinator section.
- **The Resume Schedule action had a wrong name in several languages** — In Spanish, French, Italian and Portuguese it was named after a CV ("Calendrier des CV" in French), in Dutch it was left half in English, and the French and Italian wording for "Until you resume schedule" talked about school lessons. They now use the same wording as the Resume All Schedules button.
- **The Heating Curve Slope help text said a higher slope always heats harder** ([#386](https://github.com/hiall-fyi/tado_ce/discussions/386) - @thebatfink) — That is only true when it is colder outside than your Design Outdoor Temperature. Warmer than that, a higher slope gives a lower flow temperature, so raising the slope on a mild day made the boiler run cooler, not harder. The help text now says so.

#### Zone overrides

- **A zone with no Override behaviour of its own ignored the hub's Override duration and Overlay Timer** ([#380](https://github.com/hiall-fyi/tado_ce/issues/380) - @MatrixOneXP) — A zone you hadn't set an Override behaviour for was always treated as "Until you resume schedule", so changing Override duration or Overlay Timer on the Tado CE hub did nothing for it. Such a zone now follows the hub. With the hub on "Until next automatic change" or Timer, those zones send their changes through the Tado cloud instead of HomeKit, because HomeKit writes can't carry a duration, so they use API calls. A setting made on a zone is unchanged. The zone's Override behaviour page now shows the value the zone actually uses, and clearing a field makes the zone follow the hub.
- **A zone set to "Until next automatic change" took how long the override lasted from the hub instead** — The zone's own setting was only used to send the change through the cloud, and the length came from the hub's Override duration, so with the hub on its default the override stayed until you resumed the schedule. A zone set to "Until next automatic change" now ends at the next automatic change, as its setting says. If you relied on the old behaviour to send a zone's changes through the cloud, use the new Send changes via setting below.

#### Quota

- **A failed first request after a restart could be mistaken for a quota reset.** If Tado did not answer the first request Tado CE made after Home Assistant started (for example because the network was not up yet), it saved 5000 calls remaining instead of your last known figure. With fewer than 4,750 calls left, which is always the case on the 100 and 1,000 call plans, that looked like a reset, so the reset time moved to that moment and HomeKit Reads Saved and Writes Saved went back to zero. It now keeps the figures it last saved until Tado answers.
- **Tado CE missed a quota reset that came with a change of daily limit, and could keep an older reset time** ([#377](https://github.com/hiall-fyi/tado_ce/discussions/377) - @moggy83) — When Tado changed your daily limit at the moment your quota reset (20,000 to 1,000 in the report), the remaining-calls count fell instead of rising, so no reset was recorded. The reset time stayed on the previous day, and HomeKit Reads Saved and Writes Saved were not set back to zero. A reset is now also recorded when the limit changes and the number of calls used goes down. Separately, when your usage history held two resets within 36 hours it used the older one, so a newer reset stayed hidden until the older one fell out of that window. It now uses the latest. A limit that is raised during the day with no reset, and a reading of zero calls left, are no longer mistaken for one either.

#### HomeKit

- **One Smart Thermostat was never matched to its room over HomeKit** ([#393](https://github.com/hiall-fyi/tado_ce/issues/393) - @MatteFil) — On an older Smart Thermostat (RU01) the serial Tado reports is longer than the one the HomeKit bridge shows. Tado CE only compared the longer one, so the log said "does not match any cloud zone" and that room kept using the Tado cloud while the other rooms used HomeKit. It now matches a device by either serial, so the room maps without you changing anything.

### Improvements

- **A heating zone can send its changes through the Tado cloud** ([#380](https://github.com/hiall-fyi/tado_ce/issues/380) - @MatrixOneXP) — A target written over HomeKit may not show on a wall thermostat's display, while a write through the cloud does. Each heating zone now has a **Send changes via** setting under Zone Configuration > Manual Temperature Override: Automatic, which is the default and works as before, or Tado cloud. With Tado cloud, every temperature and mode change you make on that zone goes through the cloud, so it uses API calls, while readings still arrive over HomeKit. It works with any Override behaviour, so Tado cloud with "Until you resume schedule" keeps a change until you resume the schedule.
- **The dropdown options in Zone Configuration and on the hub's Override duration now follow your language** — The options in a zone's settings (for example Override behaviour, Smart Comfort Mode and Send changes via) were shown in English only, and the hub's Override duration select showed English labels whatever language Home Assistant used. They are now translated. For the hub select this changes its state: `select.tado_ce_hub_overlay_mode` (`select.tado_ce_hub_override_duration` on a fresh install) is now `manual`, `tado_mode` or `timer` instead of the English label, so an automation or template that compares the state with the old label text needs the new value, and a call to `select.select_option` has to use `manual`, `tado_mode` or `timer`. Settings you have saved are unchanged.

- **A new action shows the flow temperature setting Tado keeps for an OpenTherm system** ([#187](https://github.com/hiall-fyi/tado_ce/issues/187) - @Sven-kilian) — The Max Flow Temperature number has not appeared, because Tado CE only creates it when the Internet Bridge reports a maximum output temperature, and none of the bridge responses sent in the report contain one. The Tado app reads and changes that setting through Tado's cloud instead. `tado_ce.get_flow_temperature_settings` asks the cloud for it once each time you run it and returns the answer with serial numbers shortened. It works with one Tado home (with two or more it returns an error), changes nothing, uses one API call, and answers `not_applicable` when Tado has no flow temperature setting for your home. If you have OpenTherm, run it from **Developer Tools → Actions** and post the response in the issue, so we can see what Tado sends.

- **The API Breakdown sensor is switched on for new installs** — It shows how many calls each part of the Tado API has used, for today and for the last 24 hours, and used to stay off until you enabled it. An install you already have keeps whatever it is set to now.

- **You can share how long Tado takes to show a change, to help tune the timings** — A new setting, **Share write timing**, sits under Configure → General Settings → Advanced and is off by default. When it is on, Tado CE counts how long Tado takes to show each change you make and saves the counts, in time bands, in a small file in Home Assistant's storage, `/config/.storage/tado_ce/write_timing_<home_id>`. The file name and one line inside it carry your Tado home id, so say which Tado CE and Home Assistant versions you run when you post it. The counts hold no names, ids or temperatures. The file doesn't exist when you switch the setting on: it appears shortly after Tado CE counts the first change you make from Home Assistant, so change a zone once to start it. The file records when counting started, which is when you switched the setting on (or when Home Assistant last started with nothing saved). Nothing is sent anywhere, so the file only leaves your system if you post it yourself, and turning the setting off, or removing the integration, deletes the counts.

### Documentation

- **The temperature offset range now reads -9.9 to +10 °C** — The `set_climate_temperature_offset` description, the README, the Features Guide and the entity reference said -10 to +10 °C. Since v4.5.0 Tado CE has accepted -9.9 to +10 °C, because Tado rejects an offset of exactly -10, so the wording now matches what it does.

### Under the hood

- **Four changes to the debug log** — With debug logging on, the log now says when a HomeKit event repeats a value Tado CE already had, lists any other rate limit or retry header Tado sends, prints the zone merge line only when its content changes, and records what Tado reports for a zone that is off without a manual overlay. Nothing else changes.

## [4.5.1] - 2026-10-17

### Heads-up: v5.0.0 needs Home Assistant 2026.8 or newer

Nothing changes for you in this release, which still works on Home Assistant 2025.11 and newer. v5.0.0 will need Home Assistant 2026.8 or newer, because it asks for the version of the HomeKit library that 2026.8 and later ship. On 2026.7 or older, update Home Assistant before you update Tado CE to v5.0.0, or stay on v4.5.x. HACS may still offer v5.0.0 on an older Home Assistant (see v4.3.1), so don't count on it to stop you. The reasoning and the Home Assistant version table are in [Discussion #367](https://github.com/hiall-fyi/tado_ce/discussions/367).

### Bug fixes

#### A sensor that has gone offline

- **A wireless sensor that has gone offline no longer leaves its last reading on show as if it were current** ([#368](https://github.com/hiall-fyi/tado_ce/issues/368) - @wrowlands3) — When the sensor that supplies a room's temperature and humidity stayed offline for hours, Tado kept sending the last thing it had heard and Tado CE showed it as live. One zone sat on the same temperature and humidity for nearly a month, and the mould risk and dew point were worked out from those numbers. After a restart or reload the old temperature also showed for a few minutes before the valve's own reading arrived. Once the zone's main device has been offline for four hours or more, Tado CE now hides that reading, and it keeps checking that four-hour mark while polling is paused for the quota reserve or Tado Cloud can't be reached and HomeKit is keeping your entities live. A device that comes back is trusted again as soon as Tado sends a reading stamped more than two hours after it went offline, without waiting for the next refresh of the device list, and an empty reply from Tado no longer clears the decision. Temperature and humidity use the valve's reading over HomeKit when it is fresh and stop showing a reading when it is not. The humidity sensor's `data_source` says `homekit` when HomeKit filled the gap, and the battery sensor's hint says the device is offline, with the date in your local time, instead of only reporting Low. A zone whose Temperature source is set to Cloud shows no temperature on its climate card in either case. Smart Valve Control keeps working from the valve's own HomeKit reading when that is fresh, and otherwise hands the zone back to Tado while this lasts (which removes the override Smart Valve Control set on that zone, not one you set yourself). Offset Sync pauses until the reading returns. Each notes it once in the log. Hot-water zones are not affected.
- **Insights and estimates no longer keep using a reading Tado CE has hidden.** When a zone's room temperature or humidity gets hidden while polling is paused (quota reserve, or Tado Cloud unreachable with HomeKit keeping things live), that zone's mould, comfort and preheat insights kept using the hidden number until the next refresh. They are now rebuilt at that moment. Preheat Time shows unavailable instead of an estimate from the hidden temperature, and the heating-cycle tracking no longer treats the target temperature as the room temperature when there is no reading, which could record a heating cycle that never happened. The heating anomaly timer restarts after a spell with no room temperature instead of counting it, and Predicted Window shows unavailable instead of leaving a possible-open-window insight standing when its reading is missing.

#### Smart Valve Control and Offset Sync

- **Smart Valve Control no longer removes a temperature you set yourself.** When it handed a zone back to Tado, for instance because you switched it off, or at startup with an old override still recorded, it cleared whatever override was on the zone, including one you had set in the Tado app or on the valve in the meantime. It now clears only the override it set, and after Home Assistant restarts it waits for the first fresh zone update from Tado before it hands anything back or judges a change on the zone, because the zone data saved before the restart can't show what is on the zone now. Offset Sync waits for that first update too before it writes an offset, and until it arrives the climate entity's `valve_control_active` attribute reads false for both. The one case it can't tell apart is your own setting being the same temperature as the last one Smart Valve Control sent. A room that takes over a zone number Tado has reused is left alone too, instead of having its override cleared or inheriting the old room's saved state.
- **Smart Valve Control now retries handing a zone back to Tado if the first attempt fails.** When Tado refused or timed out on the request that clears Smart Valve Control's override (a rate limit, say), the override stayed on the zone until you restarted Home Assistant, and the log said it would retry. It now retries, backing off from five minutes up to six hours if Tado keeps refusing. Each retry waits for the next zone update from Tado, and none runs while Tado Cloud is backing off or when the zone now shows a setting that isn't Smart Valve Control's. When only 3 or fewer calls are left for the day, a hand-back waits for the expected quota reset instead, without counting as a failed try. It keeps retrying after you switch Smart Valve Control off or clear its sensor, and after a restart, because the note that an override is still owed is saved the moment it changes. A write that timed out is treated as possibly applied, so any override it left behind is handed back too, and an override whose temperature can't be read no longer raises an error. A write still waiting to be sent when the hand-back happens is cancelled so it cannot put the override back.
- **Smart Valve Control no longer mistakes its own leftover override for your target.** After a hand-back, whether Tado refused it, it timed out, or it went through but the zone data still showed the old override, its previous valve target could still be read as the temperature you wanted, which could push the zone back to that number straight away. It now only trusts zone data fetched after its own last change.
- **A Smart Valve Control or Offset Sync controller that fails to start or to run no longer fails the poll or Home Assistant's setup.** An unexpected fault while a controller started up or ran its check could fail the whole poll, or stop Tado CE loading, and one failing zone also held back the controllers of the zones after it. The fault is now logged as one warning per zone for each run of failures (later repeats go to debug), the other zones carry on, and a controller that did not start is tried again on the next poll. Offset Sync is also built for a zone while a Smart Valve Control hand-back is still being retried there, as it already was when you switched modes. A Tado authentication error still reaches Home Assistant as before.
- **A zone Tado stops listing no longer repeats the same Smart Valve Control warning on every poll.** It is logged once, and again only after the zone's data has come back and gone missing again.

#### HomeKit

- **A room with several HomeKit devices no longer sees its target flip back and forth** ([#375](https://github.com/hiall-fyi/tado_ce/issues/375) - @slflowfoon) — With HomeKit Local Control, a room with more than one device (two radiator valves and a receiver, say) could swap its target between the Tado Cloud value and a HomeKit value on every refresh whenever the devices reported different targets, and automations saw those swaps as manual adjustments. Each device is now watched on its own, so a target counts as changed only when one device's own reading changes, and a real change still shows within one refresh (at most 2 minutes, or straight away on a push). If two devices change to different targets in the same refresh, the room shows the Tado Cloud target instead. Steady temperature and humidity readings are unchanged, with fewer debug log lines, and a removed room no longer leaves old readings behind.
- **With HomeKit connected, zone data now refreshes about every 30 minutes at the 30-minute cloud sync setting, not about every hour** — When Local Control was connected, Tado CE skipped a zone refresh whenever a poll landed a fraction of a second before the 30 minutes were up. The next refresh then came a whole extra interval later, so zone data could be an hour old. The check now allows that small early margin. At this setting zone data is fetched about twice as often, which uses more of the 100-call quota, so raise the interval there if you run low.
- **A HomeKit target can still show an old value for a while** ([#378](https://github.com/hiall-fyi/tado_ce/issues/378) - @Reinvented0) — With HomeKit connected, a target change could show briefly and then revert to the old value about five minutes later, and stay there until a zone refresh landed, up to about an hour at the default 30-minute sync. The refresh now runs about every 30 minutes, so that wait is shorter. A change that Tado Cloud has not yet caught up with can still show the old value until the next refresh, so this is a partial fix.
- **When Tado gives a zone number to a different room, the old room's HomeKit readings no longer show in the new one** — Tado CE now clears the old room's HomeKit readings and cached values as soon as it notices the reassignment. The new room shows Tado's cloud values until its own HomeKit readings arrive.
- **An AC's target temperature is no longer pulled back by a stale HomeKit reading after a fan or swing change** — The HomeKit bridge could report an older target after a fan or swing change, and that reading could replace the target you had just set. A successful fan or swing change now opens the same three-minute window that temperature and mode changes already use, so the bridge's older reading is ignored during it.

#### Quota and polling

- **Polling no longer spends the last few calls kept back for manual changes.** Tado CE stops polling when your daily API calls run down to a small reserve (5 calls, or 5% of your daily limit if that is more), so changes you make by hand still go through until the quota resets. It checked that before each poll but never counted what the poll itself costs. On the 100-call plan with Weather, frequent Mobile Devices sync and Home State Sync all on (4 calls per poll), a poll that started with 6 calls left ended with 2, inside the reserve, and manual changes were then blocked until the reset. The larger refresh of zone and device details, which runs after a restart and then every hour (every 4 hours on the 100-call plan), slipped past the check too: on that setup it cost at least 7 calls, so restarting with 10 left ended at 3 or lower. Tado CE now works out what the poll it is about to run costs, and prices the larger refresh at 2 more calls for each room Tado reports that it has no details for yet. When the larger refresh doesn't fit, a regular poll runs and the refresh waits until the quota allows, at the latest until after the daily reset; when a regular poll doesn't fit either, polling pauses. At the bottom of the quota that can mean one fewer poll, and battery and connection details that refresh later. The remaining-calls count it checks now includes calls made since the last poll, so while polling is paused each change you make by hand counts against the reserve straight away.
- **Smart Valve Control, Offset Sync and Adaptive Preheat no longer spend the calls kept back for manual changes.** With Quota Reserve on, their automatic cloud writes now wait once your remaining calls are down to the reserve plus what the write costs, until the quota is expected to reset. A valve target or a preheat start costs 1 call, and an Offset Sync write costs 1 call for each device in the zone plus 1 to read the offset back. Handing a zone back to Tado is held only at the last 3 calls, so it can still run while manual changes do. The log says so once per quota day, in one line for the three features and one for hand-backs.
- **Tado CE could miss that your quota had reset after a quiet day** ([#377](https://github.com/hiall-fyi/tado_ce/discussions/377) - @moggy83) — It noticed a reset only when the remaining-calls count jumped by more than 20 calls (5% of the limit on larger plans). After a day that used fewer calls than that, it kept the old reset time, so the pause that protects the reserve and the block on manual changes stopped protecting you the next day. It now also records a reset when the count rises by even one call from two hours before the expected reset time onwards (longer if the last reset was only spotted late), since the count only falls between resets. Because that window opens early, a small upward wobble in the count just before the reset could be taken for it. It also ignores a reset in your usage history that is older than the one it already holds, which could make it treat the next reset as already due. The HomeKit savings counters zero on that same recorded reset.

#### Staying available

- **With HomeKit connected, Tado CE now starts when Home Assistant restarts while polling is paused for the quota reserve.** Setup used to fail and retry until the quota reset, with no HomeKit control in the meantime. It now starts on the data saved before the restart and keeps your entities live over HomeKit, as it already did when the pause began while it was running.
- **A single empty zone list from Tado no longer wipes your stored zones.** Now and then Tado answers a zone request with no zones at all. Tado CE took that as your real zone list, saved it over your stored zones and every zone entity went unavailable. The first empty reply is now treated as a failed refresh and the stored zones are kept. With HomeKit connected your entities stay live; without it that poll fails like any other failed request and the entities come back with the next good reply. A second empty reply in a row is accepted as your real zone list.
- **Zone Configuration and Turn Off All now follow a room being added or removed before the next full refresh.** Tado CE updates its room list on the next full refresh after Tado adds or removes a room, and with a nearly used quota that can wait until the quota resets. Until then Zone Configuration, Turn Off All and the device services work from the last known room list. A room added since then can't be configured until that refresh. A removed room drops out of Zone Configuration and Turn Off All as soon as Tado stops listing it in the zone data (unless that data is empty, when every stored room is kept), and its controls stay on its entity page until Home Assistant restarts or the integration is reloaded after the refresh. A Smart Valve Control change for a room that isn't in the stored list is refused with a warning, as before.
- **A failed Tado request no longer empties the heating circuit selector.** With Heating Circuit Control switched on, one failed reply while refreshing the circuit list wiped the stored circuits, and a failed lookup for one room wiped that room's circuit, so the selector showed nothing until the next full refresh. The stored values are now kept until a good reply replaces them.

#### Adaptive Preheat and Weather Compensation

- **Adaptive Preheat retries a refused start a limited number of times, and no longer sends two at once.** When Tado refuses or times out on the request that starts a preheat, Adaptive Preheat now tries at most 3 times per preheat window, each retry after Tado's next zone update, logs each failed try, and then says the preheat is skipped. Only one start request per zone is sent at a time, a timer countdown no longer cancels a start that is waiting, and a start held back by the reserve or a backoff doesn't use up a try. A rate limit or sign-in error on a preheat write now starts the same backoff or sign-in repair as Tado CE's other background writes. If the preheat window ends while the start request is still being sent, the next window is no longer blocked.
- **With Room Compensation on, Weather Compensation no longer writes a flow temperature on saved data after a restart in a quota pause.** When Home Assistant restarted during a quota pause with Weather Compensation and Room Compensation both on, the first cycle ran without live room readings and could send the flow temperature without the room correction. The status now shows paused and nothing is written until the first real fetch from Tado. With Room Compensation off nothing changes.
- **Weather compensation's room feedback now compares like with like.** With Room Compensation on, the average room temperature and the average target covered different sets of heating zones when a zone had a target but no room reading. Both now cover only the heating zones that have both.
- **A failed Adaptive Preheat start no longer leaves a snapshot for Restore Previous State.** In active mode, Adaptive Preheat saved the zone's state before it sent the preheat. If Tado refused the preheat or the request failed, that snapshot stayed, and because Restore Previous State keeps the first snapshot it finds, a change you made yourself afterwards was not saved, so restoring went back to the state from the failed preheat. The state is now saved only after Tado accepts the preheat.

#### Smaller fixes

- **Pressing Heat on an off zone now uses the zone's schedule temperature** ([#379](https://github.com/hiall-fyi/tado_ce/issues/379) - @sknapek). A zone off under a manual override used to go to 20°C regardless. It now uses the schedule when Tado CE has it, which needs Schedule Calendar, Smart Valve Control's Valve Target mode with an external temperature sensor, or a press of the zone's Refresh Schedule button. Otherwise it still uses 20°C. If you change the schedule in the Tado app, press Refresh Schedule to pick it up.
- **An unrecognised Tado schedule type, or an out-of-order schedule response, could read the wrong scheduled target.** Three places that read your Tado schedule disagreed on what to do with a timetable type they didn't recognise, and the lookups for your current and upcoming scheduled target assumed the day's time blocks always arrive from Tado in start-time order. Neither has been reported, but both are fixed: an unknown type now falls back the same way the other two already did, and those lookups sort the day's blocks before reading them.
- **The battery sensor no longer says offline when Tado hasn't reported the device's connection.** Its `connection_state` attribute now shows `unknown` in that case.

### Improvements

- **The automatic polling interval on smaller plans now counts what a day really costs** ([#377](https://github.com/hiall-fyi/tado_ce/discussions/377) - @moggy83) — Tado CE spreads your remaining calls over the day, but it counted only the regular polls, not the larger refresh of zone and device details that runs after a restart and then every hour (every 4 hours on the 100-call plan), which also makes an extra call for each room when Device Offsets is on and for each heating room when Heating Circuit Control is on, and about 2 more for each room Tado reports that Tado CE has no details for yet. It also took its 5-call reserve off in the wrong unit: with Weather, frequent Mobile Devices sync and Home State Sync on (4 calls per poll) it held back 5 polls' worth, 20 calls. On the 100-call plan with a full quota and the default day and night hours, the daytime interval is now about 13 minutes with nothing optional on (11 before), about 29 with Weather on (26 before) and about 67 with Weather, frequent Mobile Devices sync and Home State Sync all on (71 before). Add Device Offsets on 3 rooms to that last setup and it is about 98 minutes; on 5 or more rooms it reaches the 120-minute cap. On the 1,000 and 5,000-call plans nothing changes at the default settings. With several rooms on Device Offsets or Heating Circuit Control on the 1,000-call plan, the interval now widens (about 12 minutes instead of 5 with 24 extra calls on every refresh) rather than polling pausing for hours near the end of the day.
- **Mobile Devices sync no longer asks Tado for the device list twice in one refresh.** With frequent Mobile Devices sync on, the larger refresh fetched the list once with the regular poll and again on its own. It now fetches it once, which saves about 6 calls a day on the 100-call plan.
- **Home IDs and device serial numbers are masked in more log lines.** Warnings about failed or rejected Tado requests (retry messages included), the response text Tado sends back with them, the messages logged when the Identify button flashes a device over HomeKit, and one heating setup debug line used to print your home ID or a device's full serial number, which is easy to miss when you paste a log into an issue. They now show only the first few characters. Error text and tracebacks that come straight from the networking library aren't covered yet.
- **HomeKit pairing logs when it's actually finished, and the pairing code field now tells your browser it's a one-time code** ([#347](https://github.com/hiall-fyi/tado_ce/issues/347) - @moggy83) — on a home where the bridge mapping takes a few polls to complete, the log previously went quiet once it caught up; it now says plainly once every zone is mapped. The pairing code field now marks itself as a one-time code rather than a password, which asks your browser not to offer saving it (browsers vary in whether they honour that).
- **The "Outdoor Sensors" section in Advanced Settings is now called "External Data Sources".** It holds the Boiler Flow Temperature Entity as well as the outdoor temperature one, so the old name no longer fitted. The matching option when you reset settings is renamed too. Nothing else changes.
- **The Change Hysteresis help text now says what the setting does.** It said Weather Compensation sends a new flow temperature when it differs from the last one by at least the Hysteresis value, but a difference of exactly that value does not send, it has to be larger. With the defaults (Step Size 1°C, Change Hysteresis 1°C) a 1°C move in the target therefore waits until it has moved 2°C. The text is corrected in every language.
- **The README and Features Guide have new diagrams and a round of corrections.** The README gains a quick start, a Cloud vs HomeKit and a Smart Polling diagram, and the Features Guide gains three: where a write from Home Assistant goes (HomeKit or the Tado cloud), how write optimisation cuts API calls, and the Weather Compensation heating curve. Checking the guides against the code also fixed claims that did not hold: Thermal Analytics is off by default on new installs, the confidence and approach-factor scales now match what the sensors report, the Bootstrap Reserve only applies with Quota Reserve on, and the zone and device refresh is about every hour rather than exactly hourly. The Weather Compensation and write optimisation sections were checked too: the three heating presets do not set different flow temperatures (only Custom changes the curve), above the shutoff temperature the flow is set to the minimum rather than switched off, the setting ranges are the ones on the settings form, and Refresh Delay restarts on every write instead of using a fixed 2-second window.
- **Settings help, pairing and error messages no longer use a dash mid-sentence.** Thirty-one texts in the settings, HomeKit pairing and service error messages now read as plain sentences, in every language. The wording is otherwise the same.
- **The geofencing, device offline and battery hints read as plain sentences.** They used a dash mid-sentence; they now use a full stop, with the same advice.

### Under the hood

- **Codebase cleanup, no user-visible behaviour change.** A CodeQL pass found and removed four unused `_LOGGER` instances, an unused regex, and two unused constants with no callers anywhere in the integration. Fourteen error handlers that previously failed silently on unexpected data (a corrupt timestamp, a missing event loop, a non-numeric sensor reading) now log at debug level instead. An unused refresh-batching class was removed as well: nothing ever called it, and the pause after a change comes from Refresh Delay After a Change.

## [4.5.0] - 2026-10-03

### Features

#### Boiler Flow Temperature

- **Bind a third-party boiler flow-temperature sensor for homes without an Internet Bridge** ([#254](https://github.com/hiall-fyi/tado_ce/issues/254) - @apilone). `boilerFlowTemperature` only ever reaches Tado's cloud through the bridge, so the boiler-flow anomaly insight (flow temp too high for the current heating demand, or too low while demand is high) was permanently dead for anyone without one, even with the same data available from their own OpenTherm/eBUS gateway. A new **Boiler Flow Temperature Entity** field under Advanced Settings → Outdoor Sensors lets you point it at that gateway's own flow-temperature sensor (tested against ebusd, OpenTherm Gateway, and myVaillant). Live Tado cloud data always takes priority when a bridge is present, this is purely a fallback for when it isn't. The existing Boiler Flow Temperature sensor now shows whichever source is currently reporting.
- **The boiler-flow anomaly insight no longer needs Thermal Analytics turned on, and now judges the whole home at once.** It was only ever collected alongside the unrelated Thermal Analytics efficiency check, so any bridge-equipped home that has never enabled Thermal Analytics has never seen this insight either, regardless of how their boiler was actually running. It now fires on its own, once, in Home Insights rather than under a zone, comparing the boiler's single flow reading against the zone asking for the most heat. Before, each zone compared that shared reading with its own demand, so an idle bedroom could report the flow as too high while the lounge was calling for full heat. It also no longer reports "too high" while your hot water is on, since a cylinder reheat runs the boiler hot with no zone calling for heat, and Tado doesn't say whether the cylinder is actually asking. If you have a bridge and had never turned Thermal Analytics on, you may start seeing a new "Boiler Flow Anomaly" entry in Home Insights the next time flow temperature and heating demand disagree.
- **The Boiler Flow Temperature sensor's `source_zone` attribute now also reports `external`.** It used to always be a bare zone number. Now that the sensor can be sourced from the bound entity above, it's `zone:<id>` for a cloud-reporting zone or `external` for the bound entity instead. If you've got an automation or template reading this specific attribute, check it still matches.

#### Sensors and Insights

- **New Absolute Humidity sensor, per zone.** Relative humidity depends on temperature (50% at 10°C is a lot less water in the air than 50% at 30°C), so it's the wrong number for comparing moisture levels across rooms running at different temperatures, or for mould-growth and ventilation automations that actually care about the water content of the air. This sensor reports it directly in g/m³, calculated from the same room temperature and humidity readings the existing Dew Point sensor already uses.
- **New Ventilation Opportunity insight.** Compares the wettest zone's Absolute Humidity against the outdoor reading from your bound Outdoor Temperature Entity, and flags it when today's gap is well above your home's own recent average, not a fixed number that would suit one climate and not another. Requires an Outdoor Temperature Entity under Advanced Settings → Outdoor Sensors; without one, this insight simply never appears.

### Bug fixes

#### Smart Valve Control

- **A zone needing the full ±10°C offset correction could get stuck retrying the same rejected write forever** ([#352](https://github.com/hiall-fyi/tado_ce/issues/352) - @mirrormurr) — Offset Sync's own floor allowed a device offset of exactly -10.0°C, but Tado's API only accepts down to -9.99°C and always rejects -10.0 outright. A zone whose calibration genuinely needed the full correction sent -10.0, got rejected, and retried the identical failing write on every sensor change with no way to recover. The floor is -9.9°C now, and the manual `set_climate_temperature_offset` service checks the same bound before sending instead of letting Tado's API reject it.
- **Offset Sync could still creep an idle zone's calibration toward Tado's ±10°C storage limit** ([#343](https://github.com/hiall-fyi/tado_ce/issues/343) - @jokinzengotita, @bysalcedo) — v4.4.1 already bounded each correction to about a degree, stopping the large multi-degree swings reported there. Two separate things still let a zone keep correcting while off. The check meant to hold off a repeat correction only confirmed a poll had happened, not that the TRV's reading had actually come back different, so a zone whose reading stayed stale for hours kept walking by a degree each poll; it now waits for that reading to genuinely change. Separately, every correction was being decided against the previous poll's numbers rather than the ones that had just arrived, so a fresh reading could sit unused for a whole extra cycle; corrections now use the numbers from the poll that's actually running.

#### Settings and options

- **Opening Options while the integration hadn't finished starting up (or had failed to) could crash instead of showing you anything.** General Settings, Advanced Settings, and Reset to Defaults all read live integration state that only exists once setup has actually finished; hitting any of them during a failed setup, mid-reload, or right after removing the entry threw an error screen instead. Zone Configuration now tells you it isn't ready yet and lets you back out; the other screens just work normally.
- **Turning a feature off for one Tado home also removed that feature's entities from your other homes.** With more than one home added, switching off something like Weather or Thermal Analytics in one home's options cleaned up the matching entities for every home, not just that one. They came back once the other home reloaded or Home Assistant restarted, with their names and history intact, but until then they were simply missing. Turning a feature off now only touches the home you changed it on.
- **Thermal Analytics sensors could appear on a fresh install even with the toggle showing off.** The setting's own default disagreed with itself: the code behind it defaulted to enabled while the options-flow checkbox defaulted to off. Both now default to off, matching Smart Comfort and Adaptive Preheat, the other two opt-in toggles in the same section. If you've ever saved the toggle either way yourself, nothing changes for you.
- **Heating Cycle History could silently keep 30 days when you'd asked for less.** The retention field accepts 1–30 days, but the code behind it only accepted 7–90 and fell back to 30 for anything outside that range, including values the field itself let you type. It now accepts the same range the field promises. If you've never touched this field, your retention was already effectively 30 days under the old fallback; it's carried forward unchanged rather than dropping to the field's new 7-day default.
- **A single corrupted Heating Cycle History record could disable cycle tracking for every zone in the home, not just the one it belonged to.** Loading stored cycles never checked that each saved record still had every field it needs, so one malformed entry threw an error that turned the whole feature off until the record was gone, rather than being skipped on its own. It's isolated to the one bad record now; every other zone and cycle keeps working.
- **A corrupted Smart Comfort cache record for one zone could stop the integration loading for the whole home.** Restoring the cached per-zone history never checked that each zone's saved record still had every field it needs, and nothing caught the error above that point, so one zone's bad cache took setup down for every zone. A bad zone's cache is now skipped and logged instead, and every other zone loads normally.
- **Reset to Defaults could leave the Internet Bridge toggle showing on with no credentials behind it.** Resetting everything when you had no bridge credentials to begin with, or resetting just the Bridge section on its own, cleared the credentials but left the toggle untouched. It's cleared along with them now. Every place that acts on the toggle already checks for credentials first, so this never actually did anything, it just looked confusing.
- **Clearing the Boiler Flow Temperature Entity left its Boiler Flow Temp sensor behind as "no longer provided".** Clearing the field in Advanced Settings, or resetting Outdoor Sensors (or everything) to defaults, now removes the sensor too. If your Tado system reports flow temperature on its own, the sensor comes straight back after the reload, with its name and history intact.
- **The manual sign-in screen showed your Tado refresh token as you typed it.** Every other credential field in the integration masks its input; this one, the fallback sign-in method for when Tado's own login server is down, didn't. It's masked the same way now.

#### Internet Bridge

- **Turning off Internet Bridge in General Settings didn't actually turn it off.** The toggle saved its state but nothing read it back: the bridge kept polling its local API in the background and its entities stayed, regardless of what the switch showed. The only way to actually stop using a paired bridge was Reset to Defaults, which also wiped your credentials. The toggle now does what it shows: polling stops, and the bridge's entities clean up on disable the same way every other feature toggle's do. Credentials are left alone either way, so re-enabling doesn't ask you to re-enter them.
- **Turning off Internet Bridge, clearing its credentials, or resetting it to defaults could also remove your Boiler Flow Temp sensor.** The bridge cleanup matches entities by a shared substring so it can catch its own boiler-related sensor, and the Boiler Flow Temp sensor's own ID happened to contain the same substring with nothing excluding it. It's excluded now, so that sensor is left alone; it works without a bridge at all.
- **A bridge that only shows up in your home's own device list, not inside any zone, didn't get a Home Assistant device entry at all, and when a bridge did get one, its name was the raw serial number, it sat outside the Tado CE Hub instead of nested under it, and it was empty, none of its own sensors lived there.** All of that's fixed now: this kind of bridge registers properly, and every bridge's device reads "Internet Bridge" and nests under the Hub like every other device, whether or not you've turned on Internet Bridge local control. Its connection sensor, renamed from "Bridge" to "Connection" so it doesn't repeat the device's own name, now shows online or offline either way too, reading straight from Tado's cloud data when local control isn't set up. The capability, schema-version, and boiler-side discovery sensors still need local control, since that data genuinely doesn't exist without it, but they now live on the bridge's own device instead of the Hub.
- **A bridge that stopped answering kept showing as connected.** A request to the bridge that timed out, rather than failing outright, was never counted as a failure, so the Connection sensor stayed online however long the bridge had been unreachable. The same fault made changing Max Flow Temperature fail with an unexpected error, and made saving bridge credentials show "Unknown error" instead of the usual check-your-details message. Timeouts now count the same as any other failed request.
- **Typing your bridge serial in lowercase could split the bridge into two devices.** Tado's cloud reports the serial in capitals, and the two weren't matched up, so the bridge's local-control sensors landed on a second "Internet Bridge" device. They now share one. If you've got an empty leftover device from this, you can delete it from the device page.

#### Sensors and translations

- **The Boiler Output Temperature and Boiler Flow Temperature sensors could collide in Spanish and Portuguese.** Both translated to the same name, so Home Assistant appended `_2` to whichever sensor loaded second, and which one that was depended on your bridge's own timing. Their Spanish and Portuguese names are now distinct.
- **A dozen error messages, covering AC control, presence mode, Early Start, Child Lock, hot water, and the Max Flow Temperature control, always showed in English regardless of what language Home Assistant was set to.** Every other error in the integration already follows your own language; these had simply never been connected to Home Assistant's translation system. They now behave the same as the rest.

#### HomeKit

- **HomeKit initialization failures no longer crash the integration and take all cloud polling offline.** A transient HomeKit connection failure during setup (zeroconf unavailable, bridge unreachable, or any HomeKit library exception) now logs a warning and degrades to cloud-only polling, instead of aborting the whole config entry. Local temperature and control will recover automatically once the bridge is reachable again, and the setting can be toggled off and back on to force an immediate retry. This applies only to initialization on setup; once running, HomeKit failures are already handled without crashing.
- **HomeKit writes that stayed on the card while syncing to the cloud now retry automatically** ([#332](https://github.com/hiall-fyi/tado_ce/issues/332) - @davidjirovec). The bridge can take 30 to 40 seconds to confirm a HomeKit write with Tado's servers; the entity showed the old value in that gap even though your write was still going through. It now re-sends automatically if the sync takes too long, so the change sticks on first attempt.
- **HomeKit pairing refused to find a bridge on a zone with only a Wireless Receiver** ([#347](https://github.com/hiall-fyi/tado_ce/issues/347) - @FerranMartin) — a zone with no Smart Thermostat in it never listed a bridge among its own devices, even with a v3+ Internet Bridge confirmed present and online, because the check only ever looked at each zone's own devices. It now checks the home's own device list too, where a standalone bridge actually shows up.
- **Ticking "Pair again" or "Unpair" alongside any other Advanced Settings edit in the same save silently dropped that other edit.** The redirect to the pairing/unpairing screen fired before the rest of the form was saved. It's saved now, whether the pairing or unpairing that follows succeeds or you cancel out of it.
- **The HomeKit Pairing screen showed the PIN as you typed it, instead of masking it.** The bridge auth key field a step earlier already hid its input behind dots; this one didn't, so the 8-digit PIN stayed visible on screen and could sit unmasked in your browser's autofill history. It's masked the same way now.
- **A HomeKit-controlled zone could flicker back to its old temperature for a few seconds after being turned off** ([#332](https://github.com/hiall-fyi/tado_ce/issues/332) - @davidjirovec) — a local HomeKit write shows the new mode and target straight away, but only schedules a fresh check with Tado's cloud about 19 seconds later, unlike an app-triggered change, which forces one immediately. An ordinary poll landing in that gap could briefly show the zone's temperature from before the write, correcting itself once the scheduled check caught up a few seconds after. Harmless to look at, but an automation that tells a real thermostat adjustment apart from a background update by context, the way the Advanced Heating Control blueprint does, could mistake that flicker for someone touching the thermostat by hand. It now waits for a poll genuinely newer than the write before accepting anything that contradicts what you just set.
- **Opening HomeKit pairing while the integration hadn't finished starting up (or had failed to) could crash with "Unknown error", the same crash-class already fixed for the other Options screens above.** This screen picked up a fresh unguarded read of its own this cycle and hit the exact same bug. It now shows a plain "not ready yet" message instead. Two related gaps in the same area: a pairing that actually succeeded, but where the integration unloaded moments later, could get wrongly reported as failed, which no longer happens; and unpairing while the integration wasn't loaded could crash after your credentials were already cleared, leaving the HomeKit toggle stuck on with no pairing behind it. Unpairing now completes properly and just logs that the leftover entities will clean up on the next reload.
- **The "ticking Pair again or Unpair alongside other edits" fix above only covered a clean save.** If the same submission also had a validation error elsewhere in the form, such as Weather Compensation's minimum flow temperature exceeding the maximum, the redirect to the pairing or unpairing screen still fired anyway. That dropped your edits and hid the validation error from you, exactly what the fix above was meant to stop, just on the error path it missed. A validation error now blocks the redirect and shows you the error instead, so you can fix it and tick the box again.
- **Disabling a feature in General Settings while also first-enabling the Internet Bridge, HomeKit, or Weather Compensation's bridge prompt in the same save could leave the disabled feature's entities behind as "no longer provided".** The redirect to whichever setup screen came next skipped the entity cleanup that a plain save already runs. All three setup screens now run that same cleanup before saving.

#### Services

- **Submitting a meter reading failed outright, with Tado's cloud rejecting the request** ([#348](https://github.com/hiall-fyi/tado_ce/issues/348) - @matteorossininchi). Tado has moved this off the endpoint tado_ce used to submit through; readings now go through the same channel the Tado app itself uses.
- **The Identify Device service and button move to that same channel alongside it**, since it's the same family of endpoint as the meter-reading one above.
- **Using either service shortly after a rate limit could throw off how long the integration then waited before trying the cloud again.** Both go through the newer channel above, and its own response headers were being read as if they belonged to the same cooldown the rest of the integration tracks, sometimes cutting that cooldown short. The two are now kept separate.

### Improvements

- **Zone Configuration's temperature limits now show your AC's real hardware ceiling and floor, not a fixed 25°C/5°C.** The Options form always displayed the same default regardless of what your unit actually supports, so a 30°C-capable AC still showed 25°C as the maximum you could set, and saving without noticing could quietly cap it below its real ceiling. It now reads the same hardware capability data the climate entity itself already uses. Heating zones are unaffected, since Tado's own 5–25°C range doesn't vary by hardware.
- **Per-zone Advanced Settings fields can now be cleared back to their default with the field's own × button.** Clicking × and saving used to keep the old value anyway: the form quietly refilled the box as soon as you emptied it, so temperature limits, heating type, comfort settings, window detection, and manual override settings had no way back to their default once you'd overridden them. Clearing one now actually clears it. The two Smart Valve Control fields lost their × button instead, since a zone left with no saved mode there caused more confusion than it solved.
- **Five global Advanced Settings fields had the same problem.** Smart Comfort mode, the mold-risk window type, the two Weather Compensation preset and smoothing fields, and the Thermal Analytics zone list also kept their old value when cleared with the × button, for the same reason as the per-zone fields above. They can now be cleared back to default too.
- **The outdoor temperature, per-zone external temperature, and per-zone external humidity sensor bindings had the same problem, with their toggle left on.** Clearing the entity box and saving kept the old sensor bound regardless, for the same reason as the fields above. Clearing one now actually removes the binding.
- **Offset Sync now respects quiet hours** ([#343](https://github.com/hiall-fyi/tado_ce/issues/343) - @Si-Hill, @jokinzengotita) — a correction due overnight now waits until your day window starts instead of firing there and then, so it can't move a valve at 3am for a calibration nudge. Reuses the same day/night hours your polling cadence already follows (Advanced Settings → Polling — those two fields now say so); set them equal if you'd rather turn this off. Applies to every held correction regardless of size, not just small ones, so a large one (say, after a battery swap) also waits for your day window. Only ever delays a temperature-offset write, never a real heating decision, so Smart Valve Control keeps working normally overnight either way.
- **Corrected the Weather Compensation heating-system-preset help text.** It said choosing a preset applies "recommended defaults for slope and flow temperatures", but every non-Custom preset actually runs the same automatic calculation from your own Max/Min Flow, Shutoff and Design Outdoor Temp fields. There's no separate per-preset table. Reworded that and the three related field descriptions to describe what actually happens.

## [4.4.1] - 2026-09-06

### Home Assistant compatibility

- **Removed a HA Core deprecation warning** — the device cleanup that runs when you disable Schedule Calendar was calling a Home Assistant device-registry lookup that's deprecated and stops working in HA 2027.8. Switched to the current replacement. No behavioural change.

### Bug fixes

#### HomeKit

- **Turning a zone back on and setting a new temperature right after could still send it back to Off a few seconds later** ([#335](https://github.com/hiall-fyi/tado_ce/issues/335) - @davidjirovec) — v4.4.0 already fixed the plainer version of this: writing a temperature to an off zone through HomeKit only stores the number and doesn't turn the thermostat on, so that write goes through the cloud instead, which can. A second command sent right after the first, the way some automations restore heat once a window closes, could still slip through on HomeKit: it checked the zone's own not-yet-confirmed mode rather than what Tado's cloud had actually confirmed, so it took the HomeKit path anyway and reverted once nothing backed it up. Both commands now wait for that confirmation.
- **HomeKit setup no longer walks a bridgeless home to a PIN entry screen** — turning on HomeKit with no v3 or v3+ Internet Bridge among your zones (a home with only Smart AC Control units, or a v2 GW-prefix bridge) used to lead straight to a PIN prompt for a device the pairing scan could never find, ending in "please try again" either way. It now says why up front and lets you back out, instead of a dead end dressed up as a login screen.
- **A HomeKit bridge that reconnects on its own now clears its own repair notice** — after a bridge lost its pairing, Tado CE raises a notice suggesting a factory reset and a re-pair. An ordinary automatic reconnect that fixed the pairing by itself (an HA restart, a retry) used to leave that notice sitting there regardless, still asking you to redo a step you no longer needed. A successful reconnect now clears it, the same as re-pairing manually already did.

#### Zone lifecycle and state

- **Removing a zone no longer wipes every zone's Smart Comfort history** — v4.4.0 fixed this same bug for per-zone settings (Smart Valve Control mode, external sensors, temperature limits): take a radiator off your Tado account or delete a zone in the Tado app, and the integration tidied its saved data too hard, wiping everything rather than trimming the one zone that left. The same bug was still there for Smart Comfort's saved temperature history, used for heating-rate estimates and preheat timing. Nothing looked wrong at the time, because the running integration carried on using what it already had in memory; the history only disappeared at the next restart. History belonging to a zone that no longer exists is now left alone; nothing reads it, so it costs you nothing.
- **A failed temperature, mode, fan, swing, timer, or operation-mode change no longer leaves a snapshot behind for Restore Previous State to wrongly apply later** — every one of those actions saves the zone's state first, so you can put it back with the Restore Previous State service. Several of them saved that snapshot before knowing whether the change actually went through, so a write Tado rejected still left a snapshot sitting there, ready to be restored onto a zone that never actually changed in the first place. Every one of those actions now only saves the snapshot once the change is confirmed.
- **A zone with no type reported by Tado no longer creates a full heating entity** — if a zone came back from Tado's API with no type at all, the integration treated it as a heating zone anyway: a live thermostat entity, plus every heating sensor. It's skipped now instead, the same way every other place in the integration already handles a zone whose type is missing.
- **A zone_id Tado reuses for a different room no longer risks restoring the previous room's saved state onto it** — a service like Restore Previous State snapshots a zone's state so it can be put back later. If Tado reassigns that zone_id to a different physical room (a rare event, seen after some re-pairs), the snapshot stayed attached to the old room's data. It's now cleared the moment Tado CE detects the reassignment, the same way the zone's other settings already were.

#### Smart Valve Control

- **Valve Target could send a leftover correction to a zone that had already gone back to its schedule** — a cloud write held back by the per-zone rate limit or a Tado quota pause used to queue itself and go out on the next check regardless of what had happened in between. If the zone reached target and handed control back to Tado's schedule in that window, the held-back write still landed anyway, briefly pulling the zone off schedule again. It's not held and replayed any more: if the correction's still wanted, the very next check works it out fresh; if the zone's already back on schedule, nothing gets sent.
- **Offset Sync no longer lurches while a zone is off** ([#343](https://github.com/hiall-fyi/tado_ce/issues/343) - @Si-Hill, [#345](https://github.com/hiall-fyi/tado_ce/issues/345) - @jokinzengotita) — with an external temperature sensor configured, Offset Sync could occasionally send a large, several-degree correction to the TRV every poll while a zone was off, audible as the valve motor moving, sometimes at night. It now moves the offset by at most a degree (or your own configured minimum-change threshold, if you've set that higher) per correction, so a shaky reading produces a small nudge instead of a sudden jump. Doesn't affect heating: the correction only keeps the app's displayed temperature accurate while a zone is off, same as always.

#### Quota and notices

- **The quota-reserve pause no longer promises manual control it can't deliver** — the log line for a paused sync said temperature and mode changes would still work through the pause. True once HomeKit local control is already serving cached data, but false the one time it mattered most: a reload or restart landing while quota is already at the reserve floor, before any entity exists yet to receive that change. It now says plainly that entities are unavailable until quota resets or the first data arrives, on that specific path.
- **The rate-limited notice now clears itself on every home, not just some** — after Tado rate-limits a request, Tado CE raises a notice and clears it once syncing succeeds again. On any home running without HomeKit configured, it never actually cleared on its own: the clearing check was tied to a flag a different startup path sets, one that home's syncs never take. It now clears the same way regardless of how HomeKit is set up.

#### Smart Comfort

- **Comfort Level and Smart Comfort Target could jump by up to 2°C right at the turn of a season, with no outdoor temperature sensor bound** — both compare your room to a target that's meant to track the weather gradually. Bind an outdoor sensor and that's exactly what happens; without one, the fallback target was keyed to the calendar month, so the same room temperature could read as noticeably more or less comfortable purely because midnight ticked over into a new season, four times a year. The fallback now drifts smoothly with the day of the year instead of jumping on fixed dates.

## [4.4.0] - 2026-08-30

### Bug fixes

#### Staying available

- **Every entity went unavailable for hours when the daily API quota ran low, even with HomeKit connected** ([#340](https://github.com/hiall-fyi/tado_ce/issues/340) - @nicohabets) — Tado CE pauses cloud polling before the quota fully runs out, keeping a few calls in reserve for manual actions like setting a temperature. That pause already kept every entity live when it was triggered by Tado rejecting a request outright, but a separate guard trips first, before the quota is actually exhausted, and always dropped every zone, hub and sensor to unavailable regardless of whether HomeKit local control was connected and could have kept them updating. It now checks the same way the other guard already did, so a connected bridge keeps entities live through the whole reserve window instead of only after Tado starts rejecting requests.
- **Upgrading to Home Assistant 2026.9 no longer breaks the integration** ([#338](https://github.com/hiall-fyi/tado_ce/issues/338) - @EDelsman) — The Home Assistant 2026.9 beta removes a device-registry field the integration used to group every zone's entities under its device. Without this fix, every thermostat, sensor and other zone entity would have gone unavailable the moment you updated to it. Tado CE now checks what your installed Home Assistant supports and adapts automatically, so this works whichever way 2026.9 ships, and on everything back to Home Assistant 2025.11, the oldest version it still supports. There's nothing for you to do.
- **A bridge that drops the connection partway through pairing, not a factory reset, could spin the CPU with no backoff at all** ([#322](https://github.com/hiall-fyi/tado_ce/issues/322) - @bobbinz) — the earlier #322 fix stopped the spin that follows a factory reset, but a bridge resetting the connection mid-handshake for any other reason hit a different gap: the underlying HomeKit library retried several times a second with zero delay, invisible to Tado CE's own reconnect logic since the connection never got far enough to report a failure. It now detects that pattern from the connection's own behaviour and interrupts it with a proper backoff, leaving the factory-reset case the first fix already covers untouched.

#### Zone settings that wouldn't stick

- **Saving a zone's Options form for any reason no longer locks in whatever Minimum/Maximum Temperature or Window Type it happened to be showing** — Opening that form to change one thing, like binding an external sensor, and hitting Save stamped every other field on the page as if you'd deliberately set it, at whatever value it was already displaying. For an AC zone that can reach 30°C but has never had its own Max Temperature set, the next unrelated save quietly capped it back to 25°C, the same ceiling issue #180 fixed. The form now only saves a field when you've actually changed it. If a zone already picked up one of these stamped values before this fix, it keeps that value; re-open the form, set the field to what you actually want, and it saves correctly from there.
- **A zone with no Window Type of its own now reads the global Window Type under Advanced Settings, instead of always assuming double-pane** ([#337](https://github.com/hiall-fyi/tado_ce/issues/337) - @davidjirovec) — Surface Temperature, Mold Risk and Condensation Risk all quietly used double-pane glazing (U=2.7) for a zone with no per-zone Window Type set, whatever the global Window Type under Smart Comfort was set to, so changing it to triple-pane never reached a zone relying on it. They now read the global value instead, and a per-zone override still wins over it as before. The Options-form stamping bug above no longer freezes it either, once you save that zone's form for an unrelated reason.
- **Removing a zone no longer resets every zone's settings** — Take a radiator off your Tado account, or delete a zone in the Tado app, and the integration tidied its saved per-zone settings to match. It tidied too much: the file was emptied rather than trimmed, so Smart Valve Control mode, the external sensor you had bound, adaptive preheat, temperature limits and every other per-zone setting went back to defaults, across all your zones and not just the one that left. Nothing looked wrong at the time, because the running integration carried on using what it already had in memory. The settings only disappeared at the next restart, which could be days later, so there was nothing to connect them to a zone you removed. Settings belonging to a zone that no longer exists are now left alone; nothing reads them, so they cost you nothing.
- **A zone that replaces a deleted one no longer inherits its old schedule, Smart Valve Control setup or HomeKit control** — Take a zone off your Tado account and add a new one, and Tado can quietly reuse the same internal ID for the zone. The integration had no way to tell the two apart, so the new zone silently picked up whatever the old one had configured: its cached schedule, its Smart Valve Control or Offset Sync setup including any external sensor you'd bound to it, and its HomeKit device mapping. It now recognises when a zone's internal ID has changed hands and clears all of that, so a replacement zone starts with a clean slate instead of someone else's settings.

#### HomeKit writes and pairing

- **Turning a zone back on from Off with HomeKit connected could silently do nothing** ([#335](https://github.com/hiall-fyi/tado_ce/issues/335) - @motoko-bv) — Setting a new temperature tried the HomeKit bridge first and only fell back to Tado's cloud if that failed. A HomeKit setpoint isn't a power switch though: writing it to a thermostat that's off changes the stored number without turning the zone on, so the bridge reported success while Tado never created an overlay, and the card reverted a few minutes later once nothing confirmed the change. Turning a zone on from Off, whether by setting a temperature or switching its mode to Heat, now always goes through the cloud, the only write that can both turn it on and carry Tado's overlay settings.
- **Pressing Heat on an off zone could send the wrong target** — Tado's frost-protection temperature (5°C) shows on the card while a zone sits off under a manual override, and asking to heat from there is meant to fall back to a sensible 20°C rather than send that placeholder on. The check for whether the card was showing the frost placeholder only looked at the number itself, so a zone following its schedule to a genuine 5°C target, or an off zone under Schedule or Away rather than a manual override, got silently bumped to 20°C too. It now checks the zone's actual state instead of the number, so only a real frost-protection Off gets the 20°C fallback.
- **HomeKit pairing now tells you what actually went wrong** ([#334](https://github.com/hiall-fyi/tado_ce/issues/334) - @BirbByte) — The two likeliest first-time failures, no bridge found on the network and a bridge that is still paired to something else, both came out as "Pairing failed, please try again". The integration knew which one it was and had a specific message for each, and the form was throwing them away. You now get the real reason, so "reset the bridge" and "check the bridge is reachable" stop looking like the same problem.

#### Schedules and quota

- **Schedule Calendar now works on the free API tier** — Enabling it on the 100-call tier produced no calendar entities at all, and never would. Before fetching a schedule it checked what quota was left against a threshold that, on that tier, is the whole day's allowance, so it always concluded quota was too low, even first thing after a reset. The warning it logged then promised an entity once the quota reset, which could never arrive. It now works to a call budget: it spends what the day can spare, up to a quarter of the allowance in one go, and leaves any zones it doesn't reach for the next restart or for that zone's Refresh Schedule button. Paid tiers were unaffected.
- **Smart Valve Control's Valve Target mode now works without Schedule Calendar enabled** — it reads the zone's Tado schedule to know what target to hold, and Schedule Calendar was the only thing that ever fetched one. On a calendar-off install, a Valve Target zone was evaluated every poll and never activated; where it did activate (via a manual overlay), the moment that overlay cleared it lost its only source of a schedule and could never reactivate. The schedule now fetches automatically for any zone using Valve Target, on the ordinary polling cycle, independent of Schedule Calendar. Offset Sync mode doesn't read the schedule and was never affected.
- **A zone that changes from a radiator to an AC unit no longer keeps its old schedule** — the cached schedule from before the change could otherwise be read as if it belonged to the zone's new type.
- **A zone type change from radiator to AC (or back) could still slip through if Home Assistant restarted at exactly the wrong moment** — detecting it relies on remembering each zone's last-known type, and that memory only lived in the running integration, not on disk. A restart between the change happening and the next check meant the new type looked like it had always been that way, so the old schedule never got cleared. That memory is now saved as it updates, closing the gap.
- **The Refresh Schedule button works without Schedule Calendar enabled, and now appears for AC zones too** — it depended on the same toggle its own fetch never needed. Every heating and AC zone now gets one.

#### Sensors and API calls

- **Offset Sync keeps correcting the device offset while a zone is off** ([#266](https://github.com/hiall-fyi/tado_ce/issues/266) - @Thilas) — Turn a zone off, or leave your whole system off over summer, and Offset Sync stopped correcting the device offset until the zone came back on, so the Tado app's room temperature reading could drift away from your external sensor's in the meantime. There's no heating decision for the offset to affect while a zone is off, but the app's display still needs it, so Offset Sync now keeps it up to date whatever the zone's power state.
- **A hot-water tank that changed hardware kept showing its old capabilities.** Swapping a boiler or updating its firmware can change whether a tank accepts a target temperature, but Tado CE only watched AC zones for that kind of change. A hot-water tank that gained or lost temperature control carried on presenting the old way (an on/off-only tank still showed as on/off-only after a swap that added a temperature dial, for instance) with no way to correct it short of removing and re-adding the integration. Hot-water zones are now watched the same way AC zones are, so a hardware or firmware change is picked up and the capabilities are re-fetched automatically.
- **The Target sensor and the climate card could disagree about an off zone's target** — with a zone off under a manual override, the climate card correctly shows the frost-protection temperature (5°C), matching the Tado app, but the Target sensor for that same zone showed unknown, since it never checked why the zone was off. It now shows the frost temperature too, so a template or automation reading either surface sees the same number. A zone that's off under its schedule or Away mode is unaffected: the sensor still reports unknown there, since the card's own value in that case isn't reliable enough yet to mirror.
- **Add Meter Reading, Identify Device and Activate Open Window could demand a re-authenticate for no reason** — if your access token happened to expire right as one of those went out, Tado CE cleared it and immediately asked you to log in again, even though a fresh token was already on its way for the next request. Repeating those three isn't safe, so they still won't retry automatically, but an expired token doesn't need to force reauth either. They now report that the request didn't go through and ask you to try again; a genuinely bad token, not just one due for a refresh, still prompts you to re-authenticate as before.

### Improvements

- **`tado_ce.refresh` can now force an immediate zone-state fetch** — the service already let you force mobile-device presence or home presence data past their normal cache window; it now has a third option, Zone states, for the actual temperature, target and mode data your cards show. With HomeKit connected, Tado CE can skip the cloud poll for a while to save API calls if HomeKit's own reading is fresh enough, so a card can lag behind a change made outside Home Assistant (the Tado app, or the thermostat itself) for longer than you'd like. Before this the only way to force a catch-up was a full integration reload.

## [4.3.3] - 2026-08-16

### Bug fixes

- **Turning a zone off now shows 5°C straight away, as one change instead of two** ([#332](https://github.com/hiall-fyi/tado_ce/issues/332) - @davidjirovec) — Switch a heating zone off and the card said "off" while still showing the old target, then jumped to 5°C by itself a few seconds later. Both now arrive together. Beyond looking odd, that second jump was indistinguishable from someone turning the dial by hand, so an automation watching for manual changes could take the 5°C as your new preference and leave the room cold when it should have warmed back up. Local control through a bridge did the same and is fixed too.
- **Turning a zone back to Heat no longer sets it to 5°C** — Because an off zone shows the 5°C frost target, switching it back to Heat without naming a temperature took that 5°C as the new setting, so the room read as on and never warmed up. It now falls back to 20°C, the same default a fresh install starts from. A 5°C you chose yourself while in Heat is left alone.
- **A zone turned on no longer reads as off underneath** — the mode changed on the card straight away while the heating indicator beside it stayed "off", until Tado caught up, which on a quiet system is a long wait. That happened both when switching a zone to Heat and when setting a timer on it, and on an AC zone the mode itself stayed off although Tado had already been told to turn on. They now match the write.
- **An off zone no longer shows a stale radiator target after a restart** — with a bridge paired, a zone that was off could show an old target read from the radiator, 16°C say, while Tado was actually holding frost protection at 5°C, flipping between the two every couple of minutes and settling on the wrong one. It lasted about five minutes after each Home Assistant restart or integration reload. Changing a target in the Tado app still reaches the card in seconds, as before.
- **A temperature change that fails no longer leaves the failed number on the card** — When Tado rejected a temperature change or the request timed out, the card kept showing the value you had tried to set until the next refresh, rather than the one still in force.

### Improvements

- **A timer's temperature reaches the card with the write** — `tado_ce.set_climate_timer` set the new target on Tado but left the previous one on the card until Tado's next refresh, which on a quiet system is a long wait. The timer itself was working; only the number shown was stale. Heating and AC zones both update straight away now. An AC mode that carries no target of its own, Fan for one, is unchanged, since there is no temperature to show.
- **Refresh Schedule button: what the guide said about it was wrong** — The feature guide offered the button as the impatient option, "rather than waiting for the next sync". There is no next sync. A zone's schedule is read once, when its calendar entity is first set up, and cached from then on, so a schedule you edit in the Tado app reaches Home Assistant only when you press this button. The guide now says so, and names what else goes stale until you do: the calendar entity, the `scheduled_target_temperature` attribute, and the target shown for a zone that is off.
- **Resuming the schedule still updates the target one step behind** — switching a zone to Auto clears the override, and the new target still turns up a few seconds after the mode, the way Off used to. It is not fixed here, and the difference is real rather than an oversight: with Off the answer is always 5°C so it can be stated up front, while after a resume the target is whatever your schedule says at that moment and only Tado knows that. Getting it right needs the integration's copy of your schedule kept up to date first, which is its own piece of work.

## [4.3.2] - 2026-08-12

### Bug fixes

- **A temperature you set no longer springs back a few seconds later** ([#330](https://github.com/hiall-fyi/tado_ce/pull/330) - @Flavien) — With a HomeKit bridge paired, changing a zone's target temperature could show the new value, then quietly revert to the old one moments afterwards, and the change never reached the Tado app either. The bridge keeps reporting the previous target for a short while after a write, and on this one path the integration was accepting that stale reading back over the value you had just set. There is already a three-minute window that tells it to trust your own change over anything the bridge echoes; the heating path never opened that window, and the air-conditioning path only opened it for changes that went via the cloud. Both now do. If you have been nudging a radiator up half a degree at a time and watching it slide back, that is this.
- **Switching a zone to Heat or Off shows straight away instead of after twenty seconds** ([#330](https://github.com/hiall-fyi/tado_ce/pull/330) - @Flavien) — With a bridge paired, changing the mode wrote to the radiator immediately but left the card showing the old mode until a follow-up check with Tado's cloud came back, about twenty seconds later. Temperature changes have always updated the card on the spot; mode changes now do the same. Zones following your schedule are unaffected, because "follow the schedule" is not something the bridge can express, so those still go via the cloud as before.
- **A Smart Valve Control zone no longer jumps to the valve figure the moment it compensates** — Smart Valve Control works by deliberately over-driving the radiator valve, so on a zone using it the card could jump to a number well above the one you asked for, 26°C against a setting of 21°C for instance, within seconds of a compensation write. That early jump is gone: the card holds the temperature you set until Tado itself reports the change. Note the card does still follow the valve figure once Tado's own data catches up a poll later, because Valve Target genuinely sets the zone's overlay to that temperature and the integration shows what Tado reports. If you want your own target on a dashboard, the `desired_target` attribute carries it, and the Smart Valve Control section of the feature guide has a template sensor for it.

## [4.3.1] - 2026-08-07

### Works on Home Assistant 2025.11 and newer, same as v4.3.0

No minimum-version change in this release, and none was ever needed.

The first build of v4.3.1 did require Home Assistant 2026.8, because of how it fixed the HomeKit clash below. That requirement is gone: the fix now works on everything from 2025.11 on. This note also claimed HACS would refuse to install v4.3.1 on an older Home Assistant, so you couldn't land on it by accident. That part was simply wrong. HACS offers it regardless of your version, and the check meant to stop the download usually has no version to compare against, so it goes ahead.

If you got the first build on a Home Assistant older than 2026.8 and the integration stopped loading, this replaces it: in HACS, open Tado CE, then ⋮ → Redownload → v4.3.1, and restart Home Assistant. Nothing was lost, and going back to v4.3.0 was always safe too.

### Still worth knowing: three things change at v5.0.0

Repeated from v4.3.0 because the release is closer now, with one correction and one addition. Nothing changes for you in this release.

**You'll need to be on v4.1.0 or later before installing v5.0.0.** This is the new one, and it's the only item here that can stop an upgrade. v5.0.0 drops the code that reads the pre-v4.1 data format, so it refuses to load if it finds settings older than that and tells you what to do instead of failing quietly. If you're on v4.1.0 or later, which almost everyone is, there is nothing to do. If you're on v3.x or v4.0.x, install v4.3.x first (your settings carry over automatically), then move to v5.0.0.

**The Predicted Window sensor is slated for retirement.** The `binary_sensor.*_window_predicted` sensor stays exactly as it is here. It drives display and insights only, never an actual heating decision, and getting its accuracy right has taken a lot of tweaking for what it gives back, so the plan is to retire it and put that effort into the core features more people rely on. If you lean on it in a dashboard or automation, raise it before v5.0.0 and it can be reconsidered.

**The Download Diagnostics button goes too.** v5.0.0 removes the **Settings → Download Diagnostics** button (the config-and-state snapshot). Sorting out an issue always comes down to a debug log, which shows what happened over time, where the snapshot only captures one frozen moment. It also carried an ongoing privacy cost, a redaction list to keep current so it never leaked a serial or token. No automation breaks and nothing you script against changes, the button just won't be there.

**Correction to the v4.3.0 note.** That note said the boiler diagnostic sensors' `bridge_` entity IDs would be renamed to `boiler_` at v5.0.0. That was wrong, and it's worth correcting because it would have read as a breaking change you needed to prepare for. Home Assistant derives an entity ID once when the entity is first created, from the name shown in your own language, and it belongs to you after that, so the integration neither sets it nor renames it. What v5.0.0 actually tidies is the internal ID these sensors use behind the scenes, which nothing you write in an automation ever refers to. Your entity IDs stay exactly as they are, and if you renamed any of them yourself, that stays too.

The full v5.0.0 list is in [ROADMAP.md](ROADMAP.md).

### Bug fixes

- **HomeKit Controller works again alongside Tado CE on Home Assistant 2026.8** ([#327](https://github.com/hiall-fyi/tado_ce/issues/327) - @jaimievansanten) — Home Assistant 2026.8 moved its built-in HomeKit Controller onto a newer version of the shared HomeKit library, while Tado CE still asked for the older one. Only one version can be installed at a time, so HomeKit Controller failed to start and every HomeKit device paired through it went unavailable, including bridges and accessories with nothing to do with Tado. Tado CE now accepts either version rather than asking for a specific one, so it uses whichever your Home Assistant ships and there is nothing left for the two to disagree about. Tado CE's own HomeKit local control was never affected, which is why this could go unnoticed on a setup that only pairs the tado bridge.
- **Installing on a Home Assistant older than 2026.8 no longer breaks the integration** ([#329](https://github.com/hiall-fyi/tado_ce/issues/329) - @Prodeguerriero) — The first build of the HomeKit fix above asked for the exact library version Home Assistant 2026.8 ships. That sorted 2026.8 and created the mirror-image problem everywhere below it, back to 2025.11, where Home Assistant wants the older library and Tado CE was then the side insisting on the newer one. The integration failed to load after a restart. Accepting either version fixes both directions, so there is nothing left to be incompatible with.

## [4.3.0] - 2026-08-01

### Heads-up: two things go away in v5.0.0

Nothing changes for you in this release, but two removals are worth flagging early so anyone who relies on them has time.

**The Predicted Window sensor is slated for retirement.** The `binary_sensor.*_window_predicted` sensor stays exactly as it is in this release. It's on the shortlist to be removed at v5.0.0 rather than kept on tuning: it drives display and insights only, never an actual heating decision, and getting its accuracy right has taken a lot of tweaking for what it gives back. The plan is to retire it and put that effort into the core features that more people rely on. If you lean on it in a dashboard or automation, raise it before v5.0.0 and it can be reconsidered.

**The Download Diagnostics button goes too.** v5.0.0 will remove the **Settings → Download Diagnostics** button (the config-and-state snapshot). In practice it hasn't earned its keep: sorting out an issue always comes down to a debug log, which shows what happened over time, where the snapshot only captures one frozen moment and can't. It also carried an ongoing privacy cost, a redaction list to keep current so it never leaked a serial or token. No automation breaks and nothing you script against changes, the button just won't be there; for any problem, a debug log is the thing to grab.

The full v5.0.0 removal list is in [ROADMAP.md](ROADMAP.md).

### Features

- **New `tado_ce.refresh` service to force a presence fetch** ([#303](https://github.com/hiall-fyi/tado_ce/issues/303) - @davidjirovec). Presence data (mobile devices, home/away) refreshes on a minimum interval to protect your API quota, which also floors how fast an automation can force it. The new service forces an immediate fetch of one of those, bypassing that floor for the one call, for anyone driving their own refresh cadence rather than relying on the automatic schedule. The automatic polling floor still applies the rest of the time.
- **Structured issue report forms**. Reporting a bug or asking for a feature now goes through GitHub's form chooser instead of a blank box, so the details that speed up a diagnosis (version, Home Assistant version, logs) get asked for up front. The in-app "report an issue" links point at the chooser too.

### Improvements

- **Outdoor temperature binding moved to its own "Outdoor Sensors" setting**. The outdoor temperature entity used to sit under Smart Comfort, so reaching it meant turning on a feature you might not want. It now lives in its own always-visible section under Advanced Settings, so any feature that reads outdoor temperature (Smart Comfort, mold risk) can reach it without switching on something unrelated. Your existing binding carries over untouched.
- **General Settings toggles regrouped**. The Tado Features toggles were listed in the order they were added, mixing presence, data, and view options together. They're now grouped by what they do: presence first, then data, then view. Weather Compensation moves to the end of Smart Automations since it needs the Internet Bridge first. Display order only, nothing behaves differently.

### Bug fixes

- **Custom polling interval can be cleared again**. Emptying the custom day or night interval box used to re-fill the old value on save, so the only way back to automatic timing was to type 0. Clearing the box now returns that interval to automatic as you'd expect.
- **AC heating/cooling status reads correctly on older firmware**. On AC units running older Tado firmware, the climate entity's action (Heating / Cooling / Idle) could show wrong because the power reading came in a shape the entity didn't recognise. It now reads both firmware shapes, so the action matches what the unit is actually doing.
- **The open-window detection count now actually counts**. The "detections today" figure on the open-window sensor was stuck at 0 and its last-detected time never updated, because the counter was checked a moment after the sensor had already marked itself detected, so the check never saw the change. Both now update on each detection.
- **HomeKit local control recovers on its own after a bridge firmware update or reconfigure**. When the tado bridge updated its firmware or rearranged its devices without dropping the connection, local control could quietly fall back to cloud (slower reactions, temperature offsets not applying straight away) and stay there until you reloaded the integration. It now spots the change and rebuilds its local device map on its own, so control comes back without a reload. It also copes with the bridge being briefly unreachable while it reboots, which is exactly when a firmware update rebuilds the map: it holds on to the working map and retries instead of being left with nothing to poll.
- **Re-pairing HomeKit brings local control straight back**. After the bridge lost its pairing (most often a factory reset), entering a new setup code saved the pairing and cleared the repair notification, but local control stayed on cloud until you restarted Home Assistant. Re-pairing now reconnects on its own once the code is accepted.
- **The HomeKit repair notification points at the right setting**. When the bridge pairing was lost, the notification sent you to General Settings to switch HomeKit on, which does nothing when it is already on, so there was no way to reach the setup code prompt by following it. It now points at Advanced Settings → HomeKit → "Pair again", which is the option that actually reopens the prompt.
- **A factory-reset bridge no longer churns the CPU** ([#322](https://github.com/hiall-fyi/tado_ce/issues/322) - @bobbinz, @onorbe). After the bridge was reset, Tado CE kept holding the old pairing, so every time the bridge announced itself on the network it tried to authenticate again and failed a second or two later, over and over, with a visible CPU cost. It now releases the dead pairing properly, so the retries stop and you get the repair notification instead.
- **Room temperature no longer shows a stale HomeKit reading as a cloud one**. On any home with the bridge paired, the temperature merge wrote its result back over the cloud reading it had just read, so the real cloud value was lost for that cycle. If you had set a room to read temperature from the cloud, it could show a HomeKit value labelled as cloud, and a stale one at that. The merge now keeps to itself and the cloud reading stays intact.
- **AC temperature changes sent over HomeKit are now checked against the cloud**. Heating zones already re-checked with Tado shortly after a local write, so a change the bridge accepted but never passed on would correct itself. AC zones did not, so a lost write could sit on screen as if it had worked until the next scheduled refresh. AC now does the same check.

## [4.2.1] - 2026-07-25

### Bug fixes

- **HomeKit local control now maps every room after a re-pair** ([#322](https://github.com/hiall-fyi/tado_ce/issues/322) - @bobbinz) — after re-pairing the bridge, some rooms could stay on cloud control while others went local, and it never sorted itself out. The bridge hands its radiators over one at a time, so a moment after pairing only some were visible, and the mapping stopped as soon as the first room matched instead of carrying on until every room was covered. It now keeps filling in rooms until they are all mapped, so a re-pair brings the whole home back to local control on its own.
- **Clearer HomeKit pairing error when another controller has the bridge** ([#322](https://github.com/hiall-fyi/tado_ce/issues/322) - @onorbe) — a pairing attempt that failed because Homebridge, Apple Home, or Home Assistant's own HomeKit was already holding the bridge showed a plain "incorrect PIN", pointing you at a code that was actually fine. The message now names the other likely cause, so you know to stop the competing controller and try again.
- **HomeKit pairing no longer tries to pair a stray bulb** ([#322](https://github.com/hiall-fyi/tado_ce/issues/322) - @bobbinz) — the pairing scan picked the first unpaired HomeKit device it saw on the network, without checking it was actually a tado bridge. On a home with unpaired HomeKit bulbs (or any other loose HomeKit accessory), it could send the tado code to a bulb, which turned it away as a wrong code even though the code was right. It now looks specifically for the tado bridge and walks past everything else.
- **Window detection counters survive a reload** — removing or reloading the integration dropped that day's open-window detection counts, so they reset instead of carrying over. They are now saved cleanly on the way out.

## [4.2.0] - 2026-07-16

### ⚠️ Heads-up: a legacy-cleanup release (v5.0.0) is on the horizon

Nothing changes for you in this release. But v5.0.0 will be a spring-clean that drops backward-compat code built up over the v3.x and v4.x cycles, and a few of those removals are worth knowing about early because they affect how you call services or which entity IDs you script against. Two to plan around:

- **Old swing values.** Automations calling `climate.set_swing_mode` with the old unified values (`off` / `vertical` / `horizontal` / `both`) have logged a deprecation warning since v4.1.0 and still work today, but the compatibility shim is removed at v5.0.0. Move them to the per-axis services (`climate.set_swing_horizontal_mode` and `climate.set_swing_vertical_mode`) before then. If your swing automations don't log a deprecation warning, they're already on the new services and need no change.
- **Boiler sensor entity IDs.** v4.1.4 renamed the boiler diagnostic sensors' display names from "Bridge …" to "Boiler …", but their entity IDs still carry the old `bridge_` wording. v5.0.0 aligns the IDs to `boiler_` with a migration step, so anything scripting against the old IDs will want updating around then. *(Corrected in v4.3.1: this turned out to be wrong. Entity IDs are yours, not the integration's, and v5.0.0 does not touch them. Nothing to update. See the v4.3.1 entry.)*

There's no date for v5.0.0 yet. The full list of planned removals (option-key migration, entity-naming polish, dead-code sweep, service-call consistency, and more) is in [ROADMAP.md](ROADMAP.md) under "v5.0.0 — Legacy cleanup", worth a read if you have automations or dashboards built on Tado CE.

### Features

- **Heating circuit control** ([#316](https://github.com/hiall-fyi/tado_ce/issues/316) - @rustyd0g) — a new per-zone select to assign a heating zone to a boiler circuit, or to "No heating circuit". Setting a zone to no circuit lets its radiator valves still open to soak up residual heat whenever the boiler is already running for another room, without that room ever firing the boiler itself, which is a genuine energy lever on a multi-circuit system. It's off by default; turn on **Heating Circuit Control** under Settings, and each heating zone gets the select (single-circuit homes get it too, for the no-circuit option). The circuit assignment reads back on the normal sync cadence rather than instantly, and it's fetched only when you enable the option, so it adds no polling for anyone who doesn't use it. Needs a bridge with boiler circuits. If you use the [Pulse Climate Card](https://github.com/hiall-fyi/pulse-card), version 1.9.0 adds an opt-in `heating_circuit` chip that shows a zone's circuit at a glance.

### Bug fixes

- **Hot-room comfort insights show up in summer** — a room getting too hot only raised a comfort insight while its heating was on, so all summer (heating off) a room could sit at 30°C or more and the insight list stayed silent, even though the Comfort Level sensor already read "Sweltering". The hot-side insight now fires whether or not heating is on. The cold-side one still waits for heating to be on, since a room that sits well below its target with the heating off is already flagged by the "heating off, room cold" insight. On air-conditioning zones the advice now points at the AC (lower the setpoint, turn on cooling) rather than telling you to reduce heating.
- **A dangerously hot room now outranks a low battery** — comfort insights all carried the same medium priority, so a room hot enough to be a real health risk sat level with, and below, a routine low-battery warning in the insight list. Heat now takes its priority from the feels-like temperature on the standard heat-index scale: the "Danger" band (heat cramps or exhaustion likely) is high priority, "Extreme Danger" (heat stroke likely) is critical, and milder heat stays medium. The priority and the recommendation text now come from the same feels-like reading, so a critical heat insight also carries the "feels like X°C" warning.
- **Hot water remembers your chosen temperature** ([#317](https://github.com/hiall-fyi/tado_ce/issues/317) - @Siiya27) — on a temperature-controlled tank, switching to Heat after the water had been off jumped to the tank's maximum instead of the temperature you last set. The target was dropped each time the tank went off, and again on a restart, so there was nothing left to resume to. It's now kept through both, so Heat comes back at your value (say 52°C) rather than the maximum. The temperature control also appears as soon as the tank supports it, instead of only after the next poll catches it on.

### Improvements

- **Heat and cold alerts for vulnerable occupants** — a new option under Advanced Settings, in its own Comfort & Safety section. For homes with elderly, infant, or unwell occupants, it raises both heat and cold warnings one level earlier, since the same temperature carries more risk for them. Cold alerts step up when a room with the heating off drops into a health-risk range (high below 16°C, critical below 12°C). Off by default.

## [4.1.4] - 2026-07-11

### Bug fixes

- **Phone trackers are grouped under the Tado CE device again** ([#314](https://github.com/hiall-fyi/tado_ce/issues/314) - @arnoslag) — v4.1.3 got the trackers reporting home / away again, but they sat loose in the entity list instead of under the Tado CE device. The tracker type introduced in v4.1.2 doesn't create a device entry at all. They've moved back to the tracker type that does, so each phone shows under the device as it did in v4.1.1, while keeping the Home Assistant compatibility that prompted the original change. Presence (home / not_home) and the geofencing sensor are unchanged.
- **Bridge connected sensor now works on setups with no boiler** ([#275](https://github.com/hiall-fyi/tado_ce/issues/275) - @50494554524F) — the sensor read the bridge's online flag from the boiler-wiring response, which is empty when nothing is wired to the bridge (a radiator-only home). On those setups it showed Unknown and never updated. It now falls back to reading the bridge's own connection status from the home device list, so the on / off state works whether or not a boiler is wired. Setups with a boiler or heat pump were already correct and are unaffected.
- **Hot water switches to Heat again on temperature-controlled tanks** ([#317](https://github.com/hiall-fyi/tado_ce/issues/317) - @Siiya27) — on hot-water zones that take a target temperature (solar or cylinder systems, not simple on/off combis), switching to Heat or pressing a boost-timer button failed every time the water was already off. Tado rejected the request because the sent payload left the temperature out. It now includes a target with the on request (your last-known one, or the tank's maximum if there isn't one), so Heat and the timer work again. On/off-only combi tanks are unaffected and still send a plain on with no temperature.

### Improvements

- **Boiler diagnostic sensors renamed from "Bridge …" to "Boiler …"** ([#275](https://github.com/hiall-fyi/tado_ce/issues/275) - @50494554524F) — the sensors fed by the bridge's boiler-wiring data (wiring state, flow and output temperature, the wired-device details) were all prefixed "Bridge", which read as if they were about the bridge itself rather than the boiler. They now read "Boiler Wiring State", "Boiler Flow Temperature", and so on. Display names only, so automations and dashboards keep working; the entity IDs are unchanged.

## [4.1.3] - 2026-07-08

### Bug fixes

- **Bridge connected sensor now reflects the bridge, not the cloud** ([#275](https://github.com/hiall-fyi/tado_ce/issues/275) - @50494554524F) — the "Bridge connected" sensor read whether the last call to Tado's cloud succeeded, not whether the bridge itself was online. Because that call is cloud-hosted, an offline bridge still got a reply and the sensor stayed on "connected" indefinitely, even across a reload. It now reads the bridge's own online status from Tado's response. Its on/off state tracks the bridge; if the Tado cloud itself becomes unreachable, the sensor shows unavailable rather than a stale reading. Only affects setups using the bridge connection with a serial and auth key.
- **HomeKit pairing recovers from a wrong code** ([#313](https://github.com/hiall-fyi/tado_ce/issues/313) - @Siiya27) — entering the wrong code on the first pairing attempt (for example the 4-digit auth code instead of the 8-digit setup code) left HomeKit switched on but never actually paired, with no way back to the code prompt short of disabling and re-enabling it. Two fixes: the setup code is now checked for the right format before pairing is attempted, with a message naming the code you need, and a new "Pair again" option in the HomeKit settings reopens the code prompt directly so you can recover without the toggle dance.
- **Mobile presence trackers no longer show unavailable** ([#314](https://github.com/hiall-fyi/tado_ce/issues/314) - @arnoslag) — a regression in v4.1.2: after the move to Home Assistant's connected/disconnected tracker style, the per-user phone trackers (`device_tracker.anne` and the like) all read "unavailable", while the home-wide presence sensor stayed correct. The new tracker type keys its identity on a hardware address, which Tado phones don't have, so each tracker registered with no identity and Home Assistant couldn't attach or restore it. The trackers now keep their own stable identity and report home / not_home per user as before. Downgrading to v4.1.1 was the workaround; this removes the need.
- **Sensors show unavailable instead of a stale reading when their own data goes away** — a handful of sensors could keep displaying their last value as if it were current after the thing behind them disappeared. The battery, connection and child-lock entities for a TRV you've removed from your account held the old reading, and the outside temperature, solar and weather-state sensors kept their last value when a poll came back without weather data. These now report unavailable and drop the stale reading. Individual thermal-model sensors (heating rate, inertia, and so on) also go unavailable when a poll fails, rather than showing a value from before the failure.


## [4.1.2] - 2026-07-05

### Home Assistant compatibility

- **Mobile presence trackers ready for Home Assistant 2027.7** — Home Assistant is retiring the old way location-based trackers report their state, and logged a deprecation warning for the Tado phone presence trackers on 2026.7.1. They've been moved to the connected/disconnected style that fits how Tado actually reports presence (a plain home / away flag, since Tado never gives out phone coordinates). The tracker state (`home` / `not_home`) and its attributes are unchanged; the one visible difference is the `source_type` attribute now reads `router` instead of `gps`, which is the honest label for a presence flag rather than a GPS fix. If you have an automation or template keyed on `source_type: gps` for a Tado tracker, update it to `router`.

### Bug fixes

- **Device Temperature Offsets show up with the toggle alone** ([#311](https://github.com/hiall-fyi/tado_ce/discussions/311) - @janchrillesen) — a question on this thread turned up a latent bug: with Device Temperature Offsets on but no zone running Smart Valve Control or Offset Sync, the offset was never fetched, so `offset_celsius` never appeared for anyone who only wanted to watch it. The offset now follows its own toggle: switch it on and it shows on your heating climate entities, and it keeps re-reading on the usual cadence instead of freezing at the boot value. The earlier restriction was meant to skip a pointless fetch when nothing used the offset, but the display itself is what uses it.
- **Bridge connection drops surface faster** — when the bridge API becomes unreachable (a network drop, or the Tado cloud rejecting the bridge call), the Bridge connected sensor now updates on the bridge's own polling cycle instead of waiting for the next cloud poll to come round. Only affects setups using the bridge connection with a serial and auth key.


## [4.1.1] - 2026-06-27

### Bug fixes

- **Integration no longer fails to load when HomeKit can't start** ([#308](https://github.com/hiall-fyi/tado_ce/issues/308) - @wisskid) — if you had HomeKit local control switched on but your Home Assistant host has no zeroconf service running, the whole integration crashed at startup and even the cloud side stopped working. HomeKit local control is optional, so it now quietly falls back to cloud-only and the integration loads normally. The same protection now covers a bridge that drops out while HomeKit is connecting, during startup or on a later refresh, so a dropped bridge falls back to cloud instead of taking the integration down with it. If you want local control, the fix is to add `default_config:` (or `zeroconf:`) to your `configuration.yaml` and restart.
- **Clearer pairing error when zeroconf is missing** ([#308](https://github.com/hiall-fyi/tado_ce/issues/308) - @wisskid) — trying to pair the HomeKit bridge on a host with no zeroconf service used to show a generic "pairing failed". It now names the actual cause and tells you to add `default_config:` (or `zeroconf:`) and restart.


## [4.1.0] - 2026-06-23

**AC swing axes, automation-friendly Smart Valve writes, temperature source control, HomeKit reliability**

Upgrading from v4.0.3: HACS auto-update, no config changes needed. All per-zone settings, HomeKit pairings, and sensor history carry forward. If you have automations or templates that read `swing_mode`, see the Migration section below.

### Features

- **Split AC swing into vertical and horizontal axes** ([#270](https://github.com/hiall-fyi/tado_ce/issues/270) - @Ralf84) — AC zones now expose a `Swing (vertical)` and a `Swing (horizontal)` dropdown, each populated from the cloud-reported capability set for your specific unit. Pick a fixed louver position on either dropdown to stop oscillation on that axis — useful in bedrooms or children's rooms where a constantly moving louver is disruptive. Simple `On / Off` units keep a two-value dropdown. Fine-grained positions (`UP`, `MID_DOWN`, `LEFT`, `MID_RIGHT`) are exposed directly where the unit reports them, with translations in German, Spanish, French, Italian, Dutch, and Portuguese.
- **Set a zone target from an automation without tripping Smart Valve Control** ([#256](https://github.com/hiall-fyi/tado_ce/issues/256) - @apilone) — the common holiday-automation workaround (raise a zone target on a bridge day) used to look identical to a manual slider grab, so Smart Valve Control backed off and left the room cold. The new `tado_ce.set_schedule_temperature` service marks the write as a scheduled change: the controller keeps compensating towards the new target and hands back to your schedule at the next Tado block. Leave `force_override` off (the default) to respect any manual override you made by hand; turn it on when the automation must take priority regardless.
- **Choose which temperature reading each zone shows** ([#293](https://github.com/hiall-fyi/tado_ce/discussions/293) - @churchofnoise) — a new per-zone Temperature source setting (Configure → Zone Configuration → Temperature). Automatic prefers the fast HomeKit reading when it's fresh and falls back to the cloud; HomeKit always prefers the local reading; Cloud always shows Tado's. An external temperature sensor, if you've set one, still takes precedence. This governs what the dashboard shows only; Smart Valve Control always calibrates against its own reading.
- **Identify a specific TRV or thermostat from Home Assistant** ([#291](https://github.com/hiall-fyi/tado_ce/issues/291) - @bobbinz) — each device now gets its own Identify button that flashes the LED so you can tell which physical radiator is which. Multi-TRV zones get one button per device. It flashes over HomeKit when the bridge is connected (no API call) and falls back to the cloud otherwise. The existing `identify_device` service now covers TRVs and thermostats, not just bridges.

### Improvements

- **Configurable refresh intervals for Home Presence, Weather Data, and Mobile Device Tracking** ([#303](https://github.com/hiall-fyi/tado_ce/issues/303) - @davidjirovec) — the per-type refresh floors (5 min for presence and mobile, 30 min for weather) were previously fixed. They're now configurable in Advanced Settings → Polling & API, each behind its own feature toggle. Defaults stay unchanged. On a 20,000-call plan, dialling presence and mobile down to 1 minute costs around 1,440 calls per device per day and gives tighter geofencing latency for automations.
- **Override duration relabelled to match the Tado app, with three options instead of four** — "Until you resume schedule", "Until next automatic change", and "Timer" replace the old "Tado Default" / "Next Time Block" / "Timer" / "Manual" wording. "Next Time Block" was a silent duplicate since v2.1.0; removing it loses nothing. New installs and new zones now default to "Until you resume schedule". The Timer cap rises from 3 hours to 12 hours, matching the Tado app.
- **Card actions update immediately and roll back on failure** — temperature sliders already worked this way; HVAC mode dropdowns, timer buttons, water-heater on/off, and boost buttons now match. If the cloud rejects or times out, the card reverts with an error toast.
- **AC capabilities refresh themselves after a re-pair or hardware swap** ([Discussion #280](https://github.com/hiall-fyi/tado_ce/discussions/280) - @Trebor87) — when you replaced or re-paired a Smart AC controller, the integration kept showing the old supported modes until you pressed Refresh AC Capabilities by hand. It now watches each zone's device serial and firmware version and re-fetches automatically on a swap or re-pair.
- **Re-pair, hardware swap, and zone changes on the Tado side are detected automatically** ([Discussion #280](https://github.com/hiall-fyi/tado_ce/discussions/280) - @Trebor87) — cache invalidation now triggers on the next quick poll instead of waiting for the next HA restart.
- **Device state sensors stay current** ([#286](https://github.com/hiall-fyi/tado_ce/issues/286) - @Fred224) — Connection, firmware version, and battery sensors used to freeze at boot-time values. They now refresh hourly on paid Auto-Assist tiers and every four hours on the free tier, so a controller dropping its cloud uplink shows up as Disconnected within the cycle.
- **Mold Risk % sensor renamed to Mold Risk Indicator** ([#90](https://github.com/hiall-fyi/tado_ce/issues/90) - @ChrisMarriott38) — the old name read like "percentage of mold risk" when it's actually surface relative humidity. The trailing `%` also caused a slug collision (`sensor.<zone>_mold_risk_2`) on fresh installs. Existing `entity_id`, `unique_id`, and attribute names are unchanged; only the UI label changes.
- **API Reference doc retired** — `API_REFERENCE.md` was mostly internal call-code taxonomy and material already in the Features Guide. The genuinely useful parts (rate-limit reset detection, per-tier polling guidance, API troubleshooting) now live in the Features Guide under Smart Polling and Troubleshooting. If you'd bookmarked the old file, those topics are all in [FEATURES_GUIDE.md](FEATURES_GUIDE.md) now.

### Bug fixes

- **Fan speed changes now reach older AC units** ([#305](https://github.com/hiall-fyi/tado_ce/issues/305) - @stefanzweig1979) — on units whose firmware reports fan options under the older naming (seen on Toshiba, Mitsubishi, and Fujitsu setups), changing the fan mode updated the dashboard but never reached the AC: temperature still applied, fan did not, and the Tado app kept showing the old setting. The integration was sending the fan setting under the wrong field name, which the cloud quietly ignored. It now sends the field the unit expects. Newer units were never affected.
- **Overnight Offset Sync swing fixed** ([#262](https://github.com/hiall-fyi/tado_ce/issues/262) - @simonotter) — with an external temperature sensor on a zone, the offset could drift to the ±10°C cap overnight and lurch back, leaving the room cold by morning. The controller now waits for Tado's room reading to reflect its last write before correcting again, so it can't chase a stale number into the cap.
- **Offset drift refresh no longer bursts every zone at once** ([#277](https://github.com/hiall-fyi/tado_ce/issues/277) - @wrowlands3) — the periodic offset drift refresh used to re-read every climate zone in one cycle, costing eight cloud calls at once on an eight-zone home. It now visits one zone per cycle, rotating through them, for a steady one call per cycle.
- **Presence mode no longer reverts to Home after a restart** ([#302](https://github.com/hiall-fyi/tado_ce/issues/302) - @beltra) — setting presence to Away with Home State Sync off held the change in memory but never wrote it to disk, so a restart brought back the last polled value. Presence changes are now saved immediately and survive a restart whether or not Sync is on.
- **Device Temperature Offsets no longer read every zone on startup when Smart Valve Control is off** ([#304](https://github.com/hiall-fyi/tado_ce/issues/304) - @wrowlands3) — with the display toggle on but SVC off everywhere, the integration was fetching every zone's stored offset on every restart and every hour for data nothing was using. Offset fetches now only run when at least one zone has Smart Valve Control or Offset Sync active.
- **Heating mode and room target no longer flip back and forth on HomeKit + cloud zones** ([#296](https://github.com/hiall-fyi/tado_ce/issues/296) - @apilone) — with both HomeKit and cloud polling active, the mode could oscillate because the integration accepted HomeKit's mode on the same value the cloud derives your schedule onto. HVAC mode now comes from the cloud only; room temperature still follows HomeKit for speed.
- **HomeKit local control now activates as soon as the zone mapping is ready** — when the link between each radiator and its zone built a moment late, local control could stay off until the next restart. It now starts listening the moment the mapping is built.
- **HomeKit local control now recovers automatically when the bridge is unreachable at startup** — if the bridge was offline or not yet reachable when HA started, the integration stayed cloud-only permanently until you reloaded. The reconnect loop now starts immediately on a failed startup connect.
- **A factory-reset bridge now surfaces a repair notice instead of retrying forever** — when the bridge is factory-reset, the stored pairing no longer matches. The integration now stops retrying and raises a Home Assistant Repairs notification pointing you to Settings → Tado CE → Configure to re-pair. Transient failures (bridge temporarily unreachable, network blip) continue to retry as before.
- **Pairing error messages are more specific** — the pairing flow now distinguishes between a wrong PIN, too many attempts, a busy bridge, a bridge that's already paired, and generic network errors, instead of guessing from the error text.
- **Removing the Tado CE integration clears its repair notices** — previously, removing and re-adding could leave stale "re-authenticate" or "quota exceeded" notices in the HA UI. They're now dismissed automatically on removal.
- **`tado_ce_ready` event now reaches boot-time automations** ([#287](https://github.com/hiall-fyi/tado_ce/issues/287) - @Newreader) — the event was firing before automation triggers had registered their listeners on a cold HA start. Anyone with an automation triggered by `tado_ce_ready` saw it never run after a restart, only after a manual reload. Fixed by deferring the fire until HA has fully started.
- **State Restore captures only persist on successful cloud writes** ([#278](https://github.com/hiall-fyi/tado_ce/issues/278) - @Newreader) — previously a snapshot was saved before the cloud write confirmed, so a failed write left a stale entry that could be replayed later. Captures now correspond to confirmed state changes only.
- **Resuming a zone already on schedule no longer wastes an API call** — `restore_previous_state`, the Resume All Schedules button, and setting a hot-water zone back to Auto used to fire a cloud call to clear an overlay that wasn't there. They now skip zones with no active overlay.
- **Setting a zone to Auto now clears an active override** — a zone carrying a timer or "until next automatic change" override used to ignore an Auto request because the mode already looked like Auto. It now clears the override so the zone genuinely returns to its schedule.
- **`set_schedule_temperature` target preserved when Smart Valve Control is already active** — if SVC was compensating toward a target when the service was called, the next evaluation could silently reset it back to the current schedule block. The target is now preserved until the schedule genuinely advances.
- **Advanced Settings no longer errors immediately after saving General Settings** — opening Advanced Settings in the same session as a General Settings save could hit a crash while the integration was still reloading. It now returns an empty page and works normally once the reload finishes.

### ⚠️ Migration

**Service-call automations using the old unified swing value** (`swing_mode: off / vertical / horizontal / both`) keep working with a deprecation warning logged per call. The compat shim is removed in v5.0.0:

```yaml
# Before (v4.0)
- service: climate.set_swing_mode
  data:
    entity_id: climate.tado_ce_living_room
    swing_mode: both

# After (v4.1+)
- service: climate.set_swing_mode
  data:
    entity_id: climate.tado_ce_living_room
    swing_mode: on
- service: climate.set_swing_horizontal_mode
  data:
    entity_id: climate.tado_ce_living_room
    swing_horizontal_mode: on
```

**Templates and Lovelace conditions** reading `state_attr('climate.X', 'swing_mode')` and matching `'both'`, `'vertical'`, or `'horizontal'` need updating. After v4.1 the attribute holds raw values like `'on'`, `'off'`, `'up'`, `'auto'`. Check `swing_mode` and `swing_horizontal_mode` separately:

```jinja
{# Before #}
{% if state_attr('climate.tado_ce_living_room', 'swing_mode') == 'both' %}

{# After #}
{% set v = state_attr('climate.tado_ce_living_room', 'swing_mode') %}
{% set h = state_attr('climate.tado_ce_living_room', 'swing_horizontal_mode') %}
{% if v not in ['off', None] and h not in ['off', None] %}
```

## [4.0.3] - 2026-06-10

A small stable patch, all bug fixes surfaced by internal audits of the code that changed across the v4.0 line, plus two HomeKit pairing fixes. Nothing here changes how you set anything up; if your installation has been fine, these are quiet correctness fixes.

### Bug fixes

- **Fixed the hot-water temperature snapping back after you set it** — changing a hot-water target temperature updated the slider straight away, then the next poll briefly reverted it to Tado's old reported value before correcting itself a poll later. The new value now holds on the dashboard until the cloud confirms it, so the slider stays where you put it.
- **Fixed Smart Valve and Offset Sync zones going quiet after a token expiry** — if your Tado token expired while a Smart Valve or Offset Sync zone was writing in the background, the write failed silently and the zone stopped responding until the next poll happened to hit the same error. Both now start the reauth prompt straight away, the same as the rest of the integration already did.
- **Fixed rate-limit recovery not kicking in when a write hit the quota** — if your daily Tado quota ran out while the integration was writing (a Smart Valve or Offset Sync adjustment, or a service call), it kept retrying into the exhausted quota and the "rate-limited" Repairs notice never showed for those writes. The rate-limit signal was being dropped before it reached the recovery path, so only the polling side ever surfaced it. Writes now record the back-off window, raise the same Repairs notice the polling path already did, and hold off until the window clears instead of retrying into a wall.
- **`tado_ce.resume_schedule` no longer wastes an API call on zones already on schedule** — resuming a zone that had no active overlay still fired a cloud call to clear an overlay that wasn't there. That skip existed once and was dropped in an earlier rewrite without anything noticing; it is now back, so resuming an already-on-schedule zone costs nothing.
- **Fixed the Offset Sync clamp warning going missing when a write was queued** — when the correction Offset Sync needs is larger than Tado's ±10°C device-offset limit, it flags the value as clamped so you know the displayed temperature still won't match the external sensor. If that write happened to be queued behind a rate-limit or quota back-off, the flag was lost when the queued write finally went out, so the dashboard showed the offset as if it had fully applied. The clamp flag now survives the queue.
- **Fixed HomeKit local control staying off after pairing** — after pairing the bridge, your zones could stay on cloud control because the link between each radiator and its room was only worked out once, right after pairing, before the bridge connection had settled. If that first attempt came up empty it never tried again until you reloaded the integration. It now retries on each polling cycle until the link is built, so local control comes up on its own.
- **Fixed being unable to recover after turning HomeKit off** — disabling HomeKit and later turning it back on demanded a fresh pairing PIN even though the pairing was still stored, and the option to unpair had vanished from Advanced Settings, so a disabled bridge was stuck both ways. Re-enabling now reconnects with the existing pairing, and the unpair toggle stays available whenever there's a pairing to remove, regardless of whether HomeKit is currently on.

### Documentation

- **Fixed the open-window automation example that didn't close the window** ([#295](https://github.com/hiall-fyi/tado_ce/issues/295) - @apilone) — the Features Guide paired `set_open_window_mode` (which writes a frost overlay) with `deactivate_open_window` to clear it, but `deactivate_open_window` only cancels an open window Tado detected itself, so it had nothing to act on and the zone stayed in frost protection. The example now uses `resume_schedule`, and the three open-window services' descriptions spell out which clears which.

### Under the hood

- Removed a handful of dead code paths an audit turned up: four config validators that the read-time range clamps had already made redundant, an unused cache-freshness check with no callers, and a stale re-export left over from a rename. No behaviour change.

## [4.0.2] - 2026-06-07

A stable patch on the v4.0 line, rolling up the v4.1.0-beta.2 work plus two passes that were scoped for v4.1.0-beta.3 and pulled forward so v4.0.x users don't have to wait for the v4.1.0 beta cycle to finish.

The headline is an adaptive-polling reframe. A 1,000-call-tier home with HomeKit connected was collapsing to 1-minute polling and burning through its daily quota. Polling now matches how fast each kind of data actually changes: weather and presence refresh on their own slower schedule instead of riding the zone-state cadence, the adaptive floor is a flat 5 minutes regardless of how big your quota is (zone temperature doesn't change any faster on a bigger plan), and HomeKit-connected setups follow your Cloud Data Refresh dial. If you want faster than 5 minutes, a custom polling interval still gets you there. Full detail under Quota handling below.

The other half is how the integration behaves when something goes wrong with Tado's cloud. Previously several classes of failure (refresh token revoked, persistent 403, rate-limit window) silently froze your entities on stale data with no UI cue. The integration now routes each into the right Home Assistant primitive: a reauth prompt for a dead token, a Repairs issue and the `Retry-After` window honoured for rate-limit, a clean error toast on service calls that hit either. Programmer bugs that the old code wrapped and silent-retried forever now surface as actual errors so they can be fixed.

If your installation has been running fine, this release should be largely invisible to you. If it hasn't been, you'll find out faster.

### Worth knowing before you upgrade

- **Cloud-only setups go `unavailable` during a rate-limit window** instead of staying on stale cached values. They recover on the first successful sync after the `Retry-After` window passes. Automations that compare temperature attributes (`>`, `<`) during that window may behave differently. HomeKit-paired setups are unaffected.
- **HomeKit-connected polling now follows your Cloud Data Refresh dial.** If you relied on the old automatic rate being faster than your dial, set a custom polling interval (Configure → Advanced Settings → Polling & API) to pin it back.
- **The automatic polling floor is now a flat 5 minutes for everyone.** If you're on a large quota (the 20,000-call plan) and relied on the old behaviour automatically polling faster than 5 minutes, set a custom polling interval (Configure → Advanced Settings → Polling & API) to pin it back. A custom interval below 5 minutes is honoured as long as your quota can sustain it.
- **Presence and mobile-device locations refresh at most every 5 minutes** in cloud-only mode (they used to update every poll). For tighter presence latency, rely on Home Assistant's own device_tracker or person integration rather than Tado's cloud presence.
- **A custom polling interval now governs zone updates only.** Weather and presence keep their own slower schedule regardless, so a fast custom interval no longer drags them along.

### When the cloud goes wrong, you see it

- **Reauth flow triggers when your refresh token is revoked** — if Tado invalidates your token (password change, manual revoke, persistent CDN block past three retries), the integration now raises a reauth prompt in Home Assistant. Previously the cloud calls returned silently, your entities stayed on stale data, and you had to notice and reload manually. The same flow also fires when a 401 hits a non-retryable POST (meter reading submission etc.) or when the home ID is missing from your config.
- **Rate-limit window honoured properly** — when Tado returns HTTP 429 with a `Retry-After` header, a cloud-only setup now waits for exactly that long before the next poll instead of polling on its configured interval and re-burning the 429. (A HomeKit-connected setup keeps serving its local readings through the window instead, so it doesn't re-burn the 429 either.) The 429 also surfaces as a Repairs issue ("Tado CE: Cloud rate-limited") with the recovery time, plus a `rate_limited_until` attribute on the API Usage sensor so dashboards can show it. The repair clears itself on the first successful sync after recovery.
- **Service calls during cloud trouble show the right error** — pressing "set temperature" or running `tado_ce.resume_schedule` while your token is dead now triggers reauth (with a toast saying "Tado authentication required") instead of a generic "set failed". Hitting the same service during a rate-limit window shows "Tado API rate-limited. Try again in N min." with the actual cooldown. Six service handlers (`set_temperature_offset`, `add_meter_reading`, `identify_device`, `set_away_configuration`, `activate_open_window`, `deactivate_open_window`) that previously bypassed this routing now flow through the same path.
- **HomeKit-connected installations stay live during cloud trouble** — if HomeKit local control is paired and the cloud is rate-limited or having a transient blip, your entities now stay live on HomeKit data instead of going `unavailable`. The Repairs entry still appears so you know cloud is down, but the dashboard isn't disrupted. Cloud-only setups (no HomeKit pairing) keep the existing behaviour: entities go `unavailable` and recover on the next successful sync.

### Home Assistant compatibility

- **Removed a HA Core deprecation warning** — Tado CE was using a device-tracker import path that HA Core marked deprecated and is removing in HA 2027.6. Switched to the current path. The "deprecated alias TrackerEntity was used from tado_ce" warning that appeared on every startup is gone. No behavioural change.

### Persistence

- **Auto-detect Tado-side zone changes** ([Discussion #280](https://github.com/hiall-fyi/tado_ce/discussions/280) - @Trebor87) — re-pair, hardware swap, and zone add/remove on the Tado side now triggers cache invalidation automatically. The integration picks up the change on the next quick poll (5-30 min depending on cadence) and refetches the affected entries. The Refresh AC Capabilities hub button stays as a manual escape hatch.
- **Stale zone cleanup** — when a zone is removed in the Tado app, the integration now drops every cached reference to it on the next poll rather than carrying stale data until the next HA restart.
- **Device state stays current** ([#286](https://github.com/hiall-fyi/tado_ce/issues/286) - @Fred224) — the Connection, firmware version, and battery sensors used to freeze at boot-time values until you restarted HA. They now refresh on a periodic cadence (hourly on the 1,000-call transitional tier and the 20,000-call legacy tier, every 4 hours on the 100-call free tier), so an AC controller that drops Tado's cloud uplink (E04 errors, mains blip, Wi-Fi flap) actually shows up as Disconnected within the cycle, and reconnections clear it the same way.

### Bug fixes

- **`tado_ce_ready` event now reaches boot-time automations** ([#287](https://github.com/hiall-fyi/tado_ce/issues/287) - @Newreader) — the event was firing as soon as the integration finished its setup, which on a cold HA start happens before automation triggers register their listeners. Anyone with an automation triggered by `tado_ce_ready` saw it never run after a restart, only after a manual reload. Fixed by deferring the fire until HA has fully started; the reload path is unchanged because that one runs while HA is already up.
- **Refresh AC Capabilities button now actually refreshes** — since v4.0.0-beta.5's storage migration, the button was deleting a legacy file path that no longer exists, so the cache stayed populated and the re-fetch was silently skipped. Pressing the button now properly invalidates the cache and forces a fresh fetch from Tado, which is what you needed it to do all along after re-pairing a Smart AC controller.
- **Mobile device trackers now explain the Unknown state** ([Discussion #271](https://github.com/hiall-fyi/tado_ce/discussions/271) - @Prodeguerriero) — when a phone's Tado-app geo-tracking is on but the Tado cloud isn't receiving its location, the device tracker entity now exposes a `location_status` attribute reading `no_location_reported` instead of leaving you guessing why the entity reads Unknown. On Android the most common cause is battery optimisation killing the Tado app's background location service — the attribute names that scenario explicitly so you know where to look in the OS settings rather than chasing it as a Tado CE bug.

### State Restore

- **Captures only persist on successful cloud writes** ([#278](https://github.com/hiall-fyi/tado_ce/issues/278) - @Newreader, root-cause companion to v4.0.1's defensive 2-poll gate) — previously a snapshot was saved before the cloud write fired, so a failed write left a stale entry that could be replayed by a later overlay-cleared event. Captures now correspond to known-applied state changes only.

### User-action consistency

- **Card actions update the dashboard immediately and roll back on failure** — temperature sliders already worked this way; HVAC mode dropdowns, timer buttons, water-heater on/off, and boost/smart-boost buttons now match. The card updates the moment you click, and if the cloud rejects or times out it rolls back with an error toast. The `tado_ce.turn_off_all_zones`, `tado_ce.resume_schedule`, `tado_ce.set_open_window_mode`, and `tado_ce.restore_previous_state` services write to the cloud and then trigger an immediate refresh, so the dashboard catches up within a second rather than instantly; a failure there surfaces as an error on the service call rather than an optimistic roll-back.

### Quota handling

- **Low-quota gate now scales with your tier** — three places in the integration back off optional cloud work when remaining quota is low: the offset drift refresh, the calendar schedule fetch on first load, and the Smart Day/Night polling switch. All three used a hardcoded 100-call threshold, sized for the 100-call free tier. On the 1,000-call transitional tier that fires at 10% remaining (sensible). On the 20,000-call legacy tier it fires at 0.5% remaining (way too late — manual actions had no cushion). The threshold is now tier-aware: 10% of your daily limit, with a 100-call absolute floor. Free tier unchanged. Transitional tier unchanged at the boundary. Legacy tier now backs off at 2,000 remaining instead of 100, leaving 1,900 calls of headroom for manual actions.
- **Polling now matches how fast each kind of data actually changes** ([#289](https://github.com/hiall-fyi/tado_ce/issues/289) - @driagi) — weather, presence, and mobile-device locations used to refresh on the same cadence as your zone temperatures, so a fast polling interval fetched them far more often than they ever change. Presence and mobile locations had no rate limit at all and fired on every single poll. They now refresh at most every 30 minutes (weather) or 5 minutes (presence and locations) no matter how fast your zones poll. The adaptive polling floor is now a flat 5 minutes for everyone, whatever your daily call limit. The old logic let a big quota buy a faster automatic cadence (down to 1-minute polling), which is what was quietly burning through the day's calls for no real gain: zone temperature doesn't change any faster just because your plan is bigger. If you genuinely want faster than 5 minutes, set a custom polling interval and it's honoured as-is. And when HomeKit local control is connected, the cloud cadence follows your Cloud Data Refresh setting instead of an automatic faster rate. A custom polling interval now governs your zone updates only; weather and presence keep their own slower schedule. The API Usage sensor gained `weather_last_fetched_min_ago`, `presence_last_fetched_min_ago`, and `mobile_devices_last_fetched_min_ago` attributes so you can see which data type is using calls.

### i18n

- **Mold Risk % renamed to Mold Risk Indicator** ([#90](https://github.com/hiall-fyi/tado_ce/issues/90) - @ChrisMarriott38) — the numeric humidity sensor (added in v2.0.1) used to display as `Mold Risk %`, which read like "percentage of mold risk" but is actually surface relative humidity. The trailing `%` also caused a slug collision on fresh installs because HA's slugify drops it, so the entity was landing as `sensor.<zone>_mold_risk_2`. The friendly name is now `Mold Risk Indicator` across all seven locales (DE, ES, FR, IT, NL, PT translated via DeepL). Existing installs are unaffected: `entity_id`, `unique_id`, `device_class=HUMIDITY` (so HA still appends `%` in the UI), and all attribute names stay the same. Only the UI label changes, and fresh installs from this release onward get a clean auto-generated slug without the `_2` suffix.

### Internal (no user-visible change)

- **Programmer bugs no longer silent-retry forever** — a number of `except Exception` catches across the API client, Smart Valve Control, services helpers, and rate-limit gate were swallowing programmer bugs (KeyError on a malformed response, AttributeError after a refactor, etc.) and silent-retrying them on every poll. Those catches are now scoped to the specific exception types they actually need to handle, so bugs surface as real errors with full tracebacks. (A couple of deliberate last-resort catches remain, e.g. the API client's "unexpected error, abandon this call and retry next poll" fallback, which is intentional rather than a swallowed bug.) If something regresses in a future Tado API change, you should see it as a failed-to-load integration rather than a silently degraded one.
- **Cloud-unreachable log gets quieter** — the warning that fired every poll when HomeKit was carrying entities through a cloud outage now logs once on the unavailable transition and once on recovery, matching Home Assistant's `log-when-unavailable` Quality Scale rule. No fewer events, just no log spam.
- **Settings descriptions corrected** — the bridge auth code is described as 4-digit (it is; the 8-digit figure was the HomeKit pairing code creeping in). The Mobile Device Tracking description now spells out that Frequent Mobile Sync lives under Advanced Settings → Polling & API and only appears once tracking is turned on and saved. The Device Sync Delay description gained its range and what to do with it. A couple of stale labels that pointed at controls which had moved were dropped.
- **Four unused feature toggles removed** — `zone_diagnostics`, `device_controls`, `boost_buttons`, and `environment_sensors` config keys had no UI anywhere and sat permanently on. The features they gated still run exactly as before; only the dead config keys are gone.

## [4.0.1] - 2026-06-03

The biggest user-visible change is the AC swing dropdown split into separate vertical and horizontal axes, which already shipped to beta testers as v4.1.0-beta.1. AC users on fine-grained swing units (Mitsubishi, Fujitsu, similar) can now park each axis independently instead of being forced into a single sweeping motion.

Beyond the swing change, this release rolls up swing-fix polish, an AC HomeKit documentation correction (Smart AC Control V3+ units don't go through the bridge), and several defensive fixes raised by beta testers and v4.0 users.

### Features

- **`tado_ce.turn_off_all_zones` service** ([#283](https://github.com/hiall-fyi/tado_ce/issues/283) - @hapklaar) — Mirrors the Tado app's "Turn OFF all rooms" button. One call places every climate zone (heating + AC) into a manual OFF overlay; schedules stay suppressed until you resume each zone manually. Designed for "outside temperature above 15°C — turn off everything" automations where the next schedule block would otherwise override the off state. Hot water out of scope (Tado's own button targets climate zones only). FEATURES_GUIDE entry #14 has the full automation example.

### Bug Fixes

- **State Restore: defensive 2-poll confirmation before firing the restoration event** ([#278](https://github.com/hiall-fyi/tado_ce/issues/278) - @Newreader) — the `tado_ce_state_restoration_available` event was firing the moment a single poll showed a zone's overlay had cleared. A single observation can be a transient (quota-reset window, partial poll response, brief upstream blip) rather than a real overlay clear. The integration now waits for two consecutive polls confirming the same overlay clear before firing the event, filtering out transients without changing steady-state behaviour. The event still fires on real overlay clears (timer expiry, user resume from Tado app), just one polling cycle later (~5–12 minutes depending on cadence). FEATURES_GUIDE adds a defensive listener pattern (delay + re-check) for any automation subscribed to this event. Reported by @Newreader after observing a frost-protection overlay reverting to schedule heat in his setup; the underlying mechanism (whether transient API response or upstream Tado server behaviour) is still under investigation, but the defensive gate addresses the symptom regardless.
- **Polling resume log line no longer fires when never paused** — the polling-pause check was logging "expected reset time XX:XX UTC has passed — resuming polling" on every poll cycle once 24 hours had elapsed since the last quota reset, even on tiers where polling was never paused (anyone on 1000+ tier under normal load). The Tado API doesn't always refresh its quota-reset timestamp promptly, so the condition stayed True every cycle and the log filled with duplicates. The line now only fires on an actual paused → unpaused transition. Cosmetic fix; no behavioural change.
- **Drift refresh log line surfaces per-cycle quota cost** ([#277](https://github.com/hiall-fyi/tado_ce/issues/277) - @wrowlands3) — `Offset Sync: drift refresh complete` now ends with `... N cloud call(s) used this cycle` so users can audit drift refresh quota usage without inferring N from rate-limit decrement traces. FEATURES_GUIDE Smart Polling adds a worked daily-total formula and notes the quota-low pause threshold.
- **Adaptive polling now scales correctly across quota tiers** ([#276](https://github.com/hiall-fyi/tado_ce/issues/276) - @churchofnoise) — The narrowing direction of the adaptive math was capped at 5 minutes regardless of available quota, leaving 20K legacy-tier users polling 1/3 of what their quota afforded. The cap is now 1 minute (Tado's cloud doesn't update faster than that anyway), so high-quota users get sub-5-minute polling automatically. 100-call free tier and 1,000-call transitional tier unchanged because the math widens well above the floor on those budgets.
- **Swing dropdowns now follow physical louver order** ([#270](https://github.com/hiall-fyi/tado_ce/issues/270) - @BirbByte) — On units that report fine-grained positions, the dropdown was alphabetical (`Down / Mid / Mid (down) / Mid (up) / Up`), which doesn't map to where the louver actually sits. Vertical now reads top-to-bottom (`Auto, Up, Mid (up), Mid, Mid (down), Down, On`) and horizontal reads left-to-right (`Auto, Left, Mid (left), Mid, Mid (right), Right, On`), matching the Tado app and most AC remotes. Unknown values Tado adds in future fall through alphabetically at the tail so they stay visible.
- **Swing dropdown icons are now consistent** ([#270](https://github.com/hiall-fyi/tado_ce/issues/270) - @BirbByte) — `On` was picking up Home Assistant's built-in `mdi:swap-vertical` while the fixed positions had no icon at all, which looked uneven. Each swing value now ships its own icon: directional arrows for the position values, the auto-mode glyph for `Auto`, the swap glyphs for continuous `On`, and a small dot for `Off`.

### Improvements

- **DeepL polysemy fixes for swing translations** — DeepL guessed the wrong sense for several context-free single-word labels. `On` came back as a preposition or article in all six locales (`Am` in German, `El` in Spanish, etc.), `Right` came back as "correct" in four (`Richtig` / `Giusto` / `Juist` / `Certo`), Spanish and Portuguese had `Auto` translated literally as "car", and Italian's `Up` came out as the scroll-up sense. 21 hand-fixed strings across the six locales. Thanks to @Ralf84 for catching the German pair on first install.

### Documentation

- **Smart AC Control V3+ HomeKit support corrected** ([Discussion #271](https://github.com/hiall-fyi/tado_ce/discussions/271) - @MacrosorcH) — the Supported devices table read `✅ (temperature only)` for Smart AC Control V3 / V3+ since v4.0.0 GA, but @MacrosorcH pointed out that Smart AC Control units are standalone WiFi accessories with their own HomeKit pairing code, not bridged through the Internet Bridge. Tado CE only handles the bridge pairing flow today, so an AC unit's own standalone HomeKit pairing isn't wired in. (A simple AC temperature change can still go local over a connected bridge, the same fast path heating uses; mode, fan, and swing writes go through the cloud.) The table cell is now `❌` with a pointer to the FEATURES_GUIDE explanation; ROADMAP records standalone-unit pairing as a no-hardware-no-code future-consideration item rather than scoped work.
- **HomeKit local control setup steps fixed** ([Discussion #271](https://github.com/hiall-fyi/tado_ce/discussions/271) - @clude86) — The README setup section incorrectly told users to add the Tado bridge as an HA HomeKit Device first; this claims the bridge's single HomeKit-controller slot and stops Tado CE from finding it. Setup now starts directly from the Tado app's HomeKit pairing code straight into Tado CE's Configure form, no HA HomeKit Device step required.
- **TRV LED feedback after a HomeKit-routed write** ([#281](https://github.com/hiall-fyi/tado_ce/issues/281) - @amplitur) — Documented that the HomeKit Accessory Protocol doesn't carry a feedback channel for the LED-flash visual confirmation, with `tado_ce.identify_device` shown as a manual workaround.
- **Hub-level buttons documented in FEATURES_GUIDE** ([Discussion #280](https://github.com/hiall-fyi/tado_ce/discussions/280) - @Trebor87) — New "Hub Buttons" section in Enhanced Controls covers Resume All Schedules, Refresh AC Capabilities, and Refresh Schedule. Each entry lists entity_id, what the button does, when to press, and quota cost. Refresh AC Capabilities is the existing recovery path for AC zones whose HVAC modes show as `[OFF]` only after re-pairing — it was hard to find before, now it's documented properly.
- **Quota Reserve switch surfaced in Smart Polling docs** — The `switch.tado_ce_{home_id}_quota_reserve_enabled` entity is now named in the Quota Reserve section so users know which switch toggles the protection.
- **Child Lock and Early Start switches dedicated section** — New entry in Enhanced Controls explains the per-device (Child Lock) vs per-zone (Early Start) distinction, sync direction, and API cost.
- **Event-listener safety patterns** — New "Event listeners for automation builders" section lists the 5 events tado_ce fires and shows a defensive listener pattern (delay + re-check) for `tado_ce_state_restoration_available`. Defensive code in 4.0.1 covers most transients; the doc pattern covers the rest.
- **`add_meter_reading` and `identify_device` services documented**. Both have been live since v3.x but only had handler-level wiring, no user docs. FEATURES_GUIDE now covers `add_meter_reading` (submit a gas or electricity reading to Tado's Energy IQ, with an automation example for monthly smart-meter readings) and `identify_device` (flash the LED on a TRV by serial, useful for finding the offline one in a multi-TRV zone).
- **v5.0.0 upgrade-path notice**. A future v5.0.0 will drop the in-place migration code that upgrades v3.x option keys, entity IDs, and storage layouts. README and FEATURES_GUIDE now flag this early so any v3.x install still around can upgrade through v4.x first; one-jump v3.x to v5.0.0 won't be supported. No timeline yet, surfacing months ahead so there's no rush.

### i18n

- **Hub button display names renamed for clarity** — `Resume All` → `Resume All Schedules`; `Refresh AC` → `Refresh AC Capabilities`. The entity name itself now tells users what the button does without needing to consult docs. DeepL pass for DE/ES/FR/IT/NL/PT, with hand-fixes for two polysemy cases (DE "anzeigen" → "fortsetzen"; ES "Volver a" → "Reanudar").

### Internal

- **Codebase cleanup, no user-visible behaviour change.** Removed `EntityMeta.legacy_name` (a pre-translation_key holdover with 67 dead callsites and zero consumers), the one-time Test Mode entity-cleanup pass that's been a no-op since v4.0.0-beta.7 ran on every install, and `async_create_deprecated_config_issue` (a YAML-deprecation repair helper that was never called and structurally couldn't be, since Tado CE doesn't accept YAML configuration). Net 111 lines of dead code dropped from the integration. Translation files lose the now-orphaned `deprecated_yaml_config` repair string across all seven locales, kept in sync via the existing translation consistency check.

The unified `Off / Vertical / Horizontal / Both` swing dropdown is replaced with two independent dropdowns, one per axis. Units that report fine-grained louver positions (Mitsubishi, Fujitsu, and similar) can now be parked at a fixed direction such as Up, Mid, or Mid (left) instead of being forced into a sweeping motion.

### Features

- **Split AC swing into vertical and horizontal axes** ([#270](https://github.com/hiall-fyi/tado_ce/issues/270) - @Ralf84) — AC zones now expose a `Swing (vertical)` and a `Swing (horizontal)` dropdown, each populated from the cloud-reported capability set for your specific unit. Pick a fixed louver position on either dropdown to stop oscillation on that axis — useful in bedrooms or children's rooms where a constantly moving louver is disruptive. Simple `On / Off` units keep a two-value dropdown.
- **Fine-grained louver positions for capable AC units** — Units that report values like `UP`, `MID_DOWN`, `LEFT`, `MID_RIGHT` now expose those values directly in the dropdowns. Translations land in German, Spanish, French, Italian, Dutch, and Portuguese alongside English.

### Bug Fixes

- **Swing changes no longer silently drop the off-axis on `OFF`-less units** ([#270](https://github.com/hiall-fyi/tado_ce/issues/270) - @Ralf84) — Picking "Vertical" on a Mitsubishi or Fujitsu unit (which doesn't report `OFF` as a swing value) used to send only `verticalSwing=ON` and omit `horizontalSwing` from the payload, leaving the bridge to keep whatever horizontal state it last had. Each axis now writes its own value independently and the silent-drop fallback is gone.
- **Picking "On" from a swing dropdown no longer silently moves the off-axis** — `On` was incorrectly being translated as a legacy v4.0 unified value, which set the opposite axis to `Off` and logged a deprecation warning the user hadn't earned. `On` is now treated as a v4.1 raw axis value and only the axis you picked moves.

### Improvements

- **One log line per AC write failure, not two** — Temperature, HVAC mode, fan mode, and swing writes used to log the specific failure reason (timeout, exception, or "rejected by Tado") and then a generic "write failed" warning right after. The generic line now fires only when no specific reason was logged, so a timeout produces a single warning rather than two.

### ⚠️ Migration

**Service-call automations** — calls using the old unified value (`swing_mode: off / vertical / horizontal / both`) keep working with a deprecation warning logged each call. The compat shim is removed in v5.0.0. Recipe:

```yaml
# Before (v4.0)
- service: climate.set_swing_mode
  data:
    entity_id: climate.tado_ce_living_room
    swing_mode: both

# After (v4.1+)
- service: climate.set_swing_mode
  data:
    entity_id: climate.tado_ce_living_room
    swing_mode: on        # or 'auto', 'up', 'mid', etc. — your unit's capability
- service: climate.set_swing_horizontal_mode
  data:
    entity_id: climate.tado_ce_living_room
    swing_horizontal_mode: on
```

**Dashboard templates and Lovelace conditions** — anything reading `state_attr('climate.X', 'swing_mode')` and matching `'both'`, `'vertical'`, or `'horizontal'` needs updating. The compat shim covers service calls, not state reads. After v4.1 the attribute holds raw values like `'on'`, `'off'`, `'up'`, `'auto'`. Cards and templates should switch to checking `swing_mode` and `swing_horizontal_mode` separately:

```jinja
{# Before #}
{% if state_attr('climate.tado_ce_living_room', 'swing_mode') == 'both' %}

{# After #}
{% set v = state_attr('climate.tado_ce_living_room', 'swing_mode') %}
{% set h = state_attr('climate.tado_ce_living_room', 'swing_horizontal_mode') %}
{% if v not in ['off', None] and h not in ['off', None] %}
```

**HomeKit users with AC zones** — temperature and HVAC mode still update locally via HomeKit (typically within 2 seconds). Swing changes still go through Tado's cloud, so picking a swing position uses cloud quota and confirms on the next cloud poll (typically 5–30 minutes). Same as v4.0 — not a regression. A follow-up to wire HomeKit's binary `SwingMode` characteristic into the new vertical-axis dropdown for ON/OFF AC units is being scoped separately.

## [4.0.0] - 2026-05-23

**HomeKit Local Control & Smart Valve Control**

Existing v3.5.3 installs upgrade in place — data, schedules, and HomeKit pairings migrate automatically.

### ⚠️ Breaking Changes

- **Connection sensors are now binary sensors** ([#160](https://github.com/hiall-fyi/tado_ce/issues/160) - @Thilas, @jeverley) — `sensor.tado_ce_*_connection` entities migrate to `binary_sensor.tado_ce_*_connection` with the Connectivity device class. The migration is automatic on first startup; automations or dashboard cards referencing the old IDs need updating.
- **Hot water power sensor is now a binary sensor** ([#160](https://github.com/hiall-fyi/tado_ce/issues/160) - @jeverley) — `sensor.tado_ce_*_power` migrates to `binary_sensor.tado_ce_*_power` with the Power device class. Same — update any references.

### Features

- **HomeKit Local Control for Tado Internet Bridge** — Pair your Tado bridge via HomeKit and temperature / mode changes go through your local network instead of Tado's cloud, with sensor pushes arriving within ~2 seconds (cloud-only mode is bound by your polling interval, typically 5–30 minutes). The integration tracks how many API calls HomeKit saves you per day. If HomeKit becomes unavailable, the integration automatically falls back to the cloud and tries to recover in the background. Set up under **Settings → Tado CE → Configure → General Settings → enable HomeKit**.
- **Smart Valve Control — two modes for compensating inaccurate TRV readings** ([Discussion #231](https://github.com/hiall-fyi/tado_ce/discussions/231) - @Si-Hill, @wrowlands3, [#221](https://github.com/hiall-fyi/tado_ce/issues/221) - @simonotter) — TRV built-in sensors sit on the radiator and read warmer than the room, so Tado closes the valve before the room reaches target. With an external temperature sensor configured for a zone, you can now choose how to compensate:
  - **Offset Sync (recommended)** — Writes a device temperature offset so the Tado app and Tado's own modulation see your external sensor's reading.
  - **Valve Target (advanced)** — Directly overrides the TRV setpoint. Use only when Offset Sync isn't enough.

  Mutually exclusive per zone. Configure under **Settings → Tado CE → Configure → Zone Configuration → External Sensors → Smart Valve Control Mode**. Adjustments go via HomeKit when available (no API cost), with cloud as fallback. The controller backs off on manual changes and resumes on the next schedule block. See [FEATURES_GUIDE.md](FEATURES_GUIDE.md#smart-valve-control) for details.
- **`tado_ce_ready` event for startup automations** ([#246](https://github.com/hiall-fyi/tado_ce/issues/246) - @Newreader) — Trigger startup automations on the `tado_ce_ready` event instead of guessing timing with delays or `wait_template` chains. The event fires once all climate entities have real data — temperature, offset, overlay mode, the lot. Payload includes `home_id`, `entry_id`, and `zone_count` for multi-home filtering.
- **Climate entity exposes Offset Sync clamp state** ([#262](https://github.com/hiall-fyi/tado_ce/issues/262) - @simonotter) — When the gap between your external sensor and the TRV needs a correction larger than ±10°C, Tado clamps the offset at the limit. The climate entity now exposes `offset_clamped: true` and `offset_clamp_direction: hit_max | hit_min` so dashboards and automations can react. A warning fires in the log so you know to check for draughts, a cold external wall behind the TRV, or an external sensor placed somewhere warmer than the radiator.

### Bug Fixes

- **Tado app changes now reach Home Assistant within seconds when HomeKit is connected** ([#253](https://github.com/hiall-fyi/tado_ce/issues/253) - @apilone, [#261](https://github.com/hiall-fyi/tado_ce/issues/261) - @apilone) — Changing temperature or HVAC mode in the Tado phone app used to take up to one cloud poll cycle to show in HA. With HomeKit connected, target temperature and mode now update from bridge events in real time, including when you flip a zone from OFF to HEAT or set a temperature on an OFF zone.
- **Climate card now shows OFF correctly** ([#258](https://github.com/hiall-fyi/tado_ce/issues/258) - @Newreader, @apilone, [Discussion #219](https://github.com/hiall-fyi/tado_ce/discussions/219) - @dragorex71) — When a zone was off — via schedule, Away mode, or `set_hvac_mode: off` — the card showed the previous heat target (e.g. 23°C) and HVAC mode "auto" while Tado was actually running frost protection at 5°C. The card now shows 5°C and "off" to match Tado's actual state.
- **HomeKit no longer overwrites your changes with stale cached values** ([#253](https://github.com/hiall-fyi/tado_ce/issues/253) - @apilone) — After changing temperature or mode, the bridge could push a stale value within seconds and undo your change. There's now a 3-minute write protection window after any HomeKit or cloud write — during this window, the bridge's stale target temperature and mode are ignored until the cloud confirms the actual state.
- **Heating controls no longer get stuck after a silent HomeKit failure** — If a HomeKit write completed locally but never reached Tado's servers, the integration could keep showing "heating" indefinitely and skip subsequent commands. Writes are now verified against Tado's cloud, the stale state is cleared if not confirmed, and future writes for that zone fall through to cloud until HomeKit recovers.
- **Service calls now refresh the entity immediately** ([Discussion #219](https://github.com/hiall-fyi/tado_ce/discussions/219) - @jeverley) — `set_open_window_mode`, `restore_previous_state`, `resume_schedule`, `set_climate_timer`, and `set_water_heater_timer` used to update the Tado app instantly but leave the HA entity stale until the next poll. They now trigger an immediate refresh.
- **Failed service calls now surface as errors instead of silent success** — `set_temperature_offset`, `set_climate_timer`, and `set_water_heater_timer` used to swallow per-zone failures and report overall success even when no write actually landed. They now raise an error visible in the HA UI when every zone fails, and log a warning for partial failures.
- **`restore_previous_state` and `resume_schedule` now actually restore the zone** ([#267](https://github.com/hiall-fyi/tado_ce/issues/267) - @apilone) — Calling `restore_previous_state` after changing a zone could leave the cloud unchanged while the HA log claimed "Restore executed". Two problems stacked: the saved state was being sent back to Tado in a format Tado's cloud rejected, and the service ignored the rejection and cleared the saved state anyway. The service now strips out fields Tado's cloud rejects before sending, checks Tado's response, and only clears the saved state when the call actually lands. On failure you get a clear error in the HA UI and the saved state stays put so you can retry. `resume_schedule` had the same problem and is fixed alongside.
- **Early Start and Child Lock switches roll back on failed writes** — If the API rejected a switch write (e.g. during a rate-limit window), the switch used to stay in the optimistic new state until the next refresh. The switch now reverts when the underlying API call reports failure.
- **Presence Mode "Auto" no longer briefly shows "Home" when you're away** — Switching to Auto used to overwrite the cached presence with "Home" for one poll cycle. Auto now leaves the cached presence alone and lets the next poll fill in the real value from geofencing.
- **Presence labels match across the Hub select and climate cards** ([Discussion #219](https://github.com/hiall-fyi/tado_ce/discussions/219) - @dragorex71) — On non-English Home Assistant installations, the Hub presence select and the climate card preset showed different translations (e.g. "Casa" vs "In casa" in Italian). All six supported languages now match.
- **Adaptive Preheat works with non-ASCII zone names** — Zones with accented characters or special characters (e.g. "Büro", "Salle-à-manger") were silently failing to find their matching entities, breaking Adaptive Preheat, water heater resume buttons, and thermal analytics. All zone-name lookups now use Home Assistant's standard slug method.
- **Weather Compensation no longer latches into "paused" overnight** ([#249](https://github.com/hiall-fyi/tado_ce/issues/249) - @driagi) — On long night-polling intervals (≥ 60 min, including auto night polling at 120 min), the engine could latch into "paused" forever even though the outdoor temperature source was reporting fresh values. The redundant guard causing this has been removed. The engine also holds the last known outdoor temperature for up to 30 minutes during transient outages instead of pausing on a single missed reading.
- **Token rotations no longer drop in-flight writes** — When Tado's auth servers rotate a session mid-request, the API returns 401. Read requests already retried with a fresh token; writes (temperature, mode, schedule resume) now do too. A transient 401 during normal token refresh also no longer deletes your refresh token — Home Assistant's reauth flow handles real auth failures, transient glitches recover on the next refresh.
- **Mold risk and surface temperature attributes are now translated** — The `temperature_source` attribute on Mold Risk / Mold Risk % sensors and the `calculation_method` attribute on the Surface Temp sensor used to display raw English values regardless of your Home Assistant language. They now show translated labels in German, Spanish, French, Italian, Dutch, and Portuguese alongside English.
- **Integration recovers from corrupt auxiliary storage files** — If one of several auxiliary storage files (weather compensation, bridge health, HomeKit savings, window detection state, state-restore) became corrupt after a crash or SD card issue, every entity could go unavailable. The integration now logs a warning and continues with defaults, healing the file on the next successful save.
- **Daily API usage no longer spikes when HomeKit is connected** ([#268](https://github.com/hiall-fyi/tado_ce/issues/268) - @wrowlands3) — A periodic offset drift refresh added during the 4.0 cycle fired every 30 minutes regardless of your HomeKit Cloud Refresh setting, pulling one cloud call per climate zone per cycle. On a home with eight zones at a 60-minute Cloud Refresh, that meant ~16 unexpected calls every hour. With HomeKit connected, the drift refresh now follows the same dial as the rest of cloud sync — set 60 minutes and it runs every 60 minutes. HomeKit-off installs keep the 30-minute floor as a safety net.
- **Weather fetches now follow your HomeKit Cloud Refresh setting** — Same shape as the drift-refresh bug above with a smaller blast radius (one call per cycle rather than per zone): the 30-minute weather skip floor was hardcoded and ignored the Cloud Refresh dial. Both paths are now driven by a single user-facing setting.
- **Adaptive Preheat tolerates incomplete cycle metrics** — When the heating cycle store had a partially-recorded cycle with a missing inertia time or heating rate, the preheat estimator could raise an error in the log instead of skipping. It now returns no estimate and lets the next valid cycle take over.

### Improvements

- **All data now uses Home Assistant's built-in storage** — Zone states, weather, rate limits, schedules, HomeKit pairings, and per-zone state files moved from custom JSON files to Home Assistant's standard storage. The move runs once on first startup; old files are renamed (not deleted) so you can roll back if needed. Startup is faster and HA stays responsive while saving.
- **Token refreshes ~50% less often** — The integration used to refresh access tokens every 5 minutes, but Tado issues them for roughly 10 minutes. It now reads the actual expiry from Tado's response and only refreshes when the token is about to expire.
- **Boiler flow temperature updates every 60 seconds** ([#237](https://github.com/hiall-fyi/tado_ce/issues/237) - @ChrisMarriott38) — The boiler flow sensor used to be tied to your cloud polling interval (up to 30 minutes between updates). It now polls the bridge independently every 60 seconds. The bridge API doesn't count against your Tado quota.
- **Custom polling interval applies everywhere** ([#239](https://github.com/hiall-fyi/tado_ce/issues/239) - @ChrisMarriott38) — If you set a custom day or night polling interval, all data (zone states, humidity, heating power, weather, boiler flow temperature) refreshes at that rate. Previously, HomeKit's Cloud Data Refresh setting could override your custom interval for some data.
- **Smarter polling when HomeKit is connected** — When HomeKit is providing live data, the integration skips redundant cloud fetches and stretches the polling interval. Weather data is fetched every 30 minutes instead of every poll. Cloud outages no longer make entities unavailable when HomeKit is still working.
- **Insight history writes drop ~50%** — The insight history file used to write once per polling cycle (up to 2,880 writes/day with 30-second polling). Writes are now debounced to once per minute, reducing SD card wear without losing data on shutdown.
- **API call history attributes capped to 10 entries (was 100)** — The API usage, limit, and call history sensors used to expose up to 100 entries each in their attributes, bloating the recorder database over time. Dashboards only show the most recent few, so the cap is now 10.
- **Less CPU work per poll on homes with many zones** — Zone insights are now computed once per polling cycle and cached for every zone sensor and the home sensor to read, instead of each sensor collecting independently.
- **Smarter HTTP error handling** — 404 on overlay deletion (already gone) is no longer logged as an error. 422 (Tado API rejection) is logged as a warning with the actual rejection reason. 429 reads the `Retry-After` header to know when to try again. 500 / 502 / 503 / 504 are retried automatically with backoff.
- **Settings UI reorganised** — General Settings now grouped by what each toggle does (Tado Features / Hardware Connections / Smart Automations / Advanced). Zone Configuration reordered to match how you think about a zone (Temperature Limits → Heating System → External Sensors → Smart Features → Manual Temperature Override). Internet Bridge gets its own settings section instead of living under "Weather Compensation" ([#240](https://github.com/hiall-fyi/tado_ce/issues/240) - @ChrisMarriott38). Existing entity IDs and config keys unchanged.
- **External sensor toggles renamed for clarity** — "Use External Temperature/Humidity Sensor" → "Override Tado's Temperature/Humidity Sensor". Turning the toggle off keeps your sensor selection saved, so you can pause without losing the configuration.
- **Hot Water Timer default moved to Polling & API** — Lived under Smart Comfort by accident; now lives next to the other service defaults. Config key unchanged.
- **Smart Comfort defaults to Light on first enable** — Used to default to None, which left the feature doing nothing.
- **Device serial numbers masked across logs and entity attributes** — Battery sensors, connection sensors, device tracker entities, log messages, and HomeKit mappings now show the first 6 characters followed by `…`. The bridge serial is printed on the device and the auth code is only 4 digits, so a leaked serial in a shared log could enable brute-force pairing.
- **Diagnostics dump redacts more sensitive fields** — Bridge serial, additional Tado API response fields, and other sensitive values are scrubbed from `Settings → Devices → Tado CE → Download Diagnostics`. Diagnostics also include a `data_flow_health` section with last cloud fetch timestamp, HomeKit and bridge connection status, and persistence state.
- **Climate entities show where their data comes from** — `temperature_source` and `humidity_source` attributes show `cloud`, `homekit`, or `external` instead of the legacy `tado` label. A new `last_write_source` attribute shows whether the most recent change went through HomeKit or the cloud.
- **Window Predicted, heating rate, and insights now react to real-time HomeKit data** — Window detection, heating cycle tracking, mold risk, comfort level, humidity trends, and heating anomalies were using cloud data even when HomeKit had fresher readings. They now use the same live data as the rest of the integration.
- **Plain-English log messages, with consistent prefixes and recovery hints** — Internal terms (`backed-off`, `bang-bang fallback`, `optimistic state expired`, `ROLLBACK`) replaced with plain-English equivalents. Every line now starts with a clear subsystem label (`Coordinator:`, `Climate AC:`, `HomeKit:`, `Smart Valve:`, etc.) so you can filter by feature when something goes wrong. Failures explain what the integration did about it ("rolling back optimistic state", "will retry on the next poll", "captured baseline preserved so you can retry"), so a log paste is enough to diagnose without a back-and-forth. Per-write chatter that used to flood multi-zone homes at info level is now debug; once-per-startup / shutdown summaries stay at info. Device serials and home IDs are masked everywhere so logs are safe to share publicly.

### Known Issues

- **`register_detection_callback() is deprecated` warning if HomeKit is enabled** — The warning comes from the `aiohomekit` library's internal BLE scanning code, not from Tado CE. It does not affect functionality and will disappear when `aiohomekit` releases an update. You can safely ignore it.

## [3.5.3] - 2026-04-08

### ⚠️ Prerequisites
- **Minimum Home Assistant version is now 2025.11** — Required by the smarter rate limit handling below. If you're on an older HA release, stay on v3.5.2 or upgrade HA first.

### Improvements
- **Overlay sensor now shows timer end time** ([#217](https://github.com/hiall-fyi/tado_ce/issues/217)) — When a Timer overlay is active, the `next_change` attribute now shows when the timer expires instead of the next schedule change. Two new attributes are also available: `overlay_expiry` (the exact end time) and `overlay_remaining_seconds` (countdown). Manual and Tado Mode overlays continue to show the next schedule change as before.
- **Smarter rate limit handling** — When the API quota is exhausted, the integration now tells HA exactly how long to wait before the next poll (using the known reset time) instead of using a fixed 15-minute retry. This means polling resumes faster after a quota reset.
- **Retry delay capped** — Exponential backoff delay is now capped at 30 seconds to prevent excessively long waits on repeated failures.
- **Device authorization polls less aggressively** — When signing in via device authorization, the integration now waits 5 seconds between polls instead of 2, matching the OAuth standard recommendation. You may notice the "waiting for browser authorization" step take a touch longer on fast networks, but it's less likely to hit rate limits on slow ones.

---

## [3.5.2] - 2026-04-06

### Bug Fixes
- **Fixed token refresh and API calls not retrying on DNS/network failures** ([#214](https://github.com/hiall-fyi/tado_ce/issues/214)) — If your DNS server briefly refused a query or the connection to Tado's servers timed out, the integration would give up immediately instead of retrying. This could leave all entities unavailable until the next poll cycle. Now token refresh and all API calls retry up to 3 times with exponential backoff on any transient network error (DNS failures, connection timeouts, connection resets), matching the existing 403 retry behaviour.

---

## [3.5.1] - 2026-04-06

**Reliability & Code Quality**

### Bug Fixes
- **Fixed stale insights sticking around after resolving** — The Home Insights sensor could show issues that had already resolved but were still within the reappearance grace period. For example, a mold risk warning that cleared would keep showing in the "persistent issues" list for up to an hour. Now only genuinely active issues appear.

### Improvements
- **More resilient API calls** — All API operations (temperature offsets, child lock, zone overlays, presence lock, schedules, meter readings, away configuration) now automatically retry when the Tado cloud returns a transient 403 error. Previously, only the main polling calls had retry logic — actions like changing temperature or toggling child lock would silently fail on a brief block from Tado's network protection layer. Now every cloud API call retries up to 3 times with increasing delays before giving up.
- **Token refresh also retries on 403** — If the Tado login server returns a transient 403 during token refresh, the integration now retries instead of immediately failing. Real authentication errors (401, invalid_grant) are still handled instantly without retry.
- **Background tasks shut down cleanly** — The write-batching system's background tasks (slider debounce and refresh coalescing) now log errors instead of failing silently, and cancel pending work on shutdown.

_Performance & storage_

- **Faster polling** — Rate limit data is now read from memory instead of reading a file from disk on every poll cycle. Small wins compound on low-quota homes that poll frequently.

---

## [3.5.0] - 2026-04-02

**Redesigned Settings & Architecture Overhaul**

### Features
- **Redesigned Options Flow** — Settings are now split into four clear sections: General Settings (feature toggles), Advanced Settings (tuning parameters for enabled features only), Zone Configuration, and Reset to Defaults. You no longer need to scroll through 79 options on one page. First-time setup for Internet Bridge and Weather Compensation now guides you through credentials step by step. You can also reset settings back to defaults (per feature or everything at once) without losing your Tado account or bridge pairing.

### Bug Fixes
- **Fixed quota deadlock on clean install** ([#204](https://github.com/hiall-fyi/tado_ce/issues/204) - @Saughassy) — On a fresh install with stale rate limit data and no known reset time, the integration could get stuck permanently in "quota critically low" state. Now allows both polling and manual actions to bootstrap fresh data when no reset time is known.
- **Fixed temperature offset not updating after service call** ([#211](https://github.com/hiall-fyi/tado_ce/issues/211) - @mat01) — After calling `set_climate_temperature_offset`, the `offset_celsius` attribute kept showing the old value until the next HA restart. Automations that read-then-write offsets would oscillate. Now updates the local cache immediately so the new offset is reflected right away.

### Improvements

_Options Flow & descriptions_

- **Clearer Settings Descriptions** ([Discussion #131](https://github.com/hiall-fyi/tado_ce/discussions/131) - @Prodeguerriero) — All option descriptions in General Settings and Advanced Settings have been rewritten in plain language. Technical jargon like "rate calculation", "inertia end", and "setpoint deviation" has been replaced with descriptions that explain what each setting actually does for you. Mobile Device Tracking now clearly states that locations only update on HA restart unless you enable Frequent Sync. API cost info uses consistent "per poll" / "on restart" wording instead of the confusing "full sync" / "quick sync" distinction.
- **Removed Legacy Options Flow** — The old single-page "Global Settings" flow has been fully removed (code, strings, and all translations). If you see a stale UI after upgrading, clear your browser cache.

_Insights & comfort_

- **Smarter, Cleaner Insights** — Insights got a full overhaul. Recommendations now only appear when they're relevant to your actual settings (e.g. no geofencing alerts when you have geofencing off). The Home Insights summary focuses on the single most urgent action with a clear reason, instead of listing everything. Empty attributes no longer clutter the sensor. Persistent issues show escalated priority (a battery problem lasting 2 weeks shows as Critical, not Low). Zone-level sensors now include how long an issue has been active. The weekly digest is a simple trend comparison — new, resolved, up or down from last week.
- **More Accurate "Feels Like" Temperature** — The Heat Index calculation no longer has a small jump at the transition point (~27°C). Previously, a tiny humidity increase could briefly make the "feels like" temperature drop instead of rise. Now the transition is smooth.

_Performance & storage_

- **Faster Startup** — The Insights feature now loads only the parts you have enabled instead of everything on every restart.

_Data integrity_

- **More state now survives HA restarts** — Weather compensation settings, bridge health status, and window detection history are now persisted and restored across restarts instead of resetting to defaults or empty on startup.
- **Configuration now lives entirely in the HA config entry** — The separate `config_{home_id}.json` file is no longer written. Existing files are migrated automatically on upgrade — no action needed.
- **Config entry version bumped to v12 with automatic migration** — Upgrading from earlier v3.x releases migrates your data to the new format on first start.

---

## [3.4.1] - 2026-03-26

### Bug Fixes
- **Fixed crash on clean install** ([#204](https://github.com/hiall-fyi/tado_ce/issues/204) - @Saughassy) — On a fresh install, the integration could fail to start with a Python `TypeError` before rate limit data was fully populated — the adaptive polling calculator was dividing by fields that hadn't arrived yet. All rate limit fields are now treated as optional during first setup, so a clean install boots cleanly even before the first API response lands.

---

## [3.4.0] - 2026-03-23

### ⚠️ Prerequisites
- **Minimum supported upgrade path is now v3.0.0+** — All migration code for upgrading from v2.x has been removed. Users still on v2.x should upgrade to a v3.x release first before taking this update.

### Features
- **API Write Optimization** — All enabled by default. Three new settings under **Settings → Tado CE → Configure → Global Settings → Polling & API** to reduce unnecessary API calls:
  - **Smart Actions Debounce** — When you drag a temperature slider, only the final value is sent to the API instead of every intermediate position. Configurable window (0–10 seconds, default 3). Set to 0 to disable.
  - **Action Guard** — Skips API calls when the requested state already matches the current state (e.g. setting 22°C when it's already 22°C). Always active.
  - **Device Sync Queue** — Device-level operations (child lock, early start) are now queued and executed sequentially with a configurable delay (0.5–5 seconds, default 1), preventing race conditions from rapid toggling. Always active.
  - **Write Coalescing** — Multiple rapid state changes trigger a single coordinated refresh instead of one per change. Always active.
  - **Resume Guard** — Resuming a zone's schedule is skipped if the zone is already following its schedule. Always active.
- **Schedule Preview** — Heating and AC climate entities now show a `scheduled_target_temperature` attribute with the current schedule target, so you can see what temperature the zone would be at without an overlay.

### Bug Fixes
- **Fixed Window Detection mode selector compatibility** — The window detection mode selector used capitalised option keys (`Active`, `Passive`, `Auto`) which Home Assistant's integration checks now reject. Switched to lowercase across all 7 languages. No user action needed — option labels in the UI are unchanged.

### Improvements
- **UFH Buffer Now Per-Zone** — Underfloor heating buffer is now configured per zone (via Zone Configuration) instead of a global setting. Zones with heating type set to Underfloor automatically get the buffer applied.
- **Crash-safe saves for zone config and outdoor temperature history** — These files now use the same crash-safe save method as other Tado CE data, so an unexpected shutdown can't leave them half-written.
- **Translation Sync** — Added missing Adaptive Preheat Mode selector translations across all 7 languages (German, Spanish, French, Italian, Dutch, Portuguese).

## [3.3.1] - 2026-03-21

### Improvements
- **Smarter Weather Compensation Curve** ([#187](https://github.com/hiall-fyi/tado_ce/issues/187) - @driagi) — Preset heating curves (Radiators Standard, Radiators Low Temp, Underfloor) now automatically calculate the slope from your min/max flow and design/shutoff temperatures. Previously, a fixed slope could cause the flow temperature to hit the minimum floor well before the shutoff temperature, creating a flat zone where outdoor changes had no effect. Now the curve modulates smoothly across the entire outdoor range. Custom preset still gives you full manual control.

## [3.3.0] - 2026-03-21

### Features
- **Weather Compensation** ([#187](https://github.com/hiall-fyi/tado_ce/issues/187) - @driagi) — Automatically adjusts your boiler's flow temperature based on outdoor temperature. Pick from three presets (Radiators Standard, Radiators Low Temp, Underfloor) or create a custom heating curve. Includes smoothing, room feedback, and a 10-minute hold between adjustments to prevent oscillation. Configured via **Settings → Tado CE → Configure → Global Settings → Flow Temperature Control**.
- **Enable Internet Bridge Toggle** — Simple on/off toggle at the top of Flow Temperature Control. Turn it off and all bridge-related entities are automatically removed — no need to manually clear credentials.
- **Adaptive Preheat Passive Mode** ([#171](https://github.com/hiall-fyi/tado_ce/issues/171) - @thefern69) — Preheat now has three modes per zone: Off, Active (always triggers), and Passive (only triggers when the zone is following its schedule — skips preheat if you've set a manual override from HomeKit, the Tado app, etc.). Existing users with preheat enabled are automatically migrated to Active. Configured via **Options Flow → Zone Configuration**.
- **Restore Previous State** — New `tado_ce.restore_previous_state` service that puts a zone back to whatever it was doing before the last change. Works with heating, AC, and hot water. State is saved automatically before any overlay action (timers, temperature changes, open window mode, preheat). If nothing was saved, it falls back to resuming the schedule. Saved state survives HA restarts and clears when you arrive home.
- **Passive Window Detection** — Detects open windows even when your heating or AC is off. Combines temperature drop speed, humidity changes, and indoor-outdoor temperature difference to tell the difference between a natural cooldown and an open window. Adjusts for your window type and is stricter in winter.
- **Window Detection Mode Per Zone** — Choose how each zone detects open windows: Active (only when heating/cooling is running), Passive (works anytime), or Auto (picks the best method automatically). Configured via **Options Flow → Zone Configuration**.
- **Heat Index & Heat Risk** — The Comfort Level sensor now shows "feels like" temperature when it's warm (above 26.7°C), factoring in humidity. Risk levels (Caution, Extreme Caution, Danger, Extreme Danger) appear in the sensor attributes and in comfort recommendations.
- **Bridge Connected Sensor** — New binary sensor that shows whether your Internet Bridge is reachable. Includes health info like response time, failure count, and last successful connection as attributes.
- **Bridge Health Tracking** — The bridge connection sensor tolerates brief hiccups — it only marks the bridge as disconnected after 3 consecutive failures, so a single timeout won't trigger a false alarm.

### Bug Fixes
- **Fixed Preheat Triggering During Away Mode** ([#171](https://github.com/hiall-fyi/tado_ce/issues/171) - @thefern69) — Preheat could still fire during the Home→Away transition due to a timing gap. Now properly checks presence before any heating action, including on startup.
- **Fixed Open Window Mode Duration** — The `set_open_window_mode` service was sending the duration as text instead of a number, which could cause the Tado API to reject the request. Now sends it correctly.

### Improvements

_Flow Temperature Control & Bridge_

- **Flow Temperature Control Settings** — Bridge credentials and weather compensation settings are now in one place instead of two separate menus, so there's less clicking around.
- **Fewer Bridge Entities by Default** — Only the most useful bridge entities are visible out of the box (Bridge Connected, Wiring State, Boiler Output Temperature, Boiler Flow Temperature). The rest are hidden and can be enabled manually if you need them.
- **Bridge Serial Validation** ([#187](https://github.com/hiall-fyi/tado_ce/issues/187) - @ChrisMarriott38) — The bridge serial field now checks that it starts with `IB` (v3+ bridge). V2 bridges (`GW` serial) aren't supported by the Bridge API. Weather Compensation still works without a bridge via cloud data.
- **Weather Compensation Blueprint Updated** ([#187](https://github.com/hiall-fyi/tado_ce/issues/187) - @driagi) — Blueprint tuned to reduce oscillation: larger step size (1.0°C), wider deadband (1.0°C), and 10-minute hold between adjustments.

_Window Detection_

- **Smoother Window Detection** — The Window Predicted sensor no longer flickers on/off rapidly. It now waits for several stable readings before clearing a detection (3 readings on Low sensitivity, 2 on Medium, 1 on High).
- **Window Detection Events** — HA events (`tado_ce_window_predicted` and `tado_ce_window_predicted_cleared`) now fire when a window is detected or cleared — useful for building your own automations.
- **Window Detection History** — The Window Predicted sensor now tracks when the last detection happened, how many times today, and which detection mode was used. Daily count resets at midnight.
- **Open Window Mode Saves State** — When `set_open_window_mode` activates, it now saves what the zone was doing first. After the window is closed, use `restore_previous_state` to go back to exactly where you were.

_Other_

- **Default Temperature on First Install** ([#182](https://github.com/hiall-fyi/tado_ce/issues/182) - @neonsp) — Climate entities now start with a sensible default (20°C heating, 24°C AC) instead of showing blank controls on first install.

## [3.2.2] - 2026-03-16

### Bug Fixes
- **Fixed Boiler Output Temperature Sensor Showing Wrong Value** ([#187](https://github.com/hiall-fyi/tado_ce/issues/187) - @driagi) — The boiler output temperature sensor was reading from the wrong data field, so it never showed the actual temperature. Now displays the correct real-time value. Also fixed the Wiring State sensor's extra attributes.

## [3.2.1] - 2026-03-16

### Features
- **Indefinite Open Window Mode** ([Discussion #184](https://github.com/hiall-fyi/tado_ce/discussions/184) - @jeverley) — The `set_open_window_mode` service now supports `duration: 0` to keep the window mode active until you manually resume. Great for contact sensor automations where you want full control.

### Bug Fixes
- **Fixed Bridge Sensor Showing "Unknown"** ([#187](https://github.com/hiall-fyi/tado_ce/issues/187) - @driagi) — Bridge API sensors were stuck on "Unknown" even when the bridge was connected. Now shows boiler temperature data correctly. Added better logging for troubleshooting.

## [3.2.0] - 2026-03-16

**Bridge API Integration — Flow Temperature Control**

### Features
- **Bridge API Integration** — Connect to your Tado Internet Bridge for direct boiler monitoring. Enter your bridge serial and auth key in Settings, and you'll get sensors for boiler wiring state, output temperature, and a control to set the max output temperature (25–80°C). Bridge data is fetched separately from the cloud, so bridge issues never affect your other sensors.
- **Bridge Entity Cleanup** — Remove your bridge credentials and all bridge-related entities are automatically cleaned up.
- **Set Open Window Mode Service** ([#172](https://github.com/hiall-fyi/tado_ce/issues/172), [Discussion #184](https://github.com/hiall-fyi/tado_ce/discussions/184) - @driagi) — New `set_open_window_mode` service lets you trigger open window mode from your own contact sensors (Zigbee, Z-Wave, etc.) without waiting for Tado's built-in detection. Defaults to your zone's timeout setting or 15 minutes.

### Bug Fixes
- **Fixed Climate Card Blank After HA Restart** ([#182](https://github.com/hiall-fyi/tado_ce/issues/182) - @neonsp) — The climate card no longer shows a blank temperature after restarting HA. Your last target temperature is now restored automatically, so the controls work right away.
- **Fixed External Sensor Not Updating Instantly** ([#143](https://github.com/hiall-fyi/tado_ce/issues/143) - @BirbByte) — External temperature and humidity sensors (HomeKit, Zigbee, etc.) now update the climate card immediately when the value changes, instead of waiting for the next poll cycle.

## [3.1.1] - 2026-03-15

**Manual Token Auth, Climate Card Fix & Smart AC Mode**

### Features
- **Manual Token Authentication** ([#185](https://github.com/hiall-fyi/tado_ce/issues/185)) — New fallback login method for when Tado's authorization server is down. You can now paste a refresh token from the Tado web app as an alternative way to sign in.

### Bug Fixes
- **Fixed Climate Card Unusable When Zone is OFF** ([#182](https://github.com/hiall-fyi/tado_ce/issues/182)) — When a heating zone is off, the climate card now keeps the last temperature showing so the slider and controls still work.

### Improvements
- **Updated Global Settings Description** ([Discussion #76](https://github.com/hiall-fyi/tado_ce/discussions/76)) — The setup instructions now match the current toggle-based settings layout.
- **AC Picks the Right Mode Automatically** ([#182](https://github.com/hiall-fyi/tado_ce/issues/182) - @neonsp) — When you turn on an AC zone by setting a temperature, it now picks HEAT or COOL based on whether the target is above or below the current temperature.

## [3.1.0] - 2026-03-14

**Options Flow Zone Configuration, Open Window Services, External Sensor Override & Entity Registry**

### Features
- **Open Window Services** ([#172](https://github.com/hiall-fyi/tado_ce/issues/172) - @driagi) — New `activate_open_window` and `deactivate_open_window` services let you trigger open window mode from your own window sensors (e.g., Zigbee contact sensors) instead of waiting 15+ minutes for Tado to detect it. A free Auto-Assist replacement via HA automations.
- **External Temperature & Humidity Sensors** ([#106](https://github.com/hiall-fyi/tado_ce/issues/106), [#143](https://github.com/hiall-fyi/tado_ce/issues/143) - @BirbByte) — Use any HA sensor (HomeKit, Zigbee, etc.) instead of Tado's built-in sensor for each zone. Configured in Zone Configuration.
- **Window Predicted Sensitivity** ([#135](https://github.com/hiall-fyi/tado_ce/issues/135) - @ChrisMarriott38) — Adjust how sensitive the open window prediction is per zone (Low, Medium, or High) to reduce false alarms.
- **Hub Control Switches** — New Test Mode and Quota Reserve switches on the hub device. Toggle them from your dashboard without going into Settings.
- **Options Flow Menu** — Settings are now organized into Global Settings and Zone Configuration sections for easier navigation.

### Bug Fixes
- **Fixed AC Max Temperature Capped at 25°C** ([#180](https://github.com/hiall-fyi/tado_ce/issues/180)) — AC zones that support up to 30°C were incorrectly limited to 25°C. Now uses your AC's actual temperature range unless you've set a custom override.

### Improvements
- **Zone Configuration Moved to Options Flow** — All per-zone settings (overlay mode, timer, temperature limits, offsets, heating type, etc.) are now in one place under Settings → Configure → Zone Configuration. No more config entities cluttering your dashboard.
- **Renamed "Tado Mode" → "Tado Default"** ([#176](https://github.com/hiall-fyi/tado_ce/issues/176)) — The overlay mode name now matches what Tado calls it.
- **Entity Categories Added** ([#178](https://github.com/hiall-fyi/tado_ce/issues/178)) — Configuration and diagnostic entities are now properly categorized, so they're organized correctly in the HA UI.
- **Smarter Full Sync** ([#141](https://github.com/hiall-fyi/tado_ce/issues/141) - @Xavinooo) — Full data sync now only runs on HA restart instead of every 6 hours, saving API calls.
- **Test Mode & Quota Reserve Skip Reload** — Toggling these settings no longer restarts the integration.
- **Health Score Formatting** — Home Insights health score now shows with emoji and label (e.g., "🟢 92 — Excellent") for quick reading.
- **Improved Translations** — All 6 non-English languages revised with more natural wording. Service names and descriptions now translated in all 7 languages.

## [3.0.4] - 2026-03-12

### Bug Fixes
- **Fixed API Reset Time Estimate Off by Hours** ([#173](https://github.com/hiall-fyi/tado_ce/issues/173) - @driagi) — The estimated API reset time was off by about 6 hours. Now calculates more accurately using your actual day/night schedule.
- **Fixed API Reset History Detection** ([#173](https://github.com/hiall-fyi/tado_ce/issues/173)) — History-based reset detection was silently failing. Added logging to help troubleshoot.
- **Fixed Smart Comfort Description** — The options flow description was listing the wrong sensors. Now correctly describes what's included.

### Improvements
- **Better Entity Cleanup** — Removing entities is now more accurate and won't accidentally remove the wrong ones.

## [3.0.3] - 2026-03-11

### Bug Fixes
- **Fixed Hub Sensors Stuck on Old Values** ([#173](https://github.com/hiall-fyi/tado_ce/issues/173) - @driagi) — Hub sensors (API Limit, Reset Time, Status, Polling Interval, Next Sync) were not updating after each sync. Now refreshes in real-time.

### Improvements
- **Better Feature Toggle Cleanup** — Disabling Weather or Mobile Device features now properly removes their entities and leftover devices.

## [3.0.2] - 2026-03-11

### Bug Fixes
- **Fixed Setup Hanging for Minutes** ([#170](https://github.com/hiall-fyi/tado_ce/issues/170) - @driagi, @tigro7, @mpartington) — The integration could hang during setup for up to 80 minutes if you had old API call history. Now starts up normally.
- **Fixed Preheat Firing During Away Mode** ([#171](https://github.com/hiall-fyi/tado_ce/issues/171) - @thefern69) — Preheat was still triggering even when nobody was home. Now correctly pauses when you're away.
- **Fixed Hub Sensors Showing Wrong Values** ([#173](https://github.com/hiall-fyi/tado_ce/issues/173) - @driagi) — Polling interval and reset time sensors were showing defaults instead of actual values.
- **Fixed Performance Warning During Sensor Update** — Resolved a warning caused by slow file access during sensor updates.
- **Fixed Raw Values in Insights** — Home Insights were showing internal codes instead of readable names.

### Improvements
- **Smarter Preheat for Active Heating** ([Discussion #163](https://github.com/hiall-fyi/tado_ce/discussions/163) - @thefern69) — Preheat now also considers cooling trends for the current temperature target, not just the next schedule change. Especially helpful for underfloor heating.
- **Cleaner Insights Display** — Insights now show grouped, emoji-prefixed lines for easier reading.
- **Shorter Recommendations** — Per-zone recommendations no longer repeat the zone name.

## [3.0.1] - 2026-03-10

### Bug Fixes
- **Removed `[CE]` Prefix from Entity Names** ([#167](https://github.com/hiall-fyi/tado_ce/issues/167) - @jeverley) — Entity names no longer include the `[CE]` prefix. Entity IDs are unchanged.
- **Fixed Duplicate Sensor Names** ([#167](https://github.com/hiall-fyi/tado_ce/issues/167) - @hapklaar) — Zones with multiple devices (e.g., a sensor and two valves) now include the device type in battery and connection sensor names to avoid duplicates.
- **Fixed Entities Going Unavailable Every 5 Minutes** ([#167](https://github.com/hiall-fyi/tado_ce/issues/167) - @hapklaar, @andyb2000) — Token refresh was accidentally restarting the integration every poll cycle, briefly making all entities unavailable. Now handles token updates silently.
- **Fixed Missing Translations** — 3 translation keys added to all 7 language files.

## [3.0.0] - 2026-03-10

**Multi-Home Support & Actionable Insights**

### Features
- **Multi-Home Support** ([#110](https://github.com/hiall-fyi/tado_ce/issues/110) - @robvol87, [#145](https://github.com/hiall-fyi/tado_ce/issues/145) - @Blankf) — Run multiple Tado accounts or homes in a single HA instance. Each home is fully isolated with its own data and settings.
- **Smarter Insight Summaries** — Home insights now show action-based summaries (e.g., "Replace batteries: Guest, Lounge — Mold risk: Bedroom") instead of generic counts.
- **Related Insights Merged** — Related issues in a zone are combined into a single action item (e.g., mold risk + high humidity + condensation → "humidity problem").
- **Insight History & Trending** — Insights are tracked across HA restarts with duration-aware messages and a weekly digest.
- **Insight Priority Escalation** — Issues that persist automatically escalate in priority (e.g., low battery for over 7 days becomes high priority).
- **Home Health Score** — A 0-100 score reflecting your overall home health, shown on the Home Insights sensor.
- **Preheat Cooling Rate Prediction** ([Discussion #163](https://github.com/hiall-fyi/tado_ce/discussions/163) - @thefern69) — Preheat now considers cooling trends when the room is above target, estimating when it will drop below target for proactive heating.

### Bug Fixes
- **Fixed Auth URL Showing 404** ([#104](https://github.com/hiall-fyi/tado_ce/issues/104)) — The authorization link during setup no longer leads to a broken page.
- **Fixed Window Sensor Not Working Without Auto-Assist** ([#157](https://github.com/hiall-fyi/tado_ce/issues/157) - @tanerpaca) — Window sensor now detects open windows even without an Auto-Assist subscription.
- **Fixed Preheat Triggering a Day Early** ([#164](https://github.com/hiall-fyi/tado_ce/issues/164) - @thefern69) — Preheat sensor no longer fires a day before it should.
- **Fixed Heating Rate Unit** — Heating rate was showing inconsistent values depending on which internal path computed it — some sites reported °C/min, others °C/h. Standardised on °C/h everywhere and set the sensor's unit attribute accordingly.

### Improvements
- **Timer Minimum Lowered to 1 Minute** ([#162](https://github.com/hiall-fyi/tado_ce/issues/162) - @joaomacp) — Climate and water heater timers now accept durations as short as 1 minute (was 15).
- **7-Language Support** — Config flow and options UI now available in English, German, Spanish, French, Italian, Dutch, and Portuguese.

## [2.3.1] - 2026-02-26

### Bug Fixes
- **Fixed AC Fan Speed Reverting on Some Brands** ([#142](https://github.com/hiall-fyi/tado_ce/issues/142) - @BirbByte) — Setting "High" fan speed on Mitsubishi/Fujitsu units would revert back. Fan speed options are now built from your AC's actual capabilities.
- **Fixed Startup Warning on Fresh Install** ([#127](https://github.com/hiall-fyi/tado_ce/issues/127) - @slflowfoon) — Resolved a warning that appeared on first install when the data folder didn't exist yet.

### Improvements
- **AC Capabilities Live Reload** — After pressing "Refresh AC Capabilities", AC entities update automatically without restarting HA.
- **Smarter AC Temperature Defaults** — Default temperature when switching modes now uses your AC's actual range instead of a fixed value.
- **Smoother AC Controls** — Fan and swing mode selections no longer flicker during updates.

---

## [2.3.0] - 2026-02-25

### Features
- **21 New Insight Types** — More actionable insights across zone efficiency, schedule, occupancy, weather, humidity, device health, and cross-zone analysis.

### Bug Fixes
- **Fixed Mold Risk Giving Wrong Advice** ([#147](https://github.com/hiall-fyi/tado_ce/issues/147) - @ChrisMarriott38) — Mold risk no longer suggests turning up the heating when the room is already warm enough. Now suggests ventilation or a dehumidifier instead.
- **Fixed Hot Water Overlay Showing for Combi Boilers** ([#149](https://github.com/hiall-fyi/tado_ce/issues/149) - @ChrisMarriott38) — Overlay Mode and Timer Duration entities no longer appear for combi boiler hot water zones where they don't apply.
- **Fixed Mobile Device Tracker Not Updating** ([#150](https://github.com/hiall-fyi/tado_ce/issues/150) - @driagi) — Device tracker was stuck on the state from last HA restart. Now updates every 30 seconds.

### Improvements
- **Flexible Climate Timer** ([#152](https://github.com/hiall-fyi/tado_ce/issues/152) - @mpartington) — `time_period` is now optional in the `set_climate_timer` service. Use `overlay: next_time_block` for "until next schedule change" or `overlay: manual` for indefinite.

---

## [2.2.3] - 2026-02-24

**Smart Day/Night Polling, AC Fan Fix & Climate Group Support**

### Bug Fixes
- **Fixed Polling Stuck at 120 Minutes for Low-Quota Users** ([#144](https://github.com/hiall-fyi/tado_ce/issues/144) - @mkruiver) — Users with few API calls left now get smart day/night polling instead of being stuck on very slow intervals.
- **Fixed Night Polling Using Wrong Interval** ([#141](https://github.com/hiall-fyi/tado_ce/issues/141) - @Xavinooo) — Day period quota now correctly accounts for your custom night interval setting.
- **Fixed AC Fan Speed Reverting** ([#142](https://github.com/hiall-fyi/tado_ce/issues/142) - @BirbByte) — Fan speed validation now checks against your AC's actual supported levels.

### Improvements
- **Climate Group Support** ([#139](https://github.com/hiall-fyi/tado_ce/discussions/139) - @merlinpimpim) — `set_climate_timer`, `set_water_heater_timer`, and `resume_schedule` services now work with climate groups defined in `configuration.yaml`.

---

## [2.2.2] - 2026-02-23

### Bug Fixes
- **Fixed API Polling Options Not Saving** ([#134](https://github.com/hiall-fyi/tado_ce/issues/134) - @Xavinooo) — Custom polling intervals now save correctly even when only one field is filled, and clearing a custom interval properly persists.

---

## [2.2.1] - 2026-02-23

### Bug Fixes
- **Fixed Hot Water Settings Missing for Tank Systems** ([#115](https://github.com/hiall-fyi/tado_ce/issues/115) - @jeverley) — Tank-based hot water users now correctly see Overlay Mode and Timer Duration controls.
- **Fixed Custom Polling Intervals Not Saving** ([#134](https://github.com/hiall-fyi/tado_ce/issues/134) - @ChrisMarriott38, @Xavinooo) — Custom polling intervals now save correctly after changing options.

---

## [2.2.0] - 2026-02-23

**Calibration Sensors & Actionable Insights**

### Features
- **Surface Temperature Sensor** ([#118](https://github.com/hiall-fyi/tado_ce/issues/118)) — Shows the calculated cold spot temperature in each zone, so you can calibrate mold risk with a laser thermometer.
- **Dew Point Sensor** ([#118](https://github.com/hiall-fyi/tado_ce/issues/118)) — Useful for dehumidifier automations and condensation prevention.
- **Window Predicted Sensor** ([Discussion #112](https://github.com/hiall-fyi/tado_ce/discussions/112) - @tigro7) — Detects open windows early by spotting unusual temperature drops, giving you a heads-up minutes before Tado's cloud detection kicks in.
- **Actionable Recommendations** ([Discussion #112](https://github.com/hiall-fyi/tado_ce/discussions/112) - @tigro7) — Environment, device, and hub sensors now include a `recommendation` attribute with specific advice.
- **Home Insights Sensor** ([Discussion #112](https://github.com/hiall-fyi/tado_ce/discussions/112) - @tigro7) — A hub-level sensor that aggregates insights from all zones with priority ranking.
- **Zone Insights Sensor** ([Discussion #112](https://github.com/hiall-fyi/tado_ce/discussions/112) - @tigro7) — Per-zone insights with an icon that changes based on the highest priority issue.

### Bug Fixes
- **Fixed Long Heating Cycles Never Completing** ([#125](https://github.com/hiall-fyi/tado_ce/issues/125) - @BruceRobertson) — Heating cycles longer than 50 minutes now complete correctly.
- **Fixed First-Run Error** ([#127](https://github.com/hiall-fyi/tado_ce/issues/127) - @slflowfoon, [PR #132](https://github.com/hiall-fyi/tado_ce/pull/132) - @hacker4257) — Fixed an error on first install when the storage folder didn't exist yet.
- **Fixed Hot Water Settings Missing for Tank Systems** ([#115](https://github.com/hiall-fyi/tado_ce/issues/115) - @jeverley) — Tank-based hot water systems now correctly get Overlay Mode and Timer Duration controls.
- **Fixed Custom Polling Issues** ([#126](https://github.com/hiall-fyi/tado_ce/issues/126) - @Xavinooo) — Custom night interval, day/night detection, and settings persistence all fixed.
- **Fixed AC Swing Mode for Mitsubishi Units** ([#128](https://github.com/hiall-fyi/tado_ce/issues/128) - @BirbByte) — AC units that don't support "OFF" as a swing value no longer get API errors.
- **Fixed Environment Sensor Cleanup** — All sensors now correctly removed when the feature is toggled off.
- **Fixed Heating Anomaly False Alarms** — Heating anomaly insight no longer fires on every update.

### Improvements
- **Readable Attribute Values** — Zone type, window type, and comfort model attributes now show human-readable names instead of internal codes.

---

## [2.1.1] - 2026-02-19

### Bug Fixes
- **Fixed Test Mode Using Wrong Reset Time** ([#120](https://github.com/hiall-fyi/tado_ce/issues/120), [#119](https://github.com/hiall-fyi/tado_ce/issues/119) - @ChrisMarriott38) — Test Mode polling intervals now calculate correctly.
- **Fixed Hot Water Zones Showing Wrong Entities** ([#115](https://github.com/hiall-fyi/tado_ce/issues/115) - @ChrisMarriott38) — Per-zone configuration controls (Surface Temp Offset, Min/Max Temp, etc.) no longer appear for hot water zones where they don't apply.

## [2.1.0] - 2026-02-18

**Per-Zone Configuration**

### Features
- **Per-Zone Overlay Mode** — Choose how long manual temperature changes last, separately for each zone (Tado Default, Timer, or Manual).
- **Per-Zone Timer Duration** — Set a custom timer duration per zone (15–180 minutes).
- **Per-Zone Thermal Analytics** ([#91](https://github.com/hiall-fyi/tado_ce/issues/91)) — Choose which zones have Thermal Analytics sensors. Zones that never call for heat can be turned off to keep your UI clean.
- **Per-Zone Surface Temp Offset** ([#90](https://github.com/hiall-fyi/tado_ce/issues/90)) — Calibrate mold risk calculation per zone using a laser thermometer reading.

### Bug Fixes
- **Fixed Preheat Time Showing `unknown` After Restart** — Preheat Time sensors now display correctly after HA restart.
- **Fixed Overlay Mode API Error** — Overlay termination now correctly maps to the Tado API.
- **Fixed Custom Polling Below 5 Minutes** ([#107](https://github.com/hiall-fyi/tado_ce/issues/107) - @jakeycrx) — Custom intervals of 1–4 minutes now work correctly.

### Improvements
- **Simplified Options UI** — Test Mode moved into the Tado CE Exclusive section for a cleaner layout.

## [2.0.2] - 2026-02-14

**Presence Mode Select & Configurable Overlay Mode**

### ⚠️ Breaking Changes
- **Presence Mode Select** — `switch.tado_ce_away_mode` has been replaced by `select.tado_ce_presence_mode` ([Discussion #102](https://github.com/hiall-fyi/tado_ce/discussions/102) - @wyx087). Update your automations from `switch.turn_on/turn_off` to `select.select_option`.

### Features
- **Presence Mode Select** — New 3-option select: Auto (resume geofencing), Home, or Away.
- **Configurable Overlay Mode** ([#101](https://github.com/hiall-fyi/tado_ce/issues/101) - @leoogermenia) — Choose how long manual temperature changes last: Tado Default, Next Time Block, or Manual (indefinite).

### Bug Fixes
- **Fixed Custom Polling Below 5 Minutes** ([#107](https://github.com/hiall-fyi/tado_ce/issues/107) - @jakeycrx) — Custom intervals of 1–4 minutes now work.
- **Fixed Polling Stuck at 120 Minutes** ([#99](https://github.com/hiall-fyi/tado_ce/issues/99) - @ChrisMarriott38) — Polling now calculates correctly when day and night hours are the same.

## [2.0.1] - 2026-02-12

**Mold Risk Percentage, Hot Water Fix & Bootstrap Reserve**

### Features
- **Mold Risk Percentage Sensor** ([#90](https://github.com/hiall-fyi/tado_ce/issues/90)) — New sensor for tracking mold risk over time in HA history.
- **Bootstrap Reserve Protection** ([#99](https://github.com/hiall-fyi/tado_ce/issues/99) - @ChrisMarriott38) — Reserves 3 API calls so the integration can always recover after a restart.
- **Test Mode** — Fully simulates the 100-call API tier with its own 24-hour cycle for testing.
- **Day/Night Aware Polling** — Uses fixed 120-minute intervals at night and adaptive intervals during the day based on remaining quota.

### Bug Fixes
- **Fixed Climate Entities Unavailable After Upgrade** ([#100](https://github.com/hiall-fyi/tado_ce/issues/100) - @Claeysjens) — Climate entities could stay unavailable after upgrading from an earlier v2.x release because of a state migration gap. Now restores correctly on first load after upgrade.
- **Fixed Hot Water Temperature Jumping Back** ([#98](https://github.com/hiall-fyi/tado_ce/issues/98) - @ChrisMarriott38) — Temperature changes no longer revert in the UI.
- **Fixed Quota Reserve Not Preventing API Limit** ([#99](https://github.com/hiall-fyi/tado_ce/issues/99) - @ChrisMarriott38) — The quota reserve guard previously didn't block all API-spending paths, so the integration could still exceed the Tado daily limit when reserve was active. All API entry points now honour the reserve.
- **Fixed Mold Risk Calculation** ([#90](https://github.com/hiall-fyi/tado_ce/issues/90) - @ChrisMarriott38) — Now correctly uses room temperature for dew point calculation.
- **Fixed Thermal Analytics Missing for Some Zones** ([#91](https://github.com/hiall-fyi/tado_ce/issues/91) - @ChrisMarriott38) — Sensors now appear for all zones with heating data, not just TRV zones.

## [2.0.0] - 2026-02-09

**Smart Polling, Mold Risk Enhancement & Thermal Analytics**

### Features
- **API Monitoring Sensors** ([#86](https://github.com/hiall-fyi/tado_ce/discussions/86), [#65](https://github.com/hiall-fyi/tado_ce/issues/65)) — New sensors showing next sync time, last sync, polling interval, call history, and API breakdown.
- **Thermal Analytics** — New sensors for heating zones: thermal inertia, average heating rate, preheat time, and more.
- **Adaptive Smart Polling** ([#89](https://github.com/hiall-fyi/tado_ce/issues/89) - @ChrisMarriott38) — Polling frequency automatically adjusts based on your remaining API quota.
- **Quota Reserve Protection** ([#94](https://github.com/hiall-fyi/tado_ce/issues/94) - @ChrisMarriott38) — Pauses polling when your API quota is critically low to prevent hitting the limit.
- **Enhanced Mold Risk** ([#90](https://github.com/hiall-fyi/tado_ce/issues/90) - @ChrisMarriott38) — Surface temperature calculation with configurable window type for more accurate mold risk assessment.

### Bug Fixes
- **Fixed hot water timer buttons not finding the right entity** ([#93](https://github.com/hiall-fyi/tado_ce/issues/93) - @Fred224) — Timer button entity IDs were constructed from the zone name, but HA may add suffixes when the ID conflicts with another integration. Buttons now look up the water heater entity via the entity registry by unique ID, with name-based lookup as fallback.

### Improvements
- **Removed "Tado CE" prefix from entity names** — Hub sensors were prefixed with "Tado CE " (e.g. "Tado CE API Usage") which was redundant once every entity was grouped under the Tado CE Hub device. Prefix dropped — entity IDs unchanged so existing automations and dashboards keep working.

## [1.10.0] - 2026-02-05

### Bug Fixes
- **Fixed Climate Entity Flickering** ([#44](https://github.com/hiall-fyi/tado_ce/issues/44) - @hapklaar, @chinezbrun, @neonsp) — Climate entities no longer flicker or revert when you make changes. Multiple layers of protection prevent stale data from overwriting your actions.

## [1.9.7] - 2026-02-04

### Bug Fixes
- **Fixed state flickering when quickly changing modes** ([#44](https://github.com/hiall-fyi/tado_ce/issues/44) - @chinezbrun) — Rapid mode changes (e.g. Auto → Heat → Off within a few seconds) could leave the climate card flicking between states as the optimistic UI reconciled against delayed API responses. Optimistic state tracking now correctly holds the latest user intent until the API confirms it.

## [1.9.6] - 2026-02-04

### Bug Fixes
- **Fixed heating/cooling status reverting after a mode change** ([#44](https://github.com/hiall-fyi/tado_ce/issues/44) - @hapklaar, @chinezbrun) — After switching modes, the `hvac_action` attribute could briefly revert to the pre-change value on the next poll, making automations that react to heating/cooling state fire twice.

## [1.9.5] - 2026-02-02

### Bug Fixes
- **Fixed heating/cooling status not updating when setting temperature** ([#44](https://github.com/hiall-fyi/tado_ce/issues/44) - @hapklaar, @chinezbrun) — Changing the target temperature didn't update the `hvac_action` attribute until the next poll cycle, so automations tracking heating state missed the transition.

## [1.9.4] - 2026-02-02

**Boost Buttons**

### Features
- **Boost Button** — One tap to set any zone to 25°C for 30 minutes.
- **Smart Boost Button** — Intelligent boost that calculates the right duration automatically.

### Bug Fixes
- **Fixed heating status stuck on "Heating" after switching to Auto** ([#44](https://github.com/hiall-fyi/tado_ce/issues/44) - @hapklaar) — The climate card kept showing "heating" after switching from a manual target back to Auto, even when the zone was actually idle.
- **Fixed AC startup warnings** ([#44](https://github.com/hiall-fyi/tado_ce/issues/44) - @neonsp) — Spurious warnings on HA startup about missing AC capabilities resolved.
- **Fixed slow zone sensor updates** ([#44](https://github.com/hiall-fyi/tado_ce/issues/44) - @chinezbrun) — Zone sensors lagged behind climate card state by up to a poll cycle; now updated in lock-step.

## [1.9.3] - 2026-02-02

### Bug Fixes
- **Fixed slow state updates for heating users** ([#44](https://github.com/hiall-fyi/tado_ce/issues/44) - @hapklaar, @chinezbrun) — Heating-mode state changes took longer to reach HA than expected. Optimistic state updates now push the new state immediately while the API catches up.
- **Fixed AC DRY mode error** ([#79](https://github.com/hiall-fyi/tado_ce/issues/79) - @Fred224, @neonsp) — Setting the AC to DRY mode raised an API error on some AC models. Now correctly mapped.

## [1.9.2] - 2026-02-01

### Bug Fixes
- **Fixed grey loading state on climate card** ([#44](https://github.com/hiall-fyi/tado_ce/issues/44) - @chinezbrun) — The climate card showed a grey "loading" overlay for several seconds after any state change. The card now shows the new value immediately instead of waiting for Tado's cloud to confirm.

## [1.9.1] - 2026-01-31

### Bug Fixes
- **Fixed crash on startup during device migration** ([#74](https://github.com/hiall-fyi/tado_ce/issues/74)) — Upgrading from an earlier 1.x release could crash at startup when the device migration path encountered a zone with no devices registered. Migration now handles empty device lists gracefully.

## [1.9.0] - 2026-01-31

**Smart Comfort Analytics + Environment Sensors**

### Features
- **Smart Comfort Analytics** — New sensors for heating/cooling rate, time to target, and heating efficiency.
- **Smart Comfort Insights** ([#33](https://github.com/hiall-fyi/tado_ce/discussions/33)) — Historical comparison, preheat advisor, and smart comfort target recommendations.
- **Environment Sensors** ([#64](https://github.com/hiall-fyi/tado_ce/issues/64)) — Mold risk and comfort level sensors for each zone.
- **Schedule Sensors** — Shows the next scheduled time and temperature for each zone.

### Bug Fixes
- **Fixed API reset detection for the 100-call limit** ([#54](https://github.com/hiall-fyi/tado_ce/issues/54)) — Users on the free 100-call API tier saw incorrect reset time estimates. The detection logic now reads the daily reset schedule correctly for low-quota accounts.
- **Fixed temperature offset for rooms with multiple TRVs** ([#66](https://github.com/hiall-fyi/tado_ce/issues/66)) — The temperature offset service only wrote to the first TRV in a zone; rooms with multiple radiator valves now get the offset applied to every TRV.
- **Fixed sensors being assigned to the wrong device** ([#56](https://github.com/hiall-fyi/tado_ce/issues/56)) — Some zone sensors appeared under the Hub device instead of the correct zone device. Device assignment now uses the zone's unique ID for lookup.

## [1.8.3] - 2026-01-26

### Features
- **Refresh AC Capabilities button** — New button on the Hub device to reload your AC unit's supported modes, fan speeds, and swing options without restarting HA. Useful if Tado's reported capabilities change or if you want to re-sync after connecting a new AC unit.

### Bug Fixes
- **Fixed AC not responding immediately after turning on** ([#44](https://github.com/hiall-fyi/tado_ce/issues/44) - @neonsp) — The first command after turning on an AC zone could take several seconds to register. Optimistic state now applies the command right away while the API catches up.

### Improvements
- **AC capabilities are now cached to save API calls** ([#61](https://github.com/hiall-fyi/tado_ce/issues/61) - @neonsp) — AC unit capabilities (supported modes, fan speeds, swing options) are only fetched when you first add the integration or manually refresh, instead of on every startup.

## [1.8.2] - 2026-01-26

### Bug Fixes
- **Fixed Resume All Schedules taking too long to respond** ([#44](https://github.com/hiall-fyi/tado_ce/issues/44) - @hapklaar) — The Resume All Schedules button could take several seconds to update the UI after pressing. Now refreshes immediately after the API confirms.

### Improvements
- **Smoother AC controls** ([#44](https://github.com/hiall-fyi/tado_ce/issues/44) - @neonsp) — Selections in AC mode, fan speed, and swing dropdowns no longer flicker during updates — optimistic state holds the new value until the API confirms.

## [1.8.1] - 2026-01-26

### Bug Fixes
- **Fixed AC instant feedback not working** ([#44](https://github.com/hiall-fyi/tado_ce/issues/44) - @neonsp) — AC mode and temperature changes didn't update the UI immediately, leaving users unsure whether the command had registered.
- **Fixed Resume All Schedules not refreshing the UI** ([#44](https://github.com/hiall-fyi/tado_ce/issues/44) - @hapklaar) — After pressing Resume All Schedules, the climate cards stayed on their overlay targets until the next poll. Now refresh immediately.

## [1.8.0] - 2026-01-26

**Schedule Calendar + Multi-Home Prep**

### Features
- **Schedule Calendar** — See your heating schedules as a calendar per zone, with each scheduled block appearing as a calendar event.
- **Per-zone Refresh Schedule button** — Trigger an on-demand schedule refresh for a specific zone without waiting for the next poll cycle.
- **API Reset sensor now shows extra details** ([#54](https://github.com/hiall-fyi/tado_ce/issues/54) - @ChrisMarriott38) — The API Reset sensor attributes now include next reset time, calls used this period, and detection method.

### Improvements
- **Multi-home preparation** — Data files are now stored per home (rather than globally) in preparation for the full multi-home support that lands in v3.0.0. No user action needed; existing single-home installs continue to work unchanged.

## [1.7.0] - 2026-01-26

### Features
- **Instant UI feedback** — Temperature changes, mode switches, and preset selections now show in the UI immediately instead of waiting for the next poll cycle to confirm. Optimistic state holds the new value until the API catches up.
- **Optional home state sync to save API calls** — Fetching Tado's cloud-side home presence state on every poll is now optional via a toggle in Options Flow. With it off, presence changes made on HA propagate to Tado without also polling for server-side changes you don't use.

### Improvements
- **Multi-home preparation — unique ID migration** — Entity unique IDs now include the home ID in preparation for the full multi-home support that lands in v3.0.0. Existing single-home installs are migrated automatically on first start; no user action needed.

## [1.6.3] - 2026-01-25

### Improvements
- **Uses HA history to detect API reset time more accurately** — The API reset time sensor now queries HA's history for past rate-limit sensor values to infer the actual reset window, rather than relying on fixed assumptions that could drift from Tado's real reset time.

## [1.6.2] - 2026-01-25

### Bug Fixes
- **Fixed API call history not being recorded** — API call counts were tracked in memory but not persisted, so the API usage sensor started from zero on every HA restart. Now correctly records history across restarts.
- **Fixed timezone issues in various sensors** — Sensors that displayed times (reset time, next sync, last sync) could show wrong values for users in non-UTC timezones. All time displays now honour HA's configured timezone.

## [1.6.1] - 2026-01-25

### Features
- **Configurable delay between rapid updates** — New Options Flow setting to adjust the debounce window for rapid state changes (e.g. slider drags). Prevents API spam when tuning temperatures quickly.

### Bug Fixes
- **Fixed API Usage and Reset sensors showing 0** — A regression in 1.6.0 left the API Usage and Reset sensors stuck on 0 regardless of actual quota state. Now reads the correct values on every poll.

## [1.6.0] - 2026-01-25

### Features
- **Faster API calls** — Tado API calls now run directly inside Home Assistant instead of through a separate process. Each call's overhead drops from ~100ms to <10ms, and the stability issues from the old approach are gone.

### Bug Fixes
- **Fixed database migration issue from older versions** — Upgrading from pre-1.5 releases could fail mid-migration, leaving entities in an inconsistent state. Upgrades can now resume safely if a previous attempt was interrupted partway through.
- **Fixed `climate.set_temperature` ignoring the mode you selected** — Passing `hvac_mode` along with `temperature` to the service was being silently dropped — only the temperature was applied. Now both fields are honoured in the same call.

## [1.5.5] - 2026-01-24

### Bug Fixes
- **Fixed AC Auto mode accidentally turning off the AC** — Setting an AC zone to Auto mode could be misinterpreted by Tado's API as "off". The mode now maps to the correct API value so Auto stays Auto.

### Improvements
- **Reduced API calls when changing settings** — Rapid setting changes in the Options Flow no longer trigger multiple config reloads; changes are coalesced and applied once.

## [1.5.4] - 2026-01-24

### Features
- **Unified swing dropdown for AC** — Vertical and horizontal swing options are now combined into a single dropdown with Off/Vertical/Horizontal/Both, matching the official Tado integration's layout.

### Bug Fixes
- **Fixed all AC control issues (modes, fan speed, swing)** — A set of regressions from 1.5.3 affecting AC mode changes, fan speed selections, and swing mode updates are all resolved in this release.

## [1.5.3] - 2026-01-24

### Features
- **Resume All Schedules button** — New one-tap button on the Hub device that resumes the schedule on every zone at once, instead of clicking each zone's resume button individually.

### Bug Fixes
- **Fixed AC control errors** — Several AC mode and fan speed commands were failing with API errors due to incorrect parameter mapping. All AC commands now pass the correct API payload.

## [1.5.2] - 2026-01-24

### Bug Fixes
- **Fixed losing your login after a HACS upgrade** — A HACS upgrade could wipe the stored refresh token, forcing you to re-authenticate after every update. The token storage path now survives HACS upgrades.

## [1.5.1] - 2026-01-24

### Features
- **Re-authenticate option in the UI** — New menu option in the integration's overflow menu to trigger the re-auth flow without removing and re-adding the integration.

### Bug Fixes
- **Fixed login errors for new users** — First-time setup could fail on accounts that hadn't been used with the old official integration because of a stale token format assumption. New-account onboarding now works cleanly.

## [1.5.0] - 2026-01-24

**Async Architecture Rewrite**

### Features
- **Temperature offset service** — New `set_climate_temperature_offset` service lets you calibrate per-TRV temperature offsets from automations or scripts.
- **Full AC support — all modes, fan speeds, and swing options** — Previously AC zones were limited to basic mode/temperature. All modes (Cool/Heat/Auto/Dry/Fan), all fan speeds, and all swing options are now exposed as climate card controls.
- **Hot water temperature control** — Tank-based hot water zones now expose a water heater entity with temperature and mode control, matching what the Tado app offers.

### Improvements
- **Faster API calls** — The way Tado CE talks to Tado's cloud has been reworked. Each call is faster and the integration uses fewer system resources.

## [1.4.1] - 2026-01-23

### Bug Fixes
- **Fixed login broken after upgrading** — Upgrading from 1.3.x to 1.4.0 could leave your login in a broken state because the token storage format changed. The upgrade path now migrates existing tokens instead of invalidating them.

## [1.4.0] - 2026-01-23

### Features
- **In-app login** — New browser-based authentication flow built into the integration setup. No more SSH or terminal access needed to grab tokens — click a link, sign in, and you're done.
- **Home selection for accounts with multiple homes** — If your Tado account manages more than one home, setup now lets you pick which home this integration entry controls. Add the integration again to add another home.

## [1.2.1] - 2026-01-22

### Bug Fixes
- **Fixed a rare startup issue with duplicate hub cleanup** — Under specific upgrade paths, two Hub devices could end up registered for the same integration. Startup cleanup now correctly deduplicates without removing the wrong entity.

## [1.2.0] - 2026-01-21

**Zone-Based Device Organization**

### Features
- **Each zone now appears as its own device in HA** — Previously every sensor and control sat under a flat "Tado CE" device. Each zone is now its own device containing its climate entity, sensors, and switches, matching how HA users expect to browse by room.
- **Optional weather sensors** — Outdoor temperature, solar intensity, and weather state sensors can now be enabled per-installation via Options Flow.
- **Customizable polling intervals** — Options Flow exposes a polling interval setting so you can balance freshness against API quota.

### Improvements
- **60–70% fewer API calls** — The polling strategy now batches zone reads and defers non-essential endpoints to a longer interval, cutting total API calls dramatically for typical multi-zone installs.

## [1.1.0] - 2026-01-19

### Features
- **Away Mode switch** — New switch on the Hub device to toggle Tado's Away mode directly from HA.
- **Home/Away preset mode support** — Climate entities now expose the Home/Away preset modes, so dashboard climate cards include a presence selector.

## [1.0.1] - 2026-01-18

### Bug Fixes
- **Fixed auto-detection of your home ID** — For accounts with multiple homes, the integration sometimes picked the wrong home ID on setup. Home ID detection now matches the first home you logged in with via the Tado app.

## [1.0.0] - 2026-01-17

### Features
- **Initial release** — First public release of Tado CE as a fork of the official Tado integration with community-driven enhancements.
