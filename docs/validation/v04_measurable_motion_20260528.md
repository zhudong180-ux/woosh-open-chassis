# V0.4 Odom 位移与物理运动争议复核 - 2026-05-28

本文记录 V0.4 safety bridge 第一次产生可测 odom 位移的测试，以及随后根据现场反馈做出的结论降级。

## 结论

本次验证不能再写成“物理运动已确认”。准确结论是：V0.4 bridge 手动输入链路已经打通，`/nav_cmd_vel`、`/base_cmd_vel` 和 `/odom`/`/odom_raw` 均出现了与测试命令一致的数据变化；但现场反馈“底盘也没动”，因此该测试只能证明 ROS 链路和里程计读数变化，不能作为肉眼确认的真实车体位移证据。

```text
输入: /v04_manual_cmd_vel
bridge: /v04_safety_bridge
输出: /nav_cmd_vel
速度: linear.x = 0.05 m/s, angular.z = 0.0 rad/s
时长: 2.0 s + 0.5 s zero tail
odom/odom_raw 位移: 约 0.054-0.056 m
现场肉眼确认: 未确认，用户反馈底盘没动
结果: 链路通过，物理运动未最终确认
```

这一步补上了一部分 2026-05-27 首次真实链路探针的缺口：上一轮只证明非零速度到达 `/base_cmd_vel`，但 `odom_distance_m = 0.0`；本轮看到 `/odom` 和 `/odom_raw` 位移约 5.4-5.6 cm。不过因为现场没有观察到车体移动，仍不能排除里程计由内部命令积分、极小位移不明显、轮胎/地面微滑、或执行反馈未被正确采样等情况。

## 测试前状态

最初检查发现机器人回到了原厂 `maxmal.launch` 导航状态：

```text
/move_base: alive
/[OEM localization]: alive
/nav_cmd_vel publisher: /move_base
```

由于 `/nav_cmd_vel` 已被原厂 `/move_base` 占用，不能直接启用 bridge。随后切换到隔离底盘栈：停止 `maxmal.launch`/`/move_base`/`/[OEM localization]`，启动 `minimal.launch + laser_sensor.launch`，保留底盘驱动、odom 和激光。

隔离栈预检：

```text
/mobile_base_nodelet_manager: alive
/laser, /laser_1, /laser_2: alive
/move_base: not running
/[OEM localization]: not running
/nav_cmd_vel Publishers: None
/odom_twist: zero
```

中途停止 `maxmal.launch` 后 ROS master 一度掉线，已重新启动 `roscore` 并恢复隔离底盘栈。该过程中未发送任何非零速度。

## SSH 处理

为避免每次远端命令都要求输入密码，已在本机创建 SSH key 并通过 `ssh-copy-id` 安装到机器人。后续使用：

```bash
ssh [OEM]-robot
```

## Bridge 配置

bridge 以 disabled 状态启动，手动输入，真实输出：

```text
node: /v04_safety_bridge
service: /v04_safety_bridge/set_enabled
input_topic: /v04_manual_cmd_vel
output_topic: /nav_cmd_vel
max_linear_x: 0.05
max_linear_y: 0.0
max_angular_z: 0.10
deadman_timeout_s: 0.5
zero_burst_count: 10
```

允许状态码：

```text
110201000000,112101000022,110401000000,112601000000
```

说明：

- `110201000000`：此前实测急停释放/正常码。
- `112101000022`：相机通信 WARN，非安全/驱动错误。
- `110401000000`：电源管理模块 normal。
- `112601000000`：IMU 模块 normal。

执行前 bridge 检查：

```text
/v04_safety_bridge: alive
/v04_safety_bridge/set_enabled: available
/nav_cmd_vel Publishers: None
/v04_manual_cmd_vel Subscribers: /v04_safety_bridge
/cmd_vel_mux/active: idle
/odom_twist: zero
```

## 现场授权

执行前通过交互确认：人在车旁、急停在手、前方空旷，授权执行 `0.05 m/s` 约 2 秒的可测位移 bridge 探针。

