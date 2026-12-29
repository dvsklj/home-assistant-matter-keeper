"""Run with Chrome or Chromium installed. All requests stay on the test fixture."""

import os
from pathlib import Path
from urllib.parse import urlparse

import pytest
import segno
from PIL import Image
from playwright.sync_api import expect, sync_playwright

ASSETS = Path(__file__).parents[1] / "custom_components" / "matter_keeper"
VECTOR = "MT:Y.K9042C00KA0648G00"
PAGE = """<!doctype html><meta name="viewport" content="width=device-width">
<matter-keeper-panel></matter-keeper-panel>
<script type="module">
import "/panel.js";
const state={positions:[{slot:"light.spot_a",name:"Spot A",area:"k",row:"Front"}],paused:false,areas:{k:"Kitchen"},saved:[],last:1,signals:0,wifi:true,thread:false,
  bluetooth:true,available:[{node:44,name:"Lamp <strong>Test</strong>",area:"k",online:true}]};
document.querySelector("matter-keeper-panel").hass={callApi: async (method,path,data)=>{
  if(path!=="matter_keeper")throw Error();
  if(method==="POST"){
    if(data.action==="add"){
      window.slot=data.slot;window.sent=data.qr;window.auto=data.auto;
      state.saved.push({id:"one",node:data.node,name:data.name,area:data.area,
        state:"Online",previous:[],recovery:data.recovery,enabled:true});
      state.available=[];
    } else state.paused=data.value;
  }
  return state;
}};
</script>"""


def test_keeper_check_before_panel_load():
    """The icon module is independent of the admin panel and other icon packs."""
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROME_PATH"))
        page = browser.new_page()
        requests = []
        page.on("request", lambda request: requests.append(request.url))
        page.route("**/*", lambda route: route.abort())
        page.evaluate("window.customIcons = {other: {}}")
        page.add_script_tag(path=ASSETS / "icon.js", type="module")
        page.wait_for_function("window.customIcons['matter-keeper']")
        assert page.evaluate("Object.keys(window.customIcons)") == ["other", "matter-keeper"]
        assert page.evaluate("""async () => {
            const icons = window.customIcons["matter-keeper"];
            const { path } = await icons.getIcon("keeper-check");
            const shape = new Path2D(path);
            const ctx = document.createElement("canvas").getContext("2d");
            const filled = (x, y) => ctx.isPointInPath(shape, x, y);
            return (await icons.getIconList())[0].name === "keeper-check"
              && !(await icons.getIcon("unknown")).path
              && !customElements.get("matter-keeper-panel")
              && filled(3, 6) && filled(15, 6) && filled(3, 18)
              && !filled(6, 6) && !filled(18, 6) && !filled(6, 18)
              && filled(14, 18) && filled(17, 20.5) && filled(21.5, 14.5);
        }""")
        assert not requests
        browser.close()


@pytest.mark.parametrize("width", [375, 1180])
def test_local_decoder_and_panel(tmp_path, width):
    image = tmp_path / "example.png"
    segno.make(VECTOR, micro=False).save(str(image), scale=8)
    seen = []

    def intercept(route):
        path = route.request.url
        seen.append(path)
        if path == "https://example.test/":
            route.fulfill(body=PAGE, content_type="text/html")
        elif (
            urlparse(path).path
            in ("/qr.js", "/panel.js", "/scanner.js", "/reader.js", "/reader.wasm")
            and urlparse(path).netloc == "example.test"
        ):
            route.fulfill(
                path=ASSETS / urlparse(path).path[1:],
                content_type="application/wasm" if path.endswith(".wasm") else "text/javascript",
            )
        else:
            route.abort()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROME_PATH"))
        page = browser.new_page(viewport={"width": width, "height": 812})
        page.route("**/*", intercept)
        page.goto("https://example.test/")
        expect(page.get_by_text("Lamp <strong>Test</strong>")).to_be_visible()
        assert page.locator("strong").count() == 0
        planned = width == 375
        page.get_by_text("Scan QR" if planned else "Save QR", exact=True).click()
        if planned:
            expect(page.locator("dialog h2")).to_have_text("Save QR for Spot A")
            expect(page.get_by_label("Device name")).to_be_hidden()
        dialog = page.locator("dialog")
        assert dialog.evaluate("e=>e.scrollWidth<=e.clientWidth+1")
        page.locator("input[type=file]:not([capture])").set_input_files(image)
        expect(page.get_by_text("Matter QR recognized.", exact=False)).to_be_visible()
        page.get_by_text("Save and pair" if planned else "Save code", exact=True).click()
        if planned:
            assert page.evaluate("window.slot") == "light.spot_a"
        expect(page.get_by_text("Recovery on", exact=False)).to_be_visible()
        assert page.evaluate("window.sent") == VECTOR
        assert (
            page.locator("input").count() == 0 and VECTOR not in page.locator("main").inner_text()
        )
        assert page.locator("main").evaluate("e=>e.scrollWidth<=e.clientWidth+1")
        page.get_by_text("Pause", exact=True).click()
        expect(page.get_by_text("Resume", exact=True)).to_be_visible()
        assert all(url.startswith("https://example.test/") for url in seen)
        browser.close()


