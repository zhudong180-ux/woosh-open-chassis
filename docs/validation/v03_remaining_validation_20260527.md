# V0.3-3 剩余项验证记录 - 2026-05-27

本记录用于补充 V0.3-3 未完成项：costmap 质量验证、inflation 调整、动态 mux 急停测试，以及 V0.4 是否可以开始的判断。

## 结论

V0.3-3 仍是 **进行中**，不能标为完成。

当前状态：

| 子项 | 状态 |
|---|---|
| 多目标 shadow goal | 通过 |
| 原厂 8 点 footprint | 通过 |
| inflation 从 0.55 提高到 1.0 | 已部署并通过 A/B/C shadow goal 复测 |
| costmap 数据层验收 | 通过 |
| RViz 人工叠图验收 | 未完成 |
| 实物障碍物 local costmap 响应验收 | 未完成 |
| 动态 mux 急停测试 | 已执行但未通过 |
| V0.4 safety bridge | 已开始写代码并完成 disabled 部署验证；真实 enable/行驶仍未执行 |

## 已新增脚本

```text
v03_scripts/restore_factory.sh
v03_scripts/validate_v03_shadow_goals.py
v03_scripts/v03_dynamic_mux_stop_test.py
```

机器人部署路径：

```text
/home/[OEM]/my_ws/src/my_robot/scripts/restore_factory.sh
/home/[OEM]/my_ws/src/my_robot/scripts/validate_v03_shadow_goals.py
/home/[OEM]/my_ws/src/my_robot/scripts/v03_dynamic_mux_stop_test.py
```

## costmap 配置变更

将 shadow 配置：

```text
v03_scripts/v03_move_base_shadow.yaml
```

中的 global/local `inflation_radius` 从 `0.55` 改为 `1.0`。`cost_scaling_factor` 暂时保持 `4.0`。

机器人运行时验证：

```text
/my_move_base/global_costmap/inflation_layer/inflation_radius: 1.0
/my_move_base/local_costmap/inflation_layer/inflation_radius: 1.0
```

真实速度安全边界仍成立：

```text
/nav_cmd_vel: Publishers None
/my_nav_cmd_vel_test: Publishers /my_move_base, Subscribers None
```

## costmap 数据层验收

采样结果：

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

判断：

1. global costmap 与 `/my_static_map` 的 frame、尺寸、分辨率、origin 匹配。
2. global costmap 有 inflated/lethal cells。
3. local costmap 有 inflated/lethal cells。
4. `/scan` 前方有效点数为 203，前方最近有效距离约 3.127 m。
5. local obstacle layer 对当前环境中的 `/scan` 有响应。

仍未完成：RViz 人工叠图验收、现场放置临时障碍物验证 local obstacle layer 动态变化。

## inflation=1.0 下 A/B/C shadow goal 复测

使用脚本：

```bash
~/my_ws/src/my_robot/scripts/validate_v03_shadow_goals.py --timeout 10
```

结果：

```json
{"label":"A","global_plan_frame":"my_map","global_plan_poses":43,"local_plan_frame":"odom","local_plan_poses":1,"status_before_cancel":1,"status_after_cancel":2,"test_cmd":{"linear_x":0.0,"linear_y":0.0,"angular_z":-0.060000002384185784},"ok":true}
{"label":"B","global_plan_frame":"my_map","global_plan_poses":30,"local_plan_frame":"odom","local_plan_poses":2,"status_before_cancel":1,"status_after_cancel":2,"test_cmd":{"linear_x":0.019999999552965164,"linear_y":0.0,"angular_z":-0.060000002384185784},"ok":true}
{"label":"C","global_plan_frame":"my_map","global_plan_poses":25,"local_plan_frame":"odom","local_plan_poses":3,"status_before_cancel":1,"status_after_cancel":2,"test_cmd":{"linear_x":0.03999999910593033,"linear_y":0.0,"angular_z":-0.060000002384185784},"ok":true}
```

判断：1.0m inflation 没有堵死当前三个 shadow 目标。

## 动态 mux 急停测试

使用脚本：

```bash
~/my_ws/src/my_robot/scripts/v03_dynamic_mux_stop_test.py \
  --allow-real-nav-cmd \
  --onsite-estop-ready \
  --linear-x 0.03 \
  --angular-z 0.0 \
  --duration 1.0 \
  --rate 10 \
  --zero-tail 2.0
```

安全前提：用户确认现场空旷、车旁有人、物理急停在手。

测试逻辑：

1. `/key_cmd_vel` 持续发布零速度。
2. `/nav_cmd_vel` 发布 `linear.x=0.03`，持续 1 秒。
3. 观察 `/cmd_vel_mux/active` 和 `/base_cmd_vel`。
4. 结束后持续发布零速度 2 秒。

结果：

```json
{
  "saw_keyboard_active": true,
  "base_cmd_nonzero_count": 2,
  "ok": false
}
```

关键解释：

1. mux 确实切到过 `Keyboard teleop`。
2. 但测试窗口内仍记录到 2 个 `/base_cmd_vel` 非零样本。
3. 所以当前不能认为 `/key_cmd_vel` 零速度能稳定压制非零 `/nav_cmd_vel`。
4. 动态 mux 急停测试未通过。

测试后复核：

```text
/nav_cmd_vel: Publishers None
/key_cmd_vel: Publishers None
/odom_twist: linear.x=0.0, angular.z=0.0
```

## 对 V0.4 的影响

V0.4 safety bridge 的代码实现已经开始，但真实 enable 和行驶测试仍不能自动跳过现场安全确认。

已新增并部署：

```text
v03_scripts/v04_safety_bridge.py
/home/[OEM]/my_ws/src/my_robot/scripts/v04_safety_bridge.py
```

当前只验证了 disabled 状态：`/my_nav_cmd_vel_test` 输入存在时，`/nav_cmd_vel` 收到 0 条消息，并且 `/nav_cmd_vel` 仍无 publisher。详见 `v04_safety_bridge_status_20260527.md`。

## 下一步

1. 不在无人现场时 enable bridge。
2. 不直接提高速度。
3. 首次真实闭环只允许 `max_linear_x=0.05`、短距离、空旷、急停在手。
4. RViz 叠图检查 global/local costmap。
5. 现场放置临时障碍物，验证 local costmap 障碍响应。