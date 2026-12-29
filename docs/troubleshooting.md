# Scanning and troubleshooting

## Read a label

1. Choose **Scan live** in an HTTPS session and allow camera access. Frame one label. Move back enough to focus, use even light and avoid reflections.
2. If the camera cannot focus, choose **Choose photo** and select a sharp close-up. When the preview remains visible, tap the centre of the QR to retry that part of the image. With several labels in view, crop the photo first.
3. Alternatively, paste the complete text beginning with `MT:` in the masked field. Keep it out of messages, logs and support tickets. The shorter printed setup number is unsupported.
4. Check the intended room or position. Save once and wait for confirmation. In batch mode **Done** closes the scanner. It does not save the last label for you.

Photos stay in the browser. Files over 24 MB or 50 megapixels need cropping. If the browser's QR reader stalls, scanning continues with the bundled readers after one second. Closing the form or hiding the page stops the live camera. If you see **Take photo** instead of **Scan live**, check the connection, browser permission and camera availability.

| Scan and save labels | Follow the pairing queue |
| --- | --- |
| ![Scan codes on a phone with live camera, photo and manual entry options](scan.png) | ![Dark mode on a phone showing the current light, elapsed time and the next light in the queue](queue.png) |

## Understand the panel

The signal count includes nearby Bluetooth addresses, even for devices outside your vault. **Already in Matter** lists controller nodes with no saved link. An online node with a generic model name may be an unnamed device. Identical models alone cannot identify the correct label.

The visible panel checks for updates about every two seconds during pairing and every eight seconds when idle. You can leave a device row expanded as its status changes. Returning to the panel, regaining connectivity or closing a dialog triggers a fresh check. The panel pauses updates while a dialog is open. If the panel displays a connection warning, the last check may be out of date.

Tap a row in **Saved devices** to see the last pairing duration and the signal strength at the start of that attempt when available. These details reset when Keeper reloads. More negative dBm readings indicate a weaker signal. If connections keep failing, move a Bluetooth adapter or an [active Bluetooth proxy](https://esphome.io/components/bluetooth_proxy/) closer to the device. An advertisement-only scanner cannot make the connection.

| Status or symptom | What to do |
| --- | --- |
| Missing sidebar | Check the administrator account, integration setup and Matter Server connection. Refresh the page. |
| Bluetooth off or missing network credentials | Check Matter Server commissioning and the connectable adapter or proxy. Supply the network details in Matter. |
| Waiting for Bluetooth | Power the device and check its pairing window. Check Bluetooth range and the original label. |
| Ready, Queued or Pairing | Leave the device powered. The controller pairs one at a time. The [queue](recovery.md) advances sooner after a verified pairing. It waits at least 30 seconds after a failed or uncertain attempt. |
| Ready to place | The light is online. Use **Blink & assign** to choose its position. |
| Online | The bound node reports online. Check the physical light before assigning a position. |
| Watching for reset | The original is offline. Recovery is armed and waits for a matching signal. Leave the node in place. |
| Offline or Paused | Check power, the per-device pause switch, recovery setting and the global pause switch. |
| Conflicting signal | Expand the device row. If several addresses share an identifier, let old signals age out for 30 seconds. If it persists, leave only the intended device in pairing mode. If the product differs, check the original label. |
| A device already uses this pairing identifier | Check for a duplicate scan. If two labels share a discriminator, use the official Matter setup for the second device. |
| Cooling down or Retry limit | After pairing, the same device has a three-minute cooldown. For ordinary failures, retries start no sooner than three minutes and then six minutes after the preceding attempt started. Check range, credentials and Matter before using **Allow retry** after three failures. |
| Pairing timed out or Check interrupted attempt | Automatic retries are paused. The last confirmed node is the most recent pairing Matter Keeper verified. Check Matter for a new pairing and try controlling the device before allowing another attempt. |
| Check original device or Check identity in Matter | Verify node ownership and hardware in Matter. Keep the old node until you understand the conflict. A conflicting identity cannot be cleared with **Allow retry**. |
| Checking device | Give Home Assistant time to register the new device and its light. Leave it powered. |
| Needs review | Open [Review & restore](recovery.md). Confirm only the changes you recognize. If the button is disabled, wait for pairing to finish or resume automatic pairing. |
| Check device or Check light ID | Expand the row for details. Check power, identity, occupied IDs and devices with multiple lights. A blocked change cannot be approved in a batch. |
| A review expired or a batch failed | Choose **Close & refresh**. Another administrator, a restart or changed device details can invalidate a review. Check **Saved devices** to see what still needs approval. |
| Power-on controls missing from the review | Check for one enabled, matching Matter configuration entity on each light. A custom name on the replacement or an occupied archive ID can prevent a match. Verify power-on values separately. |
| Interrupted power-on setting | Open **Review changes** again. If Matter Keeper cannot verify both entries, check which entity now owns each ID in Home Assistant. Resolve any conflict before approving. Matter Keeper cannot reconstruct an interrupted move from an older version using the ID suffix alone. |
| A scene or automation still targets the old device | Expand the recovered light and choose **Check references**. Inspect the listed items in Home Assistant. Check dashboards, templates and unloaded configuration separately. |
| Blink & assign unavailable | Check that matching positions are open and a new light paired via **Scan codes** is online. Resume pairing if paused. An existing or recovered bulb is excluded. |
| Positions unavailable | Validate the [position plan](positions.md) and reload the integration when idle. |
| Storage unavailable | Stop editing. Check file permissions, available space and the [vault backup](../SECURITY.md). Never regenerate one file in isolation. |

## Get help

In **Settings → Devices & services**, open Matter Keeper and download its diagnostics if available. They include counts, timestamps and product pairs. Review them before sharing. For a public issue include the version, status and steps using invented names. For sensitive problems use [private reporting](../SECURITY.md).

[Home](../README.md) · [Recovery details](recovery.md)