@pytest.mark.parametrize("width", [375, 1080])
def test_automatic_updates_keep_details_focus_and_forms(width):
    from tools.preview import render_panel

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROME_PATH"))
        page = render_panel(browser, width)
        page.clock.install()
        page.locator("summary").last.click()
        page.locator("summary").last.focus()
        page.evaluate("""() => {
          window.keeper = document.querySelector("matter-keeper-panel");
          window.live = structuredClone(keeper.data);
          window.reads = 0;
          window.hiddenTest = false;
          Object.defineProperty(document, 'hidden', {get: () => hiddenTest});
          keeper.hass = {callApi: async () => {
            ++reads;
            if (window.fail) throw new Error();
            return structuredClone(live);
          }};
          Object.assign(live.saved[2], {state:"Conflicting signal", conflict:"multiple"});
          window.dispatchEvent(new Event('online'));
        }""")
        expect(page.get_by_text("Several Bluetooth addresses", exact=False)).to_be_visible()
        page.evaluate("""() => {
          Object.assign(live.saved[2], {state:"Pairing", tries:1, updated:100});
          Object.assign(live.saved[1], {state:"Ready", queue:1, rssi:-84});
          live.now=105;
        }""")
        page.clock.run_for(2100)
        expect(page.locator(".status").last).to_have_text("Pairing · 5 s")
        expect(page.get_by_text("Queued · #1")).to_be_visible()
        expect(page.locator("summary").last).to_be_focused()
        expect(page.get_by_text("Attempt 1 of 3.", exact=False)).to_be_visible()
        assert page.locator("main").evaluate("e => e.scrollWidth <= e.clientWidth")
        page.evaluate("window.fail = true")
        page.clock.run_for(2100)
        expect(page.locator(".stale")).to_be_visible()
        expect(page.locator("details[open]")).to_have_count(1)
        page.evaluate("""() => {
          window.fail=false;
          window.hiddenTest=true;
          document.dispatchEvent(new Event('visibilitychange'));
          live.saved[2].state="Online";
        }""")
        before = page.evaluate("reads")
        page.clock.run_for(20000)
        assert page.evaluate("reads") == before
        page.evaluate("hiddenTest=false; document.dispatchEvent(new Event('visibilitychange'))")
        expect(page.locator(".status").last).to_have_text("Online")
        expect(page.locator(".stale")).to_have_count(0)
        page.get_by_role("button", name="Add device").click()
        name = page.get_by_label("Device name")
        name.fill("Keep my input")
        before = page.evaluate("reads")
        page.clock.run_for(20000)
        expect(name).to_have_value("Keep my input")
        assert page.evaluate("reads") == before
        page.keyboard.press("Escape")
        expect(page.locator("dialog")).to_be_hidden()
        page.evaluate("keeper.remove(); window.dispatchEvent(new Event('online'))")
        before = page.evaluate("reads")
        page.clock.run_for(20000)
        assert page.evaluate("reads") == before
        browser.close()


def test_small_qr_in_large_photo_without_native_detector(tmp_path):
    label = tmp_path / "label.png"
    photo = tmp_path / "photo.png"
    segno.make(VECTOR, micro=False).save(str(label), scale=8)
    with Image.open(label) as source:
        code = source.convert("RGB").resize((120, 120), Image.Resampling.NEAREST)
    canvas = Image.new("RGB", (6000, 4500), "#d8d8d8")
    canvas.paste(code, (4550, 3250))
    canvas.save(photo)

    def intercept(route):
        path = route.request.url
        if path == "https://example.test/":
            route.fulfill(body=PAGE, content_type="text/html")
        elif (
            urlparse(path).path
            in ("/qr.js", "/panel.js", "/scanner.js", "/reader.js", "/reader.wasm")
            and urlparse(path).netloc == "example.test"
        ):
            route.fulfill(
                path=ASSETS / urlparse(path).path[1:],
                content_type="application/wasm" if path.endswith(".wasm") else "text/javascript",
            )
        else:
            route.abort()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROME_PATH"))
        page = browser.new_page()
        page.add_init_script("window.BarcodeDetector = undefined")
        page.route("**/*", intercept)
        page.goto("https://example.test/")
        page.get_by_text("Save QR", exact=True).click()
        page.locator("input[type=file]:not([capture])").set_input_files(photo)
        expect(page.get_by_text("Matter QR recognized.", exact=False)).to_be_visible(timeout=30000)
        page.get_by_text("Save code", exact=True).click()
        assert page.evaluate("window.sent") == VECTOR
        browser.close()


def test_mixed_labels_local_reader_and_batch_queue(tmp_path):
    """Use the real wasm decoder with no native detector and select the right label."""
    from PIL import ImageFilter

    sheet = Image.new("RGB", (1350, 740), "#afadab")
    for x, code in [(110, VECTOR), (900, "MT:OTHER-LABEL-1234567")]:
        label = tmp_path / f"qr{x}.png"
        segno.make(code, micro=False).save(str(label), scale=9, dark="#4a4848", light="#dddddd")
        with Image.open(label) as im:
            tile = (
                im.convert("RGB")
                .rotate(11, expand=True, fillcolor="#afadab")
                .filter(ImageFilter.GaussianBlur(1.3))
            )
            sheet.paste(tile, (x, 190))
    path = tmp_path / "difficult.jpg"
    sheet.save(path, quality=65)
    seen = []

    def intercept(route):
        url = urlparse(route.request.url)
        seen.append((url.netloc, url.path))
        if url.path == "/":
            route.fulfill(body=PAGE, content_type="text/html")
        elif url.path in ("/qr.js", "/panel.js", "/scanner.js", "/reader.js", "/reader.wasm"):
            route.fulfill(
                path=ASSETS / url.path[1:],
                content_type="application/wasm"
                if url.path.endswith(".wasm")
                else "text/javascript",
            )
        else:
            route.abort()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROME_PATH"))
        page = browser.new_page(viewport={"width": 375, "height": 812})
        page.add_init_script("window.BarcodeDetector = undefined")
        page.route("**/*", intercept)
        page.goto("https://example.test/")
        page.get_by_role("button", name="Scan codes").click()
        page.locator("input[type=file]:not([capture])").set_input_files(path)
        expect(page.get_by_text("Several Matter labels", exact=False)).to_be_visible(timeout=12000)
        assert not page.evaluate("window.sent")
        preview = page.locator("canvas")
        box = preview.bounding_box()
        preview.click(position={"x": box["width"] * 0.19, "y": box["height"] * 0.48})
        expect(page.get_by_text("Matter QR recognized.", exact=False)).to_be_visible()
        page.get_by_text("Save & scan next").click()
        expect(page.get_by_text("Saved 1 this session.", exact=False)).to_be_visible()
        expect(page.get_by_role("button", name="Save & scan next")).to_be_disabled()
        assert page.evaluate("window.sent") == VECTOR and page.evaluate("window.auto")
        assert page.locator("input[type=password]").input_value() == ""
        assert ("example.test", "/reader.wasm") in seen
        assert all(host == "example.test" for host, _ in seen)
        page.get_by_text("Done", exact=True).click()
        expect(page.locator("dialog")).not_to_be_visible()
        browser.close()


