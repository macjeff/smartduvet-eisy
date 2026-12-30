# Smart DuVet

NEW in 1.1: Now supports UD Mobile and Alexa direct alerts (requires the [Alexa Devices plugin](https://github.com/macjeff/alexa-devices-eisy)).

![The Smart DuVet bed device on the eisy](smart-duvet.png)

Run your Smart DuVet from your eisy: heating and cooling with dual side control, make the bed, and work the light. Requires Smart DuVet V2 or V3 on your Wi-Fi; the original Smart DuVet is Bluetooth only and will not work.

- Make Bed Now, with Idle, Making Bed and Cooling Down shown for your programs
- Light on and off, color and brightness
- Heat or cool each side separately, levels 1 to 5, with a top heat limit you set (3 unless you change it)
- A node for each side, named after whoever sleeps there
- Last Event and Responding, so a program can tell you when a command failed or the bed went off line
- Local only: no cloud and no login

Program ideas: warm your side before bedtime, make the bed after you get up, or get a message if the duvet stops answering.

**About the Smart DuVet:** it is a self-making duvet from Smartduvet. It has heating and cooling with dual side control, inflates to make your bed, has a built-in light and comes with its own phone app. See it or buy it at https://www.smartduvet.com

**It starts in SAFE MODE: nothing is sent to the duvet, and no command works, until you turn that off.** Enter the duvet's address first, then set safe_mode to no in the settings, or run Safe Mode OFF on the bed node. You can turn safe mode back on at any time; while it is on, even a side Off is not sent. A new install also needs one extra plugin restart.

**Too many commands can freeze the duvet, even from its own app.** So the plugin sends one command at a time, at least 30 seconds apart unless you change it (never less than 10). A command that comes too soon is ignored, not saved for later, and Last Event shows Command Ignored. In a program, wait between two commands. Turning a side off is never ignored for coming too soon; it waits and is then sent.

Good to know: this is unofficial, worked out from what the SmartDuvet app sends to one duvet, and a firmware update can break it. The duvet has a heater and you are responsible for what you automate, so do not leave heat running unattended. Breathe is experimental and off unless you turn it on. Not made or supported by SmartDuvet.

FULLY COMPATIBLE WITH NEW EISY PLUGINS.

## Setup and details

**Requires Smart DuVet V2 or V3, connected to your Wi-Fi.** The original Smart DuVet is Bluetooth only and will not work with this plugin.

Talks to the Smart DuVet over your local network (its own small web interface; no cloud, no login). Only commands that were observed from the real SmartDuvet app are sent.

# SAFE MODE IS ON BY DEFAULT - NOTHING WORKS UNTIL YOU TURN IT OFF

**Getting started (new users, please read):** after you install the plugin it is in SAFE MODE. In safe mode the plugin sends NOTHING to the duvet: no status checks, no commands, no connection of any kind, so the duvet will not respond to anything from the eisy. You will see a blue message on the plugin page: "Smart DuVet: IN SAFE MODE. Nothing is sent to the duvet. To allow commands set safe_mode to no in the plugin settings, or run Safe Mode Off on the Smart DuVet node." The message is posted at every plugin start, whenever safe mode is switched on, and once a day (at the first check after midnight), with the usual count next to the plugin in the list. If you clear it, it stays cleared until one of those times. The **Safe Mode** item on the Smart DuVet Bed node always shows the current state. To let the plugin talk to the duvet, do ONE of these:
1. In the plugin settings, set **safe_mode** to **no** (and set duvet_ip first), or
2. Run the command **Safe Mode OFF (allow commands and status checks)** on the Smart DuVet Bed node, for example from the UD Mobile app.
It takes effect within a minute, without a restart. The plugin then acts like a fresh start: one status check after about a minute, regular checks after five minutes. To stop everything again, set safe_mode to yes or run **Safe Mode ON (stop all contact with the duvet)** on the bed node; commands that are still waiting are dropped. Both ways change the same setting, so the settings page and the node always agree. The Safe Mode item on the node only shows the state; use the commands or the settings page to change it.

**What safe mode does and does not do:**
- A command that reaches the plugin is refused, written to the log and reported as the event Command Ignored. That includes a side Off: in safe mode a heater or cooler that is on is NOT turned off by the plugin.
- The nodes and their events still exist, so programs can be built and tested without any risk to the duvet.
- The readings (Responding, light, Make Bed and so on) are not updated; they keep the last values from before, or the empty start-up values (Not Responding) if the plugin has not read the duvet yet.
- The bed node has a **Safe Mode** item that reads **YES (nothing is sent)** or **No (talking to the duvet)**. Programs and the UD Mobile app can use it. Use it in alert programs: a program that alerts when Responding is Not Responding should also require Safe Mode is No, because in safe mode Responding is not updated and means nothing.
- Safe mode is on whenever the setting is yes, empty or missing. Only an explicit no/false/0/off turns it off.
- Safe mode is meant for when the duvet is being repaired or investigated, when you want the plugin running with no risk, or when you are testing programs.

**Warning, please read:** this is an unofficial interface, worked out by watching what the SmartDuvet app sends to one duvet. It is not made or supported by SmartDuvet. A firmware update can change or break it, and it may behave differently on other versions. The duvet has a heater: heating is capped by the max_heat setting (default 3 of 5), but you are responsible for what you automate, so do not leave heating running unattended. Too many commands can freeze the duvet, even from its own app, so the plugin sends them one at a time and slowly. Use at your own risk.

**Setup:** enter the duvet's address (duvet_ip) in the plugin configuration. Give the duvet a fixed address on your router (a DHCP reservation). Set right_name and left_name to the people who sleep on each side. Then turn safe mode off (see above) when you want the plugin to talk to the duvet.

**Restart Plugin button:** the controller node has a "Restart Plugin" command, so a program (or UD Mobile) can restart the plugin. A restart makes one early status check about a minute later when safe mode is off.

**Upgrading from an earlier version:** versions 0.6.4 and 0.7.0 changed the node layout (0.6.4 added the Safe Mode item, 0.7.0 the Last Event item), which needs a new node layout. The first start after that upgrade deletes the bed node and both side nodes and shows the message "Smart DuVet: the nodes were reset for a new layout. Restart the plugin once to add them again."; the second start adds them again. The nodes come back at the same addresses. Nodes MAY have moved out of their folders: please check and refile if needed, and check any programs that use them. A brand-new install also needs that one extra restart. Version 0.7.1 changes no node items: one restart, no reset. It removed the hold_brightness setting (ignored if still present) and added on_brightness.

**Which side is which:** right and left mean your own right and left as you sit or lie in the bed. If you stood at the foot of the bed facing the pillows, they would appear swapped. To check, set one side to cooling level 1 from the node page, and see which person feels it. The names you enter only label the two side nodes (for example "Sam Side"); they have no other effect.

**Shows:** on the bed node: whether the duvet is responding, Safe Mode, the Last Event, the light (on/off, a color name such as Blue, red/green/blue numbers, brightness %), and the Make Bed state (Idle, Making Bed, Cooling Down). On each side node: the saved heat/cool setting and level, and the Last Event. The duvet reports the last setting it was given, not what the heater is physically doing.

**Events for programs (so you know what happened):** every command that goes through the eisy is reported on the node it belongs to in two ways: as a control event and by setting the **Last Event** item. Use Last Event in programs (If Status 'Last Event' is 'Light On Sent'): the eisy does not start programs from control events sent by plugins, but it does from a changed status. Before each new event the item goes back to None for about a second, so the same event twice in a row is still a change. Commands made in the SmartDuvet app do not pass through the eisy and report nothing.
- Bed node, when sent: Light On Sent, Light Off Sent, Light Color Changed, Make Bed Sent, Breathe Sent. Setting the brightness reports nothing.
- Side nodes (one per person), when sent: Heat Sent, Cool Sent, Side Off Sent (also used when a level of 0 is chosen).
- Both kinds of node can also report: Command Queued (the duvet answered that it is busy, so it took the command but may run it later), Command Ignored (another command was sent less than the gap ago, or safe mode is on, so this one was dropped), Failed Off Network (the duvet could not be reached at all) and Failed Error (the duvet answered with an error or did not finish answering).
"Sent" means the duvet accepted the command, not that the mattress has finished moving. The duvet sometimes drops off the network on its own for several minutes, and a command sent then cannot arrive. Sending it again and again can make the duvet freeze when it comes back, so the plugin never retries and tells you instead: after a failure, wait until the duvet is back before sending the command again. A failed side Off deserves attention, because the heater or cooler may still be running.

**Alert programs (suggested):** (A) the duvet's power or network is off: If the Ping node for the duvet (or the on/off module) shows off the network, wait about ten minutes, then notify. This works in safe mode too, because it does not use the plugin. (B) the plugin says it is not responding: If the bed node Responding is Not Responding AND Safe Mode is No, wait, then notify. Because the duvet restarts itself in the early morning, a wait of about ten minutes avoids false alarms.

**Connection lost:** if a command cannot reach the duvet (it is powered off, off the network, or the address is wrong), the plugin shows a message on its page, "Smart DuVet: connection lost, restart plugin", with the usual count next to the plugin in the list. A single failed regular status check does not show it, because the duvet restarts itself in the early morning and drops off for a few minutes; the message appears after two failed status checks in a row (at least ten minutes with the default setting), or when the very first check after a plugin start fails. The message goes away by itself after the next success, and it is cleared at every plugin start. If you clear it yourself, it stays cleared while that same problem continues, also after a restart. The plugin makes one early connection check about a minute after it starts, and the regular checks start after five minutes. Responding turns to Not Responding when two commands in a row fail, or when three status checks in a row fail, and turns back to Responding after the next success of either kind. A restart of the plugin does not fix a duvet that is off your network.

**Commands:** bed node: Light On, Light Off, Set Light Brightness (0-100%), Set Light Color (Red, Orange, Yellow, Green, Cyan, Blue, Purple, Pink, White), Make Bed Now, Refresh Now, Breathe (experimental, off by default), Safe Mode ON, Safe Mode OFF. Side node: Cooling Level (0-5, 0 = off), Heating Level (0-5, 0 = off), Side Off. The light color name is worked out from the light's red/green/blue; a color between the named ones, picked in the app, shows as Custom.

**Light brightness (on_brightness):** the duvet remembers a brightness even while the light is off, and a light turned on later comes up at that brightness. A brightness of 0 would make a light that is on look off, and the SmartDuvet app's own Off button sets the remembered brightness to 0. So the plugin does not try to keep a stored brightness; instead Light On sends the light on together with the on_brightness setting (default 100%) in one single command, and Set Light Color does the same when the light is off (a light that is already on keeps its brightness). Light Off sends what the SmartDuvet app sends: light off with brightness 0. Set Light Brightness still works when you want a dimmer light. The plugin never sends a second command to confirm the brightness; the status it reads about 2 seconds after each command shows what the duvet really did.

**Refresh Now** reads the duvet's status once, so the eisy shows what was changed in the SmartDuvet app without waiting for the next regular check. It is ignored if a command was sent or is waiting inside the command gap, or in safe mode, and it works at most once a minute. It reports no event.

**Make Bed** inflates the mattress. The duvet answers "success" at once, which only means the command was accepted, so the plugin follows a clock: Making Bed for makebed_fill_seconds (default 60), then Cooling Down for makebed_cool_minutes (default 5; the motor is off and a valve stays open to let the air out, so it cannot fill again), then Idle. Make Bed Now does nothing unless the state is Idle. If the command fails, the clock is not started. The clock is remembered only while the plugin runs.

**Breathe (experimental).** The Breathe command sends the values the SmartDuvet app sent on one press, with only the number of minutes changed. How long it runs comes from the Minutes box on the command, or from the breathe_minutes setting when the box is left empty (default 2, never more than 15). The meaning of the other values is not known, and the duvet's status does not show Breathe at all. It is OFF unless you set enable_breathe to yes. When enabled it works only while Make Bed is Idle, allows one press per 30 minutes, does not read the status afterwards, and leaves the duvet alone until the run is over. There is no Stop command, because none was captured; a Breathe run ends by itself after its minutes. Use it only if you accept that the duvet may need to be restarted.

**Gentle on purpose:** at least command_gap_seconds pass between any two commands (default 30, never less than 10). A command that arrives sooner, or while another is waiting, is ignored, written to the log and reported as Command Ignored, with one exception: turning a side's heating or cooling off is never lost to the gap, it waits for the gap and is then sent. So a program that sends two commands in a row should wait for the gap between them. Each command opens its own connection and closes it when done, so nothing is left open to go stale. After each command (except Breathe, and except when the duvet says it is busy) the plugin reads the status once. Otherwise it checks the status every poll_minutes (default 10, never less than 5), starting 5 minutes after the plugin starts, and pauses for 10 minutes after three failures in a row. Commands are never retried. If a light command fails, the plugin puts back the color and brightness it remembered before the command. The plugin never reads or stores the duvet's Wi-Fi, serial or network fields.

## Phone alerts (UD Mobile)

Supports direct UD Mobile alerts, with no program to write: the duvet not responding and the connection being lost. Off until you turn them on.

1. On your phone, install the UD Mobile app, sign in to this eisy and allow notifications.
2. In this plugin's Configuration, add a custom parameter named `phone_alerts` with the value `yes`, and Save.
3. Optional: to alert one UD Mobile group only, add `alert_group` with the group's name exactly as UD Mobile shows it.
4. Optional: add `alert_skip` with the alerts you do not want, separated by commas: duvet, connection.
5. Reload the eisy page, open the Smart DuVet Controller node and press **Send Test Alert**.

## Alexa alerts

Supports Alexa alerts (requires the Alexa Devices plugin): your Echo or speaker group says the same alerts. Off until you turn them on.

1. Install **Alexa Devices**, version 2.2 or newer (2.1 works with Echo numbers only), from the eisy plugin store, and sign it in to Amazon. Page: https://github.com/macjeff/alexa-devices-eisy Forum: https://forum.universal-devices.com/topic/47873-alexa-devices-21-speaks-for-other-plugins/
2. In this plugin's Configuration, add `alexa_alerts` with the value `yes`, and Save.
3. Choose the Echo (optional): see **Pick which Echo speaks** below. Leave `alexa_device` empty and every Echo speaks.
4. Optional: `alexa_message` for your own wording, with {what} where the alert goes. Start it with `[announce]` for a chime.
5. Press **Send Test Alert**. The Echo says it within a few seconds.

- **alexa_device**: which Echo or speaker group speaks. Leave it empty and every Echo speaks. To use one, type its **name** (for example `Kitchen`) or its **number** (for example `5`). Capitals, spaces and apostrophes do not matter: `Jeffs office` finds Jeff's office. Names need Alexa Devices 2.2 or newer. See "Pick which Echo speaks" below for how to find the name and the number.

### Pick which Echo speaks

By default every Echo speaks. To use just one:

1. In eisy-ui, open the **Alexa Devices** plugin and click its **Announcements** node.
2. Press **Set Target**. The list shows every Echo and speaker group with its number, like **Kitchen (5)** or **Jeffs office (11)**. Do not choose one; just read it and close the list.
3. Open this plugin's **Configuration** page, add the setting **alexa_device**, and type the name (`Kitchen`) or the number (`5`). Press **Save**.
4. Press **Send Test Alert** on this plugin's controller node and listen. The Echo you picked should speak.

Good to know:
- A name or a number both work. Names are easier to read; numbers are shorter.
- If two Echos have similar names, type the whole name. A name that fits two Echos is refused, and the log says so.
- If the name matches no Echo, nothing is spoken and the log says "no Echo called ...". Check the spelling against the Set Target list.
- Speaker groups work too, so one group can reach many Echos.
- If you ever delete and reinstall Alexa Devices, names keep working, but numbers might change. Check the Set Target list again.
- To pick the Echo for one message only, start `alexa_message` with `[device Kitchen]` or `[device 5]`. Start it with `[announce]` for the announcement chime. You can use both: `[device Kitchen] [announce] Heads up. {what}`.

`alert_skip` applies to both. Alerts are checked once a minute, starting a few minutes after the plugin starts. They are extra notice only.

## Plugin notices

The messages this plugin shows on its own page about a problem (a failed sign-in, a lost connection and the like) can also alert you. Each is a separate setting, off until you add it: add a custom parameter named `Alert on plugin problem to UD Mobile` with the value `yes`, and/or one named `Alert on plugin problem to Alexa` with the value `yes`, then Save. Optional: `notice_group` sends the UD Mobile ones to another group than `alert_group`. Each problem is sent once, when it first appears.

## Settings (configuration page)

**Requires Smart DuVet V2 or V3, connected to your Wi-Fi.** The original Smart DuVet is Bluetooth only and will not work with this plugin.

# SAFE MODE (safe_mode) - READ THIS FIRST

**safe_mode is `yes` by default, and while it is yes NOTHING WORKS: the plugin sends NOTHING to the duvet.** No status checks, no commands, no connection of any kind. The plugin page shows a blue message "Smart DuVet: IN SAFE MODE. Nothing is sent to the duvet. To allow commands set safe_mode to no in the plugin settings, or run Safe Mode Off on the Smart DuVet node." at every plugin start, whenever safe mode is switched on, and once a day. If you clear it, it stays cleared until then. Commands that reach the plugin are refused and reported as Command Ignored (this includes a side Off, so a running heater or cooler is NOT turned off in safe mode), and the readings are not updated.

**New users: to use the plugin you must turn safe mode off.** Enter **duvet_ip** first, then set **safe_mode** to `no` here, or run the command **Safe Mode OFF** on the Smart DuVet Bed node (for example in the UD Mobile app). It takes effect within a minute, without a restart, and the plugin then acts like a fresh start (one status check after about a minute, regular checks after five minutes). To stop everything again set it to `yes` or run **Safe Mode ON** on the bed node; commands still waiting are dropped. Both ways change this same setting. The bed node also has a **Safe Mode** item (No / YES) that always shows the state and that programs can check; it is a display, so change safe mode with the commands or this page. An empty or missing safe_mode counts as `yes`.

#### Other settings

**Read first:** this is an unofficial interface, based on watching the app talk to one duvet, and it may stop working after a firmware update. The duvet has a heater; heating is capped by max_heat, but you are responsible for what you automate. The duvet stops answering if it is sent too much, so commands are spaced apart and a command that comes too soon is ignored.

- **duvet_ip**: the duvet's address on your network, for example `192.168.1.50`. Give it a fixed address (a DHCP reservation) on your router so it never changes.
- **right_name** and **left_name**: who sleeps on each side, for example `Alex` and `Sam`. Right and left mean your own right and left as you sit or lie in the bed (swapped if you stood at the foot of the bed facing the pillows). The side nodes are named "<name> Side". Restart the plugin after changing them.
- **poll_minutes** (optional): how often the plugin reads the duvet's status. Default 10. Keep it at 5 or more.
- **command_gap_seconds** (optional): the least time between two commands to the duvet. Default 30, never below 10. A command inside the gap is ignored (written to the log), except turning a side's heating or cooling off, which waits and is then sent. Restart the plugin after changing it.
- **max_heat** (optional): the highest heating level the plugin will ever send (0-5). Default 3. A higher request is lowered to this number.
- **makebed_fill_seconds** (optional): how long the plugin shows "Making Bed" after Make Bed Now. Default 60, never below 30.
- **makebed_cool_minutes** (optional): how long it then shows "Cooling Down" (the bed vents). Default 5, never below 5. Make Bed Now works again only afterwards.
- **enable_breathe** (optional): `no` (default) or `yes`. Turns on the experimental Breathe command. Leave it off unless you accept that the duvet may need a restart. When on, Breathe works once per 30 minutes and only while Make Bed is Idle.
- **breathe_minutes** (optional): how many minutes a Breathe run lasts when the Minutes box on the command is left empty. Default 2, from 1 to 15. A Breathe run ends by itself.
- **on_brightness** (optional): the brightness in percent (1 to 100, default 100) that the light comes on at. Light On, and Set Light Color when the light is off, send the light on together with this brightness in ONE command. Set Light Brightness still lets you choose any brightness. Light Off is what the SmartDuvet app sends (off with brightness 0), so the app shows 0% after it; the next Light On from the eisy comes up at on_brightness again.

**Connection lost:** when a command cannot reach the duvet, a message "Smart DuVet: connection lost, restart plugin" appears on this page and a count shows next to the plugin in the list. Failed regular status checks show it only after two in a row (the duvet restarts itself in the early morning and may be gone for a few minutes). It clears by itself after the next success and at every plugin start.

**Tips:** every command that goes through the eisy sets the **Last Event** item on the node it belongs to (and also sends the matching control event). Programs that need a notification should watch the Last Event item (If Status 'Last Event' is 'Light On Sent'), because the eisy does not start programs from control events sent by plugins. The item returns to None for a moment before each new event, so the same event twice in a row is still a change. Events: Light On Sent, Light Off Sent, Light Color Changed, Make Bed Sent, Breathe Sent (bed node), Heat Sent, Cool Sent, Side Off Sent (side nodes), and on both: Command Queued, Command Ignored, Failed Off Network, Failed Error. After a failure or a queued command, wait before sending the command again. The Responding item on the bed node turns Not Responding when commands or status checks keep failing; it is not updated in safe mode (it shows Not Responding until the plugin first reads the duvet), so an alert program on Responding should also require the Safe Mode item to be No. The Refresh Now command reads the status on request, for example right after you used the SmartDuvet app.

**Upgrading:** the first start after upgrading to 0.7.0 (also 0.6.4) deletes the bed and side nodes and shows a message; restart the plugin once more to add them again (a brand-new install needs the same extra restart). The nodes come back at the same addresses. Nodes MAY have moved out of their folders: please check and refile if needed, and check any programs that use them. Version 0.7.1 changes no node items, so it needs only one restart and moves nothing. The old hold_brightness setting was removed; if it is still in your settings it is ignored.

The plugin waits 5 minutes after it starts before its regular status checks, but makes one early connection check after about a minute, so a duvet that is off is reported soon (not in safe mode).

## Changelog

### 1.1.1 - 2026-12-30
- New: the Echo for Alexa alerts can be chosen by its name or its number, and the Alexa instructions are rewritten step by step.

1.0.0 - December 26, 2026
- First store release.
