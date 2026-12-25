// All user-supplied values are rendered with textContent.
import { openPhoto, photoCode, frameCode } from "./scanner.js?v=1.1.0";
const el = (tag, text, cls) => {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;
  if (cls) e.className = cls;
  return e;
};
const button = (text, handler, cls) => {
  const b = el("button", text, cls);
  b.type = "button";
  b.onclick = handler;
  return b;
};
const styles = `
:host{
  --page:var(--primary-background-color,#f3f6f6);
  --paper:var(--card-background-color,#fcfefe);
  --ink:var(--primary-text-color,#182c2a);
  --muted:color-mix(in srgb,var(--ink) 76%,var(--paper));
  --line:color-mix(in srgb,var(--ink) 17%,var(--paper));
  --accent:#087360;
  --good:color-mix(in srgb,#00a980 42%,var(--ink));
  --warn:color-mix(in srgb,#e88400 45%,var(--ink));
  --bad:color-mix(in srgb,#e02937 62%,var(--ink));
  --soft:color-mix(in srgb,#10b992 8%,var(--paper));
  display:block;height:100%;overflow:auto;background:var(--page);color:var(--ink);
  font:15px/1.5 var(--ha-font-family-body,"Avenir Next","Segoe UI",sans-serif);
  container-type:inline-size;
}
*{box-sizing:border-box}
main{width:min(920px,100%);margin:auto;padding:calc(20px + env(safe-area-inset-top,0px)) 16px calc(64px + env(safe-area-inset-bottom,0px))}
header,.row,.actions,.strip,.toolbar{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
h1,h2,h3,p{margin:0;text-wrap:pretty}
h1{font-size:clamp(22px,4cqw,30px);letter-spacing:-.7px;font-weight:650;line-height:1.2}
h2{font-size:19px;letter-spacing:-.25px;margin:28px 0 12px}
h3{margin:16px 0 8px;font-size:15px}
p,.muted{color:var(--muted);font-size:14px}
.lead{flex:1;min-width:132px;overflow-wrap:anywhere}
button,select,input{font:inherit;border:1px solid var(--line);border-radius:10px;padding:10px 12px;background:var(--paper);color:inherit;min-height:44px}
button{cursor:pointer;font-size:14px;font-weight:600;touch-action:manipulation;overflow-wrap:anywhere}
button:disabled{opacity:.55;cursor:default}
button:not(:disabled):hover{border-color:var(--good);box-shadow:inset 0 0 0 1px var(--good)}
button:not(:disabled):active{opacity:.78}
:focus-visible{outline:3px solid var(--good);outline-offset:2px}
.primary{color:#f7fffc;background:var(--accent);border-color:var(--accent)}
.menu,.help{background:transparent;border-color:transparent;padding:8px;min-width:44px}
.menu{font-size:19px;margin-inline-start:-8px}
header{gap:8px}
header .lead{min-width:0}
header .lead p{margin-top:4px}
.actions{gap:8px}
header .actions{width:100%;flex-wrap:nowrap}
header .actions button{flex-grow:1;padding:8px}
header .lead p{font-variant-numeric:tabular-nums}
header .actions .primary{flex-grow:2}
.strip{gap:6px 16px;margin-top:16px;border-block:1px solid var(--line);padding:12px 0;color:var(--muted);font-size:14px}
.good,.status::before{color:var(--good)}
.strip .good::before,.status::before{content:"";display:inline-block;width:8px;height:8px;margin-right:7px;border-radius:50%;background:currentColor;vertical-align:1px}
.list{border:1px solid var(--line);border-radius:14px;background:var(--paper)}
.row{padding:12px 14px;gap:8px 12px}
.row+.row{border-top:1px solid var(--line)}
.row b{font-size:16px;font-weight:600}
.row .lead p{margin-top:2px}
.status{font-size:14px;font-weight:600;color:var(--good);overflow-wrap:anywhere}
.waiting,.waiting::before{color:var(--muted)}
.attention,.attention::before{color:var(--warn)}
.warn{color:var(--warn);background:color-mix(in srgb,#df8100 10%,var(--paper));padding:10px 12px;border-radius:8px;font-size:14px;margin:12px 0}
details{width:100%}
summary{cursor:pointer;font-size:14px;color:var(--muted);padding:11px 0;min-height:44px}
details .actions{margin:12px 0}
details p{overflow-wrap:anywhere}
.row:has(details){padding-bottom:4px;row-gap:0}
.setup{margin-top:20px;background:var(--soft);border:1px solid var(--line);border-radius:14px;padding-block:16px}
.setup p{margin-top:4px}
.setup .lead{min-width:min(100%,240px)}
.setup button{flex:1 0 auto}
.setup .progress{color:var(--good);font-weight:600;margin-top:8px}
dialog{background:var(--paper);color:inherit;border:1px solid var(--line);border-radius:18px;width:min(470px,94vw);max-width:96vw;padding:18px;max-height:90dvh;overflow:auto;overflow-wrap:anywhere;overscroll-behavior:contain}
dialog::backdrop{background:#10232999}
dialog h2{margin:0 0 8px;font-size:22px}
form h2{margin:0}
dialog>.actions{margin-top:20px}
dialog .actions button{flex-grow:1}
.places,.scans{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
.places button{padding:10px 6px}
form{display:grid;grid-template-columns:minmax(0,1fr);gap:12px}
label{display:grid;gap:4px;font-size:14px;font-weight:550}
input,select{width:100%;min-width:0;font-size:16px;font-weight:400}
input[type=checkbox]{width:20px;height:20px;min-height:20px;accent-color:var(--accent);flex-shrink:0}
.preview,video{display:block;max-width:100%;max-height:38dvh;margin:auto;border-radius:8px}
.preview{cursor:crosshair;touch-action:manipulation}
video{width:min(100%,36dvh);aspect-ratio:1;object-fit:cover}
.check{display:flex;align-items:center;gap:8px;min-height:44px}
[hidden]{display:none!important}.danger{color:var(--bad)}
@container (min-width:620px){
  main{padding-inline:28px;padding-top:32px}
  .row{padding-inline:20px;padding-block:16px}
  .setup button{flex:none}
  header .actions{width:auto}
  header .actions button{padding:10px 14px}
  .row:has(details){display:grid;grid-template-columns:minmax(0,1fr) auto 148px;align-items:start;gap:4px 24px;padding-bottom:12px}
  .row .status{padding-block:11px}
  .row details[open]{grid-column:1/-1}
  .row:has(details[open]) .status{grid-column:2/-1}
  dialog{padding:24px}
}
@media (prefers-reduced-motion:no-preference){
  button{transition:opacity 150ms,border-color 150ms}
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
        clock.textContent = "Pairing · " + seconds + " s";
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
    const open = new Set(
      [...m.querySelectorAll("details[open]")].map((e) => e.parentNode.dataset.key),
    );
    const focus = this.shadowRoot.activeElement;
    const scope = focus?.closest("[data-key]")?.dataset.key;
    m.replaceChildren();
    const header = el("header"),
      lead = el("div", undefined, "lead"),
      actions = el("div", undefined, "actions");
    const menu = button("☰", () =>
      this.dispatchEvent(new CustomEvent("hass-toggle-menu", { bubbles: true, composed: true })),
    );
    menu.className = "menu";
    menu.setAttribute("aria-label", "Toggle sidebar");
    lead.append(
      el("h1", "Matter Keeper"),
      el("p", data.paused ? "Automatic pairing paused" : "Listening for Matter devices"),
    );
    actions.append(
      button(data.paused ? "Resume" : "Pause", () =>
        this.save({ action: "pause", value: !data.paused }),
      ),
      button("Add device", () => this.enroll()),
      button("Scan codes", () => this.enroll(null, true), "primary"),
    );
    header.append(
      menu,
      lead,
      button("Help", () => this.help(), "help"),
      actions,
    );
    m.append(header);
    const strip = el("div", undefined, "strip");
    for (const [label, ready, off] of [
      ["Bluetooth", data.bluetooth, "off"],
      ["Wi-Fi", data.wifi, "missing"],
      ["Thread", data.thread, "unset"],
    ]) {
      strip.append(
        el(
          "span",
          label + " " + (ready ? (label === "Bluetooth" ? "ready" : "saved") : off),
          ready ? "good" : "",
        ),
      );
    }
    this.checked = el("span");
    strip.append(
      el("span", data.signals === 1 ? "1 pairing signal" : data.signals + " pairing signals"),
      this.checked,
    );
    m.append(strip);
    const pairing = data.saved.find((row) => row.state === "Pairing");
    const queued = data.saved.filter((row) => row.queue);
    if (pairing || queued.length) {
      const first = queued.find((row) => row.queue === 1);
      const activity = el(
        "p",
        [
          pairing && "Pairing " + pairing.name,
          first && "Up next — " + first.name,
          queued.length > 1 && queued.length + " queued",
        ]
          .filter(Boolean)
          .join(" · "),
        "row setup",
      );
      activity.setAttribute("role", "status");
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
    const group = (title, rows, saved) => {
      m.append(el("h2", title + " · " + rows.length));
      const list = el("div", undefined, "list");
      if (!rows.length)
        list.append(
          el(
            "p",
            "Use Add device for a new bulb or save the original QR code beside a paired device.",
            "row",
          ),
        );
      for (const row of rows) {
        const line = el("div", undefined, "row"),
          caption = el("div", undefined, "lead");
        line.dataset.key = saved ? row.id : "node-" + row.node;
        caption.append(
          el("b", row.name),
          el(
            "p",
            [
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
              .join(" · "),
          ),
        );
        line.append(caption);
        if (!saved) line.append(button("Save QR", () => this.enroll(row)));
        else {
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
                : row.state;
          const status = el(
            "span",
            state,
            attention ? "status attention" : state === "Online" ? "status" : "status waiting",
          );
          if (state === "Pairing" && row.updated) status.dataset.start = row.updated;
          line.append(status);
          const extra = el("details"),
            act = el("div", undefined, "actions");
          const summary = el("summary", "Manage device");
          extra.open = open.has(line.dataset.key);
          summary.setAttribute("aria-label", "Manage device " + row.name);
          extra.append(summary);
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
      const queued = data.saved.filter((r) => r.auto).length;
      const pending = data.saved.filter((r) => r.positions?.length);
      const ready = pending.filter((r) => r.ready_to_place).length;
      info.append(
        el("b", "Place your lights"),
        el(
          "p",
          ready
            ? "Watch for two blinks, then select the position. The next bulb blinks automatically."
            : "Use Scan codes in any order. Once a bulb pairs, blink it to choose its position. You can also scan by position below.",
        ),
      );
      if (queued || pending.length)
        info.append(
          el(
            "p",
            ready + " ready · " + queued + " queued · " + (pending.length - ready) + " waiting",
            "progress",
          ),
        );
      const guide = button("Blink & assign", () => this.placement(), "primary");
      guide.disabled = !ready;
      banner.append(info, guide);
      m.append(banner);
      m.append(el("h2", "Ready to scan · " + data.positions.length));
      for (const row of new Set(data.positions.map((p) => p.row))) {
        const list = el("div", undefined, "list");
        m.append(el("h3", row), list);
        for (const pos of data.positions.filter((p) => p.row === row)) {
          const line = el("div", undefined, "row"),
            caption = el("div", undefined, "lead");
          line.dataset.key = pos.slot;
          caption.append(el("b", pos.name), el("p", data.areas[pos.area]));
          line.append(
            caption,
            button("Scan QR", () => this.enroll(pos)),
          );
          list.append(line);
        }
      }
    }
    group("Saved devices", data.saved, true);
    if (data.available.length) group("Already in Matter", data.available, false);
    if (focus)
      [...m.querySelectorAll("button,summary")]
        .find(
          (item) =>
            item.closest("[data-key]")?.dataset.key === scope &&
            item.tagName === focus.tagName &&
            item.textContent === focus.textContent,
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
    f.append(heading);
    const guidance = this.data.positions?.length
      ? " Choose Done, then Blink & assign to place new lights once paired."
      : "";
    f.append(
      el(
        "p",
        auto
          ? "Scan one label at a time in any order. Saving starts pairing when the device is ready." +
              guidance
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
    const area = field(auto ? "Room for new devices only" : "Room", el("select"));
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
    const start = button(live ? "Scan live" : "Take photo", () =>
      live ? startStream() : camera.click(),
    );
    scans.append(
      start,
      button("Choose photo", () => photo.click()),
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
    const feedback = (this.feedback = el(
      "p",
      "Photos stay on this device. Use one Matter label per photo.",
    ));
    feedback.setAttribute("role", "status");
    f.append(feedback);
    const actions = el("div", undefined, "actions"),
      submit = el(
        "button",
        auto ? "Save & scan next" : device && !device.slot ? "Save code" : "Save and pair",
        "primary",
      );
    submit.type = "submit";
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
    const note = (msg, warn = false) => {
      feedback.textContent = msg;
      feedback.className = warn ? "warn" : "";
    };
    const stop = () => {
      version++;
      clearTimeout(timer);
      stream?.getTracks().forEach((t) => t.stop());
      stream = null;
      video.srcObject = null;
      video.hidden = true;
      start.textContent = live ? "Scan live" : "Take photo";
      source?.close?.();
      source = null;
      preview.hidden = true;
      preview.width = preview.height = 0;
      submit.disabled = false;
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
      note(
        auto
          ? "Matter QR recognized. Save to queue this code."
          : device?.slot
            ? "Matter QR recognized. Check the position before saving."
            : "Matter QR recognized. Check the name and room.",
      );
    };
    const read = async (id, focus) => {
      submit.disabled = true;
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
        note(err.message || "Try another photo.", true);
        submit.disabled = false;
      }
    };
    preview.onclick = (e) => {
      if (!source || submit.disabled) return;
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
          note(err.message, true);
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
            if (active(id)) note("Show only one label, or choose a photo.", true);
          }
          if (active(id)) timer = setTimeout(tick, 220);
        };
        tick();
      } catch {
        if (active(id)) {
          stop();
          note("Camera unavailable. Choose a photo or paste the full code.", true);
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
            note("Saved " + ++count + " this session. Scan the next label or choose Done.");
          }
        } catch (err) {
          if (active(id))
            note(err?.body?.error || "Could not save this code. Check your connection.", true);
        } finally {
          this.pending = false;
        }
      } else await this.save(body);
      if (active(id)) {
        for (const control of controls) control.disabled = false;
        submit.disabled = false;
      }
    };
    this.dialog.replaceChildren(f);
    this.dialog.showModal();
  }
}
if (!customElements.get("matter-keeper-panel"))
  customElements.define("matter-keeper-panel", Keeper);
