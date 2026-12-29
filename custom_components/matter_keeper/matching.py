"""Reconcile commissioned nodes. A radio observation alone never moves a light."""

import asyncio
import time

from homeassistant.helpers import entity_registry as er

from .model import Rejected

REVIEW = "Check identity in Matter"
# Positive evidence of an unsafe result must survive a restart and must never
# enter the legacy reconciliation path, even if a conflicting node disappears.
MANUAL = f"{REVIEW} (manual)"


def related(row, nodes):
    """Return all nodes sharing a hardware address, even conflicting products."""
    if not row.hardware:
        return set()
    return {n for n, data in nodes.items() if data.get("hardware") == row.hardware}


def owned(rows, row):
    return {
        n
        for other in rows
        if other is not row
        for n in [other.node, *other.previous, other.candidate]
        if n
    }


def accept_result(row, node, key, uid, hardware, before, nodes, rows):
    """Revalidate the radio result against live inventory. Return fast-handoff eligibility."""
    row.hold = MANUAL
    if node in before or node in owned(rows, row) or node in row.previous or key != row.key[:2]:
        return False
    current = nodes.get(node)
    if current and (
        current["key"] != key
        or current.get("custom")
        or current.get("area")
        or (uid and current.get("uid") and current["uid"] != uid)
        or (hardware and current.get("hardware") and current["hardware"] != hardware)
    ):
        return False
    if row.node is not None:
        old = nodes.get(row.node)
        prior = before.get(row.node)
        if (
            not old
            or not prior
            or old["online"]
            or any(old.get(k) != prior.get(k) for k in ("key", "hardware", "uid", "created"))
            or any(nodes.get(n, {}).get("online") for n in row.previous)
            or (hardware and old.get("hardware") and old["hardware"] != hardware)
        ):
            return False
    if hardware:
        # A first scan can recover one offline predecessor. It must have been
        # present and offline before the attempt, not appeared during it.
        peers = {n for n, d in nodes.items() if n != node and d.get("hardware") == hardware}
        prior_peers = {n for n, d in before.items() if d.get("hardware") == hardware}
        if peers != prior_peers or any(
            before[n]["online"]
            or nodes[n]["online"]
            or nodes[n]["key"] != key
            or before[n].get("uid") != nodes[n].get("uid")
            for n in peers
        ):
            return False
        if row.node is not None and peers - {row.node, *row.previous}:
            return False
        if row.node is None and (len(peers) > 1 or peers & owned(rows, row)):
            return False

    adopt(row, node, key, uid, hardware, nodes, rows)
    # Matter's response can precede its node-added event. Preserve a valid
    # response but never shorten the interval without live corroboration.
    return bool(
        not row.hold
        and current
        and current["online"]
        and (uid or hardware)
        and (not uid or uid == current.get("uid"))
        and (not hardware or hardware == current.get("hardware"))
    )


def adopt(row, node, key, uid, hardware, nodes, rows):
    """Bind the result of commissioning with this code. Avoid ambiguous ownership."""
    row.candidate = node
    row.hold = REVIEW
    taken = owned(rows, row)
    if not node or key != row.key[:2] or node in taken or node in row.previous:
        return
    old = nodes.get(row.node)
    if row.node is not None:
        if not old or old["online"] or old["key"] != key or (row.uid and row.uid != old["uid"]):
            return
        if row.hardware and old.get("hardware") != row.hardware:
            return
        row.hardware = old.get("hardware", "")
        if related(row, nodes) - {node, row.node, *row.previous}:
            return
    elif hardware:
        # A first scan can belong to a reset device already in HA. Recover its
        # identity only after Matter Server has accepted the saved setup code.
        others = [n for n, d in nodes.items() if d.get("hardware") == hardware and n != node]
        if len(others) > 1:
            return
        if others:
            prior = others[0]
            old = nodes[prior]
            if row.light_id or prior in taken or old["online"] or old["key"] != key:
                return
            row.node = prior
            row.uid = old["uid"]
            row.hardware = hardware
            if row.auto:
                row.name = old["name"]
                row.area = old["area"]
    if old and old.get("custom") and hardware and hardware == row.hardware:
        # A user may rename or move the light in Home Assistant between resets.
        row.name, row.area = old["name"], old["area"]
    if row.auto and row.node is None:
        row.name = nodes.get(node, {}).get("name") or f"Matter device {node}"
    row.success(node, key, uid, time.time(), hardware)


def reconcile(row, nodes, rows):
    """Revisit a completed attempt after the controller's inventory has caught up."""
    if not row.enabled or row.hold != REVIEW:
        return False
    old = nodes.get(row.node)
    if row.node is not None and (not row.recovery or not old or old["online"]):
        return False
    target = row.candidate
    if target is None:
        # v1.0.x didn't keep the result node. Require an exact, unique hardware
        # match created inside this attempt, before the next queued attempt.
        if not old or not old.get("hardware") or not row.tries:
            return False
        end = min(
            [row.updated + 245, *(r.updated for r in rows if r.updated > row.updated and r.tries)]
        )
        candidates = [
            n
            for n, d in nodes.items()
            if n != row.node
            and n not in row.previous
            and d.get("hardware") == old["hardware"]
            and row.updated <= d.get("created", 0) <= end
        ]
        if len(candidates) != 1:
            return False
        target = candidates[0]
    new = nodes.get(target)
    if not new or not new.get("hardware") or new.get("custom") or new.get("area"):
        return False
    if old and (not old.get("hardware") or old["hardware"] != new["hardware"]):
        return False
    before = (row.node, row.candidate, row.hardware, row.hold)
    adopt(row, target, new["key"], new["uid"], new["hardware"], nodes, rows)
    return before != (row.node, row.candidate, row.hardware, row.hold)


def light(registry, device, entry_id):
    lights = [
        e
        for e in er.async_entries_for_device(registry, device.id, include_disabled_entities=True)
        if e.platform == "matter"
        and e.config_entry_id == entry_id
        and e.entity_id.startswith("light.")
    ]
    if len(lights) > 1:
        raise Rejected(
            "This device has multiple Matter lights. Check the light IDs in Home Assistant."
        )
    if lights and (lights[0].disabled or lights[0].device_id != device.id):
        raise Rejected("Check the disabled light or its device assignment in Home Assistant.")
    return lights[0] if lights else None


async def wait_free(hass, entity_id):
    for _ in range(40):
        if hass.states.get(entity_id) is None:
            return True
        await asyncio.sleep(0.05)
    return False
