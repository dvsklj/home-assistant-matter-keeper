"""Read-only pairing details and on-demand reference checks for verified Matter nodes."""

from homeassistant.components import automation, group, script
from homeassistant.components.homeassistant import scene
from homeassistant.core import valid_entity_id
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from .matching import light, owned, related
from .model import Rejected

MAX_NODES = 8
MAX_ENTITIES = 64
MAX_REFERENCES = 100
UNVERIFIED = "Could not verify the current and previous devices. Check both nodes in Matter."


def _verified(keeper, row, entry, client, nodes, *, limit):
    """Resolve devices through the loaded Matter entry, never from browser IDs."""
    if (
        not any(item is row for item in keeper.rows)
        or not row.hardware
        or row.hold
        or row.candidate is not None
        or not row.previous
        or type(row.node) is not int
        or row.node <= 0
        or any(type(n) is not int or n <= 0 for n in row.previous)
        or row.node in row.previous
        or len(set(row.previous)) != len(row.previous)
    ):
        raise Rejected(UNVERIFIED)
    taken = owned(keeper.rows, row)
    current = nodes.get(row.node)
    if (
        not current
        or current.get("online") is not True
        or current.get("key") != row.key[:2]
        or (row.uid and current.get("uid") != row.uid)
        or current.get("hardware") != row.hardware
        or row.node in taken
        or related(row, nodes) - {row.node, *row.previous}
    ):
        raise Rejected(UNVERIFIED)
    device = keeper.device(entry, client, row.node)
    if not device or getattr(device, "config_entry_id", None) != entry.entry_id:
        raise Rejected(UNVERIFIED)

    previous = row.previous[-limit:]
    devices = {}
    seen = {device.id}
    for number in previous:
        node = nodes.get(number)
        if (
            not node
            or node.get("online") is not False
            or node.get("key") != row.key[:2]
            or node.get("hardware") != row.hardware
            or number in taken
        ):
            continue
        old = keeper.device(entry, client, number)
        if not old or getattr(old, "config_entry_id", None) != entry.entry_id:
            continue
        if old.id in seen:
            raise Rejected(UNVERIFIED)
        seen.add(old.id)
        devices[number] = old
    if not devices:
        raise Rejected(UNVERIFIED)
    return device, devices, [n for n in previous if n not in devices]


def _has_other_owners(hass, device) -> bool:
    return bool(
        device.composite_device_id
        or dr.async_entries_for_parent_device(dr.async_get(hass), device.id)
    )


def pairing_ids(keeper, row, entry, client, nodes) -> dict[str, str] | None:
    """Read both live light IDs, never a saved target or an inferred archive name."""
    if not row.previous or any(nodes.get(n, {}).get("online") for n in row.previous):
        return None
    try:
        current, history, _ = _verified(keeper, row, entry, client, nodes, limit=1)
        previous = history[row.previous[-1]]
        if any(d.disabled or _has_other_owners(keeper.hass, d) for d in (current, previous)):
            return None
        registry = er.async_get(keeper.hass)
        new = light(registry, current, entry.entry_id)
        old = light(registry, previous, entry.entry_id)
    except Rejected:
        return None
    if not new or not old or new.id == old.id or new.entity_id == old.entity_id:
        return None
    return {"current": new.entity_id, "previous": old.entity_id}


def inspect_recovery(keeper, row) -> dict:
    """Report direct references exposed by HA's Related helpers, without rewriting them."""
    hass = keeper.hass
    entry, client = keeper.connection()
    _, devices, unavailable = _verified(
        keeper, row, entry, client, keeper.inventory(), limit=MAX_NODES
    )
    registry = er.async_get(hass)
    truncated = len(row.previous) > MAX_NODES
    incomplete = bool(unavailable) or not {"automation", "group", "scene", "script"}.issubset(
        hass.config.components
    )
    found = set()

    def collect(number, source, target, key, helpers):
        nonlocal incomplete, truncated
        for lookup in helpers:
            try:
                results = lookup(hass, key)
            except Exception:
                # Optional integrations may be absent, reloading or unavailable.
                incomplete = True
                continue
            if not isinstance(results, list):
                incomplete = True
                continue
            if len(results) > MAX_REFERENCES:
                truncated = True
            for entity_id in results[:MAX_REFERENCES]:
                if (
                    not isinstance(entity_id, str)
                    or len(entity_id) > 255
                    or not valid_entity_id(entity_id)
                ):
                    incomplete = True
                    continue
                reference = (number, source, target, entity_id)
                if len(found) == MAX_REFERENCES and reference not in found:
                    truncated = True
                    return
                found.add(reference)

    remaining = MAX_ENTITIES
    for number, device in reversed(devices.items()):
        # A child or legacy composite device may have other owners. Don't guess.
        if _has_other_owners(hass, device):
            incomplete = True
        collect(
            number,
            "device",
            f"Node {number}",
            device.id,
            (automation.automations_with_device, script.scripts_with_device),
        )
        for entity in er.async_entries_for_device(
            registry, device.id, include_disabled_entities=True
        ):
            if entity.platform != "matter" or entity.config_entry_id != entry.entry_id:
                continue
            if not remaining:
                truncated = True
                break
            remaining -= 1
            collect(
                number,
                "entity",
                entity.entity_id,
                entity.entity_id,
                (
                    automation.automations_with_entity,
                    script.scripts_with_entity,
                    scene.scenes_with_entity,
                    group.groups_with_entity,
                ),
            )
    return {
        "node": row.node,
        "previous": list(devices),
        "unavailable": unavailable,
        "references": [
            {"node": number, "source": source, "target": target, "entity_id": entity_id}
            for number, source, target, entity_id in sorted(found)
        ],
        "truncated": truncated,
        "incomplete": incomplete or truncated,
    }
