# Scanning and troubleshooting

## Read a label

1. Choose **Scan live** in an HTTPS session and allow camera access. Frame one label. Move back enough to focus, use even light and avoid reflections.
2. If the camera cannot focus, choose **Choose photo** and select a sharp close-up. When the preview remains visible, tap the centre of the QR to retry that part of the image. With several labels in view, crop the photo first.
3. Alternatively, paste the complete text beginning with `MT:` in the masked field. Keep it out of messages, logs and support tickets. The shorter printed setup number is unsupported.
4. Check the intended room or position. Save once and wait for confirmation. In batch mode **Done** closes the scanner. It does not save the last label for you.

Photos stay in the browser. Files over 24 MB or 50 megapixels need cropping. Closing the form or hiding the page stops the live camera. If you see **Take photo** instead of **Scan live**, check the connection, browser permission and camera availability.

| Scan and save labels | Follow the pairing queue |
| --- | --- |
| ![Scan codes on a phone with live camera, photo and manual entry options](scan.png) | ![Dark mode on a phone showing the current light, elapsed time and the next light in the queue](queue.png) |

## Understand the panel

The signal count includes nearby Bluetooth addresses, even for devices outside your vault. **Already in Matter** lists controller nodes with no saved link. An online node with a generic model name may be an unnamed device. Identical models alone cannot identify the correct label.

The visible panel checks for updates about every two seconds during pairing and every eight seconds when idle. You can leave a device row expanded as its status changes. Returning to the panel, regaining connectivity or closing a form triggers a fresh check. Scanning and placement dialogs keep their own state. If the panel displays a connection warning, the last check may be out of date.

Tap a row in **Saved devices** to see the last pairing duration and the signal strength at the start of that attempt when available. These details reset when Keeper reloads. More negative dBm readings indicate a weaker signal. If connections keep failing, move a Bluetooth adapter or an [active Bluetooth proxy](https://esphome.io/components/bluetooth_proxy/) closer to the device. An advertisement-only scanner cannot make the connection.

| Status or symptom | What to do |
| --- | --- |
| Missing sidebar | Check the administrator account, integration setup and Matter Server connection. Refresh the page. |
| Bluetooth off or missing network credentials | Check Matter Server commissioning and the connectable adapter or proxy. Supply the network details in Matter. |
| Waiting for Bluetooth | Power the device and check its pairing window. Check Bluetooth range and the original label. |
| Ready, Queued or Pairing | Follow the queue number or elapsed time. Leave the device powered. One device is commissioned at a time. |
| Ready to place | The light is online. Use **Blink & assign** to choose its position. |
| Online | The bound node reports online. Check the physical light before assigning a position. |
| Watching for reset | The original is offline. Recovery is armed and waits for a matching signal. Leave the node in place. |
| Offline or Paused | Check power, the per-device pause switch, recovery setting and the global pause switch. |
| Conflicting signal | Expand the device row. If several addresses share an identifier, let old signals age out for 30 seconds. If it persists, leave only the intended device in pairing mode. If the product differs, check the original label. |
| A device already uses this pairing identifier | Check for a duplicate scan. If two labels share a discriminator, use the official Matter setup for the second device. |
| Cooling down or Retry limit | Check range and credentials. Automatic attempts wait three minutes, then six, and stop after the third failure. Inspect Matter before using **Allow retry**. |
| Check timeout in Matter or Check interrupted attempt | An attempt may have completed. Look for an existing new node before allowing another attempt. |
| Check original device or Check identity in Matter | Verify node ownership and hardware in Matter. Keep the old node until you understand the conflict. A conflicting identity cannot be cleared with **Allow retry**. |
| Check light ID or Applying settings | Wait for Home Assistant to register the light. Check for an occupied target ID or multiple light entities. Verify groups and device-based automations. |
| Blink & assign unavailable | Check that matching positions are open and a new light paired via **Scan codes** is online. Resume pairing if paused. An existing or recovered bulb is excluded. |
| Positions unavailable | Validate the [position plan](positions.md) and reload the integration when idle. |
| Storage unavailable | Stop editing. Check file permissions, available space and the [vault backup](../SECURITY.md). Never regenerate one file in isolation. |

## Get help

In **Settings → Devices & services**, open Matter Keeper and download its diagnostics if available. They include counts, timestamps and product pairs. Review them before sharing. For a public issue include the version, status and steps using invented names. For sensitive problems use [private reporting](../SECURITY.md).

[Home](../README.md) · [Recovery details](recovery.md)
