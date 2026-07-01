# V0.4 首次真实低速 Bridge 探针记录 - 2026-05-27

本文记录 V0.4 safety bridge 第一次把速度真正送入底盘真实链路的全过程。

## 结论

已完成一次极短、极低速真实链路探针：

```text
输入:  /v04_manual_cmd_vel
bridge: /v04_safety_bridge
输出:  /nav_cmd_vel
速度:  linear.x = 0.03 m/s, angular.z = 0.0 rad/s
时长:  约 0.8 s
结果:  bridge enable 成功，/base_cmd_vel 捕获到非零输出，随后 disable 成功
后检查: /nav_cmd_vel Publishers None, mux idle, /odom_twist zero
```

这次测试证明：V0.4 bridge 可以在真实链路中把受限速度送到 mux/底盘侧。脚本侧里程计位移读数为 `0.0 m`，因此这次只能记录为“真实链路非零速度输出探针已通过”，不能夸大为“已完成可测位移的闭环行驶”。

## 现场授权与前提

执行前现场确认：人在车旁、急停在手、空旷低速。用户明确授权执行极短低速探针。

为了避免 `/my_move_base` 的影子导航输出混入第一脚真实运动，本次临时将 bridge 输入改为手动测试 topic：

```text
/v04_manual_cmd_vel -> /v04_safety_bridge -> /nav_cmd_vel
```

测试结束后，主 bridge 已恢复为默认输入：

```text
/my_nav_cmd_vel_test -> /v04_safety_bridge -> /nav_cmd_vel
```

并保持 disabled。

## 状态码门槛

测试前预检发现当前 `/status_code` 为：

```text
112101000022
```

该状态不是此前物理急停实测中的正常释放码 `110201000000`，也不是急停按下码 `110201000013`，因此没有直接启动车体。

随后从 ROS 日志和厂家头文件解码：

```text
日志来源: /home/[OEM]/.ros/log/latest/rosout.log
函数: getElecStatusCodeMsg()
头文件: /opt/ros/noetic/include/[OEM identifier]/StatusCode.h
112101000022 = ELEC / CAMERA / SEQ1 / COMM_ABNOR / WARN
```

含义：相机 1 通讯异常警告，不是急停、安全模块或驱动模块错误。

bridge 已增加状态码门槛：默认只允许 `110201000000`。在本次用户明确授权后，运行时允许码临时/当前配置为：

```text
110201000000,112101000022
```

状态码门槛验证使用假输出 topic 完成，当前非默认允许码下会拒绝 enable：

```text
success: False
message: "status_code=112101000022 rejected; allowed=110201000000"
```

## 首次真实探针结果

执行参数：

```text
input_topic: /v04_manual_cmd_vel
linear_x: 0.03
angular_z: 0.0
duration_s: 0.8
rate_hz: 10.0
```

脚本输出：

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
  "status_before": "112101000022",
  "status_after": "112101000022",
  "active_before": "idle",
  "active_after": "idle",
  "base_samples": 6,
  "base_nonzero": 5,
  "base_max_linear_x": 0.03,
  "base_max_angular_z": 0.0,
  "odom_distance_m": 0.0
}
```

bridge 事件日志记录到真实 `/nav_cmd_vel` relay：

```text
enable_change enabled=true
output_publisher_created
relay output_linear_x=0.03 output_angular_z=0.0
relay output_linear_x=0.03 output_angular_z=0.0
...
relay output_linear_x=0.0 output_angular_z=0.0
enable_change enabled=false
output_publisher_unregistered
```

## 后检查

探针结束后检查：

```text
/status_code: 112101000022
/v04_safety_bridge: running
/nav_cmd_vel Publishers: None
/cmd_vel_mux/active: idle
/odom_twist linear.x: 0.0
/odom_twist angular.z: 0.0
```

判断：真实速度链路已回到静止状态，bridge 当前没有真实输出 publisher。

## zero burst 修复

首次探针后检查日志时发现一个 bridge 代码问题：状态码门槛重构后，`set_enabled(false)` 会先把 `enabled` 置为 false，再进入 disable helper，导致 disable 时没有启动完整 zero burst。首次探针仍安全收尾，是因为探针脚本在 disable 前先向输入 topic 发布了 1 帧零速度。

已修复 `v03_scripts/v04_safety_bridge.py`：disable 路径现在直接调用 `disable_locked()`，由 helper 保留 `old_enabled=true` 并启动 zero burst。

修复验证使用假 topic，不碰真实 `/nav_cmd_vel`：

```text
fake input:  /v04_zero_input
fake output: /v04_zero_output
enable: success true
disable: success true
ZERO_PROBE_SAMPLES total=10 nonzero=0 zero=10
```

事件日志确认：

```text
zero_burst_start reason=disabled count=10
publish_zero x10
zero_burst_done reason=disabled
output_publisher_unregistered
```

验证期间真实 `/nav_cmd_vel` 保持：

```text
Publishers: None
```

## 当前停放状态

最后已将主 bridge 重启为固定版，并恢复默认输入：

```text
node: /v04_safety_bridge
service: /v04_safety_bridge/set_enabled
input_topic: /my_nav_cmd_vel_test
output_topic: /nav_cmd_vel
allowed_status_codes: 110201000000,112101000022
enabled: false
/nav_cmd_vel Publishers: None
/cmd_vel_mux/active: idle
/odom_twist: zero
```

后续如果进入真正闭环导航运动，仍要重新现场授权，并从更短距离、更低风险目标开始。
