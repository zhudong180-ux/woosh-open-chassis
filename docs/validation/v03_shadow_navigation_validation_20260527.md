# V0.3-3 影子导航验证记录

## 当前结论

V0.3-3 已完成第一轮多目标影子导航验证，但整体仍是 **进行中**，不能标成全部完成。当前机器人处于 V0.3 shadow 栈：

```text
/my_amcl: alive
/my_map_server: alive
/my_move_base: alive
/[OEM localization]: absent
/move_base: absent
```

安全边界仍然成立：

```text
/nav_cmd_vel: Publishers None
/my_nav_cmd_vel_test: Publisher /my_move_base
```

因此本轮测试没有驱动真实底盘。

## V0.3-1 启动链复测和修复

复测时发现一个启动链问题：脚本只用 `pgrep rosmaster` 判断 ROS master 是否可用。当旧 `rosmaster` 进程残留但 XML-RPC 已不可通信时，脚本会误判为 `V03_ROSMASTER_ALREADY_RUNNING`，导致后续 `minimal.launch`、`laser_sensor.launch`、`my_amcl` 无法稳定拉起。

已修复 `v02_scripts/start_v03_amcl_tf.sh`：

```bash
if timeout 3 bash -c 'rostopic list >/dev/null 2>&1'; then
  echo "V03_ROSMASTER_ALREADY_RUNNING"
  return 0
fi

if pgrep -f "[r]osmaster" >/dev/null 2>&1 || pgrep -f "[r]oscore" >/dev/null 2>&1; then
  echo "V03_ROSMASTER_STALE_RESTART"
  stop_ros_master
fi
```

修复后复测结果：

```text
V03_ROSCORE_PID=28217
V03_MINIMAL_PID=28283
V03_LASER_PID=28284
my_map_server pid=28552
my_amcl pid=28553
```

TF 验证：

```text
my_map -> odom:
translation [9.545, 2.650, 0.000]
yaw about -75.039 deg

my_map -> base_footprint:
translation [9.545, 2.650, 0.000]
yaw about -74.955 deg
```

`/nav_cmd_vel` 在 V0.3-1 复测后仍无 publisher。

## footprint 对齐

原厂 footprint 来源：

```text
/home/[OEM]/.[OEM config]/robot_param/mobile_base_param/mobile_base.yaml
```

原厂 footprint：

```yaml
[[0.35, 0.222], [0.321, 0.251], [-0.321, 0.251], [-0.35, 0.222], [-0.35, -0.222], [-0.321, -0.251], [0.321, -0.251], [0.35, -0.222]]
```

本地和机器人上的 shadow 配置已从 `robot_radius: 0.25` 改为原厂 footprint，并使用：

```yaml
footprint_padding: 0.025
```

运行时验证：

```text
/my_move_base/global_costmap/footprint: 原厂 8 点 footprint
/my_move_base/local_costmap/footprint: 原厂 8 点 footprint
```

原厂 `move_base_param/costmap_common.yaml` 中 inflation 为：

```yaml
inflation_radius: 2.0
cost_scaling_factor: 10
```

本轮第一阶段 shadow 先保留已经验证可规划的：

```yaml
inflation_radius: 0.55
cost_scaling_factor: 4.0
```

原因：原厂 inflation 搭配的是 [OEM] 自研 planner、keepout layer、tof layer、narrow layer 和软引导逻辑；直接套到标准 `navfn + DWA` 可能把小地图或窄通道堵死。后续需要在 RViz 中叠加 `/my_static_map`、global costmap、local costmap 后再决定是否逐步增大 inflation。

2026-05-27 后续补测：已将 shadow 配置中的 global/local `inflation_radius` 从 `0.55` 提高到 `1.0`，`cost_scaling_factor` 仍为 `4.0`。机器人运行时参数验证为：

```text
/my_move_base/global_costmap/inflation_layer/inflation_radius: 1.0
/my_move_base/local_costmap/inflation_layer/inflation_radius: 1.0
```

1.0m inflation 下 costmap 数据验收：

```text
/my_static_map frame=my_map size=911x661 res=0.030 origin=(-5.581,-6.892) total=602171 free=137629 inflated=0 lethal=224 unknown=464318
/my_move_base/global_costmap/costmap frame=my_map size=911x661 res=0.030 origin=(-5.581,-6.892) total=602171 free=492460 inflated=86509 lethal=23202 unknown=0
/my_move_base/local_costmap/costmap frame=odom size=80x80 res=0.050 origin=(-1.950,-1.950) total=6400 free=2070 inflated=2850 lethal=1480 unknown=0
GLOBAL_STATIC_SIZE_MATCH True
GLOBAL_STATIC_ORIGIN_DELTA 0.0 0.0
SCAN_FRONT_VALID_COUNT 203
SCAN_FRONT_MIN_M 3.127
LOCAL_OBSTACLE_RESPONSE YES
```

结论：global costmap 和 `/my_static_map` 在尺寸、分辨率、origin 上一致；local costmap 在当前环境下已有 lethal/inflated cells，说明 obstacle layer 对 `/scan` 有响应。仍未完成的是 RViz 人工叠图验收，以及在底盘前放置临时障碍物的实物响应验收。

## V0.3-3 多目标影子测试

测试目标均为 `my_map` frame，速度输出只在 `/my_nav_cmd_vel_test`。

