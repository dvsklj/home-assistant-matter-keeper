# Contributing to Matter Keeper

## Development

Use Python 3.14 and a clean virtual environment.

```sh
python3.14 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-test.txt
python -m playwright install chromium
python -m pytest -q
ruff check .
ruff format --check .
```

Set `CHROME_PATH` to an installed Chrome executable to use that browser instead. Tests use synthetic records, a public example QR, simulated Bluetooth and Matter responses, Home Assistant's HTTP dispatcher and Chromium. They do not operate real devices.

The native QR reader, ZXing and jsQR all run locally. If the browser's detector stalls for a second, the scanner bypasses it until the page reloads. Photos are processed at multiple resolutions and in overlapping crops. On failure the preview stays in memory for manual selection until the form closes or the photo is replaced. See [Third party software](THIRD_PARTY.md) for the decoder version and build instructions.

## Test changes

Check scanning with synthetic images or the bundled test fixture. Avoid using a live home for automated tests. Run `python tools/preview.py` to refresh the desktop overview, tablet review and reference dialogs, and phone screenshots. Pass `--icons` to regenerate the Marketplace icons as well. Review the panel at phone and desktop widths with light and dark Home Assistant theme variables.

The tests use the pinned Home Assistant release, exercise its HTTP router and Marketplace archive reader, and simulate Matter Server. Browser tests block external requests.

Check for exactly one loaded Matter entry before calling Home Assistant’s `get_matter(hass)` helper. Use the returned adapter’s `matter_client`. Keep background checks free of writes to the device and entity registries. Cover initial pairing, reset recovery, single and bulk approval, stale proposals and **Keep current** when changing the review flow. Preserve the explicit confirmation in **Blink & assign**.

When changing the queue, simulate signals expiring while the vault is saving, a controller reconnect and the original device returning online. Test the delay between starts separately from each device's retry timer. Commission only one device at a time.

For registry changes, cover ambiguous devices, occupied IDs and mismatched power-on entities. Every ID change must appear in the review. Test reference checks against loaded groups, scenes, scripts and automations and verify they make no edits.

## Proposing a change

Describe the user action, what you expected and what happened. Include regression coverage when possible. Keep setup codes out of logs, exceptions, tests, screenshots and commits. Never attach a real label or vault. Use [the security guide](SECURITY.md) for private reports.

## Releasing

Update the manifest version, `VERSION` in `__init__.py` and the scanner import in `panel.js` together. Run the tests and both Marketplace checks on the release commit. Publish the release from the same commit with a matching version tag. The Marketplace installs the integration directory from the tag. A manual download can additionally include the guides and license notices.
