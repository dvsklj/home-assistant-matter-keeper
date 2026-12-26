// All user-supplied values are rendered with textContent.
import { openPhoto, photoCode, frameCode } from "./scanner.js?v=1.1.0";
const el = (tag, text, cls) => {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;
  if (cls) e.className = cls;
  return e;
};
const button = (text, handler, cls, symbol) => {
  const b = el("button", text, cls);
  if (symbol) b.prepend(icon(symbol));
  b.type = "button";
  b.onclick = handler;
  return b;
};
// Fixed local artwork. The panel also works outside the HA frontend in the preview.
const paths = {
  scan: "M3 8V4a1 1 0 0 1 1-1h4m8 0h4a1 1 0 0 1 1 1v4m0 8v4a1 1 0 0 1-1 1h-4M8 21H4a1 1 0 0 1-1-1v-4M7 7h3v3H7zM14 7h3v3h-3zM7 14h3v3H7zM14 14v3h3",
  add: "M5 12h14M12 5v14",
  help: "M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0M9 9a3 3 0 1 1 4.5 2.6C12.5 12.2 12 13 12 14m0 3h.01",
  pause: "M8 5v14M16 5v14",
  resume: "M6 4l13 8-13 8z",
  bluetooth: "M5 6l14 11-7 5V2l7 5L5 18",
  wifi: "M2 8a16 16 0 0 1 20 0M5.5 12a11 11 0 0 1 13 0M9 16a5 5 0 0 1 6 0M12 19h.01",
  bulb: "M9 17c0-3-4-4-4-8a7 7 0 0 1 14 0c0 4-4 5-4 8zM10 21h4",
  check: "M4 12l5 5L20 6",
  photo:
    "M5 3h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2M3 17l5-5 4 4 4-5 5 5M15 8h.1",
  down: "M6 9l6 6 6-6",
};
const icon = (name) => {
  const shape = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  const path = document.createElementNS(shape.namespaceURI, "path");
  shape.setAttribute("viewBox", "0 0 24 24");
  shape.setAttribute("aria-hidden", "true");
  path.setAttribute("d", paths[name]);
  shape.append(path);
  return shape;
};
const styles = `
:host{
  --page:var(--primary-background-color,#f3f6f6);
  --paper:var(--card-background-color,#fcfefe);
  --ink:var(--primary-text-color,#182c2a);
  --muted:color-mix(in srgb,var(--ink) 74%,var(--paper));
  --line:color-mix(in srgb,var(--ink) 16%,var(--paper));
  --accent:#087360;
  --good:color-mix(in srgb,#00a980 42%,var(--ink));
  --warn:color-mix(in srgb,#e88400 42%,var(--ink));
  --bad:color-mix(in srgb,#e02937 62%,var(--ink));
  --soft:color-mix(in srgb,#10b992 8%,var(--paper));
  --tint:color-mix(in srgb,var(--ink) 4%,var(--paper));
  --gutter:clamp(14px,2.4cqw,20px);
  display:block;height:100%;overflow:auto;background:var(--page);color:var(--ink);
  font:15px/1.5 var(--ha-font-family-body,"Avenir Next","Segoe UI",sans-serif);
  container-type:inline-size;
}
*{box-sizing:border-box}
main{width:min(920px,100%);margin:auto;padding:calc(20px + env(safe-area-inset-top,0px)) 16px calc(48px + env(safe-area-inset-bottom,0px));overflow-wrap:anywhere}
header,.row,.actions,.strip,.status,.strip span,.activity,.heading,.subhead{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
h1,h2,h3,p{margin:0;text-wrap:pretty}
h1{font-size:clamp(23px,4cqw,30px);letter-spacing:-.7px;font-weight:650;line-height:1.2}
h2{font-size:19px;letter-spacing:-.3px;margin:26px 0 10px}
h3{margin:16px 0 8px;font-size:15px}
p,.muted,.subhead,.meta{color:var(--muted);font-size:14px}
.lead{flex:1;min-width:0}
svg{display:block;width:18px;height:18px;flex:none;fill:none;stroke:currentColor;stroke-width:1.9;stroke-linecap:round;stroke-linejoin:round}
button,select,input{font:inherit;border:1px solid var(--line);border-radius:10px;padding:10px 12px;background:var(--paper);color:inherit;min-height:44px;min-width:0}
button{display:inline-flex;align-items:center;justify-content:center;gap:7px;cursor:pointer;font-size:14px;font-weight:600;touch-action:manipulation;overflow-wrap:anywhere}
button:disabled{opacity:.65;cursor:default}
.primary:disabled{opacity:1;background:color-mix(in srgb,var(--ink) 10%,var(--paper));border-color:transparent;color:var(--muted)}
button:not(:disabled):active{opacity:.78}
:focus-visible{outline:3px solid var(--good);outline-offset:2px}
.primary{color:#f7fffc;background:var(--accent);border-color:var(--accent)}
.primary svg,.scans svg{width:20px;height:20px}
.help,.pause{background:transparent;border-color:transparent;padding-inline:8px;min-width:44px;color:var(--muted)}
.pause svg{stroke-width:2.5}
header,.actions{gap:8px}
header .lead{min-width:min(160px,100%)}
.subhead{gap:6px;margin-top:3px}
.subhead::before,.status::before{content:"";width:8px;height:8px;flex:none;border-radius:50%;background:var(--good)}
.subhead.idle::before{background:var(--warn)}
header .actions{width:100%;display:grid;grid-template-columns:repeat(2,minmax(0,1fr))}
.strip{gap:8px 18px;margin-top:16px;border-block:1px solid var(--line);padding:12px 0;color:var(--muted);font-size:14px;font-variant-numeric:tabular-nums}
.strip span{gap:6px;flex-wrap:nowrap}
.strip svg{width:16px;height:16px}
.good{color:var(--good)}
.connections,.observations{display:flex;flex-wrap:wrap;gap:6px 16px}
.observations{margin-inline-start:auto}
.heading{gap:9px}
.count{font-size:15px;font-weight:500;letter-spacing:normal;color:var(--muted);font-variant-numeric:tabular-nums}
.list{border:1px solid var(--line);border-radius:14px;background:var(--paper)}
.row{padding:12px var(--gutter);gap:10px 16px}
.list>.row+.row,.list>details+details{border-top:1px solid var(--line)}
.row b,summary b,.activity b{font-size:16px;font-weight:600;line-height:1.35}
.row .lead p{margin-top:3px}
.positions h3{margin:0;padding:10px var(--gutter);background:var(--tint);color:var(--muted);font-size:14px;font-weight:600;border-block:1px solid var(--line)}
.positions h3:first-child{border-top:0;border-radius:13px 13px 0 0}
.slots{display:grid;grid-template-columns:minmax(0,1fr)}
.slots .row+.row{border-top:1px solid var(--line)}
.slots button,.available button{color:var(--good)}
details{min-width:0}
details:first-child,details:first-child summary{border-start-start-radius:13px;border-start-end-radius:13px}
details:last-child,details:last-child:not([open]) summary{border-end-start-radius:13px;border-end-end-radius:13px}
summary{display:grid;grid-template-columns:minmax(0,1fr) auto 18px;grid-template-areas:"name status arrow" "meta status arrow";align-items:center;gap:3px 16px;cursor:pointer;list-style:none;padding:14px var(--gutter);touch-action:manipulation}
summary::-webkit-details-marker{display:none}
summary b{grid-area:name}
.meta{grid-area:meta}
summary svg{grid-area:arrow;color:var(--muted)}
details[open] summary svg{transform:rotate(180deg)}
details[open]{background:var(--tint)}
.details{padding:0 var(--gutter) 16px}
.details p{max-width:70ch;overflow-wrap:anywhere}
.details p+p{margin-top:6px}
.details .actions{margin-top:14px}
.danger{color:var(--bad);margin-inline-start:auto}
.status{grid-area:status;gap:7px;flex-wrap:nowrap;font-size:14px;font-weight:600;color:var(--good);font-variant-numeric:tabular-nums}
.status::before{background:currentColor}
.waiting{color:var(--muted);font-weight:500}
.attention{color:var(--warn)}
.attention::before{border-radius:2px;transform:rotate(45deg)}
.waiting::before{background:transparent;box-shadow:inset 0 0 0 1.5px currentColor}
.warn,.success{color:var(--warn);background:color-mix(in srgb,#df8100 10%,var(--paper));padding:10px 12px;border-radius:10px;font-size:14px;margin:12px 0}
.success{display:flex;align-items:center;gap:8px;color:var(--good);background:var(--soft)}
.activity,.setup{margin-top:18px;background:var(--soft);border:1px solid color-mix(in srgb,var(--good) 23%,var(--paper));border-radius:14px;padding:16px var(--gutter)}
.setup>.lead{min-width:min(100%,210px)}
.setup .lead>b{font-size:17px}
.setup p,.activity p{margin-top:4px}
.setup .primary{flex:none}
.setup>svg{width:25px;height:25px;color:var(--good)}
.activity{gap:8px 16px}
.activity .lead{min-width:130px}
.activity b,.elapsed{color:var(--good)}
.elapsed{font-variant-numeric:tabular-nums;font-weight:600}
dialog{background:var(--paper);color:inherit;border:1px solid var(--line);border-radius:18px;width:min(470px,calc(100% - 24px));max-width:100%;padding:20px;max-height:92dvh;overflow:auto;overflow-wrap:anywhere;overscroll-behavior:contain}
dialog::backdrop{background:#10232999}
dialog h2{margin:0 0 8px;font-size:22px}
form h2{margin:0;outline:none}
dialog>.actions{margin-top:20px}
dialog .actions button{flex-grow:1}
.places,.scans{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
.places button,.scans button{padding:10px 6px}
.scans button{min-height:54px;color:var(--good);background:var(--soft)}
form{display:grid;grid-template-columns:minmax(0,1fr);gap:14px}
form .warn,form .success{margin:0}
label{display:grid;gap:5px;font-size:14px;font-weight:600}
input,select{width:100%;min-width:0;font-size:16px;font-weight:400}
input[type=checkbox]{width:20px;height:20px;min-height:20px;accent-color:var(--accent);flex-shrink:0;margin:0}
.preview,video{display:block;max-width:100%;max-height:38dvh;margin:auto;border-radius:8px}
.preview{cursor:crosshair;touch-action:manipulation}
video{width:min(100%,36dvh);aspect-ratio:1;object-fit:cover}
.check{display:flex;align-items:center;gap:10px;min-height:44px;font-weight:500}
[hidden]{display:none!important}
@container (max-width:700px){
  .strip{gap:6px 12px}
  .strip{justify-content:space-between}
  .observations{margin-inline-start:0}
  .details .danger{margin-inline-start:0}
}
@container (max-width:540px){
  .strip{gap:7px;padding-block:10px}
  .connections,.observations{width:100%;justify-content:space-between;column-gap:8px}
  summary{grid-template-areas:"name status arrow" "meta meta arrow";gap:5px 9px;grid-template-columns:minmax(0,1fr) fit-content(47%) 16px}
  .setup>svg{display:none}
  .setup .primary{width:100%}
  .details .actions button{flex:auto}
  .scans button{flex-direction:column;gap:4px}
}
@container (max-width:380px){.connections svg{display:none}}
@container (max-width:365px){
  .help,.pause{padding-inline:4px}
  .pause svg,.help svg{display:none}
  header .actions button{padding-inline:4px}
  summary{grid-template-areas:"name arrow" "meta arrow" "status arrow";grid-template-columns:minmax(0,1fr) 18px}
  dialog{padding:16px}
}
@container (min-width:620px){
  main{padding-inline:28px;padding-top:32px}
  .slots{grid-template-columns:repeat(2,minmax(0,1fr))}
  .slots .row:nth-child(2){border-top:0}
  .slots .row:nth-child(even){border-inline-start:1px solid var(--line)}
  .slots .row:last-child:nth-child(odd){grid-column:1/-1}
  dialog{padding:24px}
}
@container (min-width:720px){
  header .actions{width:auto;display:flex}
  header .actions button{padding-inline:14px}
}
@media (hover:hover){
  button:not(:disabled):hover{border-color:var(--good);box-shadow:inset 0 0 0 1px var(--good)}
  summary:hover{background:var(--tint)}
}
@media (prefers-reduced-motion:no-preference){
  button{transition:opacity 150ms,border-color 150ms}
  summary svg{transition:transform 180ms ease-out}
}
`;
class Keeper extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this.main = el("main");
    this.dialog = el("dialog");
    this.seq = 0;
    this.refresh = () => {
      clearTimeout(this.timer);
      if (!document.hidden) this.load();
    };
    this.main.append(el("h1", "Matter Keeper"), el("p", "Checking Matter Server…"));
    this.dialog.setAttribute("aria-labelledby", "dialog-title");
    this.shadowRoot.append(el("style", styles), this.main, this.dialog);
    this.dialog.onclose = () => {
      this.dispose?.();
      this.dispose = null;
      this.dialog.replaceChildren();
      this.load();
    };
  }
  set hass(v) {
    this.h = v;
    if (this.isConnected && !this.started) this.start();
  }
  connectedCallback() {
    if (this.h) this.start();
  }
  disconnectedCallback() {
    clearTimeout(this.timer);
    document.removeEventListener("visibilitychange", this.refresh);
    window.removeEventListener("pageshow", this.refresh);
    window.removeEventListener("online", this.refresh);
    ++this.seq;
    this.started = false;
    this.dispose?.();
    this.dialog.close();
  }
  start() {
    if (this.started) return;
    this.started = true;
    document.addEventListener("visibilitychange", this.refresh);
    window.addEventListener("pageshow", this.refresh);
    window.addEventListener("online", this.refresh);
    this.load();
  }
  async load() {
    clearTimeout(this.timer);
    if (!this.isConnected || document.hidden || this.dialog.open) return;
    const seq = ++this.seq;
    let delay = 5000;
    try {
      const data = await this.h.callApi("GET", "matter_keeper");
      if (seq !== this.seq || this.dialog.open || document.hidden) return;
      const { last, now, ...snapshot } = data;
      const active =
        data.signals ||
        data.saved.some(
          (row) =>
            row.metadata_pending || ["Ready", "Pairing", "Conflicting signal"].includes(row.state),
        );
      delay = active ? 2000 : 8000;
      const signature = JSON.stringify(snapshot);
      if (signature !== this.signature) {
        this.render(data);
        this.signature = signature;
      }
      this.main.querySelector(".stale")?.remove();
      this.checked.textContent = last
        ? "Checked " + new Date(last * 1000).toLocaleTimeString()
        : "Waiting for first scan";
      for (const clock of this.main.querySelectorAll("[data-start]")) {
        const seconds = Math.max(0, Math.floor((now || Date.now() / 1000) - clock.dataset.start));
        clock.textContent = clock.classList.contains("elapsed")
          ? seconds + " s elapsed"
          : "Pairing · " + seconds + " s";
      }
    } catch (err) {
      if (seq !== this.seq || this.dialog.open) return;
      if (this.data && ![401, 403].includes(err?.status_code ?? err?.status)) {
        if (!this.main.querySelector(".stale"))
          this.main.prepend(
            el("p", "Updates unavailable. Showing the last check. Retrying…", "warn stale"),
          );
      } else {
        this.data = null;
        this.signature = null;
        this.main.replaceChildren(
          el("h1", "Matter Keeper"),
          el(
            "p",
            err?.body?.error || "Check your administrator access and the Matter Server connection.",
            "warn",
          ),
          button("Try again", () => this.load()),
        );
      }
    } finally {
      if (seq === this.seq && this.isConnected && !document.hidden && !this.dialog.open)
        this.timer = setTimeout(() => this.load(), delay);
    }
  }
  async save(body) {
    if (this.pending) return;
    this.pending = true;
    try {
      await this.h.callApi("POST", "matter_keeper", body);
      if (this.dialog.open && body.action === "add") this.dialog.close();
      else await this.load();
    } catch (err) {
      const reason =
        typeof err?.body?.error === "string"
          ? err.body.error
          : "Could not save. Check the QR code, device selection and connection.";
      if (this.dialog.open) {
        this.feedback.textContent = reason;
        this.feedback.className = "warn";
      } else this.main.prepend(el("div", reason, "warn"));
    } finally {
      this.pending = false;
    }
  }
  help() {
    if (this.pending) return;
    const heading = el("h2", "Using Matter Keeper");
    heading.id = "dialog-title";
    this.dialog.replaceChildren(heading);
    for (const [title, copy] of [
      [
        "Before pairing",
        "Connect one Matter Server, enable Bluetooth commissioning and save Wi-Fi credentials or a Thread dataset in Matter. Keep the device powered and close to a Bluetooth adapter or proxy.",
      ],
      [
        "New devices",
        "Use Scan codes for several labels, or Add device to name one in advance. Saving a code enables automatic pairing. Use only original labels you trust.",
      ],
      [
        "Already paired",
        "Use Save QR beside a known device. Identical models can share a name. Check the room and node before linking a label.",
      ],
      [
        "After a reset",
        "Keep the old Matter node. Recovery waits for a matching Bluetooth signal while the original is offline. Check Matter for a partial pairing before retrying.",
      ],
      [
        "Privacy",
        "Use HTTPS. Photos stay on this device. The encrypted codes and key are both stored in your Home Assistant configuration. Protect your backups.",
      ],
    ])
      this.dialog.append(el("h3", title), el("p", copy));
    const actions = el("div", undefined, "actions");
    actions.append(button("Done", () => this.dialog.close(), "primary"));
    this.dialog.append(actions);
    this.dialog.showModal();
  }
  render(data) {
    this.data = data;
    const m = this.main;
    const top = this.scrollTop;
    const open = new Set([...m.querySelectorAll("details[open]")].map((e) => e.dataset.key));
    const focus = this.shadowRoot.activeElement;
    const scope = focus?.closest("[data-key]")?.dataset.key;
    m.replaceChildren();
    const header = el("header"),
      lead = el("div", undefined, "lead"),
      actions = el("div", undefined, "actions");
    const pairing = data.saved.find((row) => row.state === "Pairing");
    const unavailable = !data.bluetooth || !(data.wifi || data.thread) || Boolean(data.issue);
    lead.append(
      el("h1", "Matter Keeper"),
      el(
        "p",
        data.paused
          ? "Automatic pairing paused"
          : unavailable
            ? "Check pairing setup"
            : "Listening for devices",
        data.paused || unavailable ? "subhead idle" : "subhead",
      ),
    );
    const pause = button(
      data.paused ? "Resume" : "Pause",
      () => this.save({ action: "pause", value: !data.paused }),
      "pause",
      data.paused ? "resume" : "pause",
    );
    pause.disabled = Boolean(pairing);
    if (pairing) pause.title = "Available after this pairing attempt";
    actions.append(
      button("Add device", () => this.enroll(), "", "add"),
      button("Scan codes", () => this.enroll(null, true), "primary", "scan"),
    );
    header.append(
      lead,
      button("Help", () => this.help(), "help", "help"),
      pause,
      actions,
    );
    m.append(header);

    const strip = el("div", undefined, "strip");
    const connections = el("div", undefined, "connections");
    const observations = el("div", undefined, "observations");
    for (const [label, ready, off, symbol] of [
      ["Bluetooth", data.bluetooth, "off", "bluetooth"],
      ["Wi-Fi", data.wifi, "missing", "wifi"],
      ["Thread", data.thread, "unset"],
    ]) {
      const connection = el(
        "span",
        label + " " + (ready ? (label === "Bluetooth" ? "ready" : "saved") : off),
        ready ? "good" : "",
      );
      if (symbol) connection.prepend(icon(symbol));
      connections.append(connection);
    }
    this.checked = el("span");
    observations.append(
      el("span", data.signals === 1 ? "1 pairing signal" : data.signals + " pairing signals"),
      this.checked,
    );
    strip.append(connections, observations);
    m.append(strip);
    const queued = data.saved.filter((row) => row.queue);
    if (pairing || queued.length) {
      const first = queued.find((row) => row.queue === 1);
      const activity = el("div", undefined, "activity");
      const message = el("div", undefined, "lead");
      message.setAttribute("role", "status");
      message.append(el("b", pairing ? "Pairing " + pairing.name : "Waiting to pair"));
      if (first)
        message.append(
          el(
            "p",
            "Up next · " +
              first.name +
              (queued.length > 1 ? " · " + queued.length + " queued" : ""),
          ),
        );
      activity.append(message);
      if (pairing?.updated) {
        const elapsed = el("span", undefined, "elapsed");
        elapsed.dataset.start = pairing.updated;
        activity.append(elapsed);
      }
      m.append(activity);
    }
    if (data.issue) m.append(el("div", data.issue, "warn"));
    if (data.paused)
      m.append(
        el("p", "Resume automatic pairing to process saved codes and assign lights.", "warn"),
      );
    if (!data.saved.length && !data.positions?.length) {
      const intro = el("div", undefined, "row setup"),
        copy = el("div", undefined, "lead");
      copy.append(
        el("b", "Start with an original Matter label"),
        el(
          "p",
          "Scan codes to pair new devices, or use Save QR beside a device you already own. Saving a code enables automatic pairing. Only scan labels you trust.",
        ),
      );
      intro.append(copy);
      m.append(intro);
    }
    const heading = (title, count) => {
      const h = el("h2", title, "heading");
      h.append(el("span", "(" + count + ")", "count"));
      m.append(h);
    };
    const group = (title, rows, saved) => {
      if (!rows.length) return;
      heading(title, rows.length);
      const list = el("div", undefined, "list");
      for (const row of rows) {
        const line = el(saved ? "details" : "div", undefined, saved ? "" : "row available");
        line.dataset.key = saved ? row.id : "node-" + row.node;
        const name = el("b", row.name);
        const metadata = [
          data.areas[row.area],
          row.node ? "Node " + row.node : row.auto ? "Match on pairing" : "New device",
          saved
            ? row.recovery
              ? "Recovery on"
              : "Recovery off"
            : row.online
              ? "Online"
              : "Offline",
        ]
          .filter(Boolean)
          .join(" · ");
        if (!saved) {
          const caption = el("div", undefined, "lead");
          caption.append(name, el("p", metadata));
          const save = button("Save QR", () => this.enroll(row));
          save.setAttribute("aria-label", "Save QR for " + row.name + ", node " + row.node);
          save.disabled = Boolean(pairing);
          if (pairing) save.title = "Available after this pairing attempt";
          line.append(caption, save);
        } else {
          const attention =
            row.light_issue ||
            row.state.startsWith("Check") ||
            row.state === "Retry limit" ||
            row.state === "Conflicting signal";
          const state = row.light_issue
            ? "Check light ID"
            : row.metadata_pending && !attention && row.enabled
              ? "Applying settings"
              : row.queue
                ? "Queued · #" + row.queue
                : row.state === "Online" && row.ready_to_place && row.positions?.length
                  ? "Ready to place"
                  : row.state;
          const status = el(
            "span",
            state,
            attention
              ? "status attention"
              : ["Online", "Ready to place"].includes(state)
                ? "status"
                : "status waiting",
          );
          if (state === "Pairing" && row.updated) status.dataset.start = row.updated;
          const summary = el("summary");
          summary.append(name, el("span", metadata, "meta"), status, icon("down"));
          line.open = open.has(line.dataset.key);
          line.append(summary);
          const extra = el("div", undefined, "details"),
            act = el("div", undefined, "actions");
          if (row.state === "Conflicting signal")
            extra.append(
              el(
                "p",
                row.conflict === "product"
                  ? "Another product is using this setup identifier. Check the original label."
                  : "Several Bluetooth addresses share this setup identifier. Old signals expire after 30 seconds. If this persists, leave only this device in pairing mode.",
              ),
            );
          if (row.state === "Waiting for Bluetooth")
            extra.append(
              el(
                "p",
                "Check pairing mode and Bluetooth range. The device must advertise its setup information.",
              ),
            );
          if (row.state === "Watching for reset")
            extra.append(
              el(
                "p",
                "The original node is offline. Leave it in Matter. Recovery starts only after a matching pairing signal.",
              ),
            );
          if (row.state === "Cooling down" && row.due)
            extra.append(
              el("p", "Next check after " + new Date(row.due * 1000).toLocaleTimeString() + "."),
            );
          if (row.queue && !pairing && data.next_start > data.now)
            extra.append(
              el(
                "p",
                "Next start after " + new Date(data.next_start * 1000).toLocaleTimeString() + ".",
              ),
            );
          if (row.rssi != null) extra.append(el("p", "Bluetooth signal · " + row.rssi + " dBm"));
          if (row.start_rssi != null)
            extra.append(el("p", "Signal at pairing start · " + row.start_rssi + " dBm"));
          if (row.duration != null)
            extra.append(el("p", "Last pairing attempt · " + row.duration + " s"));
          if (row.positions?.length && row.ready_to_place)
            extra.append(el("p", "Use Blink & assign to choose this light’s position."));
          if (row.state === "Pairing")
            extra.append(el("p", "Attempt " + row.tries + " of 3. Keep the device powered."));
          else if (row.tries)
            extra.append(
              el(
                "p",
                row.tries + " of 3 attempts used. Check Matter before allowing more attempts.",
              ),
            );
          if (row.previous.length)
            extra.append(
              el("p", "Previous Matter nodes · " + row.previous.join(", ") + ". Kept for history."),
            );
          if (row.candidate)
            extra.append(
              el(
                "p",
                "New node " +
                  row.candidate +
                  " needs an identity check. No name or room was moved.",
              ),
            );
          if (row.light_issue)
            extra.append(
              el("p", "Check the light entity ID and its groups in Home Assistant.", "warn"),
            );
          if (row.metadata_pending) extra.append(el("p", "Waiting to apply name and room."));
          const change = (action, value) => this.save({ action, value, id: row.id });
          act.append(
            button(row.enabled ? "Pause device" : "Resume device", () =>
              change("enabled", !row.enabled),
            ),
            button(row.recovery ? "Disable recovery" : "Enable recovery", () =>
              change("recovery", !row.recovery),
            ),
          );
          if (row.held && !row.state.includes("identity"))
            act.append(
              button("Allow retry", () => {
                if (confirm("Have you checked that the device still needs pairing?"))
                  change("retry");
              }),
            );
          act.append(
            button(
              "Forget code",
              () => {
                if (
                  confirm("Forget this code and stop recovery? The Matter device will stay paired.")
                )
                  change("forget");
              },
              "danger",
            ),
          );
          if (pairing) {
            for (const control of act.children) control.disabled = true;
            extra.append(el("p", "Device controls are available after this pairing attempt."));
          }
          extra.append(act);
          line.append(extra);
        }
        list.append(line);
      }
      m.append(list);
    };
    if (data.positions?.length) {
      const banner = el("div", undefined, "row setup"),
        info = el("div", undefined, "lead");
      const ready = data.saved.filter((r) => r.positions?.length && r.ready_to_place).length;
      info.append(
        el(
          "b",
          ready
            ? ready === 1
              ? "1 light ready to place"
              : ready + " lights ready to place"
            : "Place your lights",
        ),
        el(
          "p",
          ready
            ? "Watch for two blinks, then choose the light’s position."
            : "Scan labels in any order, then assign each light when it blinks. Or scan by position below.",
        ),
      );
      const guide = button("Blink & assign", () => this.placement(), "primary");
      guide.disabled = !ready;
      banner.append(icon("bulb"), info, guide);
      m.append(banner);
      heading("Ready to scan", data.positions.length);
      const plan = el("div", undefined, "list positions");
      for (const row of new Set(data.positions.map((p) => p.row))) {
        const list = el("div", undefined, "slots");
        plan.append(el("h3", row), list);
        for (const pos of data.positions.filter((p) => p.row === row)) {
          const line = el("div", undefined, "row"),
            caption = el("div", undefined, "lead");
          line.dataset.key = pos.slot;
          caption.append(el("b", pos.name), el("p", data.areas[pos.area]));
          const scan = button("Scan QR", () => this.enroll(pos));
          scan.setAttribute("aria-label", "Scan QR for " + pos.name + ", " + row);
          line.append(caption, scan);
          list.append(line);
        }
      }
      m.append(plan);
    }
    group("Saved devices", data.saved, true);
    if (data.available.length) group("Already in Matter", data.available, false);
    if (focus)
      [...m.querySelectorAll("button,summary")]
        .find(
          (item) =>
            item.closest("[data-key]")?.dataset.key === scope &&
            item.tagName === focus.tagName &&
            (item.tagName === "SUMMARY" || item.textContent === focus.textContent),
        )
        ?.focus({ preventScroll: true });
    this.scrollTop = top;
  }
  async placement() {
    const dialog = this.dialog;
    if (dialog.open || this.pending) return;
    const skipped = new Set();
    let placed = 0;
    const title = el("h2", "Blink & assign"),
      note = el("p"),
      grid = el("div"),
      controls = el("div", undefined, "actions");
    title.id = "dialog-title";
    note.setAttribute("role", "status");
    const stop = button("Done", () => dialog.close());
    const live = () => dialog.open && title.isConnected;
    const working = (message) => {
      grid.replaceChildren();
      controls.replaceChildren(stop);
      note.className = "";
      note.textContent = message;
    };
    const error = (err, again) => {
      if (!live()) return;
      working(err?.body?.error || "Could not reach this light. Check its power and try again.");
      note.className = "warn";
      controls.prepend(button("Try again", again));
    };
    const next = async () => {
      if (!live()) return;
      working("Checking available lights…");
      let data;
      try {
        data = await this.h.callApi("GET", "matter_keeper");
      } catch (err) {
        error(err, next);
        return;
      }
      if (!live()) return;
      const candidates = data.saved.filter((r) => r.positions?.length && r.ready_to_place);
      const bulb = candidates.find((r) => !skipped.has(r.id));
      if (!bulb) {
        title.textContent = placed === 1 ? "1 position assigned" : placed + " positions assigned";
        working(
          !data.positions.length
            ? "All positions filled."
            : candidates.length
              ? "You can return to the skipped bulbs now or finish later."
              : "No more bulbs ready. Keep the remaining lights powered while they pair.",
        );
        if (data.positions.length)
          controls.prepend(
            button("Check again", () => {
              skipped.clear();
              next();
            }),
          );
        return;
      }
      const skip = () => {
        skipped.add(bulb.id);
        next();
      };
      const blink = async () => {
        if (!live()) return;
        if (document.hidden) {
          working("Ready to blink the next bulb.");
          controls.prepend(button("Blink", blink));
          return;
        }
        working("Watch for two blinks…");
        title.textContent = "Identifying node " + bulb.node;
        let result;
        try {
          result = await this.h.callApi("POST", "matter_keeper", {
            action: "blink",
            id: bulb.id,
          });
        } catch (err) {
          error(err, next);
          if (live()) controls.prepend(button("Skip", skip));
          return;
        }
        if (!live()) return;
        if (!result?.ticket) {
          error(null, next);
          return;
        }
        const choose = async (pos) => {
          if (!live() || !grid.childElementCount) return;
          working("Saving " + pos.name + "…");
          try {
            await this.h.callApi("POST", "matter_keeper", {
              action: "assign",
              id: bulb.id,
              slot: pos.slot,
              ticket: result.ticket,
            });
          } catch (err) {
            error(err, next);
            return;
          }
          if (!live()) return;
          placed++;
          working(pos.name + " saved.");
          await new Promise((resolve) => setTimeout(resolve, 700));
          if (live() && !document.hidden) next();
          else if (live()) controls.prepend(button("Next bulb", next));
        };
        title.textContent = "Which spot blinked?";
        note.textContent = "Choose its position to save it and blink the next bulb.";
        const positions = data.positions.filter((pos) => bulb.positions.includes(pos.slot));
        for (const row of new Set(positions.map((p) => p.row))) {
          grid.append(el("h3", row));
          const buttons = el("div", undefined, "places");
          for (const pos of positions.filter((p) => p.row === row)) {
            buttons.append(button(pos.name, () => choose(pos)));
          }
          grid.append(buttons);
        }
        controls.prepend(button("Blink again", blink), button("Skip", skip));
      };
      await blink();
    };
    this.dispose = null;
    dialog.replaceChildren(title, note, grid, controls);
    dialog.showModal();
    await next();
  }
  enroll(device, auto = false) {
    if (this.pending) return;
    const f = el("form");
    f.autocomplete = "off";
    const heading = el(
      "h2",
      auto ? "Scan codes" : device ? "Save QR for " + device.name : "Add a Matter device",
    );
    heading.id = "dialog-title";
    heading.tabIndex = -1;
    heading.autofocus = true;
    f.append(heading);
    const guidance = this.data.positions?.length ? " Tap Done after the last label." : "";
    f.append(
      el(
        "p",
        auto
          ? "Scan labels in any order. Save each one to start pairing." + guidance
          : device?.slot
            ? device.row +
              " · " +
              this.data.areas[device.area] +
              ". Scan the label for this position. Pairing starts when the bulb is ready."
            : device
              ? "Use this device’s original QR label. Match the physical location carefully."
              : "Power on the device in pairing mode. Saving its code enables automatic pairing.",
      ),
    );
    if (!window.isSecureContext)
      f.append(
        el(
          "div",
          "This connection uses HTTP. Use Home Assistant over HTTPS to protect the code in transit.",
          "warn",
        ),
      );
    function field(title, input) {
      const label = el("label", title);
      label.append(input);
      f.append(label);
      return input;
    }
    const name = field("Device name", el("input"));
    name.required = !auto;
    name.parentElement.hidden = auto;
    name.maxLength = 100;
    name.value = device?.name || "";
    const area = field(auto ? "Room for new devices" : "Room", el("select"));
    area.append(new Option("No room", ""));
    for (const [id, title] of Object.entries(this.data.areas)) area.append(new Option(title, id));
    area.value = device?.area || "";
    if (device?.slot) {
      name.parentElement.hidden = area.parentElement.hidden = true;
      name.disabled = area.disabled = true;
    }
    const scans = el("div", undefined, "scans"),
      video = el("video"),
      preview = el("canvas", undefined, "preview");
    video.playsInline = true;
    video.muted = true;
    video.hidden = preview.hidden = true;
    const photo = el("input");
    photo.type = "file";
    photo.accept = "image/*";
    photo.hidden = true;
    const camera = el("input");
    camera.type = "file";
    camera.accept = "image/*";
    camera.setAttribute("capture", "environment");
    camera.hidden = true;
    const live = window.isSecureContext && navigator.mediaDevices?.getUserMedia;
    const start = button(
      live ? "Scan live" : "Take photo",
      () => (live ? startStream() : camera.click()),
      "",
      "scan",
    );
    scans.append(
      start,
      button("Choose photo", () => photo.click(), "", "photo"),
    );
    f.append(scans, photo, camera, video, preview);
    const qr = field("Or paste the full MT: code", el("input"));
    qr.type = "password";
    qr.autocomplete = "off";
    qr.required = true;
    qr.maxLength = 512;
    qr.placeholder = "MT:…";
    qr.spellcheck = false;
    qr.setAttribute("autocapitalize", "off");
    const recovery = el("input");
    recovery.type = "checkbox";
    recovery.checked = true;
    const label = el("label", undefined, "check");
    label.append(recovery, "Recover after a factory reset");
    f.append(label);
    const feedback = (this.feedback = el("p", "Photos stay on this device."));
    feedback.setAttribute("role", "status");
    f.append(feedback);
    const actions = el("div", undefined, "actions"),
      submit = el(
        "button",
        auto ? "Save & scan next" : device && !device.slot ? "Save code" : "Save and pair",
        "primary",
      );
    submit.type = "submit";
    submit.disabled = true;
    actions.append(
      button(auto ? "Done" : "Cancel", () => this.dialog.close()),
      submit,
    );
    f.append(actions);
    let version = 0,
      source,
      stream,
      timer,
      count = 0;
    const active = (id) => version === id && this.dialog.open && f.isConnected;
    const note = (msg, tone = "") => {
      feedback.textContent = msg;
      feedback.className = tone;
      if (tone === "success") feedback.prepend(icon("check"));
    };
    const stop = () => {
      version++;
      clearTimeout(timer);
      stream?.getTracks().forEach((t) => t.stop());
      stream = null;
      video.srcObject = null;
      video.hidden = true;
      start.replaceChildren(icon("scan"), live ? "Scan live" : "Take photo");
      source?.close?.();
      source = null;
      preview.hidden = true;
      preview.width = preview.height = 0;
      submit.disabled = !qr.value.trim();
    };
    const cleanup = () => {
      stop();
      qr.value = "";
      document.removeEventListener("visibilitychange", hide);
    };
    const hide = () => {
      if (document.hidden && !video.hidden) stop();
    };
    this.dispose = cleanup;
    document.addEventListener("visibilitychange", hide);
    const success = (value) => {
      stop();
      qr.value = value;
      submit.disabled = false;
      note(
        auto
          ? "Matter QR recognized. Save to queue this code."
          : device?.slot
            ? "Matter QR recognized. Check the position before saving."
            : "Matter QR recognized. Check the name and room.",
        "success",
      );
    };
    const read = async (id, focus) => {
      submit.disabled = true;
      preview.hidden = true;
      note("Reading QR photo…");
      try {
        const code = await photoCode(source, () => active(id), focus);
        if (active(id) && code) success(code);
      } catch (err) {
        if (!active(id)) return;
        const scale = Math.min(1, 750 / Math.max(source.width, source.height));
        preview.width = Math.round(source.width * scale);
        preview.height = Math.round(source.height * scale);
        preview.getContext("2d").drawImage(source, 0, 0, preview.width, preview.height);
        preview.hidden = false;
        note(err.message || "Try another photo.", "warn");
        submit.disabled = !qr.value.trim();
      }
    };
    preview.onclick = (e) => {
      if (!source || preview.hidden) return;
      const rect = preview.getBoundingClientRect();
      read(++version, {
        x: (e.clientX - rect.left) / rect.width,
        y: (e.clientY - rect.top) / rect.height,
      });
    };
    photo.onchange = camera.onchange = async (e) => {
      const file = e.target.files[0];
      e.target.value = "";
      if (!file) return;
      stop();
      const id = version;
      qr.value = "";
      submit.disabled = true;
      note("Opening photo…");
      try {
        const next = await openPhoto(file);
        if (!active(id)) {
          next.close?.();
          return;
        }
        source = next;
        await read(id);
      } catch (err) {
        if (active(id)) {
          stop();
          note(err.message, "warn");
        }
      }
    };
    async function startStream() {
      const running = !video.hidden;
      stop();
      if (running) {
        note("Camera stopped.");
        return;
      }
      const id = version;
      qr.value = "";
      submit.disabled = true;
      video.hidden = false;
      start.textContent = "Stop camera";
      note("Centre one label in the square. Move back slightly if it looks blurry.");
      try {
        const next = await navigator.mediaDevices.getUserMedia({
          video: {
            facingMode: { ideal: "environment" },
            width: { ideal: 1920 },
            height: { ideal: 1080 },
          },
          audio: false,
        });
        if (!active(id)) {
          next.getTracks().forEach((t) => t.stop());
          return;
        }
        video.srcObject = stream = next;
        await video.play();
        const tick = async () => {
          if (!active(id)) return;
          try {
            const value = await frameCode(video);
            if (value && active(id)) {
              success(value);
              return;
            }
          } catch {
            if (active(id)) note("Show only one label, or choose a photo.", "warn");
          }
          if (active(id)) timer = setTimeout(tick, 220);
        };
        tick();
      } catch {
        if (active(id)) {
          stop();
          note("Camera unavailable. Choose a photo or paste the full code.", "warn");
        }
      }
    }
    qr.oninput = () => {
      stop();
      note("Check the full MT: code before saving.");
    };
    f.onsubmit = async (e) => {
      e.preventDefault();
      if (submit.disabled || this.pending) return;
      stop();
      const id = version;
      submit.disabled = true;
      note("Saving code…");
      const body = {
        action: "add",
        qr: qr.value.trim(),
        node: device?.node ?? null,
        slot: device?.slot,
        name: name.value,
        area: area.value,
        recovery: recovery.checked,
        auto,
      };
      const controls = [...f.querySelectorAll("button,input,select")].filter(
        (element) => !element.disabled,
      );
      for (const control of controls) control.disabled = true;
      if (auto) {
        this.pending = true;
        try {
          await this.h.callApi("POST", "matter_keeper", body);
          if (active(id)) {
            qr.value = "";
            note(
              "Saved " + ++count + " this session. Scan the next label or choose Done.",
              "success",
            );
          }
        } catch (err) {
          if (active(id))
            note(err?.body?.error || "Could not save this code. Check your connection.", "warn");
        } finally {
          this.pending = false;
        }
      } else await this.save(body);
      if (active(id)) {
        for (const control of controls) control.disabled = false;
        submit.disabled = !qr.value.trim();
      }
    };
    this.dialog.replaceChildren(f);
    this.dialog.showModal();
  }
}
if (!customElements.get("matter-keeper-panel"))
  customElements.define("matter-keeper-panel", Keeper);
