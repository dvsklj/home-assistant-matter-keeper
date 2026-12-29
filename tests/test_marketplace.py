"""Install a synthetic GitHub archive with the Marketplace reader from HA Core."""

import io
import json
import zipfile
from pathlib import Path

from homeassistant.components.brands import _read_brand_file
from homeassistant.components.marketplace.repositories.base import (
    RepositoryArchive,
    RepositoryManifest,
)
from homeassistant.components.marketplace.repositories.integration import (
    _check_loadable_manifest,
    _validated_domain,
)
from homeassistant.components.marketplace.utils.filters import get_first_directory_in_directory
from PIL import Image

from custom_components.matter_keeper import ICON_URL, PANEL_URL

ROOT = Path(__file__).parents[1]


def test_marketplace_install(tmp_path):
    component = "custom_components/matter_keeper"
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        for path in [ROOT / "hacs.json", ROOT / "README.md", *(ROOT / component).rglob("*")]:
            if path.is_file() and "__pycache__" not in path.parts:
                archive.write(path, "example-release/" + str(path.relative_to(ROOT)))
    release = RepositoryArchive(buf.getvalue())
    metadata = RepositoryManifest.from_dict(json.loads(release.read("hacs.json")))
    assert metadata.name == "Matter Keeper" and not metadata.content_in_root
    assert metadata.homeassistant == "2026.12.3"
    domain = get_first_directory_in_directory(release.tree, "custom_components")
    assert _validated_domain(domain) == "matter_keeper"
    folder = tmp_path / domain
    release.extract_directory(component, str(folder))
    _check_loadable_manifest(folder, domain)
    manifest = json.loads((folder / "manifest.json").read_text())
    assert manifest["issue_tracker"] == manifest["documentation"] + "/issues"
    assert PANEL_URL == f"/matter_keeper_static/panel.js?v={manifest['version']}"
    assert ICON_URL == f"/matter_keeper_static/icon.js?v={manifest['version']}"
    assert f"scanner.js?v={manifest['version']}" in (folder / "panel.js").read_text()
    for name in (
        "review.py",
        "references.py",
        "icon.js",
        "panel.js",
        "scanner.js",
        "qr.js",
        "reader.js",
        "reader.wasm",
        "translations/en.json",
    ):
        assert (folder / name).stat().st_size
    for filename, size in (("icon.png", 256), ("icon@2x.png", 512)):
        with Image.open(folder / "brand" / filename) as icon:
            assert icon.size == (size, size)
            icon.verify()
    for name in ("logo.png", "dark_logo.png", "logo@2x.png", "dark_logo@2x.png"):
        assert _read_brand_file(folder / "brand", name) == (folder / "brand/icon.png").read_bytes()
    assert not (folder / "README.md").exists()
    assert not (folder / "hacs.json").exists()


def test_published_guides(tmp_path):
    """Check links in the repository and load the example with the real plan parser."""
    import re

    from custom_components.matter_keeper.vault import Vault

    for page in [
        ROOT / "README.md",
        ROOT / "CONTRIBUTING.md",
        ROOT / "SECURITY.md",
        ROOT / "THIRD_PARTY.md",
        *(ROOT / "docs").glob("*.md"),
    ]:
        for link in re.findall(r"\]\(([^ )]+)\)", page.read_text()):
            repo = "dvsklj/home-assistant-matter-keeper"
            link = link.removeprefix(f"https://github.com/{repo}/blob/main/")
            link = link.removeprefix(f"https://raw.githubusercontent.com/{repo}/main/")
            if not link.startswith("https://"):
                assert (page.parent / link).is_file(), (page, link)
    example = (ROOT / "docs" / "positions.md").read_text().split("```json")[1].split("```")[0]
    (tmp_path / "positions.json").write_text(example)
    assert len(Vault(tmp_path).positions()) == 2


def test_ui_setup_schema():
    from custom_components.matter_keeper import CONFIG_SCHEMA

    assert CONFIG_SCHEMA({}) == {}
