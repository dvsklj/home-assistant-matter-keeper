# Install, update or remove Matter Keeper

## First installation

1. Set up [Matter](https://www.home-assistant.io/integrations/matter/) and [Bluetooth](https://www.home-assistant.io/integrations/bluetooth/). Confirm that Home Assistant can see one running Matter controller. Matter Keeper uses that controller for commissioning.
2. In [Home Assistant Marketplace](https://www.home-assistant.io/integrations/marketplace/), open **Settings → Marketplace → Add from link**. Enter `https://github.com/dvsklj/home-assistant-matter-keeper`. If asked, connect your GitHub account, then review the community integration warning.
3. Choose **Install** and restart Home Assistant if prompted. Installing the files and setting up the integration are separate steps.
4. Choose **Settings → Devices & services → Add integration → Matter Keeper**. Complete the confirmation. The setup form takes no QR codes or network credentials.
5. Refresh Home Assistant. As an administrator, look for three squares and a checkmark beside **Matter Keeper** in the sidebar. Open the panel and check the Bluetooth and network indicators. A Wi-Fi-only setup can leave Thread unset.

### Manual alternative

Download a [tagged release](https://github.com/dvsklj/home-assistant-matter-keeper/releases) and extract it. Copy only the `custom_components/matter_keeper` directory to the `custom_components` directory inside your Home Assistant configuration. Confirm the manifest is at `custom_components/matter_keeper/manifest.json`. Restart Home Assistant and follow steps 4 and 5 above.

## Updating

- Wait for active pairing and scanning to finish. Choose **Pause**. Keep a protected backup of Home Assistant and Matter Server, including the vault, its key and the optional position plan.
- For a Marketplace installation use the update offered by Home Assistant. For manual installs replace just the integration directory with the matching release files. Keep the data directory intact.
- To switch from manual to Marketplace management, keep a copy of the previous integration directory. Confirm the Marketplace project uses the same `matter_keeper` domain and install it. Keep the existing configuration entry. Never install two copies under different names.
- Restart if needed, refresh the browser and verify the saved device count, rooms and light IDs. Select **Resume** when ready. Older records with known positions keep their existing assignments. Lights already paired before version 1.3 are excluded from guided placement.
- **Upgrading from 1.5 or earlier?** Pairing is still automatic. If a name, room or light ID change is pending, open [Review & restore](recovery.md). An administrator must approve it before Matter Keeper changes Home Assistant. You can review several devices at once.
- To roll back, restore the previous integration files together with their corresponding vault backup while Home Assistant is stopped. A newer vault may contain fields that an older integration cannot read.

## Removal

To stop future attempts temporarily, choose **Pause**. To stop tracking a single device, open its row in **Saved devices** and select **Forget code**. The device remains on the Matter fabric.

To retire Matter Keeper, wait for pairing to finish. Forget any codes you no longer want retained. Remove the configuration entry under **Settings → Devices & services** and uninstall the package from Marketplace, or remove the manually installed integration directory. The separate `matter_keeper/` data directory remains. Only remove that directory when you no longer need its records. Check backups separately.

[Security and backups](../SECURITY.md) · [Home](../README.md)
