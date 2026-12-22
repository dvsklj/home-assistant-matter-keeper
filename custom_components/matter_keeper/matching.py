"""Reconcile commissioned nodes. A radio observation alone never moves a light."""

import asyncio
import time

from homeassistant.helpers import entity_registry as er

REVIEW = "Check identity in Matter"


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
        for e in er.async_entries_for_device(registry, device.id)
        if e.platform == "matter"
        and e.config_entry_id == entry_id
        and e.entity_id.startswith("light.")
    ]
    return lights[0] if len(lights) == 1 else None


async def wait_free(hass, entity_id):
    for _ in range(40):
        if hass.states.get(entity_id) is None:
            return True
        await asyncio.sleep(0.05)
    return False


async def restore_light(keeper, row, entry, client, nodes, device):
    """Preserve the single main light ID and keep the prior registry entry intact."""
    if not row.previous or not row.hardware:
        return
    prior = row.previous[-1]
    old = nodes.get(prior)
    if (
        not old
        or old["online"]
        or old.get("hardware") != row.hardware
        or old["key"] != row.key[:2]
        or related(row, nodes) - {row.node, *row.previous}
    ):
        row.light_issue = True
        return
    previous_device = keeper.device(entry, client, prior)
    if not previous_device or previous_device.id == device.id:
        row.light_issue = True
        return
    registry = er.async_get(keeper.hass)
    original = light(registry, previous_device, entry.entry_id)
    current = light(registry, device, entry.entry_id)
    if not original and not current:
        return
    if not original or not current:
        row.light_issue = True
        return
    wanted = row.light_id or original.entity_id
    archive = f"{wanted}_previous_{prior}"
    if current.entity_id == wanted:
        row.light_issue = False
        return
    if (
        original.entity_id not in (wanted, archive)
        or len(archive) > 255
        or current.name
        or (original.entity_id == wanted and registry.async_get(archive))
    ):
        row.light_issue = True
        return
    row.light_id = wanted
    row.light_issue = True
    await keeper.save()
    if original.entity_id == wanted:
        if registry.async_get(wanted) != original:
            return
        registry.async_update_entity(wanted, new_entity_id=archive)
    try:
        if (
            await wait_free(keeper.hass, wanted)
            and registry.async_get(current.entity_id) == current
            and not registry.async_get(wanted)
        ):
            registry.async_update_entity(current.entity_id, new_entity_id=wanted)
            row.light_issue = False
    finally:
        if row.light_issue and not registry.async_get(wanted) and registry.async_get(archive):
            if await wait_free(keeper.hass, wanted):
                registry.async_update_entity(archive, new_entity_id=wanted)
