# V0.3 端到端复查审计记录 - 2026-05-27

本记录对应用户要求的“从头到尾详细检查、彻底检查、确认是否做到并验证过”。

结论先写在前面：当前已经做到并现场复查通过的是 **V0.3 shadow navigation**，也就是开源 AMCL 接管 `my_map -> odom` TF、标准 ROS1 `move_base` 在影子模式规划并只输出到 `/my_nav_cmd_vel_test`。当前没有做到、也没有被允许做的是 V0.4 真实速度桥接，即还没有把 `/my_nav_cmd_vel_test` 接到 `/nav_cmd_vel`，更没有写 `/base_cmd_vel`。

## 审计范围

本次复查覆盖：

1. 本地脚本、配置、文档是否存在。
2. 本地 shell 脚本语法和 YAML 结构是否正确。
3. 机器人端部署文件是否和本地一致。
4. 机器人 ROS master、运行节点、进程结构是否是 V0.3 shadow 状态。
5. AMCL/map/TF 是否仍然工作。
6. `move_base` costmap frame、footprint、recovery 参数、DWA 限速是否正确加载。
7. 速度 topic 是否仍然保持安全隔离。
8. 重新发送一次 shadow-only goal，并 cancel，确认只触发 `/my_nav_cmd_vel_test`。
9. 检查当前日志中的 `WARN/ERROR/FATAL/recovery` 线索。

## 本地工件检查

存在并已检查的本地文件：

```text
v02_scripts/start_v03_amcl_tf.sh
v03_scripts/start_v03_move_base_shadow.sh
v03_scripts/v03_move_base_shadow.yaml
v03_physical_estop_protocol_20260527.md
v03_keyboard_stop_validation_20260526.md
v03_shadow_navigation_validation_20260527.md
v03_move_base_shadow_workflow_20260526.md
```

本地脚本/YAML 校验：

```text
bash -n v02_scripts/start_v03_amcl_tf.sh: PASS
bash -n v03_scripts/start_v03_move_base_shadow.sh: PASS
YAML parse and required-field assertions: PASS
```

本地关键配置断言：

```text
global_costmap.global_frame == my_map
local_costmap.global_frame == odom
global_costmap.footprint exists
local_costmap.footprint exists
global_costmap.robot_radius absent
local_costmap.robot_radius absent
recovery_behavior_enabled == false
```

本地文件哈希：

```text
de9cbe6d4a4710aac5cd054473eaefc1dd3cb1a83ef3aa814fc02e0c9a9795c3  v02_scripts/start_v03_amcl_tf.sh
4bb9292b124fcdf135dc652f54cba3e10b6f78167f4c04c84b886ea425a826ae  v03_scripts/start_v03_move_base_shadow.sh
9d1d75f340cf9024442f17c3ec797e710107c7f8f411facf4563613a011d35b6  v03_scripts/v03_move_base_shadow.yaml
```

## 机器人部署一致性

机器人端部署文件哈希：

```text
de9cbe6d4a4710aac5cd054473eaefc1dd3cb1a83ef3aa814fc02e0c9a9795c3  /home/[OEM]/my_ws/src/my_robot/scripts/start_v03_amcl_tf.sh
4bb9292b124fcdf135dc652f54cba3e10b6f78167f4c04c84b886ea425a826ae  /home/[OEM]/my_ws/src/my_robot/scripts/start_v03_move_base_shadow.sh
9d1d75f340cf9024442f17c3ec797e710107c7f8f411facf4563613a011d35b6  /home/[OEM]/my_ws/src/my_robot/config/v03_move_base_shadow.yaml
```

结论：机器人端部署文件和本地文件一致。

机器人端脚本/YAML 校验：

```text
bash -n ~/my_ws/src/my_robot/scripts/start_v03_amcl_tf.sh: PASS
bash -n ~/my_ws/src/my_robot/scripts/start_v03_move_base_shadow.sh: PASS
remote YAML parse and required-field assertions: PASS
```

## ROS 运行态

ROS master 检查：

```text
ROS_MASTER_OK
```

