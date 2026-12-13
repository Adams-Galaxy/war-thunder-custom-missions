"""Existing mission families built from refreshed, explicitly ranked sources."""
from tooling.build import Target
from .ranks import resolve_templates
from .shared import disable_strategic_sites, protect_players
from .spawns import add_quick_start


SOURCE = "nuclear-escalation/upstream/2.62.0.33"
ERAS = {
    "1970-early": (26, ("sam_site_s75", "sam_site_hawk_early")),
    "1970-late": (30, ("sam_site_buk", "sam_site_hawk_1970")),
    "1980": (36, ("sam_site_buk_m1", "sam_site_s300", "sam_site_hawk", "sam_site_patriot")),
    "2018": (37, ("sam_site_s300", "sam_site_sampt")),
}
MAPS = {
    "archipelago": {"label": "Archipelago", "level": "levels/air_archipelago.bin",
                    "aircraft": {"01": (1500., 6000.), "02": (1500., 6000.), "03": (1500., 6000.),
                                 "04": (3500., 6000.), "05": (3500., 6000.), "main": (7000., 1500.)},
                    "mids": ("04", "05"), "helis": ("01", "02", "03")},
    "southeastern-city": {"label": "Southeastern City", "level": "levels/air_south_eastern_city.bin",
                          "aircraft": {"01": (1500., 6000.), "02": (1500., 6000.), "03": (3500., 6000.),
                                       "04": (3500., 6000.), "main": (7000., 1500.)},
                          "mids": ("03", "04"), "helis": ("01", "02")},
    "kamchatka": {"label": "Kamchatka", "level": "levels/air_kamchatka.bin"},
}


def build(ctx, map_id, era, *, peaceful):
    config = MAPS[map_id]
    rank, site_names = ERAS[era]
    if map_id == "kamchatka" and era != "2018":
        raise ValueError("Kamchatka has no maintained mission for this era")
    source = f"{SOURCE}/rank-{rank}"
    document = ctx.load_source(f"{source}/{map_id}.blk")
    resolve_templates(document, ctx.load_source(f"{source}/rank-tables.blk"), rank)
    # The live-server Kamchatka test needed the older explicit respawn setup.
    # Its targets are map-specific, so copy only this map's known-good triggers.
    old = ctx.load_source(f"nuclear-escalation/{map_id}/2018.blk")
    triggers = document.block("triggers")
    for name in ("create_spawns", "set_up_airfields"):
        if triggers.select((name,)).all():
            raise ValueError(f"Unexpected existing {name} trigger for {map_id}")
        triggers.insert_block(name, old.block(("triggers", name)))
    mode = "Peaceful" if peaceful else "Normal"
    document["mission_settings.mission.locName"] = f"Nuclear Escalation · {config['label']} · {era.replace('-', ' ').title()} · {mode}"
    document["mission_settings.mission.locDesc"] = (
        "Explore with AI units present and player protection enabled." if peaceful
        else "The official Nuclear Escalation mission with its normal defenses."
    )
    # This maintained normal mission already had the shorter base cooldown.
    if map_id == "archipelago" and era == "2018" and not peaceful:
        document["mission_settings.mission.afterRespawnDelaySec"] = 30
    if peaceful:
        disable_strategic_sites(document, site_names, expected=16)
        protect_players(document)
        if "aircraft" in config:
            add_quick_start(document, config["aircraft"], config["mids"], config["helis"], ship_range=18000. if era == "2018" else 12000.)

    def validate(result):
        if result["mission_settings.mission.level"] != config["level"]:
            raise ValueError(f"Unexpected level for {map_id}")
        if len(result.select("mission_settings.player.wing")) != 32 or len(result.select("mission_settings.player_teamB.wing")) != 32:
            raise ValueError(f"Unexpected player slots for {map_id}")
        if result.get("ecs_templates_rank_tables") is not None:
            raise ValueError("Fixed-rank mission still contains an external rank-table reference")
        if result.block("imports").names():
            raise ValueError("Mission still contains external mission imports")
        expected_groups = 98 if map_id == "southeastern-city" else 108
        if len(result.select("units.objectGroups")) != expected_groups:
            raise ValueError(f"Unexpected object group count for {map_id}")
        expected_airfields = 10 if map_id == "southeastern-city" else 12
        fields = [group for group in result.select("units.objectGroups")
                  if (group.get("name") or "").startswith(("t1_airfield_", "t2_airfield_"))]
        if len(fields) != expected_airfields or any(field.get("additionalEcsTemplates.airfield_respawn_point") is None for field in fields):
            raise ValueError(f"Expected {expected_airfields} airfield respawn components for {map_id}")
        spawn_targets = result.select("triggers.create_spawns.actions.missionMarkAsRespawnPoint.target").all()
        if (not result["triggers.create_spawns.is_enabled"] or not result["triggers.set_up_airfields.is_enabled"]
            or len(spawn_targets) != len(fields) or set(spawn_targets) != {field["name"] for field in fields}):
            raise ValueError(f"Airfield spawn triggers do not match the airfields for {map_id}")
        expected_ships = 0 if map_id == "kamchatka" else 56
        ships = result.select("units.ships").all()
        if len(ships) != expected_ships or len({ship["name"] for ship in ships}) != len(ships):
            raise ValueError(f"Unexpected or duplicated ships for {map_id}")
        sites = [site for name in site_names for site in result.select(("units", "objectGroups", "additionalEcsTemplates", name))]
        if len(sites) != 16:
            raise ValueError(f"Unexpected strategic site count for {map_id}")
        if peaceful:
            trigger = result.block("triggers.debug_in_multiplayer")
            if (not trigger["is_enabled"] or trigger["events.periodicEvent.time"] != 0.25
                or trigger["actions.unitSetProperties.object"] != "all_players_squad"
                or trigger["actions.unitSetProperties.targetableByAi"] is not False
                or trigger["actions.unitSetProperties.isImmortal"] is not True
                or any(site["sam_site__missile_channels_max"] != 0 or site["sam_site__target_channels_max"] != 0 for site in sites)):
                raise ValueError("Peaceful player protection or strategic site settings are invalid")

    if len(document.dumps().encode("utf-8")) >= 512 * 1024:
        raise ValueError(f"Mission exceeds remote size limit: {map_id}")
    ctx.emit(f"multiplayer/nuclear-escalation/{map_id}/{era}/{mode.lower()}.blk", document, validate=validate)


def register(registry):
    for name in MAPS:
        for era in (tuple(ERAS) if name != "kamchatka" else ("2018",)):
            for peaceful in (False, True):
                mode = "peaceful" if peaceful else "normal"
                registry.register(Target(f"ne.{name}.{era}.{mode}", lambda ctx, name=name, era=era, peaceful=peaceful: build(ctx, name, era, peaceful=peaceful)))
