# V0.4 Safety Bridge 实现与禁用态验证 - 2026-05-27

本文记录 V0.4 safety bridge 的第一步：只实现并部署 bridge，保持默认 disabled，不启用真实行驶。

## 当前状态

V0.4 已开始，但只完成到：

```text
代码已写入: v03_scripts/v04_safety_bridge.py
机器人已部署: /home/[OEM]/my_ws/src/my_robot/scripts/v04_safety_bridge.py
节点已启动: /v04_safety_bridge
默认 enabled: false
/nav_cmd_vel publisher: None
disabled 输入探针: 通过，/nav_cmd_vel 收到 0 条消息
真实低速探针: 已执行一次，见 v04_first_motion_20260527.md
odom 位移测试: 已执行一次但物理运动未肉眼确认，见 v04_measurable_motion_20260528.md
```

## Bridge 设计

数据路径：

```text
/my_nav_cmd_vel_test -> /v04_safety_bridge -> /nav_cmd_vel
```

默认安全策略：

```text
enabled: false
max_linear_x: 0.05 m/s
max_linear_y: 0.0 m/s
max_angular_z: 0.10 rad/s
deadman_timeout_s: 0.5
zero_burst_rate_hz: 10.0
zero_burst_count: 10
allowed_status_codes: 默认 110201000000
```

状态码门槛：bridge 订阅 `/status_code`。默认只允许此前实测的急停释放/正常码 `110201000000`；状态码未知或不在允许列表时拒绝 enable，运行中如果状态码变为不允许值则自动 disable。

启用接口：

```text
/v04_safety_bridge/set_enabled    std_srvs/SetBool
/v04_safety_bridge/enable         std_msgs/Bool
```

日志：

```text
~/my_maps/v04_safety_bridge/events.jsonl
```

## 已完成验证

本地语法验证：

```text
python3 -m py_compile v03_scripts/v04_safety_bridge.py
```

机器人部署后节点与服务：

```text
/v04_safety_bridge
/v04_safety_bridge/set_enabled
```

启动后 `/nav_cmd_vel` 状态：

```text
Type: geometry_msgs/Twist
Publishers: None
Subscribers:
 * /mobile_base_nodelet_manager
```

disabled 探针：

1. 调用 `/v04_safety_bridge/set_enabled data: false`。
2. 本地探针订阅 `/nav_cmd_vel`。
3. 探针向 `/my_nav_cmd_vel_test` 发布 5 帧测试速度：`linear.x=0.05`、`angular.z=0.10`。
4. 等待 2 秒统计 `/nav_cmd_vel` 消息。

结果：

```text
MY_NAV_CMD_TEST_CONNECTIONS 1
NAV_CMD_MESSAGES_WHILE_DISABLED 0
/nav_cmd_vel Publishers None
```

事件日志尾部：

```json
{"enabled": false, "event": "start", "input_topic": "/my_nav_cmd_vel_test", "output_topic": "/nav_cmd_vel"}
{"enabled": false, "event": "enable_change", "old_enabled": false, "source": "service"}
{"event": "drop_disabled"}
```

判断：disabled 状态下 bridge 已经接收到 `/my_nav_cmd_vel_test` 输入，但没有创建 `/nav_cmd_vel` publisher，也没有输出任何真实速度消息。

## 未执行事项

已启用 bridge 执行一次手动输入的真实低速链路探针，并在 2026-05-28 完成一次 `0.05 m/s`、约 `2.0 s` 的 odom 位移测试：`/odom` 和 `/odom_raw` 记录位移约 `0.054-0.056 m`。但用户现场反馈底盘没有明显移动，因此该测试只能证明命令链路与里程计读数变化，不能作为物理运动最终确认。尚未执行 move_base 闭环真实行驶。

已在假输出 topic 上验证 disable 后零速度 burst：`zero_burst_start`、10 帧 `publish_zero`、`zero_burst_done`、publisher 注销。真实 `/nav_cmd_vel` 在该验证期间保持无 publisher。

下一步如果要进入真实行驶，必须现场满足：空旷、低速、短距离、车旁有人、物理急停在手，并从 `max_linear_x=0.05` 开始。