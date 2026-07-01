# my_robot ROS Package

这是 [OEM] 开源底盘控制系统的 ROS1 包整理目录。

部署目标：

```text
/home/[OEM]/my_ws/src/my_robot
```

## scripts

```text
my_map_server.py
estimate_initial_pose.py
validate_v02_localization.py
start_v02_amcl_isolated.sh
start_v02_amcl_conservative.sh
start_v03_amcl_tf.sh
start_v03_move_base_shadow.sh
validate_v03_shadow_goals.py
v03_dynamic_mux_stop_test.py
v04_safety_bridge.py
restore_factory.sh
```

## config

```text
v03_move_base_shadow.yaml
```

## 核心运行链路

```text
my_map_server.py -> /my_static_map
amcl -> /my_amcl_pose, my_map -> odom TF
my_move_base -> /my_nav_cmd_vel_test
v04_safety_bridge -> /nav_cmd_vel
mobile_base_nodelet_manager -> /base_cmd_vel, /cmd_vel_real, /odom_raw
```