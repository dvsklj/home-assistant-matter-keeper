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
const slots=["Window","Desk"].map(name=>({name,slot:"light.studio_"+name.toLowerCase(),area:"studio",row:"North wall"}));
const saved=[
  {name:"Reading lamp",area:"study",node:8,state:"Online"},
  {name:"Downlight",area:"studio",node:12,state:"Online",ready_to_place:true,positions:slots.map(p=>p.slot)},
  {name:"Pendant",area:"studio",node:18,state:"Watching for reset"}
].map(item=>({...item,id:String(item.node),recovery:true,enabled:true,previous:[]}));
if (location.pathname === "/review") {
  Object.assign(saved[0], {previous:[5], can_check_links:true, metadata_pending:true,
    pairing_ids:{current:"light.lamp_2",previous:"light.reading"}, review:{
    token:"a".repeat(32), changes:[
      {label:"Light ID",pairing:"previous",before:"light.reading",after:"light.reading_previous_5"},
      {label:"Light ID",pairing:"current",before:"light.lamp_2",after:"light.reading"},
      {label:"Power-on behavior ID",pairing:"previous",before:"select.reading",after:"select.reading_previous_5"},
      {label:"Power-on behavior ID",pairing:"current",before:"select.lamp_2",after:"select.reading"},
      {label:"Device name",before:"Lamp",after:"Reading lamp"},
      {label:"Area",before:"",after:"Study"}
    ]
  }});
  Object.assign(saved[2], {state:"Online", metadata_pending:true, review:{
    token:"b".repeat(32), changes:[
      {label:"Device name",before:"Ceiling light",after:"Pendant"},
      {label:"Area",before:"",after:"Studio"}
    ]
  }});
}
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
document.querySelector("matter-keeper-panel").hass={callApi:async (method,path,body)=>{
  if (method === "GET") return structuredClone(data);
  if (body.action === "approve") {
    const restored=[];
    for (const row of saved) {
      if (!row.review || !body.tokens.includes(row.review.token)) continue;
      if (row.can_check_links) {
        row.pairing_ids = {current:"light.reading",previous:"light.reading_previous_5"};
        restored.push({id:row.id,node:row.node,previous:row.previous.at(-1),
          name:row.name,entity_id:"light.reading",can_check_links:true});
      }
      row.review=null;
      row.metadata_pending=false;
    }
    return {applied:body.tokens.length,restored};
  }
  if (body.action === "references" && body.id === "8") {
    return {node:8,previous:[5],unavailable:[],truncated:false,incomplete:false,references:[
      {entity_id:"automation.sunset",source:"device",target:"Node 5",node:5},
      {entity_id:"group.study_lights",source:"entity",target:"light.reading_previous_5",node:5}
    ]};
  }
  throw Error("Unexpected preview request");
}};
</script>"""


def render_panel(browser, width=920, dark=False, *, height=920, scale=1, queue=False, review=False):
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
        if url.path in ("/", "/queue", "/review"):
            return route.fulfill(body=EXAMPLE, content_type="text/html")
        if url.path in ("/panel.js", "/scanner.js", "/qr.js"):
            return route.fulfill(path=ASSETS / url.path[1:], content_type="text/javascript")
        return route.abort()

    page.route("**/*", intercept)
    path = "queue" if queue else "review" if review else ""
    page.goto(f"https://example.test/{path}")
    if dark:
        page.add_style_tag(
            content="body{--primary-background-color:#141c20;--card-background-color:#202a30;--primary-text-color:#f0f3f5}"
        )
    page.get_by_text("Reading lamp").wait_for()
    return page


def screenshots(browser):
    """Render the real UI with fixed times and fictional devices at double resolution."""
    panel = render_panel(browser, height=850, scale=2, review=True)
    review = render_panel(browser, 768, height=900, scale=2, review=True)
    review.get_by_role("button", name="Review & restore").click()
    dialog = review.get_by_role("dialog", name="Review & restore")
    dialog.get_by_role("checkbox", name="Select all").check()
    dialog.get_by_role("button", name="Apply to 2 devices").wait_for()
    scanner = render_panel(browser, 390, height=844, scale=2)
    scanner.get_by_role("button", name="Scan codes").click()
    scanner.get_by_role("dialog").wait_for()
    queue = render_panel(browser, 390, dark=True, height=844, scale=2, queue=True)

    def capture(name, page):
        page.mouse.move(0, 0)
        page.evaluate("document.fonts.ready")
        page.screenshot(path=DOCS / f"{name}.png", animations="disabled")

    capture("review", review)
    dialog.get_by_role("button", name="Apply to 2 devices").click()
    dialog.get_by_role("button", name="Check references").click()
    review.get_by_text("group.study_lights", exact=True).wait_for()
    capture("references", review)
    review.get_by_role("button", name="Done").click()
    review.locator("summary").filter(has_text="Reading lamp").click()
    review.get_by_text("light.reading_previous_5", exact=True).wait_for()
    review.mouse.move(0, 0)
    review.locator("details[open]").screenshot(path=DOCS / "pairings.png", animations="disabled")
    review.close()
    for name, page in (
        ("panel", panel),
        ("scan", scanner),
        ("queue", queue),
    ):
        capture(name, page)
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
