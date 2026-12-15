"""Single source of truth for the tag taxonomy: prompt text, validation and UI options."""
import re

TAXONOMY: dict[str, list[str]] = {
    "completion_state": ["painted", "unpainted", "wip"],
    "genre": ["fantasy", "sci-fi", "historical", "grimdark", "steampunk", "cyberpunk", "horror",
              "whimsical", "post-apocalyptic", "noir", "modern"],
    "race_species": ["human", "elf", "dwarf", "orc_goblin", "undead", "demon_chaos", "alien",
                     "robot_android", "beast_creature", "dragon", "hybrid", "anthropomorphic"],
    "class_role": ["warrior", "mage", "assassin", "soldier", "monster", "pilot", "civilian", "priest"],
    "model_type": ["infantry", "cavalry_mount", "creature", "vehicle", "warmachine", "bust",
                   "scenery_terrain", "animal"],
    "surface_materials": ["metal", "wood", "fabric", "leather", "bone", "stone", "flesh", "energy_glow",
                          "plants", "liquid", "rust", "crystal", "scales", "paper"],
    "equipment_loadout": ["sword", "axe", "hammer", "mace", "spear", "polearm", "dagger", "knife", "staff",
                          "wand", "shield", "bow", "crossbow", "firearm", "energy_weapon", "heavy_weapon",
                          "claws", "tails", "fangs", "armor", "tools", "gear", "banner", "standard",
                          "backpack", "pouches", "cape", "cloak", "wings", "instrument", "book", "scroll",
                          "grenades", "explosives"],
    "environment_basing": ["forest_jungle", "desert_tundra", "urban_industrial", "dungeon_interior", "ruins",
                           "mystical_magic", "water_aquatic", "snow_ice", "space", "plain_base"],
    "predominant_colors": ["red", "blue", "green", "yellow", "orange", "purple", "brown", "black", "white",
                           "gray", "magenta", "cyan", "gold", "silver", "bronze"],
}
CATEGORIES = list(TAXONOMY)
# Legacy value renames (old prompt used "monster" for model_type too)
VALUE_ALIASES = {("model_type", "monster"): "creature", ("genre", "scifi"): "sci-fi", ("genre", "sci_fi"): "sci-fi"}


def normalize_key(k: str) -> str:
    clean = re.sub(r"[^a-z0-9\s_]", "", k.lower()).replace(" ", "_").strip("_")
    if clean in TAXONOMY or clean == "description":
        return clean
    for needle, target in [("load", "equipment_loadout"), ("basing", "environment_basing"),
                           ("predominant", "predominant_colors"), ("color", "predominant_colors"),
                           ("completion", "completion_state"), ("race", "race_species"),
                           ("species", "race_species"), ("class", "class_role"), ("role", "class_role"),
                           ("model", "model_type"), ("type", "model_type"), ("surface", "surface_materials"),
                           ("material", "surface_materials"), ("genre", "genre"), ("desc", "description")]:
        if needle in clean:
            return target
    return clean


def validate_tags(raw: dict) -> dict:
    """Return {category: [valid values]} + description; unknown keys/values are dropped."""
    out: dict = {c: [] for c in CATEGORIES}
    out["description"] = ""
    for k, v in (raw or {}).items():
        key = normalize_key(str(k))
        if key == "description":
            out["description"] = v if isinstance(v, str) else str(v)
            continue
        if key not in TAXONOMY:
            continue
        values = v if isinstance(v, list) else [v]
        for val in values:
            val = str(val).strip().lower().replace(" ", "_")
            val = VALUE_ALIASES.get((key, val), val)
            if val in TAXONOMY[key] and val not in out[key]:
                out[key].append(val)
    return out


def prompt_block() -> str:
    return "\n".join(f"- {c}: {', '.join(vals)}" for c, vals in TAXONOMY.items())


def json_schema() -> dict:
    props = {"description": {"type": "string"}}
    for c, vals in TAXONOMY.items():
        props[c] = {"type": "array", "items": {"type": "string", "enum": vals}}
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}
