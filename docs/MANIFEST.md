# Manifest

本文件说明整理包中每个正式文件的用途。

## 顶层说明文件

```text
README.md
  整理包总入口。

MANIFEST.md
  文件清单和用途说明。

CURRENT_STATUS.md
  当前阶段状态。

DEPLOYMENT.md
  部署和启动流程。

SAFETY_RULES.md
  真实运动和安全桥规则。

PACKAGE_AUDIT_20260528.md
  本次完整性、正确性、可运行性审计记录。
```

## ROS 包代码

目录：`ros_workspace/my_robot/`

```text
package.xml
  最小 catkin 包描述，声明运行依赖。

CMakeLists.txt
  最小 catkin 安装规则，安装 scripts 和 config。

config/v03_move_base_shadow.yaml
  开源 move_base shadow 参数。输出不会直接接底盘，输出 topic 为 /my_nav_cmd_vel_test。

config/[OEM identifier].lua
  底盘端 /home/[OEM]/my_ws/src/my_robot/config 中已部署的 Cartographer 2D bypass 配置备份。

config/v03_shadow_goals_5.json
  V0.3-3 多目标 shadow 导航测试的 5 目标示例配置。

scripts/my_map_server.py
  自定义 map server，从 YAML/PGM 发布 /my_static_map。

scripts/estimate_initial_pose.py
  辅助估计 AMCL 初始位姿。

scripts/validate_v02_localization.py
  V0.2 AMCL/定位验证脚本。

scripts/start_v02_amcl_isolated.sh
  V0.2 隔离 AMCL 启动脚本。

scripts/start_v02_amcl_conservative.sh
  V0.2 保守 AMCL 启动脚本。

scripts/start_v03_amcl_tf.sh
  V0.3 启动脚本：停止原厂导航，启动 minimal + laser_sensor + my_map_server + TF-enabled AMCL。

scripts/start_v03_move_base_shadow.sh
  V0.3 shadow move_base 启动脚本，等待 /my_static_map 与 /my_amcl_pose 后启动 /my_move_base。

scripts/validate_v03_shadow_goals.py
  验证 shadow move_base 连续 5+ goal、global/local plan 与 /my_nav_cmd_vel_test 输出；会拒绝真实 /nav_cmd_vel 已有发布者的状态。

scripts/v03_dynamic_mux_stop_test.py
  验证 mux/停机行为的测试脚本。

scripts/v04_safety_bridge.py
  V0.4 安全桥。disabled 默认、安全状态码门槛、速度限幅、deadman、zero burst。

scripts/restore_factory.sh
  回滚原厂栈的脚本。
```

## 地图

目录：`maps/`

```text
first_map.yaml
first_map.pgm
  当前用于 AMCL 的第一版地图，从机器人 /home/[OEM]/my_maps/ 同步而来。
```

## 底盘端镜像快照

目录：`robot_chassis_snapshot_20260528/`

该目录按原始绝对路径去掉开头 `/` 的方式保存底盘端专用文件副本。

```text
home/[OEM]/my_ws/src/
  底盘 my_ws 源码，包括 my_robot、amcl、v03_navigation_pkgs。

home/[OEM]/my_ws/devel/
home/[OEM]/my_ws/build/
  底盘 my_ws 当前编译产物快照。

home/[OEM]/my_maps/
  地图、V0.2/V0.3/V0.4 验证数据和运行日志。

home/[OEM]/.[OEM config]
  指向 /config/[OEM config] 的软链接备份。

config/[OEM config]/
  底盘真实 [OEM config] 配置目录。

opt/ros/noetic/share/[OEM]*/
opt/ros/noetic/share/mr*/
opt/ros/noetic/lib/[OEM]*/
opt/ros/noetic/lib/mr*/
  底盘已安装的 [OEM]/MR 专用 ROS 包 share/lib 文件。
```

这不是 Linux 整机 rootfs 镜像；它是当前控制系统逆向和替换工作涉及的底盘专用文件快照。

## 原厂参数快照

目录：`reference/factory_move_base_param/`

```text
costmap_common.yaml
costmap_global.yaml
costmap_local.yaml
move_base.yaml
smoother.yaml
teb_local_planner_params_four_wheel.yaml
  从机器人 /home/[OEM]/.[OEM config]/robot_param/nav_param/move_base_param/ 归档。
  这是 V0.3 shadow move_base 参数改造的正式来源。
```

注意：这些文件是参考快照，不直接作为开源 move_base 的运行参数。原厂参数中包含 [OEM] 私有 planner/layer/plugin 名称，正式 shadow 参数仍在 `config/v03_move_base_shadow.yaml` 中维护。

## 文档

目录：`docs/workflows/`

```text
v02_amcl_workflow.md
v02_amcl_complete_workflow_20260525.md
v03_move_base_shadow_workflow_20260526.md
v03_3_multi_goal_shadow_workflow_20260602.md
v04_first_closed_loop_motion_checklist_20260602.md
```

目录：`docs/validation/`

```text
V02_LOCALIZATION_VALIDATION.md
v03_shadow_navigation_validation_20260527.md
v03_keyboard_stop_validation_20260526.md
v03_remaining_validation_20260527.md
v03_end_to_end_audit_20260527.md
v03_physical_estop_protocol_20260527.md
v04_first_motion_20260527.md
v04_measurable_motion_20260528.md
```

目录：`docs/status/`

```text
v04_safety_bridge_status_20260527.md
v03_today_full_work_code_archive_20260527.md
```

目录：`docs/reverse_engineering/`

```text
Woosh_[OEM AMR Platform]_底盘完整软件控制架构说明文档.md
```

## 未纳入主包的文件

以下类型文件没有放入正式控制系统包：

```text
a.md/b.md/c.md/q.md 等临时笔记或聊天汇总
MinerU_markdown_* 原始抽取资料
__pycache__ 缓存文件
运行时临时终端输出
```

注意：运行日志未作为正式运行代码放入 `ros_workspace/my_robot/`，但已经在 `robot_chassis_snapshot_20260528/home/[OEM]/my_maps/` 中保留底盘副本。

它们仍保留在原工作区，但不作为正式代码包的一部分。