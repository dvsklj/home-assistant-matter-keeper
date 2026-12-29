"""Aggregate health only. Never return records or scanned identities."""

from collections import Counter


async def async_get_config_entry_diagnostics(hass, entry):
    keeper = entry.runtime_data
    data = keeper.status()
    nodes = keeper.inventory()
    return {
        **{
            field: data[field]
            for field in ("last", "signals", "wifi", "thread", "bluetooth", "paused", "issue")
        },
        "waiting_for_code": len(data["available"]),
        "open_positions": len(data["positions"]),
        "saved_count": len(data["saved"]),
        "states": dict(Counter(d["state"] for d in data["saved"])),
        "with_previous_pairings": sum(bool(d["previous"]) for d in data["saved"]),
        "light_issues": sum(d["light_issue"] for d in data["saved"]),
        "metadata_pending": sum(d["metadata_pending"] for d in data["saved"]),
        "wifi_interfaces": sum(bool(d.get("hardware")) for d in nodes.values()),
        "inventory_by_product": {
            f"{v}/{p}": sum(d["key"] == (v, p) for d in nodes.values())
            for v, p in {d["key"] for d in nodes.values()}
        },
    }
