"""Reusable Nuclear Escalation mission transformations."""
from tooling.blk import Block


def protect_players(document):
    trigger = document.block("triggers.debug_in_multiplayer")
    if trigger["actions.unitSetProperties.object"] != "all_players_squad":
        raise ValueError("Peaceful trigger does not protect all players")
    if trigger["actions.unitSetProperties.targetableByAi"] is not False or trigger["actions.unitSetProperties.isImmortal"] is not True:
        raise ValueError("Peaceful trigger lacks player protection")
    trigger["is_enabled"] = True
    trigger["events.periodicEvent.time"] = 0.25


def disable_strategic_sites(document, template_names=("sam_site_s300", "sam_site_sampt"), *, expected=None):
    sites = []
    for name in template_names:
        sites.extend(document.select(("units", "objectGroups", "additionalEcsTemplates", name)).all())
    if expected is not None and len(sites) != expected:
        raise ValueError(f"Expected {expected} strategic sites, found {len(sites)}")
    if not sites or any(not isinstance(site, Block) for site in sites):
        raise ValueError("No valid strategic site blocks")
    for site in sites:
        for field in ("sam_site__missile_channels_max", "sam_site__target_channels_max"):
            if site.select((field,)).all():
                raise ValueError(f"Strategic site already defines {field}")
        names = site.names()
        anchor = next((name for name in names if names.count(name) == 1), None)
        for field in ("sam_site__missile_channels_max", "sam_site__target_channels_max"):
            if anchor:
                site.insert(field, 0, before=(anchor,), type="i")
            else:
                site.add(field, 0, type="i")
