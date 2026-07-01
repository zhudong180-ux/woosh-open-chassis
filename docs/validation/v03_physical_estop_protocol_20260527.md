# V0.3 物理急停验证协议

## 结论先行

在继续 V0.3-3 多目标影子导航之前，必须先确认物理急停的真实行为。现在不能把“现场有人”和“有急停按钮”当作已验证安全条件；必须实测按下急停后 ROS 侧和底盘侧分别发生什么。

当前底盘已回到工厂完整栈，适合做这个测试：

```text
/[OEM localization]: alive
/move_base: alive
/mobile_base_nodelet_manager: alive
/[OEM robot pose ekf]: alive
/laser, /laser_1, /laser_2: alive
```

当前速度链路里，工厂 `/move_base` 正在发布 `/nav_cmd_vel`，`/key_cmd_vel` 也已有 `/sbus_speed_ctl_node` 和 `/ros_interface` publisher。这说明后续急停测试必须观察现有遥控/接口输入，而不是假设 `/key_cmd_vel` 平时为空。

## 需要判断的急停类型

按下物理急停后，可能出现以下几类行为：

1. 硬件安全继电器或安全 PLC 切断电机驱动器供电。
2. 驱动器 enable 被硬件拉低，但上位机 ROS 仍正常运行。
3. MCU 或底盘控制器进入急停状态，并继续通过串口/协议上报。
4. ROS 层发布某个状态 topic，例如 `/safety_case`、`/robot_status`、`/status_code`。
5. 串口或底盘通讯直接断开，导致 `/odom` 或 `/cmd_vel_real` 停止更新。

这些行为安全含义不同，必须区分清楚。

## 当前可观察 topic

远端只读检查发现以下状态 topic 可能有价值：

```text
/safety_case                  std_msgs/String
/robot_status                 [OEM msgs]/RobotStatus
/status_code                  std_msgs/UInt64
/navigation_mode/status       actionlib_msgs/GoalStatusArray
/cmd_vel_control/status       actionlib_msgs/GoalStatusArray
/scanner_status               [OEM msgs]/ScannerStatus
/cmd_vel_mux/active           std_msgs/String
/odom                         nav_msgs/Odometry
/scan                         sensor_msgs/LaserScan
/base_cmd_vel                 geometry_msgs/Twist
/cmd_vel_real                 geometry_msgs/Twist
```

基线样本中 `/robot_status` 为：

```text
task_state: 9
action_state: 5
robot_state: 6
robot_mode: 1
work_mode: 2
```

基线 `/status_code` 为：

```text
120101000000
```

按下急停后，要对比这些字段是否变化。

## 测试前提

测试前必须满足：

1. 机器人周围清空，轮边安全。
2. 不发布任何新的非零速度命令。
3. 不启动 V0.4 bridge。
4. 物理急停按钮位置已确认，现场人员手能立刻触达。
5. 先在工厂完整栈状态下测试，不切到 V0.3 shadow 栈。

## 观察命令

在按下急停前，先开一个 SSH 观察窗口：

```bash
ssh [OEM]@[INTERNAL_IP] '
source /opt/ros/noetic/setup.bash 2>/dev/null || true
export ROS_MASTER_URI=http://[INTERNAL_IP]:11311 ROS_IP=[INTERNAL_IP]
echo ===BASELINE_NODES===
rosnode list | grep -E "^/(move_base|[OEM localization]|mobile_base_nodelet_manager|[OEM robot pose ekf]|laser|laser_1|laser_2)$" || true
echo ===BASELINE_CMD_INFO===
for topic in /nav_cmd_vel /key_cmd_vel /base_cmd_vel /cmd_vel_real /cmd_vel_mux/active; do
  echo ---$topic---
  rostopic info $topic 2>/dev/null | sed -n "1,60p" || true
done
echo ===BASELINE_STATUS===
for topic in /cmd_vel_mux/active /robot_status /status_code /safety_case /scanner_status; do
  echo ---$topic---
  timeout 3 rostopic echo -n 1 $topic 2>/dev/null || true
done
echo ===BASELINE_ODOM_SCAN===
timeout 3 rostopic echo -n 1 /odom/header 2>/dev/null || true
timeout 3 rostopic echo -n 1 /scan/header 2>/dev/null || true
'
```

