# Matter Keeper

<!-- ha-marketplace:exclude-start -->
[![Latest release][release-badge]][release-link] [![Requires Home Assistant 2026.12.3 or later][ha-badge]][ha-link] [![Tests][tests-badge]][tests-link] [![HACS and Hassfest validation][validation-badge]][validation-link] [![MIT license][license-badge]][license-link]

[release-badge]: https://img.shields.io/github/v/release/dvsklj/home-assistant-matter-keeper?logo=github&label=release&color=087360
[release-link]: https://github.com/dvsklj/home-assistant-matter-keeper/releases/latest
[ha-badge]: https://img.shields.io/badge/Home%20Assistant-2026.12.3%2B-0078A8?logo=homeassistant&logoColor=white
[ha-link]: https://github.com/dvsklj/home-assistant-matter-keeper/blob/main/hacs.json
[tests-badge]: https://img.shields.io/github/actions/workflow/status/dvsklj/home-assistant-matter-keeper/tests.yml?branch=main&label=tests
[tests-link]: https://github.com/dvsklj/home-assistant-matter-keeper/actions/workflows/tests.yml
[validation-badge]: https://img.shields.io/github/actions/workflow/status/dvsklj/home-assistant-matter-keeper/validate.yml?branch=main&label=HACS%20%26%20Hassfest
[validation-link]: https://github.com/dvsklj/home-assistant-matter-keeper/actions/workflows/validate.yml
[license-badge]: https://img.shields.io/github/license/dvsklj/home-assistant-matter-keeper?label=license&color=64748B
[license-link]: https://github.com/dvsklj/home-assistant-matter-keeper/blob/main/LICENSE
<!-- ha-marketplace:exclude-end -->

**Save a Matter QR code once.** After a factory reset, Matter Keeper can pair the device with Home Assistant again automatically. An administrator reviews and approves changes to names, rooms and entity IDs, one device at a time or in a batch.

For identical bulbs, scan the labels in any order. **Blink & assign** flashes one bulb at a time so you can tap its position.

