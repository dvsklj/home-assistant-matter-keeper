# Security and recovery

**Access.** All inventory and enrollment requests require Home Assistant authentication and administrator privileges. Browser write requests with a different Origin are rejected. The custom panel sends QR data in a POST body and never requests a stored code. Public static assets contain application code only. Device names are rendered as text. Use a trusted HTTPS connection. On HTTP the panel shows a warning and data travels without TLS. Browser extensions, screenshots, camera apps, proxy logs, and debug logging on the controller are outside this app's protection.

**Local storage.** The server encrypts the record file with Fernet from the Python cryptography library. The files are `matter_keeper/devices.bin` and `matter_keeper/vault.key` under the Home Assistant configuration directory. The directory uses mode 0700 and the files use 0600. A copy of the record file alone does not reveal the codes. Unattended recovery needs the key, so anyone with access to both files can decrypt the data. This includes other code running as Home Assistant and anyone with a decrypted full backup. Restrict configuration shares and encrypt your backups. Never commit either file. Use the original stickers as an independent recovery source.

**Recovery.** Restore the two files together from a trusted snapshot while Home Assistant is stopped. If either is missing or the encrypted data cannot be authenticated, loading stops. Removing the integration leaves these files on disk. Forget codes through the panel before retiring it and account for historical backups separately.

**Limitations.** Bluetooth advertisements are unauthenticated. A matching advertisement may cause a bounded connection attempt. Matter Server handles the actual commissioning, device attestation, network credentials and the Matter fabric. This integration does not bypass attestation or change its settings. Review uncertain results in Matter. Keep the controller and Home Assistant updated. This project depends on internal Home Assistant Matter interfaces and needs compatibility testing on upgrades.

**Reporting.** Contact the repository owner privately. Omit real setup codes, device identifiers, addresses, backups and keys.

**Automatic matching.** The encrypted vault may also contain Wi-Fi interface addresses, archived node numbers and light IDs. Interface addresses are evidence for restoring metadata after Matter commissioning. They are device reported and can be imitated. They do not authenticate a device. Only scan trusted labels. Scan codes enables commissioning for each saved code, including devices that have never been in this home.

**Camera.** Live scanning requests video only. Closing the form, hiding the panel during capture, or recognizing a label stops the stream. Photo previews are cleared when the dialog is closed. The decoders and WebAssembly module are served by Home Assistant. Only the selected setup text is submitted when saving.

**Blink & assign.** The server selects a single Matter light from the saved node and checks its identity and online status. The browser can select only a matching position from the local plan. Starting another blink invalidates the previous assignment ticket. Tickets expire after two minutes and are consumed when a position is reserved. The server checks for occupied IDs before reserving a position in the encrypted vault. A successful command does not prove that the correct bulb blinked. Confirm visually or skip the bulb.

## Before updating or restoring

Back up the Home Assistant configuration, the Matter Server fabric and the two vault files together. Include `matter_keeper/positions.json` if you use it. It is plain text and should contain position metadata only. Losing the key makes the saved labels unusable. A new empty vault cannot recover the old codes.

Only restore from a trusted source, with the corresponding integration version. Compare the node list with Matter Server before resuming commissioning. The diagnostics export includes product pairs, counts and check times. Review it before sharing.

## Private disclosure

Use [Report a vulnerability](https://github.com/dvsklj/home-assistant-matter-keeper/security/advisories/new) on GitHub. Include affected versions and steps to reproduce with invented devices. Never upload real QR material, credentials or vault files, even in a private report. Do not post sensitive details in public issues.