def test_live_frame_and_camera_cleanup(tmp_path):
    import base64

    label = tmp_path / "camera.png"
    segno.make(VECTOR, micro=False).save(str(label), scale=10)
    fake = "data:image/png;base64," + base64.b64encode(label.read_bytes()).decode()

    def intercept(route):
        path = urlparse(route.request.url).path
        if path == "/":
            route.fulfill(body=PAGE, content_type="text/html")
        elif path in ("/qr.js", "/panel.js", "/scanner.js", "/reader.js", "/reader.wasm"):
            route.fulfill(
                path=ASSETS / path[1:],
                content_type="application/wasm" if path.endswith(".wasm") else "text/javascript",
            )
        else:
            route.abort()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROME_PATH"))
        page = browser.new_page()
        page.route("**/*", intercept)
        page.goto("https://example.test/")
        page.evaluate(
            """async src=>{
            const canvas=document.createElement("canvas");
            canvas.width=canvas.height=600;
            const ctx=canvas.getContext("2d");
            const label=new Image();label.src=src;await label.decode();
            ctx.fillStyle="white";ctx.fillRect(0,0,600,600);
            ctx.drawImage(label,130,130);
            const getUserMedia=async ()=>{
              window.synthetic=canvas.captureStream(10);
              const draw=setInterval(()=>{
                if (!window.synthetic.active) clearInterval(draw);
                else ctx.drawImage(label,130,130);
              },80);
              return window.synthetic;
            };
            // Keep the mock stable even when WebKit recreates a native MediaDevices wrapper.
            Object.defineProperty(navigator, "mediaDevices", {value: {getUserMedia}});
        }""",
            fake,
        )
        page.get_by_role("button", name="Scan codes").click()
        page.get_by_role("button", name="Scan live").click()
        expect(page.get_by_text("Matter QR recognized.", exact=False)).to_be_visible(timeout=7000)
        assert page.evaluate("window.synthetic.getTracks()[0].readyState") == "ended"
        assert not page.evaluate("window.sent")
        page.get_by_text("Done", exact=True).click()
        expect(page.locator("input[type=password]")).to_have_count(0)
        browser.close()


@pytest.mark.parametrize("count", [2, 8])
def test_guided_positions_sequence(count):
    fixture = """<!doctype html><meta name="viewport" content="width=device-width">
    <matter-keeper-panel></matter-keeper-panel>
    <script type="module">
    import "/panel.js";
    const slots=Array.from("ABCDEFGH").slice(0,COUNT);
    const positions=slots.map((name,i)=>({name:"Spot "+name,row:i<4?"Front":"Back",slot:name,area:"k"}));
    const saved=slots.map((_,i)=>({id:String(i+1),node:i+1,name:"Device "+(i+1),state:"Online",previous:[],ready_to_place:true,positions:slots}));
    const data={areas:{k:"Room"},positions,saved,available:[],signals:0};
    window.activity=[];
    document.querySelector("matter-keeper-panel").hass={callApi:async (method,url,b)=>{
      if(method==="GET")return structuredClone(data);
      window.activity.push([b.action,b.id,b.slot]);
      if(b.action==="blink")return {ticket:b.id};
      if(b.ticket!==b.id)throw Error();
      const p=positions.splice(positions.findIndex(p=>p.slot===b.slot),1)[0];
      Object.assign(saved.find(s=>s.id===b.id),{name:p.name,ready_to_place:false});
      return {saved:true};
    }};
    </script>"""
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROME_PATH"))
        page = browser.new_page(viewport={"width": 375, "height": 812})

        def intercept(route):
            path = urlparse(route.request.url).path
            if path == "/":
                route.fulfill(body=fixture.replace("COUNT", str(count)), content_type="text/html")
            elif path in ("/panel.js", "/scanner.js", "/qr.js"):
                route.fulfill(path=ASSETS / path[1:], content_type="text/javascript")
            else:
                route.abort()

        page.route("**/*", intercept)
        page.goto("https://example.test/")
        expect(page.get_by_text("Scan QR", exact=True)).to_have_count(count)
        page.get_by_role("button", name="Blink & assign").click()
        dialog = page.locator("dialog")
        if count == 8:
            expected = []
            for node, slot in enumerate("HACBFGDE", start=1):
                expect(dialog.locator(".places button")).to_have_count(9 - node)
                dialog.get_by_text("Spot " + slot, exact=True).click()
                expected.extend([["blink", str(node), None], ["assign", str(node), slot]])
            expect(dialog.get_by_text("All positions filled.")).to_be_visible()
            assert page.evaluate("window.activity") == expected
            browser.close()
            return
        dialog.get_by_text("Blink again", exact=True).click()
        dialog.get_by_text("Skip", exact=True).click()
        dialog.get_by_text("Spot B", exact=True).click()
        expect(dialog.get_by_text("1 position assigned")).to_be_visible()
        dialog.get_by_text("Check again").click()
        expect(dialog.get_by_text("Spot B", exact=True)).to_have_count(0)
        dialog.get_by_text("Spot A", exact=True).click()
        expect(dialog.get_by_text("All positions filled.")).to_be_visible()
        dialog.get_by_text("Done").click()
        expect(page.get_by_text("Scan QR", exact=True)).to_have_count(0)
        assert page.evaluate("window.activity") == [
            ["blink", "1", None],
            ["blink", "1", None],
            ["blink", "2", None],
            ["assign", "2", "B"],
            ["blink", "1", None],
            ["assign", "1", "A"],
        ]
        browser.close()