关键节点：

```text
/laser
/laser_1
/laser_2
/mobile_base_nodelet_manager
/my_amcl
/my_map_server
/my_move_base
/rosout
/[OEM robot pose ekf]
```

没有出现：

```text
/move_base
/[OEM localization]
```

结论：当前不是原厂完整导航栈，而是 V0.3 shadow 栈：底盘基础驱动和激光保留，原厂定位/导航停止，开源 AMCL 和 shadow `move_base` 运行。

关键进程：

```text
roscore / rosmaster
roslaunch minimal.launch
roslaunch laser_sensor.launch
my_map_server.py
amcl ... _tf_broadcast:=true ... __name:=my_amcl
```

## AMCL、地图和 TF

AMCL pose：

```text
/my_amcl_pose/header.frame_id: my_map
```

地图：

```text
/my_static_map/header.frame_id: my_map
```

TF `my_map -> odom`：

```text
Translation: [9.545, 2.650, 0.000]
RPY degree: [0.156, 0.115, -75.039]
```

TF `my_map -> base_footprint`：

```text
Translation: [9.545, 2.650, 0.000]
RPY degree: [-0.004, -0.003, -74.965]
```

结论：AMCL 正在以 `my_map` 为全局坐标发布定位结果，且 `my_map -> odom -> base_footprint` 链路有效。

## move_base shadow 参数

costmap header：

```text
/my_move_base/global_costmap/costmap/header.frame_id: my_map
/my_move_base/local_costmap/costmap/header.frame_id: odom
```

运行时参数：

```text
/my_move_base/global_costmap/global_frame: my_map
/my_move_base/local_costmap/global_frame: odom
/my_move_base/recovery_behavior_enabled: false
/my_move_base/clearing_rotation_allowed: false
/my_move_base/DWAPlannerROS/max_vel_trans: 0.15
/my_move_base/DWAPlannerROS/max_vel_theta: 0.25
```

运行时 footprint：

```text
[[0.35,0.222],[0.321,0.251],[-0.321,0.251],[-0.35,0.222],[-0.35,-0.222],[-0.321,-0.251],[0.321,-0.251],[0.35,-0.222]]
```

inflation：

```text
global inflation_radius: 0.55
local inflation_radius: 0.55
global cost_scaling_factor: 4.0
local cost_scaling_factor: 4.0
```

scan 订阅者：

```text
/mobile_base_nodelet_manager
/my_amcl
/my_move_base
```

结论：shadow `move_base` 正在使用 `/scan`，global costmap 在 `my_map`，local costmap 在 `odom`，并已加载原厂 8 点 footprint，不再使用旧的偏小 `robot_radius: 0.25`。

## 速度安全隔离

复查后的 topic 关系：

```text
/nav_cmd_vel
  Publishers: None
  Subscribers: /mobile_base_nodelet_manager

/base_cmd_vel
  Publishers: /mobile_base_nodelet_manager
  Subscribers: /mobile_base_nodelet_manager

/my_nav_cmd_vel_test
  Publishers: /my_move_base
  Subscribers: None
```

结论：开源 shadow 栈没有写 `/nav_cmd_vel`，也没有写 `/base_cmd_vel`。`/my_move_base` 的速度只到 `/my_nav_cmd_vel_test`，并且没有 subscriber，所以不会驱动真实底盘。

## Shadow goal 复测

本次额外发送了一个 shadow-only goal：

```text
topic: /move_base_simple/goal
frame_id: my_map
position: x=9.80, y=2.65, z=0.0
orientation: z=-0.609, w=0.793
```

结果：

```text
/move_base/status: 新目标 status=1
text: This goal has been accepted by the simple action server
```

`/my_nav_cmd_vel_test` 样本：

```text
linear.x: 0.0
angular.z: -0.060000002384185784
```

随后发布 cancel：

```text
/move_base/cancel actionlib_msgs/GoalID "{}"
```

cancel 后：

```text
/move_base/status: status=2
/my_nav_cmd_vel_test: no new sample within timeout
/nav_cmd_vel: Publishers None
/my_nav_cmd_vel_test: Publishers /my_move_base, Subscribers None
```

