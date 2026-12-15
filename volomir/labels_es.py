"""Spanish display labels for the taxonomy. Stored values stay in English."""

CATEGORY_ES = {
    "completion_state": "Estado de pintura",
    "setting": "Ambientación",
    "tone": "Tono",
    "race_species": "Raza / especie",
    "class_role": "Clase / rol",
    "model_type": "Tipo de miniatura",
    "scale": "Escala",
    "surface_materials": "Materiales",
    "equipment_loadout": "Equipo",
    "anatomy": "Anatomía",
    "environment_basing": "Peana / entorno",
    "predominant_colors": "Colores predominantes",
}

VALUE_ES = {
    # completion_state
    "painted": "pintada", "unpainted": "sin pintar", "wip": "en proceso",
    # setting
    "fantasy": "fantasía", "sci-fi": "ciencia ficción", "historical": "histórico", "modern": "moderno",
    "mythology": "mitología", "steampunk": "steampunk", "cyberpunk": "cyberpunk",
    "post-apocalyptic": "postapocalíptico",
    # tone
    "heroic": "heroico", "horror": "terror", "whimsical": "fantasioso / caprichoso", "comedic": "cómico",
    "noir": "noir",
    # race_species
    "human": "humano", "elf": "elfo", "dwarf": "enano", "orc_goblin": "orco / goblin", "undead": "no muerto",
    "vampire": "vampiro", "demon_chaos": "demonio / caos", "angel": "ángel", "giant": "gigante",
    "alien": "alienígena", "insectoid": "insectoide", "lizardfolk": "hombre lagarto", "ratkin": "hombre rata",
    "robot_android": "robot / androide", "beast_creature": "bestia / criatura", "dragon": "dragón",
    "hybrid": "híbrido", "anthropomorphic": "antropomorfo",
    # class_role
    "warrior": "guerrero", "knight": "caballero", "barbarian": "bárbaro", "soldier": "soldado",
    "hunter": "cazador", "assassin": "asesino", "mage": "mago", "priest": "sacerdote", "monk": "monje",
    "noble_leader": "noble / líder", "pirate": "pirata", "pilot": "piloto", "civilian": "civil",
    "monster": "monstruo",
    # model_type
    "infantry": "infantería", "cavalry_mount": "caballería / montura", "creature": "criatura",
    "vehicle": "vehículo", "warmachine": "máquina de guerra", "bust": "busto",
    "scenery_terrain": "escenografía", "animal": "animal", "diorama": "diorama", "vignette": "viñeta",
    "group": "grupo",
    # scale
    "28-35mm": "28–35 mm", "54-75mm": "54–75 mm", "90mm+": "90 mm o más",
    # surface_materials
    "metal": "metal", "wood": "madera", "fabric": "tela", "leather": "cuero", "bone": "hueso",
    "stone": "piedra", "flesh": "piel / carne", "energy_glow": "brillo / energía", "plants": "plantas",
    "liquid": "líquido", "rust": "óxido", "crystal": "cristal", "scales": "escamas", "paper": "papel",
    # equipment_loadout
    "sword": "espada", "axe": "hacha", "hammer": "martillo", "mace": "maza", "spear": "lanza",
    "polearm": "arma de asta", "dagger": "daga", "knife": "cuchillo", "staff": "bastón", "wand": "varita",
    "shield": "escudo", "bow": "arco", "crossbow": "ballesta", "firearm": "arma de fuego",
    "energy_weapon": "arma de energía", "heavy_weapon": "arma pesada", "armor": "armadura",
    "tools": "herramientas", "gear": "equipamiento", "banner": "estandarte", "backpack": "mochila",
    "pouches": "bolsas", "cape": "capa", "cloak": "manto", "instrument": "instrumento", "book": "libro",
    "scroll": "pergamino", "grenades": "granadas", "explosives": "explosivos",
    # anatomy
    "claws": "garras", "tails": "cola", "fangs": "colmillos", "wings": "alas", "horns": "cuernos",
    "tentacles": "tentáculos",
    # environment_basing
    "forest_jungle": "bosque / jungla", "desert_tundra": "desierto / tundra",
    "urban_industrial": "urbano / industrial", "dungeon_interior": "mazmorra / interior", "ruins": "ruinas",
    "mystical_magic": "místico / mágico", "water_aquatic": "agua / acuático", "snow_ice": "nieve / hielo",
    "space": "espacio", "plain_base": "peana lisa",
    # predominant_colors
    "red": "rojo", "blue": "azul", "green": "verde", "yellow": "amarillo", "orange": "naranja",
    "purple": "morado", "brown": "marrón", "black": "negro", "white": "blanco", "gray": "gris",
    "magenta": "magenta", "cyan": "cian", "gold": "dorado", "silver": "plateado", "bronze": "bronce",
}

STATUS_ES = {"pending": "pendiente", "tagged": "etiquetada", "error": "error", "edited": "editada a mano"}


def cat(c: str) -> str:
    return CATEGORY_ES.get(c, c.replace("_", " ").capitalize())


def val(v: str) -> str:
    return VALUE_ES.get(v, v)


def week(w: str) -> str:
    return w.replace("Semana_", "Semana ")