然后按下物理急停，保持按下至少 5 秒，再运行同一组观察命令，重点比较：

```text
/odom/header.seq 和 stamp 是否继续更新
/scan/header.seq 和 stamp 是否继续更新
/cmd_vel_real 是否继续发布
/base_cmd_vel 是否继续发布
/cmd_vel_mux/active 是否变化
/robot_status 字段是否变化
/status_code 是否变化
/safety_case 是否出现字符串
/scanner_status 是否变化
```

最后释放急停，再运行同一组观察命令，确认系统是否自动恢复、是否需要重新上电、是否需要重启 ROS 或驱动。

## 判据

如果按下急停后：

1. `/scan` 继续更新，但 `/odom` 停止或速度归零：更像驱动器/底盘运动链路被切断，激光仍工作。
2. `/odom` 和 `/scan` 都继续更新，但车不动且状态码变化：更像控制器急停状态。
3. `/base_cmd_vel` 或 `/cmd_vel_real` 仍有非零命令但车不动：更像硬件 enable 或驱动供电被切断。
4. ROS master 或多个节点消失：可能是急停切断了上位机/底盘通讯或供电链路，后续切栈风险更高。
5. 没有任何 topic 或状态变化，但车能被硬件停住：可能是独立安全继电器/安全 PLC，不经过 ROS。

## 和后续阶段的关系

只有确认物理急停真实行为后，才继续：

1. V0.3-1 启动脚本稳定性复测。
2. V0.3-3 多目标影子导航测试。
3. 原厂 footprint、inflation、cost scaling 对齐。
4. 手动 `/nav_cmd_vel` 非零 + `/key_cmd_vel` 零速度 mux 动态急停测试。
5. V0.4 safety bridge。

V0.4 bridge 仍然只能写 `/nav_cmd_vel`，禁止写 `/base_cmd_vel`。

## 2026-05-27 实测记录

用户现场连续操作物理急停 4 次：初始按下、释放、再次按下、再次释放。每次均运行同一组 ROS 观察命令。

共同现象：

```text
/laser, /laser_1, /laser_2: alive
/mobile_base_nodelet_manager: alive
/move_base: alive
/[OEM localization]: alive
/[OEM robot pose ekf]: alive
/cmd_vel_mux/active: idle
/safety_case: no sample
/scanner_status: no sample
/odom/header.seq: continues increasing
/scan/header.seq: continues increasing
```

四次状态码变化：

```text
初始按下急停:   /status_code = 120101000000
释放急停:       /status_code = 110201000000
再次按下急停:   /status_code = 110201000013
再次释放急停:   /status_code = 110201000000
```

`/robot_status` 主要字段没有明显状态跳变，观察到的字段仍为：

```text
task_state: 9
action_state: 5
robot_state: 6
robot_mode: 1
work_mode: 2
```

当前保守判断：

1. 物理急停不会切断上位机 ROS、ROS master、激光驱动或定位/导航节点。
2. 按下急停时 `/odom` 和 `/scan` 仍继续更新，说明传感器链路和里程计发布链路仍在线。
3. 急停状态至少会反映到 `/status_code`，第二轮按下/释放的可重复模式是 `110201000013 -> 110201000000`。
4. 这更像底盘控制器、驱动器 enable、安全继电器或安全 PLC 层面的运动使能/故障状态，而不是切断整机供电。
5. 仅凭静态测试还不能证明“非零速度命令下急停一定切断运动输出”。这个结论必须在后续低速动态测试中验证。

后续安全结论：

1. 可以认为物理急停不会导致 ROS 图崩溃，这对 V0.3-3 影子导航测试是有利条件。
2. 进入任何真实速度测试前，仍必须现场确认按下急停时车体物理上不能运动。
3. 动态 mux 急停测试仍要单独做：手动发布极低 `/nav_cmd_vel`，同时持续发布 `/key_cmd_vel` 零速度，观察 `/cmd_vel_mux/active` 和车体运动。
4. V0.4 bridge 仍不得直接写 `/base_cmd_vel`。
