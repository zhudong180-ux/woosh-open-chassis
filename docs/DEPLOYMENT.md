# Deployment

本整理包的 ROS 代码目标部署位置：

```text
机器人: [OEM]@[INTERNAL_IP]
SSH alias: [OEM]-robot
目标工作空间: /home/[OEM]/my_ws
目标包目录: /home/[OEM]/my_ws/src/my_robot
地图目录: /home/[OEM]/my_maps
原厂参数参考: /home/[OEM]/.[OEM config]/robot_param/nav_param/move_base_param
```

## 部署脚本和配置

从本机工作区执行：

```bash
cd /home/jetson/[OEM]/[OEM identifier]
scp ros_workspace/my_robot/scripts/* [OEM]-robot:~/my_ws/src/my_robot/scripts/
scp ros_workspace/my_robot/config/* [OEM]-robot:~/my_ws/src/my_robot/config/
scp maps/first_map.yaml maps/first_map.pgm [OEM]-robot:~/my_maps/
ssh [OEM]-robot 'chmod +x ~/my_ws/src/my_robot/scripts/*.py ~/my_ws/src/my_robot/scripts/*.sh'
```

说明：`reference/factory_move_base_param/` 是原厂参数归档，不需要部署覆盖到机器人。它用于后续改造 `v03_move_base_shadow.yaml`，避免直接运行依赖 [OEM] 私有插件的原厂 move_base 参数。

说明：`robot_chassis_snapshot_20260528/` 是 Jetson 侧底盘文件镜像，不是部署源。不要把整个快照反向覆盖到底盘；正式部署只使用 `ros_workspace/my_robot/`、`maps/` 中明确列出的文件。

如果要把它作为完整 catkin 包部署：

```bash
cd /home/jetson/[OEM]/[OEM identifier]
scp ros_workspace/my_robot/package.xml ros_workspace/my_robot/CMakeLists.txt [OEM]-robot:~/my_ws/src/my_robot/
ssh [OEM]-robot 'cd ~/my_ws && catkin_make'
```

## 启动隔离 AMCL TF

```bash
ssh [OEM]-robot
source /opt/ros/noetic/setup.bash
source ~/my_ws/devel/setup.bash 2>/dev/null || true
export ROS_MASTER_URI=http://[INTERNAL_IP]:11311
export ROS_IP=[INTERNAL_IP]
nohup ~/my_ws/src/my_robot/scripts/start_v03_amcl_tf.sh start > ~/my_maps/v03_shadow/start_v03_amcl_tf.log 2>&1 &
```

验证：

```bash
rosnode list | grep -E '^/(my_amcl|my_map_server|mobile_base_nodelet_manager|laser|laser_1|laser_2)$'
rostopic echo -n 1 /my_amcl_pose/header
rosrun tf tf_echo my_map base_footprint
```

## 启动 shadow move_base

```bash
ssh [OEM]-robot
source /opt/ros/noetic/setup.bash
source ~/my_ws/devel/setup.bash 2>/dev/null || true
export ROS_MASTER_URI=http://[INTERNAL_IP]:11311
export ROS_IP=[INTERNAL_IP]
nohup ~/my_ws/src/my_robot/scripts/start_v03_move_base_shadow.sh > ~/my_maps/v03_shadow/start_v03_move_base_shadow.log 2>&1 &
```

验证：

```bash
rosnode list | grep -E '^/my_move_base$'
rostopic info /my_nav_cmd_vel_test
rostopic info /nav_cmd_vel
```

注意：此时 bridge 必须仍然 disabled，`/nav_cmd_vel` 不应由 shadow move_base 直接发布。

V0.3 参数来源说明：

```text
当前可运行 shadow 参数: ros_workspace/my_robot/config/v03_move_base_shadow.yaml
原厂参考参数快照: reference/factory_move_base_param/
```

原厂参数里有 `[OEM global planner]`、`TofSensorsLayer`、`NarrowLayer` 等私有插件。开源 shadow move_base 不能直接照搬运行，必须保留可用项、替换 frame/topic、降低速度，并去掉不可用私有插件。

## 运行 V0.3-3 多目标 shadow 验证

只观察 shadow 输出，不启用 bridge：

```bash
stamp=$(date +%Y%m%d_%H%M%S)
~/my_ws/src/my_robot/scripts/validate_v03_shadow_goals.py \
	--goals-file ~/my_ws/src/my_robot/config/v03_shadow_goals_5.json \
	--result-json ~/my_maps/v03_shadow/v03_3_multi_goal_shadow_${stamp}.json
```

如果 `/nav_cmd_vel` 已经有发布者，脚本会拒绝运行。这是预期安全行为。

## 启动 safety bridge

默认手动输入模式：

```bash
ssh [OEM]-robot
source /opt/ros/noetic/setup.bash
source ~/my_ws/devel/setup.bash 2>/dev/null || true
export ROS_MASTER_URI=http://[INTERNAL_IP]:11311
export ROS_IP=[INTERNAL_IP]
rosparam set /v04_safety_bridge/enabled false
rosparam set /v04_safety_bridge/input_topic /v04_manual_cmd_vel
rosparam set /v04_safety_bridge/output_topic /nav_cmd_vel
# P0-1 (2026-06-05): 白名单从 4 码升级为 5 码，移除 120101000000（曾在"初始按下急停"场景出现），
# 加入 110302000000（2m 测试末尾回归码，driver module 释放后 normal）。
rosparam set /v04_safety_bridge/allowed_status_codes "'110201000000,112101000022,110401000000,112601000000,110302000000'"
rosparam set /v04_safety_bridge/max_linear_x 0.05
rosparam set /v04_safety_bridge/max_linear_y 0.0
rosparam set /v04_safety_bridge/max_angular_z 0.10
nohup ~/my_ws/src/my_robot/scripts/v04_safety_bridge.py > ~/my_maps/v04_safety_bridge/node.log 2>&1 &
```

闭环 move_base 模式只改输入 topic：

```bash
rosparam set /v04_safety_bridge/input_topic /my_nav_cmd_vel_test
```

任何 enable 前必须检查：

```bash
rostopic info /nav_cmd_vel
rosparam get /v04_safety_bridge/enabled
timeout 3 rostopic echo -n 1 /status_code
timeout 3 rostopic echo -n 1 /odom_twist
```

## 恢复手动遥控 SBUS

隔离底盘栈不会自动启动 SBUS 遥控节点。需要手动恢复：

```bash
ssh [OEM]-robot
source /opt/ros/noetic/setup.bash
source ~/my_ws/devel/setup.bash 2>/dev/null || true
export ROS_MASTER_URI=http://[INTERNAL_IP]:11311
export ROS_IP=[INTERNAL_IP]
nohup roslaunch [OEM identifier] sbus_rc.launch > ~/my_maps/sbus_remote/sbus_rc.log 2>&1 &
```

验证：

```bash
rosnode list | grep -E '^/(sbus_serial_node|sbus_speed_ctl_node)$'
rostopic info /key_cmd_vel
```

## 回滚原厂栈

```bash
ssh [OEM]-robot
source /opt/ros/noetic/setup.bash
source ~/my_ws/devel/setup.bash 2>/dev/null || true
~/my_ws/src/my_robot/scripts/start_v03_amcl_tf.sh rollback
```

或使用：

```bash
~/my_ws/src/my_robot/scripts/restore_factory.sh
```