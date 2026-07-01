# Package Audit 2026-05-28

本文件记录对 `[OEM identifier]/` 的完整性、正确性和可运行性审计。

## 结论

整理包现在可以作为当前阶段的正式包使用。

范围说明：这个结论覆盖 V0.2 AMCL、V0.3 shadow move_base、V0.4 safety bridge、手动真实运动验证、急停停桥验证、SBUS 遥控恢复，以及相关文档/地图/原厂参数参考归档。它不等于已经完成真实闭环 move_base 导航；闭环导航仍未开始。

## 本次发现并修正的问题

1. 机器人端部署版本与本地旧副本有 3 个文件不一致：

```text
my_map_server.py
estimate_initial_pose.py
start_v02_amcl_isolated.sh
```

已按机器人当前部署版本覆盖整理包。后续应以 `[OEM identifier]/ros_workspace/my_robot/` 为正式来源，不再以旧的 `v02_scripts/`、`v03_scripts/` 目录作为最终判断依据。

2. 整理包中曾出现 `__pycache__`/`.pyc` 编译缓存。

已清理。这类文件不属于正式包。

3. 原厂 move_base 参数目录未归档。

已从机器人归档到：

```text
reference/factory_move_base_param/
```

包含：

```text
costmap_common.yaml
costmap_global.yaml
costmap_local.yaml
move_base.yaml
smoother.yaml
teb_local_planner_params_four_wheel.yaml
```

注意：这些是参考快照。原厂参数包含 [OEM] 私有插件，例如 `[OEM global planner]/NavfnROS`、`costmap_2d::[OEM tof layer]`、`costmap_2d::[OEM narrow layer]`，不能直接作为开源 shadow move_base 的运行配置。

4. 底盘端还有文件只存在于机器人，不在 Jetson 正式整理包中。

已新增完整底盘专用文件快照：

```text
robot_chassis_snapshot_20260528/
```

已复制范围：

```text
/home/[OEM]/my_ws/src
/home/[OEM]/my_ws/devel
/home/[OEM]/my_ws/build
/home/[OEM]/my_maps
/home/[OEM]/.[OEM config] -> /config/[OEM config]
/config/[OEM config]
/opt/ros/noetic/share/[OEM]*
/opt/ros/noetic/share/mr*
/opt/ros/noetic/lib/[OEM]*
/opt/ros/noetic/lib/mr*
```

另外已把底盘已部署但正式包缺失的 `my_robot/config/[OEM identifier].lua` 补入：

```text
ros_workspace/my_robot/config/[OEM identifier].lua
```

## 已验证项目

完成以下静态验证：

```text
bash -n ros_workspace/my_robot/scripts/*.sh
PYTHONDONTWRITEBYTECODE=1 python3 -m py_compile ros_workspace/my_robot/scripts/*.py
XML parse ros_workspace/my_robot/package.xml
YAML parse ros_workspace/my_robot/config/*.yaml
YAML parse reference/factory_move_base_param/*.yaml
YAML parse maps/*.yaml
VS Code diagnostics: no errors found
```

完成以下一致性验证：

```text
整理包脚本/config 与机器人 /home/[OEM]/my_ws/src/my_robot 中当前部署版本逐项 SHA256 MATCH
所有 ros_workspace/my_robot/scripts/*.py 和 *.sh 均为可执行权限
包内无 __pycache__ 或 .pyc 文件
robot_chassis_snapshot_20260528 中已保存 3066 个底盘端 regular files 的副本
```

说明：`/home/[OEM]/my_maps/v04_motion_recover/minimal.log` 是仍在变化的运行日志。已复制快照；如果底盘继续运行，该日志后续新增内容会继续只先出现在底盘上，需要再次增量同步。

## 仍需现场验证的内容

以下内容不能只靠静态检查证明：

```text
重新启动 V0.3 AMCL TF 后当前地图位姿是否准确
shadow move_base 当前目标规划是否合理
bridge 输入切到 /my_nav_cmd_vel_test 后的真实闭环导航
状态码 110302000000 是否应加入长期允许列表
```

这些项目必须按 `SAFETY_RULES.md` 和 `DEPLOYMENT.md` 的现场流程逐步验证。

## 当前正式入口

```text
ros_workspace/my_robot/scripts/start_v03_amcl_tf.sh
ros_workspace/my_robot/scripts/start_v03_move_base_shadow.sh
ros_workspace/my_robot/scripts/v04_safety_bridge.py
ros_workspace/my_robot/scripts/restore_factory.sh
ros_workspace/my_robot/config/v03_move_base_shadow.yaml
ros_workspace/my_robot/config/[OEM identifier].lua
```
