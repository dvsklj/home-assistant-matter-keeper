"""Generate the Marketplace icons and documentation preview from local, fictitious data."""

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
const data={areas:{studio:"Studio",study:"Study"},positions:slots,signals:1,
  saved,available:[],bluetooth:true,wifi:true,thread:false,last:1767259800};
document.querySelector("matter-keeper-panel").hass={callApi:async ()=>structuredClone(data)};
</script>"""


def render_panel(browser, width=920, dark=False):
    """Use a local fixture, without opening a Home Assistant session."""
    page = browser.new_page(
        viewport={"width": width, "height": 920}, locale="en-GB", timezone_id="UTC"
    )

    def intercept(route):
        url = urlparse(route.request.url)
        if url.netloc != "example.test":
            return route.abort()
        if url.path == "/":
            return route.fulfill(body=EXAMPLE, content_type="text/html")
        if url.path in ("/panel.js", "/scanner.js", "/qr.js"):
            return route.fulfill(path=ASSETS / url.path[1:], content_type="text/javascript")
        return route.abort()

    page.route("**/*", intercept)
    page.goto("https://example.test/")
    if dark:
        page.add_style_tag(
            content="body{--primary-background-color:#141c20;--card-background-color:#202a30;--primary-text-color:#f0f3f5}"
        )
    page.get_by_text("Reading lamp").wait_for()
    return page


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROME_PATH"))
        render_icons(browser)
        preview = render_panel(browser)
        preview.screenshot(path=DOCS / "panel.png")
        browser.close()
