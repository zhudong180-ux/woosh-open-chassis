# V0.3-3 Multi-Goal Shadow Navigation Workflow

目标：在不发布真实底盘速度的前提下，让 `/my_move_base` 连续处理 5 个以上目标点，验证 global/local costmap、规划路径、局部轨迹和 `/my_nav_cmd_vel_test` 输出是否合理。

本流程不启用 safety bridge，不向 `/nav_cmd_vel` 发布速度。

## 前置安全规则

运行 V0.3-3 前必须满足：

```text
/nav_cmd_vel 没有原厂 /move_base 或 safety bridge 发布者
/v04_safety_bridge/enabled 为 false 或 safety bridge 未运行
/my_move_base 只输出 /my_nav_cmd_vel_test
人在车旁，急停可用，SBUS 遥控可恢复
```

当前如果原厂 `/move_base` 仍在发布 `/nav_cmd_vel`，`validate_v03_shadow_goals.py` 会直接拒绝运行。

## 启动隔离 AMCL TF

```bash
ssh [OEM]-robot
source /opt/ros/noetic/setup.bash
source ~/my_ws/devel/setup.bash 2>/dev/null || true
export ROS_MASTER_URI=http://[INTERNAL_IP]:11311
export ROS_IP=[INTERNAL_IP]
nohup ~/my_ws/src/my_robot/scripts/start_v03_amcl_tf.sh start > ~/my_maps/v03_shadow/start_v03_amcl_tf.log 2>&1 &
```

确认：

```bash
rosnode list | grep -E '^/(my_amcl|my_map_server|mobile_base_nodelet_manager|laser|laser_1|laser_2)$'
rostopic echo -n 1 /my_amcl_pose/header
rosrun tf tf_echo my_map base_footprint
```

## 启动 shadow move_base

```bash
nohup ~/my_ws/src/my_robot/scripts/start_v03_move_base_shadow.sh > ~/my_maps/v03_shadow/start_v03_move_base_shadow.log 2>&1 &
```

确认：

```bash
rosnode list | grep -E '^/my_move_base$'
rostopic info /my_nav_cmd_vel_test
rostopic info /nav_cmd_vel
rosparam get /v04_safety_bridge/enabled 2>/dev/null || true
```

## 运行 5 目标 shadow 验证

```bash
stamp=$(date +%Y%m%d_%H%M%S)
~/my_ws/src/my_robot/scripts/validate_v03_shadow_goals.py \
  --goals-file ~/my_ws/src/my_robot/config/v03_shadow_goals_5.json \
  --result-json ~/my_maps/v03_shadow/v03_3_multi_goal_shadow_${stamp}.json
```

通过标准：

```text
goal_count >= 5
ok_count == goal_count
每个目标 global_plan_poses > 0
每个目标 local_plan_poses > 0
每个目标 test_cmd 不为空
status_after_cancel 为 PREEMPTED/SUCCEEDED/ABORTED 之一
/nav_cmd_vel 仍没有 shadow move_base 或 bridge 发布者
```

## 失败处理

如果失败，先不要进入真实桥接。保存：

```text
~/my_maps/v03_shadow/start_v03_amcl_tf.log
~/my_maps/v03_shadow/start_v03_move_base_shadow.log
~/my_maps/v03_shadow/v03_3_multi_goal_shadow_*.json
rostopic info /nav_cmd_vel
rostopic info /my_nav_cmd_vel_test
rosrun tf tf_echo my_map base_footprint
```

常见失败原因：

```text
AMCL 当前位姿未校准
目标点落在障碍/未知区域
global/local costmap 膨胀过大
scan frame/topic 不匹配
原厂 move_base 仍占用 /nav_cmd_vel
safety bridge 仍处于 enabled
```

## 回滚

```bash
~/my_ws/src/my_robot/scripts/start_v03_amcl_tf.sh rollback
```

或：

```bash
~/my_ws/src/my_robot/scripts/restore_factory.sh
```
