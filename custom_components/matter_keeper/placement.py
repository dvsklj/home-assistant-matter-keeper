"""Identify a newly commissioned light and bind it to a planned position."""

import asyncio
import secrets
import time

from homeassistant.helpers import entity_registry as er

from .matching import light
from .model import Rejected


def choices(keeper, row):
    """Offer only matching, unreserved positions from the local plan."""
    if not row.unplaced or row.light_id or row.previous or row.hold or not row.enabled:
        return []
    used = {r.light_id for r in keeper.rows}
    return [
        slot
        for slot, pos in keeper.positions.items()
        if slot not in used and tuple(pos["product"]) == row.key[:2]
    ]


async def pulse(hass, entity_id):
    """Use normal light controls. The final command restores the initial power state."""
    state = hass.states.get(entity_id)
    if not state or state.state not in ("on", "off"):
        raise Rejected("This light is unavailable. Check its power and try again.")
    initial = state.state
    opposite = "off" if initial == "on" else "on"

    async def command(target):
        async with asyncio.timeout(4):
            await hass.services.async_call(
                "light", "turn_" + target, {"entity_id": entity_id}, blocking=True
            )

    try:
        try:
            for target in (opposite, initial, opposite):
                await command(target)
                await asyncio.sleep(0.65)
        finally:
            await command(initial)
    except Exception:
        raise Rejected("Blink interrupted. Check the light and try again.") from None


async def place(keeper, body):
    """Run inside the manager lock. Never accept device or entity targets from a browser."""
    row = keeper.select(body.get("id"))
    slots = choices(keeper, row)
    entry, client = keeper.connection()
    nodes = keeper.inventory()
    if (
        not slots
        or keeper.paused
        or row.metadata_pending
        or not row.node
        or row.state(nodes, {}, time.time()) != "Online"
        or not (row.uid or row.hardware)
    ):
        raise Rejected("This light is no longer ready. Refresh and try again.")
    device = keeper.device(entry, client, row.node)
    registry = er.async_get(keeper.hass)
    current = light(registry, device, entry.entry_id) if device else None
    if not current:
        raise Rejected("Waiting for one available Matter light.")
    identity = (row.id, row.node, current.entity_id)
    if body["action"] == "blink":
        keeper.identifying = None
        await pulse(keeper.hass, current.entity_id)
        ticket = secrets.token_hex(16)
        keeper.identifying = (identity, ticket, time.monotonic() + 120)
        return {"ticket": ticket}
    active = keeper.identifying
    if (
        not active
        or active[0] != identity
        or active[1] != body.get("ticket")
        or time.monotonic() >= active[2]
    ):
        raise Rejected("Blink this bulb again before assigning it.")
    slot = body.get("slot")
    if slot not in slots:
        raise Rejected("Position unavailable. Refresh and try again.")
    position = keeper.positions[slot]
    if (
        position["area"] not in keeper.areas()
        or registry.async_get(slot)
        or keeper.hass.states.get(slot)
    ):
        raise Rejected("This room or light ID is unavailable. Check Home Assistant.")
    keeper.identifying = None
    original = (row.name, row.area)
    row.light_id = slot
    row.name, row.area = position["name"], position["area"]
    row.metadata_pending = True
    row.unplaced = False
    # Reserve durably first. The regular tick resumes a pending move after a restart.
    try:
        await keeper.save()
    except Rejected:
        row.name, row.area = original
        row.light_id = ""
        row.metadata_pending = False
        row.unplaced = True
        raise
    try:
        await keeper.apply_metadata(row, entry, client, nodes)
    except Exception:
        raise Rejected("Position saved. Check the pending assignment in Saved devices.") from None
    if row.metadata_pending:
        raise Rejected("Position saved. Check the pending light ID in Saved devices.")
    return {"saved": True}
