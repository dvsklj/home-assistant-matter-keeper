"""Plan registry edits from current Matter data. Only an administrator can commit them."""

import secrets
import time
from dataclasses import dataclass, replace

from homeassistant.const import EntityCategory
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from .matching import light, owned, related, wait_free
from .model import Rejected

STALE = "The device or its settings changed. Review the current changes and try again."
WAIT = "Waiting for Home Assistant to register the light."
CONFLICT = "Check the light IDs in Home Assistant. The original or replacement is ambiguous."
SETTING_CONFLICT = "Check the interrupted power-on setting and its entity IDs in Home Assistant."


# Only these well-defined configuration entities are eligible on a verified light.
# Match registry metadata, never a translated display name or a parsed unique ID.
SETTINGS = {
    ("select", "startup_on_off"): "power-on behavior",
    ("number", "power_on_level"): "power-on brightness",
    ("number", "power_on_color_temperature"): "power-on color temperature",
}


@dataclass(frozen=True)
class Move:
    label: str
    current_id: str
    current: str
    wanted: str
    prior_id: str = ""
    prior: str = ""
    archive: str = ""


@dataclass(frozen=True)
class Plan:
    """A private snapshot. Registry IDs stay on the server, including across UI polls."""

    entry: str
    device: str
    node: int
    name: str
    area: str
    target_name: str
    target_area: str
    area_before: str
    area_after: str
    prior_device: str = ""
    moves: tuple[Move, ...] = ()

    def changes(self):
        fields = []

        def add(label, before, after, **details):
            if after and before != after:
                fields.append({"label": label, "before": before, "after": after, **details})

        for move in self.moves:
            label = f"{move.label.capitalize()} ID"
            add(label, move.prior, move.archive, pairing="previous")
            add(label, move.current, move.wanted, pairing="current")
        add("Device name", self.name, self.target_name)
        add("Area", self.area_before, self.area_after)
        return fields

    def with_move(self, index, **changes):
        moves = list(self.moves)
        moves[index] = replace(moves[index], **changes)
        return replace(self, moves=tuple(moves))


def _settings(registry, device, entry_id):
    candidates = {}
    for item in er.async_entries_for_device(registry, device.id, include_disabled_entities=True):
        if (
            item.platform != "matter"
            or item.device_id != device.id
            or item.config_entry_id != entry_id
            or item.entity_category != EntityCategory.CONFIG
        ):
            continue
        key = (item.domain, item.translation_key)
        if key in SETTINGS:
            candidates.setdefault(key, []).append(item)
    return {k: v[0] for k, v in candidates.items() if len(v) == 1 and not v[0].disabled}


def _setting_moves(hass, registry, previous, device, entry_id, prior, approved, pending):
    old = _settings(registry, previous, entry_id)
    new = _settings(registry, device, entry_id)
    suffix = f"_previous_{prior}"
    verified = not pending
    for key, label in SETTINGS.items():
        before, after = old.get(key), new.get(key)
        if not before or not after or after.name or before.id == after.id:
            continue
        if before.original_device_class != after.original_device_class:
            continue
        wanted = before.entity_id
        recovering = pending and pending["prior_id"] == before.id
        if recovering:
            # A restart can leave either rename committed. Reconstruct the proposal
            # only for this exact pair, and never take an ID now in someone else's use.
            wanted = pending["wanted"]
            if (
                pending["label"] != label
                or pending["current_id"] != after.id
                or before.entity_id not in (wanted, wanted + suffix)
                or after.entity_id not in (pending["source"], wanted)
                or (
                    wanted not in (before.entity_id, after.entity_id)
                    and (registry.async_get(wanted) or hass.states.get(wanted))
                )
            ):
                raise Rejected(SETTING_CONFLICT)
        elif wanted.endswith(suffix):
            # A suffix alone is never permission to infer a target from a name.
            # Only recognize our own in-flight archive while rechecking an approval.
            active = next(
                (m for m in approved if m.prior_id == before.id and m.archive == wanted), None
            )
            if not active:
                continue
            wanted = active.wanted
        archive = wanted + suffix
        if len(archive) > 255 or (
            before.entity_id != archive
            and (registry.async_get(archive) or hass.states.get(archive))
        ):
            continue
        if recovering:
            verified = True
        yield Move(label, after.id, after.entity_id, wanted, before.id, before.entity_id, archive)
    if not verified:
        # A missing, disabled or ambiguous setting cannot silently end a recovery.
        raise Rejected(SETTING_CONFLICT)


