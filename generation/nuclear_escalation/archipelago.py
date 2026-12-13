"""An initial build target for the 2018 Archipelago mission."""
from tooling.build import Target
from .shared import disable_strategic_sites, protect_players
from .spawns import add_quick_start

AIRCRAFT = {"01": (1500., 6000.), "02": (1500., 6000.), "03": (1500., 6000.),
            "04": (3500., 6000.), "05": (3500., 6000.), "main": (7000., 1500.)}


def normal_2018(ctx):
    mission = ctx.load_source("nuclear-escalation/archipelago/2018.blk")
    mission["mission_settings.mission.locName"] = "Nuclear Escalation · Archipelago · 2018 · Normal"

    def validate(document):
        if document["mission_settings.mission.level"] != "levels/air_archipelago.bin":
            raise ValueError("Unexpected Archipelago level")

    ctx.emit("multiplayer/nuclear-escalation/archipelago/2018/normal.blk", mission, validate=validate)


def peaceful_2018(ctx):
    mission = ctx.load_source("nuclear-escalation/archipelago/2018.blk")
    disable_strategic_sites(mission, expected=16)
    protect_players(mission)
    add_quick_start(mission, AIRCRAFT, ("04", "05"), ("01", "02", "03"))
    mission["mission_settings.mission.locName"] = "Nuclear Escalation · Archipelago · 2018 · Peaceful"
    mission["mission_settings.mission.locDesc"] = (
        "Custom version of the event mission with 2018-era air defenses. "
        "Stars mark Soviet-aligned air defenses; crosses mark NATO. "
        "All map units remain present, strategic sites have zero engagement channels, "
        "and every player vehicle is continuously hidden from AI targeting and made immortal. "
        "Quick-start aircraft, helicopter, and naval spawns are enabled."
    )
    def validate(document):
        if document["mission_settings.mission.level"] != "levels/air_archipelago.bin":
            raise ValueError("Unexpected Archipelago level")
        if not document["triggers.debug_in_multiplayer.is_enabled"]:
            raise ValueError("Peaceful protection is disabled")
    ctx.emit("multiplayer/nuclear-escalation/archipelago/2018/peaceful.blk", mission, validate=validate)


def register(registry):
    registry.register(Target("ne.archipelago.2018.normal", normal_2018))
    registry.register(Target("ne.archipelago.2018.peaceful", peaceful_2018))
