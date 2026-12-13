# War Thunder missions · live 2.61

Custom missions for the live server.

- [Archipelago](missions/multiplayer/nuclear-escalation/archipelago/README.md)
- [Southeastern City](missions/multiplayer/nuclear-escalation/southeastern-city/README.md)
- [Kamchatka](missions/multiplayer/nuclear-escalation/kamchatka/README.md)
- [Multiplayer sandbox](missions/multiplayer/sandbox/README.md)
- [Singleplayer sandbox](missions/singleplayer/sandbox/README.md)

Use a mission's raw link in **Custom Battles → Missions by URL**. Remove `https://` if the game rejects it.

Run `python3 tools/build_variants.py` to rebuild the missions and `python3 -m unittest discover -s tests` to check them.
