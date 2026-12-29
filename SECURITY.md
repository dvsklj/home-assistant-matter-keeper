# Security and recovery

**Access.** All inventory and enrollment requests require Home Assistant authentication and administrator privileges. Browser write requests with a different Origin are rejected. The custom panel sends QR data in a POST body and never requests a stored code. Public static assets contain application code only. Device names are rendered as text. Use a trusted HTTPS connection. On HTTP the panel shows a warning and data travels without TLS. Browser extensions, screenshots, camera apps, proxy logs, and debug logging on the controller are outside this app's protection.

**Sidebar icon.** Home Assistant loads the local `icon.js` module for all users so the icon appears before anyone opens the panel. It only registers the Keeper Check drawing. It makes no requests and reads no device data.

**Local storage.** The server encrypts the record file with Fernet from the Python cryptography library. The files are `matter_keeper/devices.bin` and `matter_keeper/vault.key` under the Home Assistant configuration directory. The directory uses mode 0700 and the files use 0600. A copy of the record file alone does not reveal the codes. Unattended recovery needs the key, so anyone with access to both files can decrypt the data. This includes other code running as Home Assistant and anyone with a decrypted full backup. Restrict configuration shares and encrypt your backups. Never commit either file. Use the original stickers as an independent recovery source.

**Recovery.** Restore the two files together from a trusted snapshot while Home Assistant is stopped. If only one file is present or the encrypted data cannot be authenticated, loading stops. If both files are absent, Matter Keeper creates a new, empty vault. Removing the integration leaves the files on disk. Forget codes through the panel before retiring it and account for historical backups separately.

**Limitations.** Bluetooth advertisements are unauthenticated. A matching advertisement may cause a bounded connection attempt. Matter Server handles commissioning, device attestation, network credentials and the Matter fabric. Matter Keeper uses Home Assistant's `get_matter(hass)` helper to reach the running controller. It does not change attestation settings. Review uncertain results in Matter. Keep the controller and Home Assistant updated.

**Reporting.** Contact the repository owner privately. Omit real setup codes, device identifiers, addresses, backups and keys.

**Automatic matching.** The encrypted vault may also contain Wi-Fi interface addresses, archived node numbers and light IDs. Devices report their own addresses, which can be imitated. A match alone cannot authenticate a device. Matter Keeper rechecks the controller, the original node and the current signals before pairing. If the controller or original node changes during commissioning, inspect the result in Matter. Only scan trusted labels. **Scan codes** enables commissioning for each saved code, including devices that have never been in this home.

**Registry changes.** Pairing is automatic. A background match cannot change Home Assistant's entity IDs, device names or areas. An administrator must [review the proposed changes](docs/recovery.md) or explicitly assign a blinking bulb to a position. Check each node before approving a batch. Moving an entity ID can change which device a dashboard or automation controls.

The server computes the changes. Approval requests send opaque 32-character tokens for the selected proposals. The browser cannot supply replacement IDs, names or areas in an approval. A restart or a changed proposal invalidates the previous token. The server rechecks the selection before making changes. Earlier items can succeed if a later write fails. The request size limit is 12,288 bytes for `approve` (up to 256 devices) and 4,096 bytes for other actions.

**Power-on entities.** Only a verified light recovery with matching Wi-Fi hardware can propose moving the startup behavior, brightness or color temperature entity IDs. Each move appears in the review. Approval leaves the device's setting values unchanged. Switches are excluded.

During a move, the encrypted vault records the setting, the two registry entries and the source and target IDs. After an interruption, Matter Keeper checks the entries again and requires fresh approval for any remaining change. Approval tokens never go into the vault.

**Check references.** An administrator can request a read-only check for a recovered device. The result can reveal entity names and IDs from the home. Keep screenshots private. The check never edits groups, automations, scripts or scenes, removes devices or deletes registry entries.

**Camera.** Live scanning requests video only. Closing the form, hiding the panel during capture, or recognizing a label stops the stream. Photo previews are cleared when the dialog is closed. The decoders and WebAssembly module are served by Home Assistant. Only the selected setup text is submitted when saving.

**Blink & assign.** The server selects a single Matter light from the saved node and checks its identity and online status. The browser can select only a matching position from the local plan. Starting another blink invalidates the previous assignment ticket. Tickets expire after two minutes and are consumed when a position is reserved. The server checks for occupied IDs before reserving a position in the encrypted vault. A successful command does not prove that the correct bulb blinked. Confirm visually or skip the bulb.

## Before updating or restoring

Back up the Home Assistant configuration, the Matter Server fabric and the two vault files together. Include `matter_keeper/positions.json` if you use it. It is plain text and should contain position metadata only. Losing the key makes the saved labels unusable. A new empty vault cannot recover the old codes.

Only restore from a trusted source, with the corresponding integration version. Compare the node list with Matter Server before resuming commissioning. The diagnostics export includes product pairs, counts and check times. Review it before sharing.

## Private disclosure

Use [Report a vulnerability](https://github.com/dvsklj/home-assistant-matter-keeper/security/advisories/new) on GitHub. Include affected versions and steps to reproduce with invented devices. Never upload real QR material, credentials or vault files, even in a private report. Do not post sensitive details in public issues.