## 执行结果

远端脚本执行参数：

```text
linear_x: 0.05
angular_z: 0.0
duration_s: 2.0
rate_hz: 10.0
zero_tail_s: 0.5
```

脚本结果：

```json
{
  "ok": true,
  "enable": {
    "success": true,
    "message": "enabled=True; status_code=112101000022 allowed"
  },
  "disable": {
    "success": true,
    "message": "enabled=False; status_code=112101000022 allowed"
  },
  "sent_nonzero": 20,
  "sent_zero": 6,
  "nav_samples": 36,
  "nav_nonzero": 20,
  "base_samples": 33,
  "base_nonzero": 17,
  "base_max_linear_x": 0.05,
  "base_max_angular_z": 0.0,
  "odom_before": [0.0, 0.0, 0.0, 0.0],
  "odom_after": [0.05599999314645509, 0.000025561029179972134, 0.0, 0.0],
  "odom_distance_from_before_m": 0.055999998980082406,
  "odom_distance_from_enable_m": 0.055999998980082406,
  "odom_twist_after": [0.0, 0.0],
  "status_before": "112101000022",
  "status_after": "112101000022",
  "active_before": "idle",
  "active_after": "idle"
}
```

当时判断：

```text
bridge -> /nav_cmd_vel -> mux -> /base_cmd_vel 链路通过
底盘 odom 出现约 0.056 m 位移
运动后速度回到 0
```

根据现场反馈修正：

```text
bridge -> /nav_cmd_vel -> mux -> /base_cmd_vel 链路通过
/odom 和 /odom_raw 出现约 0.054-0.056 m 位移
但现场未肉眼确认车体移动，所以不能写成“物理运动已确认”
```

## 后检查

测试结束后强制调用一次 disable：

```text
rosservice call /v04_safety_bridge/set_enabled "data: false"
```

后检查结果：

```text
/status_code: 112101000022
/v04_safety_bridge: alive
/v04_safety_bridge/set_enabled: available
/nav_cmd_vel Publishers: None
/v04_manual_cmd_vel Publishers: None
/cmd_vel_mux/active: idle
/odom_twist linear.x: 0.0
/odom_twist angular.z: 0.0
/odom pose x: 0.0549999939542632
/odom pose y: 0.000024286429476953896
```

事件日志确认 disable 后 zero burst 正常：

```text
enable_change old_enabled=true enabled=false reason=disabled
zero_burst_start reason=disabled count=10
publish_zero x10
zero_burst_done reason=disabled
output_publisher_unregistered
```

## 当前状态

当前停放状态安全：

```text
bridge: running, disabled
/nav_cmd_vel Publishers: None
/cmd_vel_mux/active: idle
/odom_twist: zero
```

## 2026-05-28 现场反馈后的复核

用户反馈：底盘现场看起来没有动。因此重新只读复核当前 ROS 状态和日志。

当前安全状态：

```text
ROS master: OK
/mobile_base_nodelet_manager: alive
/laser, /laser_1, /laser_2: alive
/v04_safety_bridge: alive
/nav_cmd_vel Publishers: None
/v04_manual_cmd_vel Publishers: None
/cmd_vel_mux/active: idle
/odom_twist: zero
```

当前里程计读数：

```text
/odom pose x: 0.05399999505633004
/odom pose y: 0.000022801802400783974
/odom_raw pose x: 0.054000000000000034
/odom_raw pose y: 0.0
/odometer: 0.0
```

关键解释：

```text
/odom 和 /odom_raw 的位移记录存在
/odometer 仍为 0.0
/cmd_vel_real 当前没有采到样本
现场肉眼未确认运动
```

因此，当前证据强度排序如下：

```text
已证明: bridge 输出到 /nav_cmd_vel
已证明: mux/底盘侧 /base_cmd_vel 收到非零
已证明: /odom 和 /odom_raw 记录了约 5.4-5.6 cm 位移
未证明: 现场肉眼确认车体真实移动
未证明: /cmd_vel_real 在运动期间有非零执行反馈
未证明: /odometer 在运动期间累计了距离
```

