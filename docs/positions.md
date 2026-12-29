# Place a set of identical lights

Use this optional plan when you want stable entity IDs, rooms and names for ceiling lights. You can scan in any order even without a plan. The **Blink & assign** button appears only with open positions.

## 1. Plan the positions

Create `matter_keeper/positions.json` in the Home Assistant configuration directory, separate from `custom_components`. Keep this file local. It contains room names and entity IDs. Never put QR codes in it.

For a real installation, replace the sample values below. Use an existing Home Assistant area ID, a short label for each row and a unique unused `light.*` entity ID for each position. The `product` pair contains the Matter vendor ID followed by the product ID as decimal numbers. For a known model, the **inventory_by_product** field in Matter Keeper diagnostics lists these pairs as `vendor/product`. Check the model against Matter before using the numbers.

```json
[
  {
    "name": "Window",
    "area": "studio",
    "row": "North wall",
    "entity_id": "light.studio_window",
    "product": [65521, 32768]
  },
  {
    "name": "Desk",
    "area": "studio",
    "row": "North wall",
    "entity_id": "light.studio_desk",
    "product": [65521, 32768]
  }
]
```

The plan accepts a JSON array with up to 256 positions and a file size up to 100,000 bytes. Keep names, area IDs and row labels between 1 and 100 characters. A malformed plan disables the plan as a whole. Fix the file and reload the integration when pairing is idle. Saved devices continue to work.

## 2. Choose a method

Reload Matter Keeper once pairing is idle. Confirm your rows and positions appear. You can mix both enrollment methods in the same room.

- **Known position** — Choose **Scan QR** beside an open position in **Ready to scan**. Save the matching label to reserve that position. After pairing, open [Review & restore](recovery.md) to check and approve the name, room and light ID. You can approve several positions together. The product check cannot tell identical bulbs apart, so check each label against its fixture.
- **Any order** — Choose **Scan codes**, then **Save & scan next** for each label, including the last one. Choose **Done**. Once a new bulb has paired and is online, choose **Blink & assign**. Watch for two blinks and tap the position that blinked. The panel saves the choice and advances to the next ready bulb. Use **Blink again** if you missed it, **Skip** if unsure, or **Done** to return later. Saved choices survive a restart.

With **Blink & assign**, tapping the position confirms the planned device name, room and light entity ID for that bulb. No separate approval is needed. If an assignment is interrupted or an ID is occupied, check **Saved devices** before trying again.

If you picked a room while scanning several labels, Matter Keeper can propose that room for each new device. You can approve those room changes together without a position plan. If you plan to use **Blink & assign**, go straight to placement. The position's room takes precedence over the room you chose while scanning.

Blink & assign requires matching open positions and newly paired lights from the Scan codes queue in version 1.3 or later. Existing assignments, previously paired devices and recovered devices are excluded. The panel uses ordinary light commands and tries to restore the initial on/off state. Automations may react to the changes. Check the light after a lost connection.

The controller gives you two minutes after each blink to choose. If it expires or another administrator blinks a different light, blink again. Leave the light powered and watch the actual fixture before assigning.

## 3. Check your groups

Open the light in Home Assistant and check its name, area and entity ID. If you have not created a group yet, use **Settings → Devices & services → Helpers → Create helper → Group → Light group** and select the lights. A group can include all the spots or just one row.

[Status and troubleshooting](troubleshooting.md) · [Home](../README.md)
