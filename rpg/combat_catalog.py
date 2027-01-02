"""Data-driven elemental combat catalog for Productivity RPG.

This module intentionally has no Flask or database dependencies. It is the
content/rules foundation for the staged weapon-progression combat overhaul.
All names and move descriptions are original to this project.
"""

ELEMENT_TYPES = (
    "flame", "aqua", "flora", "volt", "stone", "gale",
    "frost", "shadow", "light", "metal", "bug", "arcane",
)

TYPE_LABELS = {
    "flame": "Flame", "aqua": "Aqua", "flora": "Flora",
    "volt": "Volt", "stone": "Stone", "gale": "Gale",
    "frost": "Frost", "shadow": "Shadow", "light": "Light",
    "metal": "Metal", "bug": "Bug", "arcane": "Arcane",
}

# Multipliers are deliberately readable and editable. Unlisted matchups are 1.0.
TYPE_EFFECTIVENESS = {
    "flame": {"flora": 1.5, "bug": 1.5, "frost": 1.5, "aqua": 0.7, "stone": 0.7, "flame": 0.7},
    "aqua": {"flame": 1.5, "stone": 1.5, "metal": 1.2, "flora": 0.7, "volt": 0.7, "aqua": 0.7},
    "flora": {"aqua": 1.5, "stone": 1.5, "bug": 0.7, "flame": 0.7, "frost": 0.7, "metal": 0.7, "flora": 0.7},
    "volt": {"aqua": 1.5, "gale": 1.5, "stone": 0.7, "flora": 0.7, "volt": 0.7},
    "stone": {"flame": 1.5, "volt": 1.5, "frost": 1.2, "aqua": 0.7, "flora": 0.7, "gale": 0.7, "bug": 1.2},
    "gale": {"flora": 1.2, "bug": 1.5, "stone": 0.7, "volt": 0.7, "metal": 0.7},
    "frost": {"flora": 1.5, "gale": 1.5, "stone": 0.7, "flame": 0.7, "metal": 0.7, "frost": 0.7},
    "shadow": {"light": 1.5, "arcane": 1.2, "shadow": 0.7},
    "light": {"shadow": 1.5, "bug": 1.2, "arcane": 0.7, "light": 0.7},
    "metal": {"frost": 1.5, "stone": 1.2, "flora": 1.2, "flame": 0.7, "aqua": 0.7, "volt": 0.7, "metal": 0.7},
    "bug": {"flora": 1.5, "shadow": 1.2, "flame": 0.7, "gale": 0.7, "stone": 0.7, "light": 0.7},
    "arcane": {"shadow": 1.5, "metal": 0.7, "light": 0.7, "arcane": 0.7},
}


def normalize_type(element_type):
    value = str(element_type or "").strip().lower()
    return value if value in TYPE_LABELS else "arcane"


def type_multiplier(attack_type, defender_type):
    """Return the damage multiplier for one attacking and one defending type."""
    attack = normalize_type(attack_type)
    defender = normalize_type(defender_type)
    return TYPE_EFFECTIVENESS.get(attack, {}).get(defender, 1.0)


def effectiveness_text(multiplier):
    if multiplier >= 1.4:
        return "It's super effective!"
    if multiplier <= 0.75:
        return "It's not very effective."
    return ""