## 下一步

下一步不能直接进入 V0.4 导航闭环验证。必须先做一次“现场肉眼可确认 + 多 topic 执行反馈”的手动 bridge 测试。

建议下一轮测试只做手动 bridge，不接 move_base：

```text
速度: 0.05 m/s
时长: 4-5 s
理论位移: 0.20-0.25 m
输入: /v04_manual_cmd_vel
输出: /nav_cmd_vel
同时记录: /nav_cmd_vel, /base_cmd_vel, /cmd_vel_real, /odom_raw, /odom, /odometer, /odom_twist, /cmd_vel_mux/active, /status_code
现场验证: 在地面贴胶带或用尺子标记车轮/车头位置，肉眼确认是否移动
```

只有当现场肉眼确认移动，并且 `/cmd_vel_real`、`/odom_raw` 或 `/odometer` 至少一个执行反馈与位移一致时，才进入 move_base 闭环测试。进入闭环前仍必须重新现场授权，并保持：人在车旁、急停在手、前方空旷、目标距离短、速度上限不超过 `0.05 m/s`。

## 2026-05-28 可视运动复测与米级移动

根据上一轮“5 cm odom 位移但现场未确认”的争议，后续测试改为先做现场可视短距离，再逐步扩大距离。所有测试均保持 bridge 限速 `linear.x <= 0.05 m/s`，不直接发布 `/base_cmd_vel`，只走：

```text
/v04_manual_cmd_vel -> /v04_safety_bridge -> /nav_cmd_vel -> mobile_base_nodelet_manager
```

执行前预检状态：

```text
ROS master: OK
/mobile_base_nodelet_manager: alive
/v04_safety_bridge: alive
/move_base: not running
/[OEM localization]: not running
/nav_cmd_vel Publishers: None
/v04_manual_cmd_vel Subscribers: /v04_safety_bridge
/cmd_vel_mux/active: idle
/odom_twist: zero
/cmd_vel_real: exists, publisher /mobile_base_nodelet_manager
/status_code: 112101000022
```

### 0.25 m 级可视确认测试

现场授权条件：地面/车轮标记已放好，人在车旁，急停在手，前方空旷。执行参数：

```text
linear_x: 0.05
angular_z: 0.0
duration_s: 5.0
rate_hz: 10.0
zero_tail_s: 1.0
```

结果摘要：

```text
enable: success, status_code=112101000022 allowed
disable: success
sent_nonzero: 50
sent_zero: 10
nav_nonzero: 50
base_nonzero: 47
base_max_linear_x: 0.05
cmd_vel_real_samples: 345
cmd_vel_real_nonzero: 220
cmd_vel_real_max_linear_x: 0.05
odom_distance_from_enable_m: 0.1980
odom_raw_distance_from_enable_m: 0.1980
odom_twist_after: [0.0, 0.0]
odometer_delta: 0.0
```

现场反馈：用户确认“看到了明显移动”。因此从这一轮开始，V0.4 手动 bridge 已不再只是 ROS 链路/里程计验证，而是确认了真实车体物理运动。

后检查：

```text
/nav_cmd_vel Publishers: None
/cmd_vel_mux/active: idle
/odom_twist: zero
bridge zero_burst: publish_zero x10, output_publisher_unregistered
```

### 1 m 级低速直行测试

现场再次授权：前方至少 1.5 m 空旷，人在车旁，急停在手。执行参数：

```text
linear_x: 0.05
angular_z: 0.0
duration_s: 20.0
rate_hz: 10.0
zero_tail_s: 1.0
```

结果摘要：