def plan(keeper, row, entry, client, nodes, *, approved=()):
    """Read, never mutate. Refuse ambiguous ownership, offline devices or occupied IDs."""
    if not row.enabled:
        raise Rejected("Resume this device to review its changes.")
    if not row.metadata_pending or not row.node or row.hold or row.node in owned(keeper.rows, row):
        raise Rejected(STALE)
    if row.pending_setting and not (row.previous and row.hardware and row.light_id):
        raise Rejected(SETTING_CONFLICT)
    node = nodes.get(row.node)
    if not node or not node["online"]:
        raise Rejected("Waiting for the paired device to come online.")
    if row.state(nodes, {}, time.time()) != "Online":
        raise Rejected("Check the paired device’s identity in Matter.")
    device = keeper.device(entry, client, row.node)
    if not device:
        raise Rejected("Waiting for Home Assistant to register the device.")
    areas = keeper.areas()
    if row.area and row.area not in areas:
        raise Rejected("The saved area is missing. Check areas in Home Assistant.")
    area = node.get("area", "")
    result = Plan(
        entry.entry_id,
        device.id,
        row.node,
        node.get("name", ""),
        area,
        node.get("name", "") if row.unplaced else row.name,
        row.area,
        areas.get(area, area),
        areas.get(row.area, ""),
    )
    if not row.previous and not row.light_id:
        return result

    if not row.previous:
        registry = er.async_get(keeper.hass)
        current = light(registry, device, entry.entry_id)
        if not current:
            raise Rejected(WAIT if time.time() - row.updated < 30 else CONFLICT)
        if current.entity_id != row.light_id and (
            registry.async_get(row.light_id) or keeper.hass.states.get(row.light_id)
        ):
            raise Rejected("This position is already in use. Check the light ID in Home Assistant.")
        return replace(result, moves=(Move("light", current.id, current.entity_id, row.light_id),))

    prior = row.previous[-1]
    old = nodes.get(prior)
    if (
        not old
        or old["online"]
        or old["key"] != row.key[:2]
        or prior in owned(keeper.rows, row)
        or any(nodes.get(n, {}).get("online") for n in row.previous)
    ):
        raise Rejected("Check the previous node in Matter. It must be present and offline.")
    if not row.hardware:
        # Without a verified Wi-Fi address, never transfer a light ID.
        if row.light_id:
            raise Rejected(CONFLICT)
        return result
    if old.get("hardware") != row.hardware or related(row, nodes) - {row.node, *row.previous}:
        raise Rejected("Check the hardware match in Matter before restoring this light.")
    previous = keeper.device(entry, client, prior)
    if not previous or previous.id == device.id:
        raise Rejected(CONFLICT)
    registry = er.async_get(keeper.hass)
    current = light(registry, device, entry.entry_id)
    original = light(registry, previous, entry.entry_id)
    if not current or not original:
        if time.time() - row.updated < 30:
            raise Rejected(WAIT)
        if not current and not original and not row.light_id:
            return result
        raise Rejected(CONFLICT)
    wanted = row.light_id or original.entity_id
    archive = f"{wanted}_previous_{prior}"
    if (
        original.entity_id not in (wanted, archive)
        or len(archive) > 255
        or (current.name and current.entity_id != wanted)
        or (
            original.entity_id == wanted
            and (registry.async_get(archive) or keeper.hass.states.get(archive))
        )
        or (
            original.entity_id == archive
            and current.entity_id != wanted
            and registry.async_get(wanted)
        )
    ):
        raise Rejected(CONFLICT)
    primary = Move(
        "light", current.id, current.entity_id, wanted, original.id, original.entity_id, archive
    )
    settings = _setting_moves(
        keeper.hass,
        registry,
        previous,
        device,
        entry.entry_id,
        prior,
        approved,
        row.pending_setting,
    )
    return replace(result, prior_device=previous.id, moves=(primary, *settings))


def preview(keeper, row, entry, client, nodes):
    """Keep a single opaque ticket per row. A changed preview deselects stale approvals."""
    if not row.metadata_pending:
        keeper.reviews.pop(row.id, None)
        return None, ""
    try:
        proposal = plan(keeper, row, entry, client, nodes)
    except Rejected as err:
        keeper.reviews.pop(row.id, None)
        return None, str(err)
    changes = proposal.changes()
    if not changes:
        keeper.reviews.pop(row.id, None)
        return None, ""
    previous, token = keeper.reviews.get(row.id, (None, None))
    if previous != proposal:
        token = secrets.token_hex(16)
        keeper.reviews[row.id] = (proposal, token)
    return {"token": token, "changes": changes}, ""


def recheck(keeper, row, expected):
    entry, client = keeper.connection()
    if plan(keeper, row, entry, client, keeper.inventory(), approved=expected.moves) != expected:
        raise Rejected(STALE)


