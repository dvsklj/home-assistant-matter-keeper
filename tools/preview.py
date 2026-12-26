"""Generate the Marketplace icons and documentation preview from local, fictitious data."""

import argparse
import os
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).parents[1]
ASSETS = ROOT / "custom_components" / "matter_keeper"
DOCS = ROOT / "docs"


def render_icons(browser):
    mark = (DOCS / "mark.svg").read_text()
    for size, name in [(256, "icon.png"), (512, "icon@2x.png")]:
        page = browser.new_page(viewport={"width": size, "height": size})
        page.set_content(
            "<style>body{margin:0}svg{display:block;width:100%;height:100%}</style>" + mark
        )
        page.screenshot(path=ASSETS / "brand" / name, omit_background=True)
        page.close()


EXAMPLE = """<!doctype html>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>body{margin:0}matter-keeper-panel{height:100vh}</style>
<matter-keeper-panel></matter-keeper-panel>
<script type="module">
import "/panel.js";
const slots=["Window","Desk"].map((name,i)=>({name,slot:"light.demo_"+i,area:"studio",row:"North wall"}));
const saved=[
  {name:"Reading lamp",area:"study",node:8,state:"Online"},
  {name:"Downlight",area:"studio",node:12,state:"Online",ready_to_place:true,positions:slots.map(p=>p.slot)},
  {name:"Pendant",area:"studio",node:18,state:"Watching for reset"}
].map(item=>({...item,id:String(item.node),recovery:true,enabled:true,previous:[]}));
if (location.pathname === "/queue") {
  slots.length = 0;
  Object.assign(saved[1], {name:"Desk light", state:"Pairing", tries:1, updated:1767259776,
    start_rssi:-67, ready_to_place:false, positions:[]});
  Object.assign(saved[2], {name:"Ceiling light", state:"Ready", queue:1, rssi:-72});
  saved.push({id:"23", name:"Wall light", area:"study", node:23, state:"Online",
    recovery:true,enabled:true,previous:[15]});
  saved.push({id:"27", name:"Porch lamp", area:"entry", node:27, state:"Watching for reset",
    recovery:true,enabled:true,previous:[]});
}
const data={areas:{studio:"Studio",study:"Study",entry:"Entrance"},positions:slots,signals:slots.length ? 0 : 2,now:1767259800,
  saved,available:[],bluetooth:true,wifi:true,thread:false,last:1767259800};
document.querySelector("matter-keeper-panel").hass={callApi:async ()=>structuredClone(data)};
</script>"""


def render_panel(browser, width=920, dark=False, *, height=920, scale=1, queue=False):
    """Use a local fixture, without opening a Home Assistant session."""
    page = browser.new_page(
        viewport={"width": width, "height": height},
        locale="en-GB",
        timezone_id="UTC",
        device_scale_factor=scale,
        reduced_motion="reduce",
        color_scheme="dark" if dark else "light",
    )

    def intercept(route):
        url = urlparse(route.request.url)
        if url.netloc != "example.test":
            return route.abort()
        if url.path in ("/", "/queue"):
            return route.fulfill(body=EXAMPLE, content_type="text/html")
        if url.path in ("/panel.js", "/scanner.js", "/qr.js"):
            return route.fulfill(path=ASSETS / url.path[1:], content_type="text/javascript")
        return route.abort()

    page.route("**/*", intercept)
    page.goto("https://example.test/queue" if queue else "https://example.test/")
    if dark:
        page.add_style_tag(
            content="body{--primary-background-color:#141c20;--card-background-color:#202a30;--primary-text-color:#f0f3f5}"
        )
    page.get_by_text("Reading lamp").wait_for()
    return page


def screenshots(browser):
    """Render the real UI with fixed times and fictional devices at double resolution."""
    panel = render_panel(browser, height=754, scale=2)
    scanner = render_panel(browser, 390, height=844, scale=2)
    scanner.get_by_role("button", name="Scan codes").click()
    scanner.get_by_role("dialog").wait_for()
    queue = render_panel(browser, 390, dark=True, height=844, scale=2, queue=True)
    for name, page in (("panel", panel), ("scan", scanner), ("queue", queue)):
        page.mouse.move(0, 0)
        page.evaluate("document.fonts.ready")
        page.screenshot(path=DOCS / f"{name}.png", animations="disabled")
        page.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--icons", action="store_true", help="Also regenerate Marketplace icons")
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROME_PATH"))
        if args.icons:
            render_icons(browser)
        screenshots(browser)
        browser.close()