@pytest.mark.parametrize("width,dark", [(320, True), (768, False), (1180, True)])
def test_responsive_help_and_management(width, dark):
    from tools.preview import render_panel

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROME_PATH"))
        page = render_panel(browser, width, dark)
        assert page.locator("main").evaluate("e => e.scrollWidth <= e.clientWidth")
        page.get_by_role("button", name="Help").click()
        dialog = page.get_by_role("dialog", name="Using Matter Keeper")
        expect(dialog.get_by_role("heading", name="After a reset")).to_be_visible()
        expect(dialog.get_by_role("heading", name="Matter nodes and entity IDs")).to_be_visible()
        assert dialog.evaluate("e => e.scrollWidth <= e.clientWidth")
        page.keyboard.press("Escape")
        expect(dialog).to_have_count(0)
        page.locator("summary").last.click()
        expect(page.get_by_text("The original node is offline.", exact=False)).to_be_visible()
        assert page.locator("main").evaluate("e=> e.scrollWidth <= e.clientWidth")
        page.get_by_role("button", name="Scan codes").click()
        dialog = page.get_by_role("dialog", name="Scan codes")
        assert dialog.evaluate("e => e.scrollWidth <= e.clientWidth")
        page.keyboard.press("Escape")
        expect(dialog).to_have_count(0)
        browser.close()


@pytest.mark.parametrize("width", [320, 390, 768, 1024])
def test_device_disclosure_and_navigation(width):
    from tools.preview import render_panel

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROME_PATH"))
        page = render_panel(browser, width, dark=width == 768)
        expect(page.get_by_role("button", name="Toggle sidebar")).to_have_count(0)
        expect(page.locator("header button")).to_have_count(4)
        expect(page.get_by_role("button", name="Scan QR for Window, North wall")).to_be_visible()
        expect(page.get_by_text("1 light ready to place")).to_be_visible()
        expect(page.get_by_text("Ready to place", exact=True)).to_be_visible()
        summary = page.locator("summary").first
        status = summary.locator(".status")
        initial = status.bounding_box()
        summary.get_by_text("Reading lamp").click()
        expect(page.get_by_role("button", name="Pause device")).to_be_visible()
        expect(page.get_by_role("button", name="Forget code")).to_be_visible()
        assert status.bounding_box() == initial
        summary.press("Space")
        expect(page.locator("details[open]")).to_have_count(0)
        summary.press("Enter")
        expect(page.locator("details[open]")).to_have_count(1)
        assert page.locator("main").evaluate("e => e.scrollWidth <= e.clientWidth")
        assert page.locator("summary, main button:visible").evaluate_all(
            "nodes => nodes.every(n => n.offsetHeight >= 44 && n.offsetWidth >= 44)"
        )
        browser.close()


def test_long_names_empty_state_and_pairing_controls():
    from tools.preview import render_panel

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROME_PATH"))
        page = render_panel(browser, 375, queue=True)
        expect(page.get_by_role("button", name="Pause", exact=True)).to_be_disabled()
        expect(page.get_by_text("24 s elapsed")).to_be_visible()
        expect(page.get_by_text("Up next · Ceiling light")).to_be_visible()
        page.locator("summary").first.click()
        expect(page.get_by_role("button", name="Forget code")).to_be_disabled()
        page.evaluate("""async () => {
          const panel = document.querySelector("matter-keeper-panel");
          const data = structuredClone(panel.data);
          data.saved[0].name = 'A'.repeat(100);
          data.areas.study = 'B'.repeat(100);
          data.saved[1].name = 'C'.repeat(100);
          data.available = [{node:99, name:'Other light', online:true}];
          panel.hass = {callApi: async () => structuredClone(data)};
          await panel.load();
        }""")
        expect(page.get_by_role("button", name="Save QR for Other light, node 99")).to_be_disabled()
        expect(page.locator("details[open]")).to_have_count(1)
        for width in (320, 366, 390, 541, 620, 720, 980):
            page.set_viewport_size({"width": width, "height": 920})
            assert page.locator("main").evaluate("e => e.scrollWidth <= e.clientWidth")
        page.evaluate("""async () => {
          const panel = document.querySelector("matter-keeper-panel");
          const data = {...panel.data, saved:[], available:[],signals:0};
          panel.hass = {callApi: async () => structuredClone(data)};
          await panel.load();
        }""")
        expect(page.get_by_text("Start with an original Matter label")).to_be_visible()
        expect(page.locator("main .list")).to_have_count(0)
        expect(page.get_by_role("button", name="Pause", exact=True)).to_be_enabled()
        browser.close()


