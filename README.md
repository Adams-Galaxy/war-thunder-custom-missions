# War Thunder missions

Custom missions for War Thunder.

`main` contains work in progress for 2.62. The `live-2.61` branch keeps the existing live-server missions and their original paths.

## Multiplayer

- [Archipelago](missions/multiplayer/nuclear-escalation/archipelago/README.md)
- [Southeastern City](missions/multiplayer/nuclear-escalation/southeastern-city/README.md)
- [Kamchatka](missions/multiplayer/nuclear-escalation/kamchatka/README.md)
- [Sandbox](missions/multiplayer/sandbox/README.md)

Open a mission file and use its raw link in **Custom Battles → Missions by URL**. If the game rejects the link, try removing `https://`.

## Singleplayer

[Sandbox](missions/singleplayer/sandbox/README.md) is for local user missions.

## Building

Run `python3 -m generation.nuclear_escalation` to build 2.62 candidates in `build/ne-candidates`, and `python3 -m unittest discover -s tests` to check them. The older missions above can still be rebuilt with `python3 tools/build_variants.py` while the candidates are tested. Source snapshots are in `sources/`.
