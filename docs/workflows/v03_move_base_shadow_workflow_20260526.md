# V0.3-2 move_base 影子导航工作流记录

## 当前阶段结论

V0.3-2 已完成第一轮安全影子验证：标准 ROS1 `move_base` 已经在底盘上启动为 `/my_move_base`，使用开源导航包 `move_base + navfn + dwa_local_planner + costmap_2d`，全局 frame 为 `my_map`，局部 frame 为 `odom`，障碍输入为工厂融合激光 `/scan`。

最关键的安全边界已经验证：`move_base` 的速度输出被 remap 到 `/my_nav_cmd_vel_test`，没有发布到 `/nav_cmd_vel`，也没有接入 `/base_cmd_vel`，所以这一步不会驱动底盘真实运动。

## 依赖前置状态

V0.3-2 依赖 V0.3-1 已经处于工作状态：

1. 工厂完整 `maxmal.launch` 已停止。
2. 工厂 `/[OEM localization]` 和 `/move_base` 不存在。
3. 底层基础栈仍在：`minimal.launch + laser_sensor.launch`。
4. `/odom` 和 `/scan` 正常。
5. 自己的 AMCL 正在发布 `my_map -> odom`。
6. TF 链为 `my_map -> odom -> base_footprint`。

V0.3-1 启动脚本仍然是：

```bash
~/my_ws/src/my_robot/scripts/start_v03_amcl_tf.sh start
```

## 新增文件

本地工作区：

```bash
v03_scripts/v03_move_base_shadow.yaml
v03_scripts/start_v03_move_base_shadow.sh
```

机器人部署路径：

```bash
~/my_ws/src/my_robot/config/v03_move_base_shadow.yaml
~/my_ws/src/my_robot/scripts/start_v03_move_base_shadow.sh
```

## 配置逻辑

`v03_move_base_shadow.yaml` 的核心策略：

1. `base_global_planner: navfn/NavfnROS`，先用 ROS1 标准全局规划器，减少变量。
2. `base_local_planner: dwa_local_planner/DWAPlannerROS`，先用标准 DWA 局部规划器。
3. `global_costmap.global_frame: my_map`，因为开源 AMCL 的全局定位 frame 是 `my_map`。
4. `local_costmap.global_frame: odom`，局部代价地图跟随底盘里程计。
5. 全局静态地图使用 `/my_static_map`。
6. 全局和局部障碍层都使用融合后的 `/scan`。
7. 速度限制非常保守：`max_vel_x=0.15`，`max_vel_trans=0.15`，`max_vel_theta=0.25`。
8. 关闭恢复行为：`recovery_behavior_enabled=false`，避免影子阶段出现不可控恢复动作。

脚本 `start_v03_move_base_shadow.sh` 的核心逻辑：

1. source ROS Noetic 和 `~/my_ws/devel/setup.bash`。
2. 设置 `ROS_MASTER_URI=http://[INTERNAL_IP]:11311` 和 `ROS_IP=[INTERNAL_IP]`。
3. 清理旧的 `/my_move_base`。
4. 如果发现工厂 `/[OEM localization]` 或 `/move_base` 存活，直接拒绝启动。
5. 等待 `/my_static_map` 和 `/my_amcl_pose` 可用。
6. 将参数加载到 `/my_move_base` 命名空间。
7. 启动：

```bash
rosrun move_base move_base \
  __name:=my_move_base \
  cmd_vel:=/my_nav_cmd_vel_test
```

这里最重要的是 `cmd_vel:=/my_nav_cmd_vel_test`，它保证标准 `move_base` 的速度输出不会进入工厂底盘速度链路。

## 本地验证

本地 Bash 和 YAML 校验已通过：

```bash
bash -n v03_scripts/start_v03_move_base_shadow.sh
python3 -c 'import yaml; yaml.safe_load(open("v03_scripts/v03_move_base_shadow.yaml"))'
```

后来发现 DWA 参数使用了旧名字，日志提示：

```text
Parameter max_trans_vel is deprecated. Use max_vel_trans instead.
Parameter min_trans_vel is deprecated. Use min_vel_trans instead.
Parameter max_rot_vel is deprecated. Use max_vel_theta instead.
Parameter min_rot_vel is deprecated. Use min_vel_theta instead.
```

已修正为 Noetic 识别的参数：

```yaml
max_vel_trans: 0.15
min_vel_trans: 0.02
max_vel_theta: 0.25
min_vel_theta: 0.05
```

## 远端部署命令

```bash
scp v03_scripts/v03_move_base_shadow.yaml \
  [OEM]@[INTERNAL_IP]:~/my_ws/src/my_robot/config/v03_move_base_shadow.yaml

scp v03_scripts/start_v03_move_base_shadow.sh \
  [OEM]@[INTERNAL_IP]:~/my_ws/src/my_robot/scripts/start_v03_move_base_shadow.sh

ssh [OEM]@[INTERNAL_IP] \
  'chmod +x ~/my_ws/src/my_robot/scripts/start_v03_move_base_shadow.sh && \
   bash -n ~/my_ws/src/my_robot/scripts/start_v03_move_base_shadow.sh'
```

## 启动命令

```bash
ssh [OEM]@[INTERNAL_IP] \
  'source /opt/ros/noetic/setup.bash; \
   source ~/my_ws/devel/setup.bash; \
   export ROS_MASTER_URI=http://[INTERNAL_IP]:11311 ROS_IP=[INTERNAL_IP]; \
   nohup ~/my_ws/src/my_robot/scripts/start_v03_move_base_shadow.sh \
     > ~/my_maps/v03_shadow/start_v03_move_base_shadow.log 2>&1 &'
```

## 已验证结果

节点状态：

```text
/my_amcl
/my_map_server
/my_move_base
```

