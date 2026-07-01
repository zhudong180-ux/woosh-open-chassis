# Changelog

All notable changes to the **Woosh Open Chassis** open-source replacement
stack are documented here. Dates use `YYYY-MM-DD`. Phases use the project
naming convention `V0.x` (release-track) and `P0/P1/P2` (incremental
hardening).

## V0.4 — Safety bridge + first closed-loop navigation — 2026-05-27 → 2026-06-10

### Added

- `v04_safety_bridge.py` — guarded velocity bridge from `/my_nav_cmd_vel_test`
  to `/nav_cmd_vel`, with status-code whitelist, velocity clamp, deadman
  timeout, zero-burst shutdown, publisher unregister on disable.
- `v04_p2_repeated_motion_test.py` — 5-trial runner with `clear_costmaps`
  service invocation, odom sanity check, AMCL-jump detection, 90 s timeout.
- `start_v03_amcl_tf.sh` — V0.3 starter that stops the OEM stack and starts
  the isolated AMCL TF-enabled stack on `/my_*` topics.
- `restore_factory.sh` — rollback to the OEM stack on demand.

### Hardened

- P0-1 status-code whitelist updated from 4 codes to 5 codes; explicit
  rejection of `120101000000` (initial E-stop press) and `110201000013`
  (E-stop pressed).
- P0-2 dynamic mux stop test: confirmed that `Keyboard teleop` produces
  `base_cmd_nonzero_count=0` when the SBUS CH7 is off.
- P1-1 bridge `max_angular_z` raised from 0 to 0.10 rad/s after isolated
  validation.
- P1-3.1 costmap integration fix: corrected `OccupancyGrid` lethal /
  inscribed threshold interpretation (`value>=99`, not `>=250`); ASCII
  heatmap confirms obstacle cluster coincides with physical box.

### Verified

- First closed-loop 0.5 m: `status=3 ("Goal reached.")`, odom +0.33 m,
  AMCL +0.29 m, zero-burst on disable, no `/nav_cmd_vel` leak.
- Hardware E-stop auto-disable: verified that pressing the physical
  E-stop produces status `110201000013`, which the bridge catches and
  publishes zero + unregisters the publisher.
- P2 5-trial: 4/5 pass engineering spec (`odom≥0.25 + AMCL≥0.20`); trial 5
  timed out on a chassis angular spike (known chassis overshoot issue,
  tracked for P3 work).

## V0.3 — Shadow navigation — 2026-05-25 → 2026-05-28

### Added

- `start_v03_move_base_shadow.sh` — launches `/my_move_base` that publishes
  to `/my_nav_cmd_vel_test` only; never touches `/nav_cmd_vel` directly.
- `validate_v03_shadow_goals.py` — 3+ goal shadow runner; refuses to run if
  `/nav_cmd_vel` already has a publisher (safety gate).
- `validate_v02_localization.py` — closed-loop verification of bypass AMCL.
- `v03_dynamic_mux_stop_test.py` — validates `Keyboard teleop` → mux idle
  → zero cmd_vel behavior.
- `v03_move_base_shadow.yaml` — community `move_base` + DWA config tuned
  for the OEM chassis (clamped to bridge limits).
- `p13_rviz_visual_check.rviz` — RViz subscription list for overlay
  verification.

### Verified

- Shadow planner produces sensible 2-D paths for 3 hand-picked goals.
- DWA velocity cap aligned with bridge `max_linear_x=0.05`,
  `max_angular_z=0.10`.

## V0.2 — Bypass localization — 2026-05-21 → 2026-05-25

### Added

- `my_map_server.py` — minimal `OccupancyGrid` re-publisher that converts
  the community-built `.pgm` map into a `/my_static_map` topic with a
  dedicated service.
- `estimate_initial_pose.py` — laser-scan vs map score-grid search for
  AMCL initial pose, using a 7×7-pixel inflation mask.
- `start_v02_amcl_isolated.sh` / `start_v02_amcl_conservative.sh` — two
  AMCL launch variants; conservative one suppresses in-map jumps during
  initial alignment.

### Verified

- Community-built map loads and AMCL converges within `~10 s`.
- Initial-pose estimator publishes the top-8 candidates ranked by
  map-laser overlap.

## V0.1 — Bypass mapping — 2026-03 to 2026-04

- Built `first_map.pgm` using community Cartographer with a custom
  `[OEM]_cartographer_bypass.lua` configuration that bypasses OEM front-end.
- Verified map coverage by teleop-driving through the work area.

## Repository note

This `CHANGELOG.md` describes the **final state** of each phase. The
intermediate drafts and debugging iterations live in the private
`[OEM]-archive` repository under `docs/audit/` and
`docs/journal/sessions/`.