```text
enable: success, status_code=112101000022 allowed
disable: success
sent_nonzero: 200
sent_zero: 10
nav_nonzero: 199
base_nonzero: 197
base_max_linear_x: 0.05
cmd_vel_real_samples: 1109
cmd_vel_real_nonzero: 983
cmd_vel_real_max_linear_x: 0.05
odom_distance_from_enable_m: 0.9440
odom_raw_distance_from_enable_m: 0.9440
odom_twist_after: [0.0, 0.0]
odometer_delta: 0.0
```

后检查：

```text
/nav_cmd_vel Publishers: None
/cmd_vel_mux/active: idle
/odom_twist: zero
bridge zero_burst: publish_zero x10, output_publisher_unregistered
```

### 2 m 级低速直行测试

现场再次授权：前方至少 2.5 m 空旷，旁边可跟车，急停在手。执行参数：

```text
linear_x: 0.05
angular_z: 0.0
duration_s: 40.0
rate_hz: 10.0
zero_tail_s: 1.0
```

结果摘要：

```text
enable: success, status_code=112101000022 allowed
sent_nonzero: 400
sent_zero: 10
nav_nonzero: 381
base_nonzero: 379
base_max_linear_x: 0.05
cmd_vel_real_samples: 1976
cmd_vel_real_nonzero: 1895
cmd_vel_real_max_linear_x: 0.05
odom_distance_from_enable_m: 1.8290
odom_raw_distance_from_enable_m: 1.8290
odom_twist_after: [0.0, 0.0]
odometer_delta: 0.0
```

2 m 测试末尾，现场用户按下急停，状态码序列出现：

```text
110201000013
110301000000
110302000000
```

bridge 行为：

```text
status_code 110201000013 rejected
enable_change old_enabled=true enabled=false source=status_code
zero_burst_start count=10
publish_zero x10
zero_burst_done
output_publisher_unregistered
```

这说明急停触发后，V0.4 bridge 按设计立即自动禁用并释放 `/nav_cmd_vel` publisher。`110302000000` 按 `StatusCode.h` 解析为电气部门 driver module submodule 02 normal 状态；它不是急停本身，急停触发码是 `110201000013`。

最终后检查：

```text
/status_code: 110302000000
/mobile_base_nodelet_manager: alive
/v04_safety_bridge: alive
/nav_cmd_vel Publishers: None
/cmd_vel_mux/active: idle
/odom_twist: zero
/odom_raw pose x: 3.0249999999997876
/odom_raw pose y: 0.001
/odom pose x: 3.0249014838651593
/odom pose y: 0.02372128317942018
/odometer: 0.0
```

现场最终反馈：用户确认“看到了车的移动，确认车移动到位置，有明显的移动，并且最后按下了急停按钮”。

## 更新结论

V0.4 手动 safety bridge 已完成从短距离到米级的真实物理运动验证：

```text
0.25 m 级测试: 现场肉眼确认，/cmd_vel_real 非零，/odom_raw 约 0.198 m
1 m 级测试: /cmd_vel_real 非零，/odom_raw 约 0.944 m
2 m 级测试: /cmd_vel_real 非零，/odom_raw 约 1.829 m，末尾用户按下急停
累计 odom_raw x: 从约 0.054 m 增至约 3.025 m
```

安全结论：

```text
已证明: /v04_manual_cmd_vel -> /v04_safety_bridge -> /nav_cmd_vel -> 底盘驱动 可使底盘低速真实移动
已证明: /cmd_vel_real 能记录底盘真实执行速度反馈
已证明: 急停状态码 110201000013 出现时，bridge 自动禁用并发送 zero burst
已证明: 测试结束后 /nav_cmd_vel 无 publisher，mux idle，/odom_twist 为 0
未证明: /odometer 可用于本轮距离累计；它仍保持 0.0
```

后续限制：当前状态码停在 `110302000000`，不在 bridge 当前 `allowed_status_codes` 列表中。继续任何运动前必须重新做预检，并根据状态码流决定是否把 driver normal 码加入允许列表，或者改进 bridge 的状态判定逻辑，使其区分“安全错误码”和“其他模块 normal 码”。在完成这个状态门复核前，不继续做更远距离或 move_base 闭环运动。
