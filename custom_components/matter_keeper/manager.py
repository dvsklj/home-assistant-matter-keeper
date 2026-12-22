"""One controller, one queue. No event or service carries a credential."""

import asyncio
import copy
import time

from homeassistant.components import bluetooth
from homeassistant.components.matter.helpers import get_node_device_identifier
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from .matching import adopt, light, reconcile, restore_light
from .model import LIMIT, Record, Rejected, parse_qr, scan, wifi_id
from .placement import choices, place

DOMAIN = "matter_keeper"


def identity(attrs):
    return (attrs.get("0/40/2"), attrs.get("0/40/4")), str(attrs.get("0/40/18") or "")


class Manager:
    def __init__(self, hass, entry, vault):
        self.hass = hass
        self.entry = entry
        self.vault = vault
        self.lock = asyncio.Lock()
        self.rows = []
        self.paused = False
        self.deadline = 0
        self.busy = ""
        self.error = ""
        self.last = 0
        self.closed = False
        self.broken = False
        self.identifying = None

    async def open(self):
        self.rows, self.paused, self.deadline = await self.hass.async_add_executor_job(
            self.vault.load
        )

        self.plan_issue = ""
        try:
            self.positions = await self.hass.async_add_executor_job(self.vault.positions)
        except ValueError, OSError, RecursionError:
            self.positions = {}
            self.plan_issue = (
                "Positions unavailable. Check positions.json and reload Matter Keeper."
            )

    async def save(self):
        try:
            await self.hass.async_add_executor_job(
                self.vault.write, self.rows, self.paused, self.deadline
            )
        except Exception:
            self.broken = True
            raise Rejected("Storage unavailable. Pairing is suspended.") from None

    def connection(self):
        entries = self.hass.config_entries.async_loaded_entries("matter")
        if len(entries) != 1:
            raise Rejected("A single running Matter controller is required.")
        entry = entries[0]
        client = entry.runtime_data.adapter.matter_client
        if not client.connection.connected or not client.server_info:
            raise Rejected("Waiting for Matter Server.")
        return entry, client

    def device(self, entry, client, node_id):
        return dr.async_get(self.hass).async_get_device_by_identifier(
            get_node_device_identifier(client.server_info, node_id), entry.entry_id
        )

    def inventory(self):
        entry, client = self.connection()
        nodes = {}
        for node in client.get_nodes():
            data = node.node_data
            key, uid = identity(data.attributes)
            if data.is_bridge or not all(key):
                continue
            device = self.device(entry, client, node.node_id)
            title = (device.name_by_user or device.name) if device else ""
            nodes[node.node_id] = dict(
                name=title or data.attributes.get("0/40/3") or f"Node {node.node_id}",
                area=(device.area_id or "") if device else "",
                key=key,
                uid=uid,
                hardware=wifi_id(data.attributes),
                created=device.created_at.timestamp()
                if device and getattr(device, "created_at", None)
                else 0,
                custom=bool(device and device.name_by_user),
                online=node.available,
            )
        return nodes

    def areas(self):
        return {area.id: area.name for area in ar.async_get(self.hass).async_list_areas()}

    def observe(self):
        infos = bluetooth.async_discovered_service_info(self.hass, connectable=True)
        return scan(infos, bluetooth.MONOTONIC_TIME())

    def status(self):
        _, client = self.connection()
        info = client.server_info
        nodes = self.inventory()
        seen = self.observe()
        now = time.time()
        used = {n for r in self.rows for n in [r.node, r.candidate, *r.previous]}
        saved = []
        for r in self.rows:
            state = "Pairing" if self.busy == r.id else r.state(nodes, seen, now)
            saved.append(
                dict(
                    id=r.id,
                    name=r.name,
                    area=r.area,
                    node=r.node,
                    previous=r.previous,
                    tries=r.tries,
                    due=r.due,
                    updated=r.updated,
                    enabled=r.enabled,
                    recovery=r.recovery,
                    state=state,
                    metadata_pending=r.metadata_pending,
                    light_issue=r.light_issue,
                    auto=r.auto,
                    positions=choices(self, r),
                    ready_to_place=bool(
                        r.unplaced
                        and state == "Online"
                        and (r.uid or r.hardware)
                        and not r.metadata_pending
                        and not self.paused
                    ),
                    candidate=r.candidate,
                    held=bool(r.hold or r.tries >= LIMIT),
                )
            )
        return dict(
            saved=saved,
            positions=[
                dict(slot=target, name=item["name"], area=item["area"], row=item["row"])
                for target, item in self.positions.items()
                if not any(r.light_id == target for r in self.rows)
            ],
            available=[
                dict(node=n, name=d["name"], area=d["area"], online=d["online"])
                for n, d in nodes.items()
                if n not in used
            ],
            areas=self.areas(),
            paused=self.paused,
            last=self.last,
            issue="Storage unavailable" if self.broken else self.error or self.plan_issue,
            signals=sum(map(len, seen.values())),
            wifi=info.wifi_credentials_set,
            thread=info.thread_credentials_set,
            bluetooth=info.ble_proxy_enabled or info.bluetooth_enabled,
        )

    def select(self, id):
        for row in self.rows:
            if row.id == id:
                return row
        raise Rejected("Refresh the device list.")

    def update(self, body):
        action = body.get("action")
        if action == "pause" and type(body.get("value")) is bool:
            self.paused = body["value"]
            return
        if action == "add":
            if len(self.rows) >= 256:
                raise Rejected("The vault is full.")
            qr = body.get("qr")
            key = parse_qr(qr)
            if any(row.key[2] == key[2] for row in self.rows):
                raise Rejected(
                    "A device already uses this pairing identifier. Use the Matter app for this device."
                )
            node = body.get("node")
            existing = {}
            if node is not None:
                if type(node) is not int or any(
                    node in [r.node, r.candidate, *r.previous] for r in self.rows
                ):
                    raise Rejected("Check the original node.")
                existing = self.inventory().get(node, {})
                if existing.get("key") != key[:2]:
                    raise Rejected("This QR code does not match the selected product.")
            auto = node is None and body.get("auto") is True
            name = body.get("name", existing.get("name", ""))
            if auto:
                used = {r.name for r in self.rows}
                name = next(
                    label for i in range(1, 258) if (label := f"Unassigned code {i}") not in used
                )
            area = body.get("area", existing.get("area", ""))
            slot = body.get("slot", "")
            if not isinstance(slot, str):
                raise Rejected("Invalid light position.")
            if slot:
                position = self.positions.get(slot)
                if (
                    not position
                    or node is not None
                    or auto
                    or any(r.light_id == slot for r in self.rows)
                ):
                    raise Rejected("This position is unavailable. Refresh the panel.")
                if tuple(position["product"]) != key[:2]:
                    raise Rejected("This label is for a different product.")
                if er.async_get(self.hass).async_get(slot) or self.hass.states.get(slot):
                    raise Rejected("A light already uses this position. Check Home Assistant.")
                name, area = position["name"], position["area"]
            if not isinstance(name, str) or not 1 <= len(name.strip()) <= 100:
                raise Rejected("Use a device name of 1 to 100 characters.")
            if not isinstance(area, str) or (area and area not in self.areas()):
                raise Rejected("Select an existing Home Assistant area.")
            self.rows.append(
                Record(
                    name.strip(),
                    area,
                    qr,
                    body.get("recovery") is True,
                    node,
                    existing.get("uid", ""),
                    hardware=existing.get("hardware", ""),
                    auto=auto,
                    light_id=slot,
                )
            )
            return
        row = self.select(body.get("id"))
        if action == "forget":
            self.rows.remove(row)
        elif action in ("enabled", "recovery") and type(body.get("value")) is bool:
            setattr(row, action, body["value"])
        elif action == "retry" and (row.hold or row.tries >= LIMIT):
            if row.hold == "Check identity in Matter":
                raise Rejected(
                    "Inspect the new node in Matter. Forget this record before linking it again."
                )
            row.hold = ""
            row.tries = 0
            row.due = time.time() + 30
        else:
            raise Rejected("Unsupported change.")

    async def change(self, body):
        if self.closed or self.broken or self.lock.locked():
            raise Rejected("Busy or unavailable. Refresh and try again.")
        if body.get("action") in ("blink", "assign"):
            async with self.lock:
                return await place(self, body)
        if self.busy and (body.get("action") != "add" or body.get("node") is not None):
            raise Rejected("Pairing in progress. Try again after this attempt.")
        async with self.lock:
            before = (copy.deepcopy(self.rows), self.paused)
            try:
                self.update(body)
                await self.save()
            except Exception:
                self.rows, self.paused = before
                raise

    async def apply_metadata(self, row, entry, client, nodes):
        device = self.device(entry, client, row.node)
        if not device:
            return
        if row.previous and row.hardware:
            await restore_light(self, row, entry, client, nodes, device)
        elif row.light_id and not row.previous:
            registry = er.async_get(self.hass)
            current = light(registry, device, entry.entry_id)
            if not current:
                row.light_issue = True
                return
            if current.entity_id != row.light_id:
                try:
                    registry.async_update_entity(current.entity_id, new_entity_id=row.light_id)
                except ValueError:
                    row.light_issue = True
                    return
            row.light_issue = False
        changes = {"name_by_user": row.name}
        if row.area and row.area in self.areas():
            changes["area_id"] = row.area
        dr.async_get(self.hass).async_update_device(device.id, **changes)
        row.metadata_pending = False
        await self.save()

    async def tick(self, *_):
        if self.closed or self.broken or self.lock.locked() or self.busy:
            return
        try:
            async with self.lock:
                entry, client = self.connection()
                info = client.server_info
                nodes = self.inventory()
                signals = self.observe()
                self.last = time.time()
                self.error = ""
                if self.paused:
                    return
                for row in self.rows:
                    if reconcile(row, nodes, self.rows):
                        await self.save()
                    if row.enabled and row.metadata_pending and row.node in nodes:
                        current = nodes[row.node]
                        if (
                            current["key"] == row.key[:2]
                            and (not row.uid or current["uid"] == row.uid)
                            and (not row.hardware or current.get("hardware") == row.hardware)
                        ):
                            await self.apply_metadata(row, entry, client, nodes)
                if not (info.bluetooth_enabled or info.ble_proxy_enabled) or not (
                    info.wifi_credentials_set or info.thread_credentials_set
                ):
                    self.error = "Check Bluetooth and network credentials in Matter Server."
                    return
                if self.last < self.deadline:
                    return
                for row in sorted(self.rows, key=lambda r: r.updated):
                    if not row.metadata_pending and row.state(nodes, signals, self.last) == "Ready":
                        self.busy = row.id
                        row.begin(self.last)
                        self.deadline = self.last + 30
                        # Commit before the radio request. A crash requires human review.
                        await self.save()
                        break
                else:
                    return
            # Keep enrollment open for the next unassigned code while the radio is busy.
            await self.attempt(row.qr, client, nodes)
        except Rejected as exc:
            self.error = str(exc)
        except Exception:
            self.error = "Scan unavailable. Check Matter Server and Bluetooth."
        finally:
            self.busy = ""

    async def attempt(self, qr, client, nodes):
        result = None
        hold = "Check interrupted attempt"
        try:
            async with asyncio.timeout(240):
                result = await client.commission_with_code(qr, network_only=False)
        except TimeoutError:
            hold = "Check timeout in Matter"
        except Exception:
            # Never log or persist the upstream error. It may echo the payload.
            hold = ""
        async with self.lock:
            if self.broken:
                return
            row = self.select(self.busy)
            if result is None:
                row.hold = hold
            else:
                attrs = result.attributes
                adopt(row, result.node_id, *identity(attrs), wifi_id(attrs), nodes, self.rows)
            await self.save()
