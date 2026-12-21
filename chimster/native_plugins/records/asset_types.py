"""FNV asset intent categories backed by the current record schema.

These are record *intent*, not automatic record creation or equip support.
Keep game-specific classification in the record adapter.
"""
from .record_schema import TEXT

# (label, default archetype, permissible portable geometry)
FNV_TYPES = {
    "STAT": ("Static / world object", "crate", (
        "rock", "tree", "shrub", "grass", "building", "crate", "barrel",
        "machine", "door", "furniture", "tool", "shield", "helmet", "bottle", "book", "key")),
    "WEAP": ("Weapon", "sword", ("sword", "dagger", "hammer")),
    "ARMO": ("Armor / clothing", "helmet", ("helmet", "outfit")),
    "MISC": ("Miscellaneous item", "tool", ("tool", "crate", "key", "bottle", "book", "shield", "helmet")),
    "CONT": ("Container", "crate", ("crate", "barrel")),
    "AMMO": ("Ammunition pickup", "ammo box", ("ammo box",)),
    "ALCH": ("Aid / consumable", "bottle", ("bottle",)),
    "BOOK": ("Book", "book", ("book",)),
    "KEYM": ("Key", "key", ("key",)),
    "NPC_": ("NPC / character", "character", ("character",)),
}
assert set(FNV_TYPES) <= TEXT.keys()

def choices(game):
    # No invented cross-game record dictionary for adapters without FNV schemas.
    return FNV_TYPES.copy() if game in ("newvegas", "new-vegas") else {}


def infer(kind):
    return next((code for code, kinds in (
        ("WEAP", ("sword", "dagger", "hammer")), ("ARMO", ("helmet", "outfit")),
        ("NPC_", ("character",)), ("AMMO", ("ammo box",)), ("ALCH", ("bottle",)),
        ("BOOK", ("book",)), ("KEYM", ("key",)), ("MISC", ("tool",))
    ) if kind in kinds), "STAT")
