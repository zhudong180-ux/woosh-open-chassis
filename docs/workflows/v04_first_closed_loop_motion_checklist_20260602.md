# V0.4 First Closed-Loop Motion Checklist

目标：在 V0.3-3 多目标 shadow 规划通过之后，让开源 `/my_move_base` 通过 `v04_safety_bridge` 控制真实 `/nav_cmd_vel`，完成第一次 0.3-0.5 m 小目标闭环自主移动。

本清单必须现场执行。没有人在车旁、急停不在手、SBUS 遥控不可用时，不允许 enable bridge。

## 进入条件

必须全部满足：

```text
V0.3-3 multi-goal shadow 验证通过
/nav_cmd_vel 无原厂 /move_base 发布者
/my_move_base 只发布 /my_nav_cmd_vel_test
/v04_safety_bridge/enabled 为 false
/status_code 当前处于允许状态
/odom_twist 当前为 0
急停可用
SBUS 遥控节点在线
车周围至少 2 m 空旷
```

## 启动 bridge 但保持 disabled

```bash
ssh [OEM]-robot
source /opt/ros/noetic/setup.bash
source ~/my_ws/devel/setup.bash 2>/dev/null || true
export ROS_MASTER_URI=http://[INTERNAL_IP]:11311
export ROS_IP=[INTERNAL_IP]

rosnode kill /v04_safety_bridge 2>/dev/null || true
rosparam set /v04_safety_bridge/enabled false
rosparam set /v04_safety_bridge/input_topic /my_nav_cmd_vel_test
rosparam set /v04_safety_bridge/output_topic /nav_cmd_vel
# P0-1 (2026-06-05): 白名单从 4 码升级为 5 码，移除 120101000000（曾在"初始按下急停"场景出现），
# 加入 110302000000（2m 测试末尾回归码，driver module 释放后 normal）。
rosparam set /v04_safety_bridge/allowed_status_codes "'110201000000,112101000022,110401000000,112601000000,110302000000'"
rosparam set /v04_safety_bridge/max_linear_x 0.05
rosparam set /v04_safety_bridge/max_linear_y 0.0
rosparam set /v04_safety_bridge/max_angular_z 0.10
rosparam set /v04_safety_bridge/deadman_timeout_s 0.5
rosparam set /v04_safety_bridge/zero_burst_count 10
mkdir -p ~/my_maps/v04_safety_bridge
nohup ~/my_ws/src/my_robot/scripts/v04_safety_bridge.py > ~/my_maps/v04_safety_bridge/node.log 2>&1 &
```

## Enable 前检查

```bash
rosnode list | grep -E '^/(my_move_base|v04_safety_bridge|sbus_serial_node|sbus_speed_ctl_node)$'
rostopic info /nav_cmd_vel
rostopic info /my_nav_cmd_vel_test
rosparam get /v04_safety_bridge/enabled
timeout 3 rostopic echo -n 1 /status_code
timeout 3 rostopic echo -n 1 /odom_twist
```

此时 `/nav_cmd_vel` 最多只能出现 `/v04_safety_bridge` 发布者，并且 bridge 仍必须 disabled。

## 发送极小目标并 enable

先发送 0.3-0.5 m 小目标，让 `/my_move_base` 产生 shadow cmd。目标点必须从 RViz 或 AMCL 当前位姿确认，不使用未经确认的历史坐标。

确认 `/my_nav_cmd_vel_test` 有合理低速输出后，再 enable：

```bash
rosservice call /v04_safety_bridge/set_enabled "data: true"
```

## 立即停止命令

任一异常立即执行：

```bash
rosservice call /v04_safety_bridge/set_enabled "data: false"
rostopic pub -1 /v04_safety_bridge/enable std_msgs/Bool "data: false"
```

同时现场按急停或使用 SBUS 遥控接管。

异常包括：

```text
车体运动方向与预期不一致
速度明显超过 0.05 m/s
障碍物进入 2 m 范围
AMCL 位姿跳变
local plan 抖动或绕远
status_code 切到未允许状态
/odom_twist 非预期持续非零
```

## 通过标准

```text
车体完成 0.3-0.5 m 自主闭环移动
运动由 /my_move_base -> /my_nav_cmd_vel_test -> v04_safety_bridge -> /nav_cmd_vel 链路产生
bridge 日志记录 relay/deadman/disable 事件
急停或 disable 后 /nav_cmd_vel 归零
SBUS 遥控仍可恢复
```

## 记录文件

保存：

```text
~/my_maps/v03_shadow/v03_3_multi_goal_shadow_*.json
~/my_maps/v04_safety_bridge/events.jsonl
~/my_maps/v04_safety_bridge/node.log
rostopic echo /odom_twist 片段
rostopic echo /cmd_vel_real 片段
```