def review_panel(browser, width=390, dark=False):
    """Drive the local preview with a changing registry and record every POST."""
    from tools.preview import render_panel

    page = render_panel(browser, width, dark, review=True)
    page.evaluate("""() => {
      window.panel = document.querySelector("matter-keeper-panel");
      window.state = structuredClone(panel.data);
      window.posts = [];
      window.reads = 0;
      panel.hass = {callApi: async (method, path, body) => {
        if (path !== "matter_keeper") throw Error();
        if (method === "GET") {
          reads++;
          return structuredClone(state);
        }
        posts.push(body);
        if (body.action === "blink") return {ticket:"fixture"};
        if (window.delay) await new Promise(resolve => { window.complete = resolve; });
        if (window.reject) throw {body: {error: window.reject}};
        if (body.action === "references") return structuredClone(window.links);
        for (const row of state.saved) {
          if (row.review && body.tokens.includes(row.review.token)) {
            row.review = null;
            row.metadata_pending = false;
          }
        }
        return {applied: body.tokens.length, restored: window.restored};
      }};
    }""")
    return page


@pytest.mark.parametrize("width", [320, 768])
def test_pairing_history_separates_matter_nodes_from_live_light_ids(width):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROME_PATH"))
        page = review_panel(browser, width, dark=width == 320)
        page.locator("summary").first.click()
        row = page.locator("details[open]")
        expect(row.locator("dt")).to_have_text(["Current · Node 8", "Previous · Node 5"])
        expect(row.locator("dd")).to_have_text(["light.lamp_2", "light.reading"])
        page.evaluate("""async () => {
          Object.assign(state.saved[0], {
            previous:[2, 4, 5], metadata_pending:false, review:null,
            pairing_ids:{current:"light.reading", previous:"light." + "a".repeat(220)}
          });
          await panel.load();
        }""")
        expect(row.locator("dd")).to_have_text(["light.reading", "light." + "a" * 220])
        expect(row.get_by_text("Earlier pairings · Node 2, Node 4")).to_be_visible()
        assert row.evaluate("e => e.scrollWidth <= e.clientWidth")
        page.evaluate("""async () => {
          Object.assign(state.saved[0], {
            node:28, previous:[16], pairing_ids:null, held:true, tries:1,
            can_check_links:false, state:"Check timeout in Matter"
          });
          await panel.load();
        }""")
        expect(row.locator("summary")).to_contain_text("Last confirmed node 28")
        expect(row.get_by_text("Previously paired as Matter node 16.")).to_be_visible()
        expect(row.get_by_text("Pairing timed out")).to_be_visible()
        expect(row.get_by_text("Retries are paused.", exact=False)).to_be_visible()
        expect(row.locator("dd")).to_have_count(0)
        expect(row.get_by_role("button", name="Allow retry")).to_be_visible()
        assert page.evaluate("posts") == []
        browser.close()


@pytest.mark.parametrize("action", ["Scan codes", "Add device", "Blink & assign"])
def test_pending_save_keeps_dialog_open_for_error(action):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROME_PATH"))
        page = review_panel(browser)
        page.evaluate("window.delay = true; window.reject = 'Unable to save. Try again.'")
        page.get_by_role("button", name=action).click()
        dialog = page.get_by_role("dialog")
        if action == "Blink & assign":
            dialog.locator(".places button").first.click()
            expected = ["blink", "assign"]
        else:
            if action == "Add device":
                dialog.get_by_label("Device name").fill("Desk light")
            dialog.locator("input[type=password]").fill(VECTOR)
            dialog.get_by_role("button", name="Save").click()
            expected = ["add"]
        close = dialog.get_by_role("button", name="Cancel" if action == "Add device" else "Done")
        expect(close).to_be_disabled()
        page.keyboard.press("Escape")
        expect(dialog).to_be_visible()
        page.evaluate("complete()")
        expect(dialog.get_by_role("status")).to_have_text("Unable to save. Try again.")
        expect(close).to_be_enabled()
        assert page.evaluate("posts.map(p => p.action)") == expected
        page.keyboard.press("Escape")
        expect(dialog).to_have_count(0)
        browser.close()


@pytest.mark.parametrize("width", [320, 390, 768, 1180])
def test_review_changes_bulk_selection_and_cancel(width):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROME_PATH"))
        page = review_panel(browser, width, dark=width == 390)
        review = page.get_by_role("button", name="Review & restore")
        expect(page.get_by_text("2 devices need review")).to_be_visible()
        expect(page.get_by_text("Needs review", exact=True)).to_have_count(2)
        assert page.locator("main").evaluate("e => e.scrollWidth <= e.clientWidth")
        review.click()
        dialog = page.get_by_role("dialog", name="Review & restore")
        expect(dialog.get_by_text("Keep current")).to_have_count(0)
        expect(dialog.get_by_role("table")).to_have_count(2)
        expect(dialog.get_by_role("columnheader", name="Setting")).to_have_count(2)
        expect(dialog.get_by_text("Previous node 5", exact=True)).to_have_count(2)
        expect(dialog.get_by_text("Current node 8", exact=True)).to_have_count(2)
        expect(dialog.get_by_text("After approval", exact=True)).to_have_count(2)
        expect(dialog.locator(".outcome")).to_have_text(
            "After approval, node 8 will use light.reading. Node 5 stays in Matter."
        )
        expect(dialog.get_by_text("Device name", exact=True).first).to_be_visible()
        expect(dialog.get_by_text("Area", exact=True).first).to_be_visible()
        expect(dialog.get_by_text("None", exact=True).first).to_be_visible()
        expect(dialog.get_by_text("light.reading_previous_5", exact=True)).to_be_visible()
        expect(dialog.get_by_role("cell", name="light.reading", exact=True)).to_have_count(2)
        assert dialog.locator(".review-list").evaluate("e => e.scrollWidth <= e.clientWidth")
        assert dialog.evaluate("e => e.scrollWidth <= e.clientWidth")
        all_devices = dialog.get_by_role("checkbox", name="Select all")
        first = dialog.get_by_role("checkbox", name="Reading lamp")
        last = dialog.get_by_role("checkbox", name="Pendant")
        apply = dialog.get_by_role("button", name="Apply")
        expect(apply).to_be_disabled()
        first.press("Space")
        expect(apply).to_have_text("Apply to 1 device")
        assert all_devices.evaluate("e => e.indeterminate")
        all_devices.check()
        expect(apply).to_have_text("Apply to 2 devices")
        expect(last).to_be_checked()
        all_devices.uncheck()
        expect(first).not_to_be_checked()
        expect(apply).to_be_disabled()
        last.check()
        dialog.get_by_role("button", name="Cancel").click()
        expect(dialog).to_have_count(0)
        review.click()
        expect(last).not_to_be_checked()
        expect(apply).to_be_disabled()
        assert page.evaluate("posts") == []
        if width == 320:
            last.check()
            expected = ["b" * 32]
        else:
            all_devices.check()
            expected = ["a" * 32, "b" * 32]
        apply.click()
        expect(dialog.get_by_role("status")).to_contain_text("Applied changes")
        assert page.evaluate("posts") == [{"action": "approve", "tokens": expected}]
        dialog.get_by_role("button", name="Done").click()
        expect(page.get_by_text("Needs review", exact=True)).to_have_count(2 - len(expected))
        browser.close()