# Move fields: id, name, type, category, power, accuracy, energy, description.
# category is physical, special, or support. Support moves have power 0.
_MOVE_ROWS = [
    ("ember_cut", "Ember Cut", "flame", "physical", 42, 100, 8, "A quick heated slash."),
    ("flare_arc", "Flare Arc", "flame", "special", 58, 95, 13, "A sweeping crescent of fire."),
    ("cinder_burst", "Cinder Burst", "flame", "special", 76, 88, 19, "A concentrated blast of sparks."),
    ("solar_brand", "Solar Brand", "flame", "physical", 92, 85, 24, "A blazing finishing strike."),
    ("tidal_edge", "Tidal Edge", "aqua", "physical", 44, 100, 8, "A fluid wave-shaped cut."),
    ("undertow", "Undertow", "aqua", "special", 62, 94, 14, "A pulling current of water."),
    ("maelstrom", "Maelstrom", "aqua", "special", 82, 88, 20, "A spiraling column of water."),
    ("rainfall", "Rainfall", "aqua", "support", 0, 100, 12, "Restore a small amount of health."),
    ("thorn_jab", "Thorn Jab", "flora", "physical", 40, 100, 7, "A precise strike tipped with thorns."),
    ("vine_lash", "Vine Lash", "flora", "physical", 56, 95, 12, "A long-reaching lash of vines."),
    ("pollen_wave", "Pollen Wave", "flora", "special", 72, 90, 17, "A cloud of shimmering pollen."),
    ("root_guard", "Root Guard", "flora", "support", 0, 100, 12, "Raise defense for the next enemy hit."),
    ("spark_thrust", "Spark Thrust", "volt", "physical", 46, 100, 8, "A rapid electrified thrust."),
    ("chain_lightning", "Chain Lightning", "volt", "special", 68, 92, 16, "A bolt that jumps through the air."),
    ("storm_lance", "Storm Lance", "volt", "special", 88, 85, 22, "A piercing lance of lightning."),
    ("static_field", "Static Field", "volt", "support", 0, 100, 13, "Disrupt the foe and lower its accuracy."),
    ("stone_breaker", "Stone Breaker", "stone", "physical", 54, 95, 10, "A heavy impact strike."),
    ("fault_line", "Fault Line", "stone", "special", 74, 90, 17, "A shockwave through the ground."),
    ("granite_wall", "Granite Wall", "stone", "support", 0, 100, 12, "Brace and reduce incoming damage."),
    ("pebble_shot", "Pebble Shot", "stone", "special", 38, 100, 6, "A quick volley of stones."),
    ("razor_wind", "Razor Wind", "gale", "special", 54, 100, 10, "A sharp gust of cutting air."),
    ("sky_piercer", "Sky Piercer", "gale", "physical", 78, 90, 18, "A diving strike from above."),
    ("tailwind", "Tailwind", "gale", "support", 0, 100, 10, "Increase your next move's accuracy."),
    ("cyclone_edge", "Cyclone Edge", "gale", "physical", 88, 86, 22, "A spinning multi-angle slash."),
    ("frost_needle", "Frost Needle", "frost", "special", 48, 100, 9, "A sharp shard of ice."),
    ("glacier_drop", "Glacier Drop", "frost", "physical", 82, 88, 20, "A crushing block of ice."),
    ("winter_lock", "Winter Lock", "frost", "support", 0, 90, 14, "Slow the enemy's next action."),
    ("whiteout", "Whiteout", "frost", "special", 96, 80, 25, "A powerful blizzard-like blast."),
    ("shade_strike", "Shade Strike", "shadow", "physical", 52, 98, 10, "A strike from a shifting shadow."),
    ("dusk_orb", "Dusk Orb", "shadow", "special", 70, 92, 16, "A sphere of dark energy."),
    ("nightfall", "Nightfall", "shadow", "special", 94, 84, 24, "A wave of gathering darkness."),
    ("veil", "Veil", "shadow", "support", 0, 100, 12, "Reduce the power of the foe's next move."),
    ("radiant_poke", "Radiant Poke", "light", "physical", 48, 100, 9, "A focused flash of light."),
    ("prism_beam", "Prism Beam", "light", "special", 72, 94, 16, "A beam refracted into bright colors."),
    ("daybreak", "Daybreak", "light", "special", 98, 82, 25, "A brilliant high-energy strike."),
    ("renewal", "Renewal", "light", "support", 0, 100, 16, "Restore a moderate amount of health."),
    ("iron_edge", "Iron Edge", "metal", "physical", 54, 100, 10, "A dependable steel slash."),
    ("gear_crush", "Gear Crush", "metal", "physical", 78, 90, 18, "A crushing mechanical blow."),
    ("alloy_stance", "Alloy Stance", "metal", "support", 0, 100, 13, "Increase defense for several turns."),
    ("magnet_burst", "Magnet Burst", "metal", "special", 86, 86, 21, "A magnetic shockwave."),
    ("needle_flurry", "Needle Flurry", "bug", "physical", 48, 100, 9, "A fast sequence of tiny strikes."),
    ("silk_bind", "Silk Bind", "bug", "support", 0, 95, 11, "Reduce the enemy's speed."),
    ("swarm_signal", "Swarm Signal", "bug", "special", 68, 94, 15, "A coordinated burst of energy."),
    ("colony_rush", "Colony Rush", "bug", "physical", 90, 84, 22, "A relentless rushing attack."),
    ("aether_bolt", "Aether Bolt", "arcane", "special", 56, 100, 10, "A compact bolt of arcane energy."),
    ("rune_sunder", "Rune Sunder", "arcane", "physical", 74, 92, 17, "A rune-etched strike."),
    ("astral_wave", "Astral Wave", "arcane", "special", 96, 84, 24, "A broad wave of astral force."),
    ("focus", "Focus", "arcane", "support", 0, 100, 9, "Strengthen your next damaging move."),
]

MOVES = {
    row[0]: {
        "id": row[0], "name": row[1], "type": row[2], "category": row[3],
        "power": row[4], "accuracy": row[5], "energy_cost": row[6],
        "description": row[7],
    }
    for row in _MOVE_ROWS
}