不存在工厂导航节点：

```text
/[OEM localization] 不存在
/move_base 不存在
```

影子速度输出：

```text
/my_nav_cmd_vel_test
  Type: geometry_msgs/Twist
  Publishers: /my_move_base
  Subscribers: None
```

真实底盘导航速度入口仍安全：

```text
/nav_cmd_vel
  Type: geometry_msgs/Twist
  Publishers: None
  Subscribers: /mobile_base_nodelet_manager
```

costmap 已发布：

```text
/my_move_base/global_costmap/costmap/header.frame_id: "my_map"
/my_move_base/local_costmap/costmap/header.frame_id: "odom"
```

DWA 限速参数已加载：

```text
/my_move_base/DWAPlannerROS/max_vel_trans: 0.15
/my_move_base/DWAPlannerROS/max_vel_theta: 0.25
```

发送影子目标点后，`move_base` 能生成测试速度和全局 plan：

```text
/my_nav_cmd_vel_test sample:
linear.x: 0.019999999552965164
angular.z: -0.060000002384185784

/my_move_base/NavfnROS/plan/header.frame_id: "my_map"
/move_base/status: status=1, goal accepted
```

随后已向 `/move_base/cancel` 发布取消消息，取消影子目标。

## 当前安全状态

目前底盘处于 V0.3 影子导航状态：

1. 自己的 AMCL 正在提供 `my_map -> odom`。
2. 自己的 `move_base` 正在提供 costmap、plan 和测试速度。
3. 测试速度只在 `/my_nav_cmd_vel_test`。
4. `/nav_cmd_vel` 没有 publisher。
5. 没有把开源导航接入真实底盘控制。

## 回滚

如需回到工厂完整栈：

```bash
~/my_ws/src/my_robot/scripts/start_v03_amcl_tf.sh rollback
```

该 rollback 会杀掉 `/my_amcl`、`/my_move_base`、`/my_map_server` 和 V0.3 base-only launch，再启动工厂 `maxmal.launch`。

## 下一步建议

下一阶段是 V0.3-3：继续保持速度输出隔离，不接真实底盘，做更系统的影子导航验证。

在继续 V0.3-3 或进入 V0.4 之前，已补做一轮键盘急停前置验证，详见：`v03_keyboard_stop_validation_20260526.md`。当前结论是：`/key_cmd_vel` 在 mux 中 priority 10，高于 `/nav_cmd_vel` 的 priority 3；纯零速度测试中 `/cmd_vel_mux/active` 能切到 `Keyboard teleop`。但还没有做非零 `/nav_cmd_vel` 被 `/key_cmd_vel` 零速度压制的动态测试，因为那一步会触碰真实速度入口。

物理急停真实行为必须排在 V0.3-3 之前确认，详见：`v03_physical_estop_protocol_20260527.md`。

关于 recovery：当前 shadow yaml 显式设置了 `recovery_behavior_enabled: false` 和 `clearing_rotation_allowed: false`。标准 ROS1 `move_base` 没有专门的 recovery 状态 topic；后续只用 `rosparam get /my_move_base/recovery_behavior_enabled` 确认参数，并检查 `start_v03_move_base_shadow.log` 里是否出现 recovery 相关 WARN/ERROR。如果 `/my_nav_cmd_vel_test` 出现纯 `angular.z`，优先结合 `/my_move_base/DWAPlannerROS/local_plan` 判断是否只是 DWA 原地朝向调整。

关于 footprint：`robot_radius` 和 `footprint` 是二选一，不是叠加。当前 `robot_radius: 0.25` 对 700 x 500 mm 底盘偏小；后续应优先读取原厂 footprint、inflation_radius、cost_scaling_factor，并尽量使用矩形 footprint，而不是继续用拍脑袋的圆形半径。

建议顺序：

1. 确认物理急停真实行为。
2. 复测 V0.3-1 启动脚本稳定性。
3. 完成 V0.3-3 影子多目标测试：在 RViz 或 topic 层连续发送多个 `my_map` 内目标点。
4. 记录每个目标点的 `/move_base/status`、`NavfnROS/plan`、`DWAPlannerROS/local_plan`、`/my_nav_cmd_vel_test` 和 shadow move_base 日志。
5. 检查局部 costmap 是否正确反映 `/scan` 障碍。
6. 读取并对齐原厂 footprint、inflation_radius、cost_scaling_factor。
7. 现场条件满足后，单独做动态键盘急停测试。
8. 只有当影子导航、物理急停、动态 mux 急停都稳定后，才考虑 V0.4：受控桥接 `/my_nav_cmd_vel_test -> /nav_cmd_vel`，并且必须先做限速、死区、deadman、超时 1 秒零速度填充、急停、人工遥控优先级保护。

## 2026-05-27 V0.3-3 更新

详见 `v03_shadow_navigation_validation_20260527.md`。

本次更新完成：

1. 修复 `start_v03_amcl_tf.sh` 对 stale `rosmaster` 的误判，改为先用 `rostopic list` 验证 master 可通信。
2. 复测 V0.3-1 AMCL TF 成功，`my_map -> odom -> base_footprint` 正常。
3. 将 shadow costmap 从 `robot_radius: 0.25` 改为原厂 8 点 footprint。
4. 保留 shadow inflation `0.55 / 4.0`，暂不直接套用原厂 `2.0 / 10.0`，避免标准 `navfn + DWA` 被过宽膨胀层堵死。
5. 完成 A/B/C 三个影子目标测试，均有 `my_map` 全局 plan、`odom` 局部 plan、`/my_nav_cmd_vel_test` 测试速度，cancel 后状态为 `2`。
6. 日志未出现 recovery/fail/error，且 `/nav_cmd_vel` 仍无 publisher。