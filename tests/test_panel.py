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
            navigator.mediaDevices.getUserMedia=async ()=>{
              window.synthetic=canvas.captureStream(10);
              const draw=setInterval(()=>{
                if (!window.synthetic.active) clearInterval(draw);
                else ctx.drawImage(label,130,130);
              },80);
              return window.synthetic;
            };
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
        expect(dialog.get_by_text("After a reset")).to_be_visible()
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
