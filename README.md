# Matter Keeper

Pair a batch of Matter devices and recover them after an accidental factory reset. Save each original QR label once. When a device advertises for pairing, Matter Keeper can ask your existing Matter Server to bring it back.

For a ceiling full of identical bulbs, scan the labels in any order. **Blink & assign** identifies one new light at a time so you can tap its position and keep the names and light groups you planned.

![The Matter Keeper admin panel with two open positions, three saved lights and a recovery waiting for a matching signal](https://raw.githubusercontent.com/dvsklj/home-assistant-matter-keeper/main/docs/panel.png)

## Before you start

- Home Assistant **2026.12.3 or later** with administrator access. The pinned test version is 2026.12.3.
- One active [Matter integration](https://www.home-assistant.io/integrations/matter/) connected to Matter Server. Enable Bluetooth commissioning. Save the appropriate Wi-Fi credentials or Thread dataset there.
- A connectable Bluetooth adapter or proxy visible to Home Assistant, and the original Matter QR label for each device.
- A trusted HTTPS connection. Use a secure browser context for live camera scanning.

**Saving a code authorizes automatic pairing.** Only scan labels for devices you own and intend to add. The panel processes photos locally. Home Assistant stores the encrypted codes and their key on the same host. Keep your labels and protect your backups. [Read the security guide](https://github.com/dvsklj/home-assistant-matter-keeper/blob/main/SECURITY.md).

<!-- ha-marketplace:exclude-start -->
## Install

[Open Matter Keeper in Home Assistant Marketplace](https://my.home-assistant.io/redirect/marketplace_repository/?owner=dvsklj&repository=home-assistant-matter-keeper&category=integration)

You can also open **Settings → Marketplace → Add from link**, enter `https://github.com/dvsklj/home-assistant-matter-keeper` and choose **Integration** if prompted. Adding a custom link requires a GitHub connection in Home Assistant. Review the community software notice, install the integration and restart if requested.

For an existing manual installation, [read the upgrade instructions](https://github.com/dvsklj/home-assistant-matter-keeper/blob/main/docs/installation.md) first.
<!-- ha-marketplace:exclude-end -->

## Set up

Open **Settings → Devices & services → Add integration → Matter Keeper** and finish setup. Refresh the browser, then open **Matter Keeper** from the administrator sidebar.

| What you want to do | Where to start |
| --- | --- |
| Protect a device already in Matter | Under **Already in Matter**, choose **Save QR** beside its node. Keep the device paired. |
| Name a new device before pairing | Choose **Add device**, enter its name and room, then save its label. |
| Add several devices | Choose **Scan codes**, then **Save & scan next** for each label, including the last. Choose **Done** when finished. |
| Place identical lights | [Create a position plan](https://github.com/dvsklj/home-assistant-matter-keeper/blob/main/docs/positions.md). Scan by position with **Scan QR**, or scan in any order and use **Blink & assign** once the lights pair. |

## If a device resets

Leave the original node in Matter. Keep the device powered and in pairing mode. Matter Keeper checks Bluetooth every 30 seconds. Recovery waits for an offline original and a matching setup signal. An ordinary network outage alone cannot start a pairing attempt.

When the identity matches, the integration can restore the room, name and a single main light entity ID. Automations that use device IDs and secondary entities may need attention. If an attempt stalls, check Matter for a newly paired node before retrying.

## Compatibility

This community integration supports standalone devices with standard Bluetooth commissioning QR codes and identifying advertisements. Wi-Fi and Thread depend on the controller, radios and network. Use the official Matter flow for bridges, manual numeric codes, combined labels and custom commissioning flows. The vault accepts up to 256 records. Devices sharing a setup discriminator cannot both be enrolled.

## Guides and support

- [Installation, upgrades and removal](https://github.com/dvsklj/home-assistant-matter-keeper/blob/main/docs/installation.md)
- [Scanning labels and reading device status](https://github.com/dvsklj/home-assistant-matter-keeper/blob/main/docs/troubleshooting.md)
- [Light positions and groups](https://github.com/dvsklj/home-assistant-matter-keeper/blob/main/docs/positions.md)
- [How matching and recovery work](https://github.com/dvsklj/home-assistant-matter-keeper/blob/main/docs/recovery.md)
- [Security, backups and private reports](https://github.com/dvsklj/home-assistant-matter-keeper/blob/main/SECURITY.md)
- [Development and testing](https://github.com/dvsklj/home-assistant-matter-keeper/blob/main/CONTRIBUTING.md) · [Third-party notices](https://github.com/dvsklj/home-assistant-matter-keeper/blob/main/THIRD_PARTY.md)

[Report a bug](https://github.com/dvsklj/home-assistant-matter-keeper/issues) with your Home Assistant version and the status text. Leave out QR codes, photos of labels, host addresses and backup files.

## License

Matter Keeper is available under the [MIT license](https://github.com/dvsklj/home-assistant-matter-keeper/blob/main/LICENSE). The QR decoders retain their [upstream licenses](https://github.com/dvsklj/home-assistant-matter-keeper/blob/main/THIRD_PARTY.md).
