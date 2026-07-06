# Woosh Open Chassis — Reverse-Engineered ROS1 Navigation Stack

> An open-source **ROS1 Noetic** localization + planning + safety-bridge stack
> that replaces the proprietary `[OEM]` AMR control plane while preserving the
> original chassis driver, hardware E-stop, and SBUS manual remote.

[![ROS1 Noetic](https://img.shields.io/badge/ROS1-Noetic-22314E?logo=ros)](https://wiki.ros.org/noetic)
[![Python 3](https://img.shields.io/badge/Python-3-3776AB?logo=python)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](./LICENSE)

---

## What this project is

A four-month reverse-engineering effort on a real `[OEM AMR Platform]`
omni-directional mobile robot. The robot shipped with a closed-source
navigation / localization stack; this repository contains the **open-source
replacement** that I built, deployed, and verified on the actual hardware.

The work spans mapping → localization → shadow planning → a guarded
velocity bridge → real closed-loop navigation → safety audits.

## Highlights

- **Full open-source replacement of the proprietary localization + planning
  stack** using `map_server` + community `amcl` + community `move_base` (DWA).
- **Verified on real hardware**: 4 / 5 closed-loop trials reached the target
  (`status_code=3`, odom ≥ 0.25 m, AMCL ≥ 0.20 m, chassis overshoot bounded).
- **Safety-first design**: status-code whitelist, velocity clamping, deadman
  timeout, zero-burst shutdown, hardware E-stop auto-disable.
- **Topic isolation**: the open-source stack runs in its own namespace
  (`/my_*`), never collides with the OEM stack, and is started/stopped
  without disturbing the chassis driver or hardware E-stop.
- **Reproducible audit trail**: every phase (V0.2 AMCL → V0.3 shadow
  → V0.4 safety bridge → P0-1/P0-2/P1-1/P1-2/P1-3/P2) has its own
  workflow + validation document.
- **Six-section business brief** (`docs/business/six_section_brief.{docx,md}`):
  业务需求 / 数据形态 / 方案算法 / 关键实现 / 指标效果 / 复盘 — written for
  recruiters and project stakeholders, sanitized to remove OEM-sensitive
  identifiers.

## Architecture

```
                                ┌────────────────────────────────┐
   /scan  (LiDAR, 360°)         │                                │
        │                       │   Open-source nav (this repo)  │
        ▼                       │                                │
   /my_amcl ──► /my_amcl_pose   │                                │
                                │       ┌────────────────────┐   │
   /my_static_map ◄─── my_      │       │   /my_move_base     │   │
                  map_server    │       │   (DWA planner)     │   │
                                │       └─────────┬──────────┘   │
                                │                 ▼              │
                                │     /my_nav_cmd_vel_test       │
                                │                 │              │
                                │       ┌─────────▼──────────┐   │
                                │       │ v04_safety_bridge  │   │
                                │       │  • status whitelist│   │
                                │       │  • velocity clamp  │   │
                                │       │  • deadman timeout │   │
                                │       │  • zero-burst kill │   │
                                │       └─────────┬──────────┘   │
                                │                 ▼              │
                                │           /nav_cmd_vel         │
                                └────────────────│───────────────┘
                                                 ▼
                                  OEM cmd_vel_mux (preserved)
                                                 ▼
                                  OEM chassis driver (preserved)
                                                 ▼
                                       motors (preserved)

  /key_cmd_vel (SBUS remote, priority 10)  ──────────┐
                                                    ▼
                                               cmd_vel_mux
                                                (always wins)
```

Key design choices:

- **Open-source and OEM stacks coexist, never collide.** The OEM stack is
  stopped cleanly before the open-source one is started
  (`start_v03_amcl_tf.sh`).
- **Bridge is disabled by default**, has an explicit whitelist of chassis
  status codes, and only ever touches `/nav_cmd_vel` (priority 3) which the
  SBUS remote (priority 10) can always override.
- **Restore path**: `restore_factory.sh` re-launches the OEM stack in case
  of any trouble.

## Repository layout

```
woosh-main/
├── README.md                         ← you are here
├── CHANGELOG.md                      ← V0.1 → V0.4 phase history
├── LICENSE                           ← MIT
├── docs/
│   ├── CURRENT_STATUS.md             ← phase progress snapshot
│   ├── DEPLOYMENT.md                 ← run / verify / rollback
│   ├── MANIFEST.md                   ← asset inventory
│   ├── SAFETY_RULES.md               ← hard constraints
│   ├── PACKAGE_AUDIT_20260528.md     ← package integrity report
│   ├── workflows/                    ← 4 finalized workflows
│   ├── validation/                   ← 12 finalized validation reports
│   ├── status/                       ← phase status snapshots
│   ├── research/                     ← 6 research papers (raw + curated)
│   ├── business/                     ← six-section business brief (Word + MD)
│   ├── audit-report/                 ← sanitized reverse-engineering audit (Word + MD)
│   ├── lessons-learned/              ← 20-problem retrospective (Word + MD)
│   └── reverse_engineering/
│       └── [OEM]_chassis_software_architecture.md   ← sanitized
├── reference/
│   ├── README.md                     ← how to interpret these snapshots
│   ├── costmap_common.yaml           ← sanitized OEM costmap layers
│   ├── costmap_global.yaml           ← sanitized
│   ├── costmap_local.yaml            ← sanitized
│   ├── move_base.yaml                ← sanitized (planner names redacted)
│   ├── smoother.yaml                 ← velocity smoother
│   └── teb_local_planner_params_four_wheel.yaml
├── ros_workspace/
│   └── my_robot/                     ← core ROS1 catkin package (12 scripts + 3 configs)
└── maps/
    ├── README.md
    └── first_map.yaml                ← self-built map (PGM in archive repo)
```

## Quick start (sanitized)

```bash
# On a workstation with ROS1 Noetic + catkin tools installed:
mkdir -p ~/catkin_ws/src
cp -r ros_workspace/my_robot ~/catkin_ws/src/
cd ~/catkin_ws && catkin_make
source devel/setup.bash

# Start the isolated open-source stack (preserves OEM driver)
rosrun my_robot start_v03_amcl_tf.sh start

# In another shell, start the shadow move_base (does NOT publish to /nav_cmd_vel)
rosrun my_robot start_v03_move_base_shadow.sh

# Validate the shadow output without enabling the bridge
rosrun my_robot validate_v03_shadow_goals.py

# When satisfied with shadow output, enable the safety bridge
# (default: disabled, see v04_safety_bridge.py for whitelist + clamp params)
rosparam set /v04_safety_bridge/enabled true
rosrun my_robot v04_safety_bridge.py
```

> Full deployment procedure, including hardware E-stop checks, status-code
> whitelist interpretation, and rollback steps, is in `docs/DEPLOYMENT.md`.

## Project status

| Phase | Status | Evidence |
|---|---|---|
| V0.1 bypass mapping | ✅ | `first_map.pgm` built with community Cartographer |
| V0.2 bypass localization (AMCL) | ✅ | `docs/validation/V02_LOCALIZATION_VALIDATION.md` |
| V0.3 shadow move_base | ✅ | `docs/workflows/v03_move_base_shadow_workflow_20260526.md` |
| V0.3-3 multi-goal shadow | ✅ | 3 goals A/B/C through shadow |
| V0.4 safety bridge (manual mode) | ✅ | `docs/status/v04_safety_bridge_status_20260527.md` |
| V0.4 first closed-loop 0.5 m | ✅ | odom +0.33 m, AMCL +0.29 m, status=3 |
| V0.4 E-stop auto-stop bridge | ✅ | validated against real E-stop press |
| P0-1 status-code whitelist | ✅ | 5 codes whitelisted, 2 explicitly rejected |
| P0-2 dynamic mux stop test | ✅ | base_cmd_nonzero_count=0 |
| P1-3 RViz overlay + physical obstacle | ✅ | ASCII heatmap confirms lethal(100)+inscribed(99) at 0.6–0.7 m |
| P2 5-trial closed-loop | ⚠️ 4/5 | engineering pass with `odom≥0.25 + AMCL≥0.20` |
| P3 soft-guide line | ⏸ pending | blocked on chassis velocity overshoot analysis |

## Tech I worked with

- **ROS1 Noetic** — nodes, topics, services, actions, TF, launch, nodelets.
- **Python** — ROS nodes, geometry/TF transformations, map-server rewrite,
  AMCL initial-pose estimator, multi-trial test runners, JSONL audit logs.
- **Bash** — repeatable `start` / `stop` / `rollback` scripts with
  defensive checks (refuse to run if a conflicting topic already has a
  publisher).
- **AMCL / move_base / DWA / costmap_2d** — tuning oscillation timeout,
  DWA velocity cap, xy/yaw goal tolerance, clearing costmaps on trial
  restart.
- **LiDAR + depth-camera fusion** — front/rear 2-D LiDAR (`/scan_1`,
  `/scan_2` → `/scan` merger), depth-camera cloud → costmap obstacle layer.
- **Hardware safety** — physical E-stop wiring, SBUS remote priority
  arbitration, status-code whitelist + auto-disable.

## Research context

Six papers in `docs/research/` cover the broader 2024–2026 landscape of
outdoor delivery, consumer-grade, and autonomous-delivery navigation
systems — to put this project's design choices in context.

## Author

Open-source stack designed, implemented, debugged, and verified on real
hardware by **zhudong180-ux** as a personal portfolio project, 2026-03 to
2026-06.

---

> **Privacy note**: All OEM-proprietary identifiers (plugin names, internal
> IPs, contact emails, hostnames, service IDs, camera serial numbers) have
> been replaced with `[OEM …]` placeholders in this repository. The original
> (unsanitized) versions are kept in a separate private archive repository.