# Recovery after a factory reset

To prepare a working device, choose **Save QR** beside its node in **Already in Matter**. Check the original label carefully and leave **Recover after a factory reset** enabled.

If a device has already reset, **keep its original node in Matter**. Power the device and follow the manufacturer's instructions to enter pairing mode. Matter Keeper can pair it again while the panel is closed. An administrator decides whether to restore its name, area and entity IDs.

## Review & restore

Open **Matter Keeper → Review & restore**. Check each node against the physical device. The **Now** and **After approval** columns show only the fields that would change. A new device can appear alongside a recovered light.

![Review of two devices showing light and power-on entity ID changes for the reading lamp and a new name and area for the pendant.](review.png)

The reading lamp was first paired as **Matter node 5**. After a reset, the same lamp paired again as **node 8**. Those numbers identify pairings. Home Assistant uses a separate **entity ID** such as `light.reading` to control the lamp.

On approval, the previous pairing gets `light.reading_previous_5`. The current pairing takes `light.reading`, so a dashboard button targeting that ID can control the lamp again. Node 5 stays in Matter. The pendant only needs a name and area.

| What you want | What to do |
| --- | --- |
| Restore one device | Expand its row in **Saved devices**, choose **Review changes**, then **Apply changes**. |
| Restore several | Select each device you recognize. Use **Select all** only after checking every change. Confirm the count on the button, for example **Apply to 2 devices**. Unchecked devices stay pending. |
| Leave Home Assistant's settings as they are | Open the individual review and choose **Keep current**. Matter Keeper adopts the current values for that device. If its light ID differs from the planned one, the position becomes available again. |
| Decide later | Choose **Cancel**. The device stays paired and its proposal remains pending. Other devices can continue pairing. |

Wait for any pairing attempt to finish and resume Matter Keeper if paused. Only online, enabled devices can be approved. No review is needed when the values already match. Tapping a position in [Blink & assign](positions.md) is itself a confirmation.

Matter Keeper checks the whole selection before making changes. If a proposal is stale, choose **Close & refresh** and review the new values. If an error happens after changes begin, earlier approvals may already have succeeded. Check **Saved devices** before trying again.

## Which pairing uses my light ID?

Expand a light in **Saved devices**. When Matter Keeper can verify both pairings, it shows their current Home Assistant entity IDs. The number after `_previous_` identifies the older Matter node. Check the **Current** row to see which entity controls the light now.

![The current pairing on node 8 uses light.reading. The previous pairing on node 5 uses light.reading_previous_5.](pairings.png)

If you see only the previous node number, Matter Keeper has a record of the earlier pairing but cannot confirm both light IDs. Pairing history alone does not tell you whether an ID was restored.

## Which settings move?

When Matter Keeper can match one light on each node to the same Wi-Fi hardware, it can also propose moving these entity IDs with the light.

| What the entity controls | Home Assistant domain | Matter translation key |
| --- | --- | --- |
| Power-on behavior | `select` | `startup_on_off` |
| Power-on brightness | `number` | `power_on_level` |
| Power-on color temperature | `number` | `power_on_color_temperature` |

Each setting needs one eligible, enabled Matter configuration entity on each device. The review shows both the previous ID moving aside and the ID that the replacement would receive. Verify every row before approving the device. Switches, ambiguous matches and unrelated entities are excluded.

**Only the IDs move.** A factory reset can change the bulb's power-on behavior. Check those values in Home Assistant and set them again if needed.

## Check references after recovery

Check the names and light IDs under **Restored lights**. Choose **Check references** to check all eligible lights in that batch, one at a time. To check a single device later, expand its row in **Saved devices** and choose **Check references**. The replacement needs to be online and at least one previous node must still be present, offline and match its Wi-Fi hardware.

![Check references showing a sunset automation targeting node 5 and a study group using the previous light ID.](references.png)

In this example, open `automation.sunset` in Home Assistant and change its device target from node 5 to node 8. In `group.study_lights`, replace `light.reading_previous_5` with `light.reading`. Test both changes. Check dashboard cards and templates separately, along with any configuration Home Assistant hasn't loaded.

The check is read-only and runs on request. It looks for direct device references in automations and scripts, and entity references in those plus scenes and groups. Per device, it considers up to eight previous nodes, 64 of their Matter entities and 100 references. An empty result cannot rule out every reference.

## What triggers pairing

Matter Keeper listens for Bluetooth setup advertisements through Home Assistant. A matching signal normally triggers a check within one to two seconds. A fallback check runs every 30 seconds. A single Bluetooth address must match the saved label's manufacturer, product and full discriminator. Only one record can use a discriminator. For recovery, the original node must still exist, be offline and have the expected product. A network outage alone cannot trigger pairing.

Ready devices queue in order of their last update. The controller handles one at a time. Devices awaiting review do not rejoin the queue. Matter Keeper can wait a second for a new node to appear before deciding when to start the next device.

| Result | Earliest start for another device |
| --- | --- |
| New node online and verified, another device ready | Five seconds after the previous start and at least one second after it finished |
| New node online and verified, no other device ready | 30 seconds after the previous start and at least one second after it finished |
| Failure, hold or uncertain result | 30 seconds after the previous attempt finished |

Matter Keeper records each attempt, then checks the inventory and signals again before commissioning. If the original reconnects, a signal disappears or a second address appears, the queue can change. The controller verifies the code during commissioning. A Bluetooth match alone cannot authenticate a device.

After pairing, Matter Keeper checks the controller and original node again. If the result is uncertain, check **Settings → Connectivity → Matter** for a new node before trying again. Timeouts and interruptions require inspection. After an ordinary failure, the next attempt can start three minutes after the first attempt started, then six minutes after the second started. Automatic retries stop after the third failure.

## How matching works

A factory reset can change the Matter unique ID. Matter Keeper checks the product and a single factory Wi-Fi interface address from Matter General Diagnostics. A match with one offline predecessor can identify a replacement. Moving the original light ID also requires one eligible Matter light on each node. A conflicting identity or an occupied target ID needs inspection in Home Assistant.

If no usable hardware address is available, a stored Matter unique ID must still match when present. An unassigned code without hardware evidence cannot recover an old name. Check the node in Matter before saving a label again.

On upgrade, an identity hold from 1.0.x can clear automatically only for a matching product and unique Wi-Fi address on an unnamed, unassigned replacement created during that record’s pairing attempt. Timeouts and interrupted attempts remain on hold.

[Status and troubleshooting](troubleshooting.md) · [Backup and restore](../SECURITY.md) · [Home](../README.md)
