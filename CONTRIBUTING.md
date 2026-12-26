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

The native QR reader, ZXing and jsQR all run locally. Photos are processed at multiple resolutions and in overlapping crops. On failure the preview stays in memory for manual selection until the form closes or the photo is replaced. See [Third party software](THIRD_PARTY.md) for the decoder version and build instructions.

## Test changes

Check scanning with synthetic images or the bundled test fixture. Avoid using a live home for automated tests. Run `python tools/preview.py` to refresh the desktop and phone screenshots. Pass `--icons` to regenerate the Marketplace icons as well. Review the panel at phone and desktop widths with light and dark Home Assistant theme variables.

The tests use the pinned Home Assistant release, exercise its HTTP router and Marketplace archive reader, and simulate Matter Server. Before supporting another Core release, check the controller adapter, device identifiers, radio observations, registry changes and panel registration. Browser tests block external requests.

## Proposing a change

Describe the user action, what you expected and what happened. Include regression coverage when possible. Keep setup codes out of logs, exceptions, tests, screenshots and commits. Never attach a real label or vault. Use [the security guide](SECURITY.md) for private reports.

## Releasing

Update the manifest version and sidebar module URL together. Run the tests and both Marketplace checks on the release commit. Publish the release from the same commit with a matching version tag. The Marketplace installs the integration directory from the tag. A manual download can additionally include the guides and license notices.