# Each weapon blueprint has a primary type, a progression family, and a
# level-gated learnset. Individual weapon instances will persist this data later.
WEAPON_BLUEPRINTS = {
    "training_blade": {"name": "Training Blade", "type": "metal", "family": "blade", "learnset": [(1, "iron_edge"), (3, "radiant_poke"), (6, "gear_crush"), (10, "alloy_stance")]},
    "ember_sabre": {"name": "Ember Sabre", "type": "flame", "family": "blade", "learnset": [(1, "ember_cut"), (3, "flare_arc"), (6, "cinder_burst"), (10, "solar_brand")]},
    "tide_katana": {"name": "Tide Katana", "type": "aqua", "family": "blade", "learnset": [(1, "tidal_edge"), (3, "undertow"), (6, "maelstrom"), (10, "rainfall")]},
    "thorn_sword": {"name": "Thorn Sword", "type": "flora", "family": "blade", "learnset": [(1, "thorn_jab"), (3, "vine_lash"), (6, "pollen_wave"), (10, "root_guard")]},
    "storm_rapier": {"name": "Storm Rapier", "type": "volt", "family": "blade", "learnset": [(1, "spark_thrust"), (3, "chain_lightning"), (6, "storm_lance"), (10, "static_field")]},
    "granite_maul": {"name": "Granite Maul", "type": "stone", "family": "heavy", "learnset": [(1, "pebble_shot"), (3, "stone_breaker"), (6, "fault_line"), (10, "granite_wall")]},
    "gale_spear": {"name": "Gale Spear", "type": "gale", "family": "spear", "learnset": [(1, "razor_wind"), (3, "sky_piercer"), (6, "cyclone_edge"), (10, "tailwind")]},
    "glacier_axe": {"name": "Glacier Axe", "type": "frost", "family": "heavy", "learnset": [(1, "frost_needle"), (3, "glacier_drop"), (6, "whiteout"), (10, "winter_lock")]},
    "dusk_dagger": {"name": "Dusk Dagger", "type": "shadow", "family": "dagger", "learnset": [(1, "shade_strike"), (3, "dusk_orb"), (6, "nightfall"), (10, "veil")]},
    "sunrise_staff": {"name": "Sunrise Staff", "type": "light", "family": "staff", "learnset": [(1, "radiant_poke"), (3, "prism_beam"), (6, "daybreak"), (10, "renewal")]},
    "magnet_hammer": {"name": "Magnet Hammer", "type": "metal", "family": "heavy", "learnset": [(1, "iron_edge"), (3, "gear_crush"), (6, "magnet_burst"), (10, "alloy_stance")]},
    "silk_fang": {"name": "Silk Fang", "type": "bug", "family": "dagger", "learnset": [(1, "needle_flurry"), (3, "silk_bind"), (6, "swarm_signal"), (10, "colony_rush")]},
    "rune_sword": {"name": "Rune Sword", "type": "arcane", "family": "blade", "learnset": [(1, "aether_bolt"), (3, "rune_sunder"), (6, "astral_wave"), (10, "focus")]},
    "wildwood_bow": {"name": "Wildwood Bow", "type": "flora", "family": "ranged", "learnset": [(1, "thorn_jab"), (3, "pollen_wave"), (6, "vine_lash"), (10, "root_guard")]},
    "tempest_bow": {"name": "Tempest Bow", "type": "gale", "family": "ranged", "learnset": [(1, "razor_wind"), (3, "tailwind"), (6, "sky_piercer"), (10, "cyclone_edge")]},
    "frost_wand": {"name": "Frost Wand", "type": "frost", "family": "staff", "learnset": [(1, "frost_needle"), (3, "winter_lock"), (6, "whiteout"), (10, "glacier_drop")]},
    "void_scythe": {"name": "Void Scythe", "type": "shadow", "family": "heavy", "learnset": [(1, "shade_strike"), (3, "veil"), (6, "nightfall"), (10, "dusk_orb")]},
    "starforged_blade": {"name": "Starforged Blade", "type": "arcane", "family": "blade", "learnset": [(1, "aether_bolt"), (3, "focus"), (6, "astral_wave"), (10, "rune_sunder")]},
}


def weapon_moves_at_level(weapon_key, level):
    """Return the move IDs this weapon has learned by the supplied level."""
    blueprint = WEAPON_BLUEPRINTS.get(weapon_key)
    if not blueprint:
        return []
    return [move_id for required_level, move_id in blueprint["learnset"] if level >= required_level]


def moves_for_type(element_type):
    """Return move definitions that belong to an elemental type."""
    element_type = normalize_type(element_type)
    return [move for move in MOVES.values() if move["type"] == element_type]


def get_move(move_id):
    """Return a defensive copy of a move definition, or None."""
    move = MOVES.get(move_id)
    return dict(move) if move else None


def starter_weapon_key():
    return "training_blade"