### Goal A

```text
target: x=10.20, y=2.65
global plan frame: my_map
local plan frame: odom
cmd sample: linear.x=0.0, angular.z=-0.060000002384185784
status after send: 1 accepted
status after cancel: 2 canceled
```

### Goal B

```text
target: x=9.55, y=3.10
global plan frame: my_map
local plan frame: odom
cmd sample: linear.x=0.019999999552965164, angular.z=-0.060000002384185784
status after send: 1 accepted
status after cancel: 2 canceled
```

### Goal C

```text
target: x=9.15, y=2.65
global plan frame: my_map
local plan frame: odom
cmd sample: linear.x=0.03999999910593033, angular.z=-0.060000002384185784
status after send: 1 accepted
status after cancel: 2 canceled
```

日志检查：

```text
No recover/recovery/clearing/rotating/abort/fail/error entries during the goal tests.
```

注意：Goal A 使用 footprint 后出现 `linear.x=0.0`、`angular.z=-0.06`，这更像 DWA 在当前姿态和局部可行轨迹下先做朝向调整，不是 recovery。因为 recovery 已禁用：

```text
/my_move_base/recovery_behavior_enabled: false
/my_move_base/clearing_rotation_allowed: false
```

## 当前状态

V0.3 shadow 栈仍在运行：

```text
/my_amcl
/my_map_server
/my_move_base
```

真实速度入口仍安全：

```text
/nav_cmd_vel: no publishers
/base_cmd_vel: not written by our stack
/my_nav_cmd_vel_test: published by /my_move_base only
```

## 2026-05-27 inflation=1.0 复测

新增脚本：

```text
v03_scripts/validate_v03_shadow_goals.py
```

该脚本只发布 `/move_base_simple/goal` 和 `/move_base/cancel`，读取 plan/status/test velocity，不发布 `/nav_cmd_vel` 或 `/base_cmd_vel`。

1.0m inflation 下 A/B/C 结果：

```json
{"label":"A","global_plan_frame":"my_map","global_plan_poses":43,"local_plan_frame":"odom","local_plan_poses":1,"status_before_cancel":1,"status_after_cancel":2,"test_cmd":{"linear_x":0.0,"linear_y":0.0,"angular_z":-0.060000002384185784},"ok":true}
{"label":"B","global_plan_frame":"my_map","global_plan_poses":30,"local_plan_frame":"odom","local_plan_poses":2,"status_before_cancel":1,"status_after_cancel":2,"test_cmd":{"linear_x":0.019999999552965164,"linear_y":0.0,"angular_z":-0.060000002384185784},"ok":true}
{"label":"C","global_plan_frame":"my_map","global_plan_poses":25,"local_plan_frame":"odom","local_plan_poses":3,"status_before_cancel":1,"status_after_cancel":2,"test_cmd":{"linear_x":0.03999999910593033,"linear_y":0.0,"angular_z":-0.060000002384185784},"ok":true}
```

结论：`inflation_radius=1.0` 没有堵死当前 A/B/C 三个 shadow 目标，且真实速度安全边界仍成立：

```text
/nav_cmd_vel: Publishers None
/my_nav_cmd_vel_test: Publishers /my_move_base, Subscribers None
```

## 2026-05-27 动态 mux 急停测试

新增脚本：

```text
v03_scripts/v03_dynamic_mux_stop_test.py
```

脚本默认拒绝运行；只有显式传入：

```text
--allow-real-nav-cmd --onsite-estop-ready
```

才会发布非零 `/nav_cmd_vel`。本次在现场确认后执行了极低速测试：

```text
/nav_cmd_vel linear.x: 0.03
/key_cmd_vel: continuous zero
duration: 1.0 s
rate: 10 Hz
zero_tail: 2.0 s
```

结果：

```text
saw_keyboard_active: true
base_cmd_nonzero_count: 2
ok: false
```

解释：mux 确实多次切到 `Keyboard teleop`，但测试窗口内仍记录到 2 个 `/base_cmd_vel` 非零样本。这说明当前“`/key_cmd_vel` 零速度覆盖 `/nav_cmd_vel` 非零速度”不能视为已通过。测试结束后已发布零速度并复核：

```text
/nav_cmd_vel: Publishers None
/key_cmd_vel: Publishers None
/odom_twist: linear.x=0.0, angular.z=0.0
```

结论：动态 mux 急停测试 **未通过**。V0.4 safety bridge 继续阻塞，不能开始真实速度桥接。

## 下一步

下一步不进入 V0.4。V0.3-3 当前状态为进行中：多目标 shadow goal 通过、1.0m inflation 数据验收通过、动态 mux 覆盖测试未通过。后续建议：

1. 在 RViz 叠加 `/my_static_map` 和 `/my_move_base/global_costmap/costmap`。
2. 检查 footprint + inflation 是否堵死可行通道。
3. 在车前放临时障碍物，确认 `/scan` 能进入 local costmap obstacle layer。
4. 记录 local costmap 是否出现对应障碍。
5. 复盘动态 mux 测试中出现 2 个 `/base_cmd_vel` 非零样本的原因，必要时提高 `/key_cmd_vel` 零速度发布频率、调整发布顺序后再重测。
6. 只有动态 mux 急停通过后，才允许设计 V0.4 safety bridge。