<!-- ha-marketplace:exclude-start -->
[![Open Matter Keeper in Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=dvsklj&repository=home-assistant-matter-keeper&category=integration)

[Manual installation and upgrades](https://github.com/dvsklj/home-assistant-matter-keeper/blob/main/docs/installation.md) · [Troubleshooting](https://github.com/dvsklj/home-assistant-matter-keeper/blob/main/docs/troubleshooting.md) · [Security](https://github.com/dvsklj/home-assistant-matter-keeper/blob/main/SECURITY.md)
<!-- ha-marketplace:exclude-end -->

![Matter Keeper with two devices awaiting review, one light ready to place and two open positions](https://raw.githubusercontent.com/dvsklj/home-assistant-matter-keeper/main/docs/panel.png)

## What you need

- **Home Assistant 2026.12.3 or later** with administrator access over HTTPS.
- **One [Matter Server](https://www.home-assistant.io/integrations/matter/)** connected through Home Assistant’s Matter integration. Enable Bluetooth commissioning and save your Wi-Fi credentials or Thread dataset in Matter Server.
- **A connectable [Bluetooth adapter or proxy](https://www.home-assistant.io/integrations/bluetooth/)** and the original Matter QR label for each device.

<!-- ha-marketplace:exclude-start -->
## Install

Open the Marketplace link above and select **Install**. Connect GitHub or restart Home Assistant if prompted.

You can also choose **Settings → Marketplace → Add from link** and paste `https://github.com/dvsklj/home-assistant-matter-keeper`.
<!-- ha-marketplace:exclude-end -->

## Set up Matter Keeper

1. [Add the integration](https://my.home-assistant.io/redirect/config_flow_start/?domain=matter_keeper) or search for **Matter Keeper** under **Settings → Devices & services → Add integration**.
2. Finish setup and refresh the page. Open **Matter Keeper** in the sidebar.

## Save your first code

**Saving a code enables automatic pairing.** Only scan labels you trust. Use **Scan live**, choose a photo or paste the full code beginning with `MT:`.

| What you have | What to do in Matter Keeper |
| --- | --- |
| Already paired | Under **Already in Matter**, find the correct device and select **Save QR**. Leave it paired and keep **Recover after a factory reset** enabled. |
| One new device | Select **Add device**, enter a name, choose a room and scan the label. Put the device in pairing mode. Review any proposed changes after it pairs. |
| Several new devices | Select **Scan codes**. Tap **Save & scan next** after every label, including the last one. Tap **Done** to close the scanner. Devices pair one at a time. If you chose a room, you can approve the changes together. |

Crop photos to one label. If the preview stays open, tap the centre of the QR code to try again. [Phone screenshots and scanning tips](https://github.com/dvsklj/home-assistant-matter-keeper/blob/main/docs/troubleshooting.md)

## Place identical lights

You can install eight downlights without tracking which bulb came from which box.

1. [Create a position plan](https://github.com/dvsklj/home-assistant-matter-keeper/blob/main/docs/positions.md) with a name, room and light entity ID for each spot. You only need this file if you want to assign positions.
2. Choose **Scan codes** and save each label. Tap **Done**, then **Blink & assign** once a new light is online.
3. Tap the position of the bulb that blinked twice. The next bulb blinks automatically. If you’re unsure, choose **Blink again** or **Skip**.

Already know which label goes where? Choose **Scan QR** beside that position. This reserves the spot. Approve the proposed changes after pairing. With **Blink & assign**, tapping the position confirms the assignment.

## After a factory reset

**Keep the original entry in Matter.** Power the device and put it in pairing mode. Matter Keeper listens for Bluetooth setup signals and checks again every 30 seconds as a fallback. Recovery starts only when the original is offline and a matching setup signal appears. A network outage alone won’t trigger pairing.

The queue and elapsed pairing time update automatically. Devices pair one at a time. Once the new node is online and verified, another ready device can start as soon as one second later, with at least five seconds between starts. If an attempt times out, look for a new device in Matter before retrying.

## Review & restore

1. Open **Review & restore** after pairing. Check the node and each proposed change. A matched light can reclaim its original entity ID and eligible power-on entity IDs. Check the power-on values separately.
2. For one device, choose **Apply changes**. For several, select the devices you recognize and check the count on the **Apply** button before confirming. Unchecked devices stay pending.
3. Check each restored name and light ID. Choose **Check references** to find groups, scenes, scripts or automations that may still use a previous device or entity. You can also check one device later under **Saved devices**. Check dashboards and templates separately.

To leave Home Assistant’s values in place, expand one device in **Saved devices**, choose **Review changes** and select **Keep current**. [Review example and recovery rules](https://github.com/dvsklj/home-assistant-matter-keeper/blob/main/docs/recovery.md)

## Compatibility and privacy

Matter Keeper supports standalone Matter devices that advertise identifying information during standard Bluetooth setup. Use the official Matter setup for bridges, numeric setup codes, combined labels or custom pairing flows. You can save up to 256 devices. Two labels with the same Matter setup discriminator cannot both be enrolled.

Restoring light entity IDs and checking references require matching Wi-Fi hardware addresses on the previous and current Matter nodes. A Thread-only device can still pair, but these two features are unavailable.

Photos stay in your browser. The encrypted codes and their key live on the same Home Assistant host. Anyone with both files can read the codes. Keep your original labels and protect your backups. [Security and backup guide](https://github.com/dvsklj/home-assistant-matter-keeper/blob/main/SECURITY.md)

## Help and development

- [Troubleshoot a device status](https://github.com/dvsklj/home-assistant-matter-keeper/blob/main/docs/troubleshooting.md) or [report a bug](https://github.com/dvsklj/home-assistant-matter-keeper/issues/new). Include your Home Assistant version and the status text. Leave out codes, label photos, addresses and backups.
- [Report a security issue privately](https://github.com/dvsklj/home-assistant-matter-keeper/security/advisories/new).
- [Run the tests and contribute](https://github.com/dvsklj/home-assistant-matter-keeper/blob/main/CONTRIBUTING.md). Matter Keeper uses the [MIT license](https://github.com/dvsklj/home-assistant-matter-keeper/blob/main/LICENSE). The QR readers retain their [upstream licenses](https://github.com/dvsklj/home-assistant-matter-keeper/blob/main/THIRD_PARTY.md).
