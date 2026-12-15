"""Single source of truth for the tag taxonomy: prompt text, validation, JSON schema and UI options."""
import re

PROMPT_VERSION = "v2"

TAXONOMY: dict[str, list[str]] = {
    "completion_state": ["painted", "unpainted", "wip"],
    "setting": ["fantasy", "sci-fi", "historical", "modern", "mythology", "steampunk", "cyberpunk",
                "post-apocalyptic"],
    "tone": ["heroic", "horror", "whimsical", "comedic", "noir"],
    "race_species": ["human", "elf", "dwarf", "orc_goblin", "undead", "vampire", "demon_chaos", "angel",
                     "giant", "alien", "insectoid", "lizardfolk", "ratkin", "robot_android", "beast_creature",
                     "dragon", "hybrid", "anthropomorphic"],
    "class_role": ["warrior", "knight", "barbarian", "soldier", "hunter", "assassin", "mage", "priest", "monk",
                   "noble_leader", "pirate", "pilot", "civilian", "monster"],
    "model_type": ["infantry", "cavalry_mount", "creature", "vehicle", "warmachine", "bust", "scenery_terrain",
                   "animal", "diorama", "vignette", "group"],
    "scale": ["28-35mm", "54-75mm", "90mm+"],
    "surface_materials": ["metal", "wood", "fabric", "leather", "bone", "stone", "flesh", "energy_glow",
                          "plants", "liquid", "rust", "crystal", "scales", "paper"],
    "equipment_loadout": ["sword", "axe", "hammer", "mace", "spear", "polearm", "dagger", "knife", "staff",
                          "wand", "shield", "bow", "crossbow", "firearm", "energy_weapon", "heavy_weapon",
                          "armor", "tools", "gear", "banner", "backpack", "pouches", "cape", "cloak",
                          "instrument", "book", "scroll", "grenades", "explosives"],
    "anatomy": ["claws", "tails", "fangs", "wings", "horns", "tentacles"],
    "environment_basing": ["forest_jungle", "desert_tundra", "urban_industrial", "dungeon_interior", "ruins",
                           "mystical_magic", "water_aquatic", "snow_ice", "space", "plain_base"],
    "predominant_colors": ["red", "blue", "green", "yellow", "orange", "purple", "brown", "black", "white",
                           "gray", "magenta", "cyan", "gold", "silver", "bronze"],
}
CATEGORIES = list(TAXONOMY)
SINGLE_VALUE = {"completion_state", "model_type", "scale"}
MAX_VALUES = {"predominant_colors": 3}
# Free-text fields extracted by the model (subject/painter/brand come from the article title)
TEXT_FIELDS = ["description", "subject", "painter", "brand"]

# Short definitions for ambiguous values, injected into the prompt
DEFINITIONS = {
    "completion_state": "painted = fully painted; unpainted = bare resin/metal/plastic, primer, grey 3D print "
                        "or digital 3D render/sculpt; wip = partially painted",
    "setting": "the fictional/real world of the subject, not the colors or mood",
    "tone": "only if clearly conveyed; heroic = noble/epic; noir = detective/1940s crime mood; else []",
    "model_type": "the single best type; diorama = scene with several elements and narrative; "
                  "vignette = small scene with 1-2 figures on a sculpted base; group = several separate "
                  "figures (unit, squad) photographed together",
    "scale": "ONLY if the title or article text states a size (e.g. 32mm, 75mm, 1/10, bust); "
             "never guess it from the image, else []",
    "class_role": "monster only for creatures with no humanoid role",
    "anatomy": "visible body features, not equipment",
    "predominant_colors": "at most 3, ordered from most to least present",
}

# Legacy → new mappings (old prompt: "genre", model_type "monster", banner/standard, anatomy in equipment)
LEGACY_KEYS = {"genre": None}  # None = route each value to whichever category contains it
VALUE_ALIASES = {("model_type", "monster"): "creature", ("equipment_loadout", "standard"): "banner",
                 ("setting", "scifi"): "sci-fi", ("setting", "sci_fi"): "sci-fi"}


def normalize_key(k: str) -> str:
    clean = re.sub(r"[^a-z0-9\s_]", "", k.lower()).replace(" ", "_").strip("_")
    if clean in TAXONOMY or clean in TEXT_FIELDS or clean in LEGACY_KEYS:
        return clean
    for needle, target in [("load", "equipment_loadout"), ("basing", "environment_basing"),
                           ("predominant", "predominant_colors"), ("color", "predominant_colors"),
                           ("completion", "completion_state"), ("race", "race_species"),
                           ("species", "race_species"), ("class", "class_role"), ("role", "class_role"),
                           ("model", "model_type"), ("type", "model_type"), ("surface", "surface_materials"),
                           ("material", "surface_materials"), ("desc", "description")]:
        if needle in clean:
            return target
    return clean


def _clean(v) -> str:
    return str(v).strip().lower().replace(" ", "_")


def validate_tags(raw: dict) -> dict:
    """Return {category: [valid values]} + text fields; unknown keys/values are dropped."""
    out: dict = {c: [] for c in CATEGORIES}
    out.update({f: "" for f in TEXT_FIELDS})

    def add(cat, val):
        val = VALUE_ALIASES.get((cat, val), val)
        if val in TAXONOMY[cat] and val not in out[cat]:
            out[cat].append(val)

    for k, v in (raw or {}).items():
        key = normalize_key(str(k))
        if key in TEXT_FIELDS:
            out[key] = (v if isinstance(v, str) else "" if v is None else str(v)).strip()
            continue
        values = v if isinstance(v, list) else [v]
        if key in LEGACY_KEYS:
            for val in map(_clean, values):
                for cat in ("setting", "tone"):
                    add(cat, val)
            continue
        if key not in TAXONOMY:
            continue
        for val in map(_clean, values):
            if key == "equipment_loadout" and val in TAXONOMY["anatomy"]:
                add("anatomy", val)
            else:
                add(key, val)
    for cat in SINGLE_VALUE:
        out[cat] = out[cat][:1]
    for cat, n in MAX_VALUES.items():
        out[cat] = out[cat][:n]
    return out


def prompt_block() -> str:
    lines = []
    for c, vals in TAXONOMY.items():
        rule = " (exactly one)" if c in {"completion_state", "model_type"} else " (one or none)" if c in SINGLE_VALUE else ""
        lines.append(f"- {c}{rule}: {', '.join(vals)}")
        if c in DEFINITIONS:
            lines.append(f"    note: {DEFINITIONS[c]}")
    return "\n".join(lines)


def item_schema() -> dict:
    props = {"index": {"type": "integer"}}
    props.update({f: {"type": "string"} for f in TEXT_FIELDS})
    for c, vals in TAXONOMY.items():
        props[c] = {"type": "array", "items": {"type": "string", "enum": vals}}
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


def batch_schema() -> dict:
    return {"type": "object", "additionalProperties": False, "required": ["results"],
            "properties": {"results": {"type": "array", "items": item_schema()}}}