结论：shadow `move_base` 可以接收目标并输出测试速度；cancel 生效；整个过程没有让 `/nav_cmd_vel` 获得 publisher。

## 日志检查

日志目录：

```text
/var/log/[OEM]/roslog/log/b7ea2bd6-5996-11f1-8899-00e04c69b3b8
```

窄查统计：

```text
WARN /my_move_base: 0
ERROR /my_move_base: 1
FATAL /my_move_base: 0
Aborting: 1
Clearing costmap: 0
Rotating: 0
Recovery behavior started: 0
```

唯一 `/my_move_base` ERROR 内容：

```text
Aborting because the robot appears to be oscillating over and over. Even after executing all recovery behaviors
```

这条发生在 shadow 模式的早前目标运行期间。因为 `/my_nav_cmd_vel_test` 没有 subscriber，真实底盘不会动，所以 `move_base` 看到里程计位置不按命令变化，长时间后进入 oscillation abort 是合理现象。这不是速度安全问题，但说明当前 shadow 模式不能证明“真实车辆会按规划行驶”。

`/move_base/recovery_status`：

```text
NO_RECOVERY_STATUS_MSG
```

结论：没有观察到实际 recovery status 消息；日志中的 recovery 插件初始化 INFO 是标准 `move_base` 启动行为，不等于执行了恢复动作。

## 已做到并已验证

1. 已反向确认原厂架构核心路径：底盘基础驱动、激光、mux、原厂定位/导航、速度 topic 关系。
2. 已完成 V0.2 隔离 AMCL 基线，并保留回退脚本。
3. 已完成 V0.3-1：按方案 A 停原厂定位/导航，保留 `minimal.launch + laser_sensor.launch`，开源 AMCL 发布 `my_map -> odom`。
4. 已完成 V0.3-2：标准 ROS1 `move_base` 以 `/my_move_base` 节点运行，速度 remap 到 `/my_nav_cmd_vel_test`。
5. 已完成 V0.3-3 的多目标 shadow goal 行为验证；V0.3-3 整体仍是进行中，因为 costmap 人工/实物验收和动态安全验收尚未全部通过。
6. 已把 costmap 从旧 `robot_radius: 0.25` 改成原厂 8 点 footprint，并在机器人运行时参数中验证加载成功。
7. 已验证 `/nav_cmd_vel` 没有 publisher，`/my_nav_cmd_vel_test` 没有 subscriber，未触碰真实速度入口。
8. 已记录物理急停静态测试：ROS 图保持，`/odom` 和 `/scan` 继续，`/status_code` 会随急停状态变化。

## 没有做到，不能假装已经做到

1. 还没有做 RViz/costmap 可视化质量验收。当前知道 costmap 在发布，但还没有人工确认障碍物膨胀、可通行区域、局部窗口是否合理。
2. 已做一次动态 mux 急停测试，但未通过：`/key_cmd_vel` 零速度覆盖期间仍记录到 2 个 `/base_cmd_vel` 非零样本。
3. 还没有写 V0.4 safety bridge。
4. 还没有把 `/my_nav_cmd_vel_test` 桥接到 `/nav_cmd_vel`。
5. 从未允许、也没有实现直接写 `/base_cmd_vel`。
6. 还没有验证真实底盘按开源规划闭环行驶，因为当前 shadow 模式故意没有让速度进入底盘。

## 最终判断

如果问题是“V0.3 shadow 架构是否做到、是否部署、是否运行、是否验证过”，答案是：**V0.3-1 和 V0.3-2 已通过；V0.3-3 只能算部分通过/进行中**。

如果问题是“开源导航是否已经真正接管底盘并让机器人自动行驶验证过”，答案是：**没有，还不能这么说**。目前只到安全影子模式。2026-05-27 后续补测中，`inflation_radius=1.0` 的 costmap 数据验收和 A/B/C shadow goal 复测通过，但动态 mux 急停测试未通过，因此 V0.4 safety bridge 继续阻塞。