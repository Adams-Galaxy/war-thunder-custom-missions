"""Quick-start spawns for maps with known airfield and carrier positions."""
from __future__ import annotations

import math


def _position(document, name):
    matches = document.select("units.objectGroups").where(name=name)
    if len(matches) != 1:
        raise ValueError(f"Expected one object group named {name}")
    return matches.first()["tm"][3]


def _sphere(areas, name, forward, position, radius, height):
    x, z = forward
    px, py, pz = position
    block = areas.add_block(name)
    block.add("type", "Sphere")
    block.add("tm", ((round(x * radius, 6), 0., round(z * radius, 6)),
                     (0., height, 0.), (round(-z * radius, 6), 0., round(x * radius, 6)),
                     (round(px, 3), round(py, 1), round(pz, 3))), type="m")
    block.add("objLayer", 0)
    block.add_block("props")


def _trigger(triggers, name):
    trigger = triggers.add_block(name)
    trigger.add("is_enabled", True)
    trigger.add("comments", "")
    props = trigger.add_block("props")
    props.add("actionsType", "PERFORM_ONE_BY_ONE")
    props.add("conditionsType", "ALL")
    props.add("enableAfterComplete", False)
    trigger.add_block("events").add_block("initMission")
    trigger.add_block("conditions")
    actions = trigger.add_block("actions")
    trigger.add_block("else_actions")
    return actions


def _respawn(actions, title, name, team, tags):
    action = actions.add_block("missionMarkAsRespawnPoint")
    action.add("loc_name", title)
    action.add("radius", -1.0)
    action.add("target", name)
    action.add("team", team)
    action.add("isStrictPosAndDir", True)
    action.add("offset", (0., 0., 0.), type="p3")
    tag_block = action.add_block("tags")
    for key, value in tags:
        tag_block.add(key, value)


def _forward(source, target):
    dx, dz = target[0] - source[0], target[2] - source[2]
    length = math.hypot(dx, dz)
    if not length:
        raise ValueError("Spawn direction cannot be computed from coincident positions")
    return dx / length, dz / length


def add_quick_start(document, aircraft, main_forward_fields, helicopter_fields, *, ship_range=18000.0):
    mission = document.block("mission_settings.mission")
    mission["afterRespawnDelaySec"] = 30
    for name, enabled in (("isAirplanesAllowed", True), ("isHelicoptersAllowed", True),
                          ("isShipsAllowed", True), ("isTanksAllowed", False)):
        mission[("allowedUnitTypes", name)] = enabled

    ships = document.select("units.ships").all()
    missile_ships = [ship for ship in ships if ship.get("unit_class") == "us_frigate_oliver_hazard_perry" or any(
        isinstance(value, str) and "rocket_naval" in value
        for name in ship.names() for value in ship.select((name,))
    )]
    if len(missile_ships) != 48:
        raise ValueError(f"Expected 48 missile ships, found {len(missile_ships)}")
    for ship in missile_ships:
        templates = ship.block("additionalEcsTemplates")
        if templates.get("custom_gun_properties") is not None:
            raise ValueError("Missile ship already has a gun overlay")
        first = templates.names()[0]
        overlay = templates.insert_block("custom_gun_properties", before=(first,))
        overlay.add("custom_gun_properties__aimMaxDist", ship_range, type="r")
        overlay.add("custom_gun_properties__attackMaxDist", ship_range, type="r")

    areas, triggers = document.block("areas"), document.block("triggers")
    air_actions = _trigger(triggers, "create_airfield_air_spawns")
    heli_actions = _trigger(triggers, "create_frontal_helicopter_spawns")
    navy_actions = _trigger(triggers, "create_carrier_forward_naval_spawns")
    for team, letter, opponent in ((1, "A", 2), (2, "B", 1)):
        enemy = _position(document, f"t{opponent}_airfield_main")
        main = _position(document, f"t{team}_airfield_main")
        mids = [_position(document, f"t{team}_airfield_{suffix}") for suffix in main_forward_fields]
        for suffix, (altitude, offset) in aircraft.items():
            field_name = f"t{team}_airfield_{suffix}"
            field = _position(document, field_name)
            if suffix == "main" and mids:
                field = (main[0] + (sum(p[0] for p in mids) / len(mids) - main[0]) * 0.5,
                         main[1], main[2] + (sum(p[2] for p in mids) / len(mids) - main[2]) * 0.5)
            forward = _forward(field, enemy)
            name = field_name + "_air_spawn"
            _sphere(areas, name, forward, (field[0] - forward[0] * offset, altitude, field[2] - forward[1] * offset), 200., 50.)
            label = "Main" if suffix == "main" else f"Field {int(suffix)}"
            _respawn(air_actions, f"Air Spawn · {label} · {altitude / 1000:g} km", name, letter,
                     (("air", True), ("type_longrange_bomber", False), ("tank", False), ("ship", False)))
    for team, letter, opponent in ((1, "A", 2), (2, "B", 1)):
        enemy = _position(document, f"t{opponent}_airfield_main")
        for suffix in helicopter_fields:
            field_name = f"t{team}_airfield_{suffix}"
            field = _position(document, field_name)
            forward = _forward(field, enemy)
            name = field_name + "_helicopter_spawn"
            _sphere(areas, name, forward, (field[0] + forward[0] * 8000., field[1] + 300., field[2] + forward[1] * 8000.), 120., 35.)
            _respawn(heli_actions, f"Helicopter Spawn · Field {int(suffix)} · 300 m AGL", name, letter,
                     (("air", False), ("helicopter", True), ("tank", False), ("ship", False), ("boat", False)))
    for team, letter in ((1, "A"), (2, "B")):
        for number in (1, 2):
            carrier_name = f"t{team}_aircraftcarrier_{number:02d}"
            matches = document.select("units.ships").where(name=carrier_name)
            if len(matches) != 1:
                raise ValueError(f"Expected one carrier named {carrier_name}")
            transform = matches.first()["tm"]
            forward = _forward((0., 0., 0.), transform[0])
            position = transform[3]
            name = carrier_name + "_naval_spawn"
            _sphere(areas, name, forward, (position[0] + forward[0] * 3000., 0., position[2] + forward[1] * 3000.), 650., 50.)
            _respawn(navy_actions, f"Naval Spawn · Carrier {number}", name, letter,
                     (("air", False), ("helicopter", False), ("tank", False), ("ship", True), ("boat", True)))