async def apply(keeper, row, proposal):
    """Called under the manager lock only for an approved review or Blink & assign."""
    if proposal.moves and not row.light_id:
        # The primary light is always first. Retain its target across interruptions.
        row.light_id = proposal.moves[0].wanted
        await keeper.save()
    recheck(keeper, row, proposal)
    # Resolve an interrupted setting before another one can replace its saved evidence.
    order = sorted(
        range(len(proposal.moves)),
        key=lambda i: bool(i and proposal.moves[i].prior_id != row.pending_setting.get("prior_id")),
    )
    for index in order:
        move = proposal.moves[index]
        if move.current == move.wanted:
            continue
        registry = er.async_get(keeper.hass)
        wanted, archive = move.wanted, move.archive
        move_prior = bool(archive and move.prior == wanted)
        if move_prior:
            if index:
                # The primary light already has a durable target in row.light_id.
                # Save only one setting at a time. This is never an approval ticket.
                row.pending_setting = {
                    "label": move.label,
                    "prior_id": move.prior_id,
                    "current_id": move.current_id,
                    "source": move.current,
                    "wanted": wanted,
                }
                await keeper.save()
                recheck(keeper, row, proposal)
            registry.async_update_entity(wanted, new_entity_id=archive)
            proposal = proposal.with_move(index, prior=archive)
        moved = False
        try:
            if archive:
                if not await wait_free(keeper.hass, wanted):
                    raise Rejected("The previous ID is still busy. Review the light again.")
                # Revalidate identity and the entire remaining plan after every yield.
                recheck(keeper, row, proposal)
            if registry.async_get(wanted) or keeper.hass.states.get(wanted):
                raise Rejected(STALE)
            registry.async_update_entity(move.current, new_entity_id=wanted)
            moved = True
            proposal = proposal.with_move(index, current=wanted)
        finally:
            if move_prior and not moved and await wait_free(keeper.hass, wanted):
                archived = registry.async_get(archive)
                if archived and archived.id == move.prior_id and not registry.async_get(wanted):
                    registry.async_update_entity(archive, new_entity_id=wanted)
    updates = {}
    if proposal.target_name != proposal.name:
        updates["name_by_user"] = proposal.target_name
    if proposal.target_area and proposal.target_area != proposal.area:
        updates["area_id"] = proposal.target_area
    if updates:
        dr.async_get(keeper.hass).async_update_device(proposal.device, **updates)
    await finish(keeper, row)


async def finish(keeper, row):
    row.pending_setting = {}
    row.metadata_pending = False
    row.light_issue = False
    keeper.reviews.pop(row.id, None)
    await keeper.save()


async def decide(keeper, body):
    """Preflight the whole selection before writing. Never accept browser-supplied targets."""
    tokens = body.get("tokens")
    keep = body["action"] == "keep"
    if (
        set(body) != {"action", "tokens"}
        or not isinstance(tokens, list)
        or not 1 <= len(tokens) <= (1 if keep else 256)
        or not all(isinstance(t, str) and len(t) == 32 for t in tokens)
        or len(set(tokens)) != len(tokens)
    ):
        raise Rejected("Select valid changes to review.")
    if keeper.paused:
        raise Rejected("Resume Matter Keeper before applying changes.")
    tickets = {token: (key, p) for key, (p, token) in keeper.reviews.items()}
    entry, client = keeper.connection()
    nodes = keeper.inventory()
    selected = []
    touched = set()
    for token in tokens:
        if token not in tickets:
            raise Rejected(STALE)
        key, proposal = tickets[token]
        row = keeper.select(key)
        if plan(keeper, row, entry, client, nodes) != proposal:
            raise Rejected(STALE)
        ids = {proposal.device, proposal.prior_device} - {""}
        for move in proposal.moves:
            members = {move.current, move.wanted, move.archive} - {""}
            if ids & members:
                raise Rejected(CONFLICT)
            ids.update(members)
        if ids & touched:
            raise Rejected("Two changes affect the same device or light. Review them separately.")
        touched.update(ids)
        selected.append((row, proposal))

    completed = 0
    restored = []
    for row, proposal in selected:
        try:
            if keep:
                row.name, row.area = proposal.name or row.name, proposal.area
                if row.light_id and (
                    not proposal.moves or row.light_id != proposal.moves[0].current
                ):
                    row.light_id = ""
                await finish(keeper, row)
            else:
                await apply(keeper, row, proposal)
                if row.previous and proposal.moves:
                    restored.append(
                        {
                            "id": row.id,
                            "node": row.node,
                            "previous": row.previous[-1],
                            "name": row.name,
                            "entity_id": proposal.moves[0].wanted,
                            "can_check_links": True,
                        }
                    )
        except Exception:
            keeper.reviews.pop(row.id, None)
            if keeper.broken:
                raise Rejected(
                    "Storage unavailable. Check the registry and restore the vault."
                ) from None
            raise Rejected(
                f"Applied {completed} of {len(selected)}. Check the remaining devices and review again."
            ) from None
        completed += 1
    return {"applied": completed, "restored": restored} if restored else {"applied": completed}