def test_single_review_keep_and_approve_are_explicit():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROME_PATH"))
        page = review_panel(browser, 375)
        page.locator("summary").first.click()
        page.get_by_role("button", name="Review changes").click()
        dialog = page.get_by_role("dialog", name="Review & restore")
        expect(dialog.get_by_role("table")).to_have_count(1)
        expect(dialog.get_by_role("checkbox")).to_have_count(0)
        page.keyboard.press("Escape")
        expect(dialog).to_have_count(0)
        assert page.evaluate("posts") == []
        page.get_by_role("button", name="Review changes").click()
        dialog.get_by_role("button", name="Keep current").click()
        expect(dialog.get_by_role("status")).to_contain_text("Kept")
        assert page.evaluate("posts") == [{"action": "keep", "tokens": ["a" * 32]}]
        dialog.get_by_role("button", name="Done").click()
        expect(page.get_by_text("1 device needs review")).to_be_visible()
        page.get_by_role("button", name="Review & restore").click()
        expect(dialog.get_by_role("table")).to_have_count(1)
        expect(dialog.get_by_text("Previous node 5")).to_have_count(0)
        expect(dialog.get_by_text("Area", exact=True)).to_be_visible()
        page.evaluate("window.delay = true")
        dialog.get_by_role("button", name="Apply changes").click()
        expect(dialog.get_by_role("button", name="Apply changes")).to_be_disabled()
        expect(dialog.get_by_role("button", name="Keep current")).to_be_disabled()
        page.keyboard.press("Escape")
        expect(dialog).to_be_visible()
        page.evaluate("complete()")
        dialog.get_by_role("button", name="Done").click()
        expect(page.get_by_role("button", name="Review & restore")).to_have_count(0)
        assert page.evaluate("posts[1]") == {"action": "approve", "tokens": ["b" * 32]}
        assert page.evaluate("posts.length") == 2
        browser.close()


def test_review_stale_selection_never_replayed():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROME_PATH"))
        page = review_panel(browser, 320)
        page.evaluate("""async () => {
          state.saved[0].name = 'D'.repeat(100);
          state.saved[0].review.changes[0].after = 'light.' + 'x'.repeat(240);
          state.saved[0].review.changes[2].after = '<img src=x onerror=alert(0)>';
          await panel.load();
        }""")
        open_list = page.get_by_role("button", name="Review & restore")
        open_list.click()
        dialog = page.get_by_role("dialog")
        expect(dialog.get_by_text("<img src=x onerror=alert(0)>")).to_be_visible()
        expect(dialog.locator("img")).to_have_count(0)
        assert dialog.locator(".review-list").evaluate("e => e.scrollWidth <= e.clientWidth")
        dialog.get_by_role("checkbox", name="Select all").check()
        reads = page.evaluate("reads")
        page.evaluate("""async () => {
          window.reject = "The device changed. Review again.";
          state.saved[0].review.token = "c".repeat(32);
          state.saved[0].review.changes[2].after = "Changed name";
          await panel.load();
        }""")
        assert page.evaluate("reads") == reads
        expect(dialog.get_by_text("Changed name")).to_have_count(0)
        dialog.get_by_role("button", name="Apply to 2 devices").click()
        expect(dialog.get_by_role("status")).to_contain_text("Review again")
        expect(dialog.get_by_role("button", name="Apply")).to_have_count(0)
        dialog.get_by_role("button", name="Close & refresh").click()
        page.wait_for_function("previous => reads > previous", arg=reads)
        open_list.click()
        expect(dialog.get_by_text("Changed name")).to_be_visible()
        expect(dialog.get_by_role("button", name="Apply changes")).to_be_disabled()
        expect(dialog.locator("input:checked")).to_have_count(0)
        assert page.evaluate("posts") == [{"action": "approve", "tokens": ["a" * 32, "b" * 32]}]
        browser.close()


def test_review_busy_paused_and_unavailable():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROME_PATH"))
        page = review_panel(browser)
        banner = page.get_by_role("button", name="Review & restore")
        single = page.get_by_role("button", name="Review changes")
        page.locator("summary").first.click()
        page.evaluate("async () => { state.paused = true; await panel.load(); }")
        expect(banner).to_be_disabled()
        expect(single).to_be_disabled()
        page.evaluate("""async () => {
          state.paused = false;
          state.saved[1].state = 'Pairing';
          await panel.load();
        }""")
        expect(single).to_be_disabled()
        expect(banner).to_be_disabled()
        expect(page.get_by_role("button", name="Forget code")).to_be_disabled()
        page.evaluate("""async () => {
          state.saved[1].state = 'Online';
          Object.assign(state.saved[0], {review:null, review_issue:"Check the previous node."});
          Object.assign(state.saved[2], {enabled:false, state:'Paused', review:null});
          await panel.load();
        }""")
        expect(page.get_by_text("Check the previous node.")).to_be_visible()
        expect(single).to_have_count(0)
        expect(banner).to_have_count(0)
        expect(page.get_by_role("button", name="Forget code")).to_be_enabled()
        expect(page.get_by_role("button", name="Pause device")).to_be_enabled()
        assert page.evaluate("posts") == []
        browser.close()


