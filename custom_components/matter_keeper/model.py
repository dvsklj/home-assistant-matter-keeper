"""Matter onboarding records and rules. Only a QR payload can arm a record."""

import base64
import time
import uuid
from dataclasses import dataclass, field
from functools import cached_property

ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ-."
SERVICE = "0000fff6-0000-1000-8000-00805f9b34fb"
LIMIT = 3
FRESH = 30
SETTLE = 180


def wifi_id(attrs):
    """Only one unambiguous factory Wi-Fi address from Matter General Diagnostics."""
    interfaces = attrs.get("0/51/0")
    if not isinstance(interfaces, list):
        return ""
    addresses = set()
    for item in interfaces:
        if not isinstance(item, dict):
            continue
        if item.get("7", item.get(7)) != 1:
            continue
        raw = item.get("4", item.get(4))
        if isinstance(raw, str):
            try:
                raw = base64.b64decode(raw, validate=True)
            except ValueError:
                return ""
        if not isinstance(raw, bytes) or len(raw) != 6 or not any(raw) or raw[0] & 3:
            return ""
        addresses.add(raw.hex())
    return addresses.pop() if len(addresses) == 1 else ""


class Rejected(ValueError):
    """Fixed messages only. The API can display them."""


def parse_qr(text):
    """Read the fixed Matter QR header. Keep optional TLV for the controller."""
    if not isinstance(text, str) or not text.startswith("MT:") or not 22 <= len(text) <= 512:
        raise Rejected("Use the full Matter QR code beginning with MT.")
    raw = bytearray()
    for i in range(3, len(text), 5):
        part = text[i : i + 5]
        size = {5: 3, 4: 2, 2: 1}.get(len(part))
        if not size or any(c not in ALPHABET for c in part):
            raise Rejected("Invalid Matter QR format.")
        num = sum(ALPHABET.index(c) * 38**j for j, c in enumerate(part))
        if num >= 1 << (size * 8):
            raise Rejected("Invalid Matter QR data.")
        raw.extend(num.to_bytes(size, "little"))
    if len(raw) > 11 and (len(raw) < 13 or raw[11] != 0x15 or raw[-1] != 0x18):
        raise Rejected("Invalid optional Matter data.")
    head = int.from_bytes(raw[:11], "little")
    if len(raw) < 11 or head & 7 or head >> 84 or (head >> 35) & 3 or not (head >> 37) & 2:
        raise Rejected("Use a standard Matter device that supports Bluetooth setup.")
    pin = (head >> 57) & 0x7FFFFFF
    if not 1 <= pin <= 99999998 or pin in (12345678, 87654321) or pin % 11111111 == 0:
        raise Rejected("Invalid Matter setup code.")
    vendor, product = (head >> 3) & 65535, (head >> 19) & 65535
    if not vendor or not product:
        raise Rejected("Missing manufacturer or product number.")
    return vendor, product, (head >> 45) & 4095


def scan(infos, now, strengths=None):
    """Keep distinct Bluetooth addresses. Never merge ambiguous devices."""
    seen = {}
    for info in infos:
        payload = info.service_data.get(SERVICE, b"")
        if (
            not 0 <= now - info.time <= FRESH
            or len(payload) != 8
            or payload[0]
            or payload[2] & 0xF0
        ):
            continue
        disc = int.from_bytes(payload[1:3], "little")
        identity = (
            int.from_bytes(payload[3:5], "little"),
            int.from_bytes(payload[5:7], "little"),
            disc,
        )
        seen.setdefault(disc, {})[info.address] = identity
        power = getattr(info, "rssi", None)
        if strengths is not None and isinstance(power, int) and -127 <= power < 0:
            strengths[disc, info.address] = power
    return seen


@dataclass
class Record:
    name: str
    area: str
    qr: str = field(repr=False)
    recovery: bool = False
    node: int | None = None
    uid: str = ""
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    tries: int = 0
    due: float = 0
    hold: str = ""
    previous: list[int] = field(default_factory=list)
    updated: float = field(default_factory=time.time)
    metadata_pending: bool = False
    enabled: bool = True
    hardware: str = field(default="", repr=False)
    auto: bool = False
    candidate: int | None = None
    light_id: str = ""
    light_issue: bool = False
    unplaced: bool = False
    # Encrypted recovery evidence for a single in-flight setting ID transfer.
    pending_setting: dict[str, str] = field(default_factory=dict, repr=False)

    @cached_property
    def key(self):
        # A saved label never changes. Keep only the public matching fields here.
        return parse_qr(self.qr)

    def state(self, nodes, seen, now):
        if self.hold:
            return self.hold
        if not self.enabled:
            return "Paused"
        if self.node is not None:
            current = nodes.get(self.node)
            if current is None or current["key"] != self.key[:2]:
                return "Check original device"
            if self.uid and current.get("uid") != self.uid:
                return "Check original device"
            if self.hardware and current.get("hardware") != self.hardware:
                return "Check original device"
            if current["online"]:
                return "Online"
            if not self.recovery:
                return "Offline"
        if self.tries >= LIMIT:
            return "Retry limit"
        if now < self.due:
            return "Cooling down"
        signals = seen.get(self.key[2], {})
        if not signals:
            return "Waiting for Bluetooth" if self.node is None else "Watching for reset"
        if len(signals) != 1 or self.key not in signals.values():
            return "Conflicting signal"
        return "Ready"

    def begin(self, now):
        self.tries += 1
        self.updated = now
        self.hold = "Check interrupted attempt"
        self.due = now + 180 * 2 ** (self.tries - 1)

    def success(self, node, key, uid, now, hardware=""):
        same_hardware = bool(self.hardware and hardware == self.hardware)
        if (
            not node
            or key != self.key[:2]
            or (self.hardware and not same_hardware)
            or (self.uid and self.uid != uid and not same_hardware)
        ):
            self.hold = "Check identity in Matter"
            self.candidate = node
            return
        if self.node and self.node != node:
            self.previous.append(self.node)
        if self.auto:
            self.unplaced = self.node is None and not self.light_id
        self.node = node
        self.uid = uid
        self.hardware = hardware
        self.auto = False
        self.candidate = None
        self.tries = 0
        self.hold = ""
        self.due = now + SETTLE
        self.updated = now
        self.metadata_pending = not self.unplaced or bool(self.area)
