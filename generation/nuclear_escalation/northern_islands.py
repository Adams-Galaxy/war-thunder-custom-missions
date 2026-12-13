"""Experimental Northern Islands build using one explicitly selected rank."""
import re

from tooling.blk import loads
from tooling.build import Target
from .shared import disable_strategic_sites, protect_players
from .ranks import resolve_templates


SOURCE = "nuclear-escalation/upstream/2.62.0.33/rank-37/northern-islands.blk"
OUTPUT = "multiplayer/sandbox/northern-islands-rank-37"
SITES = ("sam_site_s300", "sam_site_sampt")


def validate(document, *, peaceful):
    if document["mission_settings.mission.level"] != "levels/air_northern_islands.bin":
        raise ValueError("Unexpected Northern Islands level")
    if len(document.select("mission_settings.player.wing")) != 32 or len(document.select("mission_settings.player_teamB.wing")) != 32:
        raise ValueError("Northern Islands must retain both teams' player slots")
    if len(document.select("units.objectGroups")) != 108:
        raise ValueError("Northern Islands must retain its object groups")
    ships = document.select("units.ships").all()
    if len(ships) != 56 or len({ship["name"] for ship in ships}) != len(ships):
        raise ValueError("Northern Islands must retain one rank-selected ship set")
    fields = [group for group in document.select("units.objectGroups")
              if (group.get("name") or "").startswith(("t1_airfield_", "t2_airfield_"))]
    if len(fields) != 12 or any(field.get("additionalEcsTemplates.airfield_respawn_point") is None for field in fields):
        raise ValueError("Northern Islands must retain its airfield respawn components")
    if document.get("ecs_templates_rank_tables") is not None or document.block("imports").names():
        raise ValueError("Northern Islands must not depend on external mission imports or rank tables")
    if peaceful:
        trigger = document.block("triggers.debug_in_multiplayer")
        if (not trigger["is_enabled"] or trigger["events.periodicEvent.time"] != 0.25
            or trigger["actions.unitSetProperties.object"] != "all_players_squad"
            or trigger["actions.unitSetProperties.targetableByAi"] is not False
            or trigger["actions.unitSetProperties.isImmortal"] is not True):
            raise ValueError("Peaceful player protection is not active")
        sites = [site for name in SITES for site in document.select(("units", "objectGroups", "additionalEcsTemplates", name))]
        if len(sites) != 16 or any(site["sam_site__missile_channels_max"] != 0 or site["sam_site__target_channels_max"] != 0 for site in sites):
            raise ValueError("Strategic sites must remain present and have no firing channels")


def build(ctx, *, peaceful):
    document = ctx.load_source(SOURCE)
    resolve_templates(document, ctx.load_source("nuclear-escalation/upstream/2.62.0.33/rank-37/rank-tables.blk"), 37)
    mode = "Peaceful" if peaceful else "Normal"
    document["mission_settings.mission.locName"] = f"Nuclear Escalation · Northern Islands · Rank 37 Test · {mode}"
    if peaceful:
        disable_strategic_sites(document, SITES, expected=16)
        protect_players(document)
        document["mission_settings.mission.locDesc"] = "Explore Northern Islands with AI units present and player protection enabled."
    document = loads(re.sub(r"(?m)^[ \t]+$", "", document.dumps()))
    if len(document.dumps().encode("utf-8")) >= 512 * 1024:
        raise ValueError("Northern Islands mission exceeds the remote mission size limit")
    ctx.emit(f"{OUTPUT}/{mode.lower()}.blk", document, validate=lambda result: validate(result, peaceful=peaceful))


def register(registry):
    registry.register(Target("ne.northern-islands.rank-37.normal", lambda ctx: build(ctx, peaceful=False)))
    registry.register(Target("ne.northern-islands.rank-37.peaceful", lambda ctx: build(ctx, peaceful=True)))