def test_review_eight_devices_partial_failure_and_blink_alternative():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROME_PATH"))
        page = review_panel(browser, 375)
        page.evaluate("""async () => {
          const bulb = state.saved[1];
          state.saved = Array.from({length:8}, (_, i) => ({
            ...bulb, id:String(i), node:20+i, metadata_pending:true,
            review:{token:String(i).repeat(32), changes:[{label:"Area",before:"",after:"Studio"}]}
          }));
          await panel.load();
        }""")
        page.locator("summary").first.click()
        expect(
            page.locator("details[open]").get_by_text("Use Blink & assign instead", exact=False)
        ).to_be_visible()
        expect(page.get_by_role("button", name="Blink & assign")).to_be_enabled()
        page.get_by_role("button", name="Review & restore").click()
        dialog = page.get_by_role("dialog")
        expect(dialog.get_by_role("checkbox", name="Downlight")).to_have_count(8)
        expect(dialog.get_by_role("checkbox", name="Downlight Matter node 27")).not_to_be_checked()
        dialog.get_by_role("checkbox", name="Select all").check()
        page.evaluate("""() => {
          window.reject = "Applied 3 of 8. Check the remaining devices and review again.";
          for (const row of state.saved.slice(0, 3)) {
            row.metadata_pending = false;
            row.review = null;
          }
        }""")
        dialog.get_by_role("button", name="Apply to 8 devices").click()
        expect(dialog.get_by_role("status")).to_contain_text("Applied 3 of 8")
        dialog.get_by_role("button", name="Close & refresh").click()
        expect(page.get_by_text("5 devices need review")).to_be_visible()
        page.get_by_role("button", name="Review & restore").click()
        expect(dialog.get_by_role("checkbox", name="Downlight")).to_have_count(5)
        expect(dialog.locator("input:checked")).to_have_count(0)
        expect(dialog.get_by_role("button", name="Apply changes")).to_be_disabled()
        assert page.evaluate("posts") == [
            {"action": "approve", "tokens": [str(i) * 32 for i in range(8)]}
        ]
        browser.close()


@pytest.mark.parametrize("width", [320, 768])
def test_review_restored_ids_and_on_demand_references(width):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROME_PATH"))
        page = review_panel(browser, width, dark=width == 320)
        page.evaluate("""async () => {
          state.saved[0].can_check_links = true;
          window.restored = [
            {id:"8",name:"Reading lamp",entity_id:"light.reading_actual",can_check_links:true},
            {id:"18",name:"Pendant",entity_id:"light.pendant_actual",can_check_links:false}
          ];
          window.links = {
            node:8,previous:[5],unavailable:[4],truncated:true,incomplete:true,
            references:[
              {entity_id:"automation.sunset",source:"device",target:"Node 5",node:5},
              {entity_id:"group."+"x".repeat(200),source:"entity",target:"light.reading",node:5}
            ]
          };
          await panel.load();
        }""")
        page.get_by_role("button", name="Review & restore").click()
        dialog = page.get_by_role("dialog")
        expect(dialog.get_by_text("Power-on behavior ID")).to_have_count(2)
        assert dialog.locator(".review-list").evaluate("e => e.scrollWidth <= e.clientWidth")
        dialog.get_by_role("checkbox", name="Select all").check()
        dialog.get_by_role("button", name="Apply to 2 devices").click()
        expect(dialog.get_by_role("status")).to_contain_text("Applied changes to 2 devices")
        expect(dialog.get_by_role("listitem")).to_have_count(2)
        expect(dialog.get_by_role("listitem").first).to_contain_text("Reading lamp")
        expect(dialog.get_by_text("light.reading_actual")).to_be_visible()
        expect(dialog.get_by_text("light.pendant_actual")).to_be_visible()
        expect(dialog.get_by_text("Check which groups", exact=False)).to_be_visible()
        expect(dialog.get_by_role("button", name="Apply")).to_have_count(0)
        assert page.evaluate("posts") == [{"action": "approve", "tokens": ["a" * 32, "b" * 32]}]
        dialog.get_by_role("button", name="Check references").click()
        report = page.get_by_role("dialog", name="Check references")
        expect(report.get_by_text("Read-only check", exact=False)).to_be_visible()
        expect(report.get_by_text("2 direct references found for previous node 5.")).to_be_visible()
        expect(report.get_by_text("Check limit reached", exact=False)).to_be_visible()
        expect(report.get_by_text("Could not verify node 4", exact=False)).to_be_visible()
        expect(report.get_by_role("heading", name="Device references")).to_be_visible()
        expect(report.get_by_role("heading", name="Entity references")).to_be_visible()
        expect(report.get_by_text("These entity IDs still belong", exact=False)).to_be_visible()
        expect(report.get_by_role("listitem").first).to_contain_text("automation.sunset")
        expect(report.get_by_text("Uses previous node 5")).to_be_visible()
        expect(report.get_by_text("Uses light.reading")).to_be_visible()
        assert report.locator(".review-list").evaluate("e => e.scrollWidth <= e.clientWidth")
        assert report.evaluate("e => e.scrollWidth <= e.clientWidth")
        page.evaluate("panel.load()")
        report.get_by_role("button", name="Done").click()
        page.evaluate("panel.load()")
        assert page.evaluate("posts.slice(1)") == [{"action": "references", "id": "8"}]
        browser.close()


