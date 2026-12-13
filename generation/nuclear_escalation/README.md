# Nuclear Escalation generation

Run `python3 -m generation.nuclear_escalation --list` to see targets, or run it without arguments to build candidates in `build/ne-candidates`.

The old maps use the refreshed 2.62.0.33 sources at their existing fixed ranks, with explicit airfield spawn triggers for live-server compatibility. The Kamchatka peaceful diagnostic loaded on the live server; the other outputs still need custom-room tests. Northern Islands has a separate rank-37 test; it is not an all-ranks mission.

Run `python3 -m generation.nuclear_escalation.review` to compare candidates with the current missions. Add `--details 5` to see examples.
