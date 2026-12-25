# Recovery after a factory reset

If a device still works in Home Assistant, leave it paired. To prepare it for future recovery, choose **Save QR** beside the correct node in **Already in Matter**. Check the original label carefully. Leave **Recover after a factory reset** enabled.

If a bulb has already reset, leave its original node in Matter. Power the bulb and follow its manufacturer's instructions to enter pairing mode. Open **Saved devices**. Once a matching signal appears, wait for the attempt to finish. Check the light entity and its group after recovery.

## Pairing rules

Matter Keeper listens for Bluetooth setup advertisements through Home Assistant. It groups incoming signals into a short check, normally within two seconds, and runs a fallback check every 30 seconds. A new signal triggers a fresh check of all recent addresses. An eligible device must have one matching Bluetooth address, a matching manufacturer, product and full discriminator, and a saved QR code. A second record using the same discriminator is rejected. An offline state alone never initiates recovery. Recovery also requires the prior Matter node to still exist, be offline and have the expected product. Leave that node in place.

Ready devices queue in order of their last update. The controller handles one at a time with at least 30 seconds between starts. After an attempt finishes, Keeper checks again in about two seconds to apply settings and process the next eligible device. If a signal disappears, the original reconnects or a second address appears, the queue can change. Devices in a signal conflict are checked again every few seconds while the controller is idle. No one needs to keep the panel open.

Only one attempt runs at once. Each attempt is recorded before commissioning. Ordinary failures back off for three and six minutes, then stop after the third failure. Timeouts or interruptions stop for manual review. Check **Settings → Connectivity → Matter** for a partially paired device before allowing another attempt. The app asks the controller to verify the QR during commissioning. A Bluetooth match is a discovery filter and does not authenticate a device.

## Reset recovery

After commissioning, the controller returns a Matter node. A factory reset can change the Matter unique ID. Matter Keeper compares the product and a single factory Wi-Fi interface address from Matter General Diagnostics. A match with one offline predecessor can restore the name and room. If a previously bound address changes, two devices could claim the same address, or a different record owns the match, inspect the node in Matter. The controller may already have paired it. With no usable hardware address, existing bindings still require a matching stored Matter unique ID when one exists. Unassigned codes without hardware evidence cannot recover an old name.

For a matched pair with one eligible Matter light each, the old light moves to a suffix such as `_previous_15` and the replacement takes the original light entity ID. Previous nodes stay in Matter for history and appear under **Manage device** in the panel. Keep them during recovery. Device IDs, scenes targeting device IDs, and secondary entities such as power-on settings are separate. Check them after recovery. If an ID is occupied the panel flags the link for review.

On upgrade, an identity hold from 1.0.x can clear automatically only for a matching product and unique Wi-Fi address on an unnamed, unassigned replacement created during that record’s pairing attempt. Timeouts and interrupted attempts remain on hold. Back up the configuration and Matter Server before upgrading. Use the matching version of the integration and vault if restoring a backup.

## When to stop

If you find a new node after a timeout, do not immediately retry or remove the original. Check the product, room, light entity and any remaining bindings in Matter. If the panel reports an identity conflict, the device may have joined the fabric already. Resolve ownership before saving a label again.

[Status and troubleshooting](troubleshooting.md) · [Backup and restore](../SECURITY.md) · [Home](../README.md)