@pytest.mark.parametrize("cancel", [True, False])
def test_reference_checks_run_in_order_stop_on_close_and_tolerate_failure(cancel):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROME_PATH"))
        page = review_panel(browser)
        page.evaluate("""() => {
          window.restored = [
            {id:"8",name:"Reading lamp",entity_id:"light.reading",can_check_links:true},
            {id:"18",name:"Pendant",entity_id:"light.pendant",can_check_links:true}
          ];
          window.links = {node:18,previous:[10],unavailable:[],references:[]};
        }""")
        page.get_by_role("button", name="Review & restore").click()
        dialog = page.get_by_role("dialog")
        dialog.get_by_role("checkbox", name="Select all").check()
        dialog.get_by_role("button", name="Apply to 2 devices").click()
        page.evaluate("window.delay = true; window.reject = 'Unable to verify this device.'")
        dialog.get_by_role("button", name="Check references").click()
        expect(dialog.get_by_text("Waiting to check…")).to_have_count(1)
        expect(dialog.get_by_role("button")).to_have_count(1)
        expected = [
            {"action": "approve", "tokens": ["a" * 32, "b" * 32]},
            {"action": "references", "id": "8"},
        ]
        assert page.evaluate("posts") == expected
        if cancel:
            dialog.get_by_role("button", name="Done").click()
            page.evaluate("complete()")
            expect(dialog).to_have_count(0)
        else:
            page.evaluate("window.first = complete; first()")
            expect(dialog.get_by_text("Unable to verify this device.")).to_be_visible()
            page.wait_for_function("first !== complete")
            page.evaluate("window.reject = null; complete()")
            expect(
                dialog.get_by_text("No direct references found for previous node 10.")
            ).to_be_visible()
            expect(dialog.get_by_text("light.pendant")).to_be_visible()
            dialog.get_by_role("button", name="Done").click()
            expected.append({"action": "references", "id": "18"})
        assert page.evaluate("posts") == expected
        browser.close()


def test_references_unavailable_empty_error_and_late_result():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROME_PATH"))
        page = review_panel(browser)
        page.evaluate("async () => { state.saved[0].can_check_links = false; await panel.load(); }")
        page.locator("summary").first.click()
        check = page.get_by_role("button", name="Check references")
        expect(check).to_have_count(0)
        page.evaluate("""async () => {
          window.links = {node:8,previous:[5],unavailable:[],references:[],incomplete:true};
          state.saved[0].can_check_links = true;
          await panel.load();
        }""")
        check.click()
        dialog = page.get_by_role("dialog", name="Check references")
        expect(dialog.get_by_role("status")).to_contain_text("No direct references found")
        expect(dialog.get_by_text("could not be checked", exact=False)).to_be_visible()
        dialog.get_by_role("button", name="Done").click()
        page.evaluate("""() => {
          window.links.references = [
            {entity_id:"group.study",source:"entity",target:"light.reading",node:5}
          ];
        }""")
        check.click()
        expect(dialog.get_by_text("1 direct reference found for previous node 5.")).to_be_visible()
        expect(dialog.get_by_text("can move to the current pairing", exact=False)).to_be_visible()
        dialog.get_by_role("button", name="Done").click()
        page.evaluate("window.reject = 'Unable to verify <img src=x>'")
        check.click()
        expect(dialog.get_by_role("status")).to_contain_text("Unable to verify <img src=x>")
        expect(dialog.locator("img")).to_have_count(0)
        page.keyboard.press("Escape")
        page.evaluate("window.reject = null; window.delay = true")
        check.click()
        expect(dialog.get_by_role("status")).to_contain_text("Checking")
        page.keyboard.press("Escape")
        page.get_by_role("button", name="Review changes").click()
        page.evaluate("complete()")
        review = page.get_by_role("dialog", name="Review & restore")
        expect(review.get_by_role("table")).to_have_count(1)
        expect(review.get_by_text("group.study")).to_have_count(0)
        assert page.evaluate("posts") == [{"action": "references", "id": "8"}] * 4
        browser.close()


def test_scanner_uses_native_results_then_bypasses_a_stalled_detector(tmp_path):
    """An unresolved native detect() must not block later frames or local decoding."""
    import base64

    from tools.preview import render_panel

    label = tmp_path / "frame.png"
    segno.make(VECTOR, micro=False).save(str(label), scale=8)
    src = "data:image/png;base64," + base64.b64encode(label.read_bytes()).decode()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROME_PATH"))
        page = render_panel(browser)
        result = page.evaluate(
            """async ([src, example]) => {
              const {frameCode} = await import('/scanner.js');
              const image = new Image();
              image.src = src;
              await image.decode();
              const frame = document.createElement('canvas');
              frame.width = frame.videoWidth = image.width;
              frame.height = frame.videoHeight = image.height;
              let calls = 0;
              window.BarcodeDetector = class {
                async detect() {
                  if (++calls === 1) return [{rawValue:example}];
                  return new Promise(() => {});
                }
              };
              const native = await frameCode(frame);
              frame.getContext('2d').drawImage(image, 0, 0);
              const timeout = new Promise(resolve => setTimeout(() => resolve('stalled'), 4000));
              const local = async () => [await frameCode(frame), await frameCode(frame)];
              const fallback = await Promise.race([local(), timeout]);
              return {native, fallback, calls};
            }""",
            [src, VECTOR],
        )
        assert result == {"native": VECTOR, "fallback": [VECTOR, VECTOR], "calls": 2}
        browser.close()
