# [OEM] OSH100 V0.2 开源 AMCL 旁路定位完整流程文档

日期：2026-05-25  
对象：[OEM] / 优刷 OSH100 底盘  
底盘：`[OEM]@[INTERNAL_IP]`，ROS Noetic  
Jetson 工作空间：`/home/jetson/[OEM]`

## 0. 最终结论

V0.2 最终完成到：

```txt
conservative 版开源 AMCL 旁路定位已经通过：
1. 静态稳定验证
2. 静态位置可视化验证
3. 直线推车连续跟踪验证
4. 局部闭环验证
5. 长路径严格闭环验证
```

最终严格闭环 `loop_return_conservative_04_strict` 结果：

```txt
status=OK
motion_check=OK
return_position_check=OK
return_yaw_check=OK
jump_count=0
bad_frames=[]
bad_cloud_frames=[]

AMCL path_length_m=18.2264
AMCL net_delta_m=0.1729
AMCL net_delta_yaw_deg=-4.5100

ODOM path_length_m=18.4046
ODOM net_delta_m=0.2204
ODOM net_delta_yaw_deg=-1.8344

final_cloud_std_x_m=0.0130
final_cloud_std_y_m=0.0063
```

因此当前判断是：

```txt
V0.2 conservative 版 AMCL 旁路定位，在 first_map 覆盖范围内已经达到进入 V0.3 设计阶段的前置条件。
```

仍然不是 V0.3：

```txt
1. `_tf_broadcast:=false`，开源 AMCL 还没有发布 `my_map -> odom` TF。
2. 没有停原厂 `[OEM localization]`。
3. 没有启动开源 `move_base` 接管导航。
4. 没有接管 `/cmd_vel`。
5. 地图外定位不可信，V0.3 目标点必须限制在 `first_map` 覆盖范围内。
```

## 1. V0.2 的工程目标

V0.2 要证明的不是“AMCL 能启动”，而是：

```txt
在原厂 [OEM] 全栈继续运行的情况下，
用开源 ROS amcl 加载自己建出的 first_map，
让它在独立坐标系 my_map 中稳定输出 /my_amcl_pose，
并用数据证明静态、直线、闭环运动都可靠。
```

V0.2 的核心边界：

```txt
原厂系统继续管底盘安全和导航控制。
开源 AMCL 只做旁路定位观察。
不抢 TF，不抢 /cmd_vel。
```

## 2. 早期卡住的根因

### 2.1 坐标系混用

错误做法：

```txt
用原厂 `map -> base_footprint` 坐标初始化自己 first_map 上的 AMCL。
```

为什么错：

```txt
原厂 `map` 属于原厂 [OEM localization] 的地图坐标系。
first_map 属于社区 Cartographer 旁路建图得到的新地图坐标系。
两个坐标系名字相似，但不是同一个坐标系。
```

修复：

```txt
把 first_map 发布为独立 frame：my_map
地图 topic：/my_static_map
AMCL 参数：_global_frame_id:=my_map
```

### 2.2 `/amcl_pose` topic 混线

错误现象：

```txt
/amcl_pose 中同时出现 frame_id=map 和 frame_id=my_map。
位置在两组坐标之间跳。
```

修复：

```txt
amcl_pose:=/my_amcl_pose
particlecloud:=/my_particlecloud
initialpose:=/my_initialpose
```

### 2.3 静止时粒子云不刷新

现象：

```txt
rostopic hz /my_particlecloud 显示 no new messages
```

原因：

```txt
AMCL 静止时不一定持续发布新粒子云。
```

解决：

```bash
rosservice call /request_nomotion_update "{}"
```

## 3. 最终架构

| 项目 | 原厂系统 | V0.2 开源旁路系统 |
| --- | --- | --- |
| 地图 frame | `map` | `my_map` |
| 地图 topic | 原厂地图 | `/my_static_map` |
| 定位节点 | `/[OEM localization]` | `/my_amcl` |
| 位姿输出 | `/amcl_pose` 等 | `/my_amcl_pose` |
| 粒子云 | `/particlecloud` | `/my_particlecloud` |
| 初始位姿 | `/initialpose` | `/my_initialpose` |
| 是否发 TF | 原厂发 | V0.2 不发：`_tf_broadcast:=false` |
| 是否控制底盘 | 原厂控制 | 不控制，只验证 |

## 4. 文件和脚本总清单

### 4.1 底盘运行文件

```bash
/home/[OEM]/my_maps/first_map.pgm
/home/[OEM]/my_maps/first_map.yaml
/home/[OEM]/my_ws/devel/lib/amcl/amcl

/home/[OEM]/my_ws/src/my_robot/scripts/my_map_server.py
/home/[OEM]/my_ws/src/my_robot/scripts/estimate_initial_pose.py
/home/[OEM]/my_ws/src/my_robot/scripts/start_v02_amcl_isolated.sh
/home/[OEM]/my_ws/src/my_robot/scripts/start_v02_amcl_conservative.sh
/home/[OEM]/my_ws/src/my_robot/scripts/validate_v02_localization.py
```

### 4.2 Jetson 工作空间备份

```bash
/home/jetson/[OEM]/v02_scripts/my_map_server.py
/home/jetson/[OEM]/v02_scripts/estimate_initial_pose.py
/home/jetson/[OEM]/v02_scripts/start_v02_amcl_isolated.sh
/home/jetson/[OEM]/v02_scripts/start_v02_amcl_conservative.sh
/home/jetson/[OEM]/v02_scripts/validate_v02_localization.py
/home/jetson/[OEM]/v02_scripts/V02_LOCALIZATION_VALIDATION.md
/home/jetson/[OEM]/first_map_with_my_amcl.png
/home/jetson/[OEM]/v02_amcl_workflow.md
/home/jetson/[OEM]/v02_amcl_complete_workflow_20260525.md
```

## 5. 从头到尾怎么完成 V0.2

### 5.1 登录底盘

免密 SSH 失败后，使用交互密码登录：

```bash
ssh [OEM]@[INTERNAL_IP]
```

进入底盘：

```txt
[OEM]@[ROBOT_HOSTNAME]:~$
```

### 5.2 检查初始状态

目的：确认原厂系统、传感器、地图和 AMCL 二进制都存在。

命令：

```bash
source /opt/ros/noetic/setup.bash
source ~/my_ws/devel/setup.bash

ls -la ~/my_maps
cat ~/my_maps/first_map.yaml

if [[ -x ~/my_ws/devel/lib/amcl/amcl ]]; then
  echo AMCL_BINARY_OK
else
  echo AMCL_BINARY_MISSING
fi

ps aux | grep -E "roslaunch|RobotControl|[OEM localization]|move_base|cartographer|amcl|map_publisher" | grep -v grep
rosnode list | grep -E "amcl|my_map|map_server|cartographer|localization|move_base" || true
rostopic list | grep -E "^/(scan|scan_1|imu/data_raw|odom|amcl_pose|particlecloud|my_static_map|initialpose)$" || true
timeout 5 rostopic echo -n 1 /scan/header
timeout 5 rostopic echo -n 1 /scan_1/header
timeout 5 rostopic echo -n 1 /odom/header
```

结果：

```txt
原厂栈正常运行。
first_map.pgm / first_map.yaml 存在。
AMCL_BINARY_OK。
/scan、/scan_1、/odom 都有数据。
```

### 5.3 清理旧旁路节点

目的：清理旧 `/my_amcl`、`/my_map_server` 和 ROS master 僵尸注册。

命令：

```bash
rosnode kill /my_amcl 2>/dev/null || true
rosnode kill /my_map_server 2>/dev/null || true
pkill -f map_publisher || true
pkill -f "/home/[OEM]/my_ws/devel/lib/amcl/amcl" || true
yes | rosnode cleanup
```

原则：

```txt
只清理 my_* 旁路节点，不碰原厂 [OEM localization] / move_base / RobotControl。
```

### 5.4 创建 `my_map_server.py`

目的：标准 `map_server` 在底盘上不可用，所以用 Python 读取 `first_map.yaml/pgm` 并发布 `/my_static_map`。

脚本逻辑：

```txt
1. 读取 YAML。
2. 读取 PGM。
3. 转成 nav_msgs/OccupancyGrid。
4. 设置 frame_id=my_map。
5. latched 发布 /my_static_map。
6. 提供 /my_static_map_service。
```

启动：

```bash
~/my_ws/src/my_robot/scripts/my_map_server.py \
  _yaml_path:=$HOME/my_maps/first_map.yaml \
  _frame_id:=my_map &
```

验证：

```bash
timeout 5 rostopic echo -n 1 /my_static_map/header
timeout 5 rostopic echo -n 1 /my_static_map/info
```

关键结果：

```txt
frame_id: "my_map"
width: 911
height: 661
resolution: 0.03
```

### 5.5 创建 `estimate_initial_pose.py`

目的：不用原厂 TF 坐标，而是用当前 `/scan` 在 `first_map` 中自动粗搜索初始位姿。

脚本逻辑：

```txt
1. 读取 first_map。
2. 读取当前 /scan。
3. 获取 laser 到 base_footprint 的 TF。
4. 在地图白色区域采样候选点。
5. 遍历 yaw。
6. 把激光点投影到地图。
7. 按障碍物命中情况打分。
8. 输出 top 候选。
```

命令：

```bash
~/my_ws/src/my_robot/scripts/estimate_initial_pose.py \
  _yaml_path:=$HOME/my_maps/first_map.yaml \
  _scan_topic:=/scan \
  _base_frame:=base_footprint \
  _stride_px:=18 \
  _yaw_step_deg:=15 \
  _max_candidates:=10
```

结果：

```txt
rank=1 score=16.15 x=9.539 y=2.648 yaw=-1.309 yaw_deg=-75.0
```

采用：

```txt
x=9.539
y=2.648
yaw=-1.309 rad
```

### 5.6 启动原始隔离版 AMCL

关键命令：

```bash
rosrun amcl amcl \
  scan:=/scan \
  amcl_pose:=/my_amcl_pose \
  particlecloud:=/my_particlecloud \
  initialpose:=/my_initialpose \
  _use_map_topic:=true \
  _odom_frame_id:=odom \
  _base_frame_id:=base_footprint \
  _global_frame_id:=my_map \
  _odom_model_type:=omni \
  _tf_broadcast:=false \
  _initial_pose_x:=9.539 \
  _initial_pose_y:=2.648 \
  _initial_pose_a:=-1.309 \
  __name:=my_amcl \
  /map:=/my_static_map
```

验证：

```bash
timeout 10 rostopic echo -n 1 /my_amcl_pose/header
timeout 10 rostopic echo -n 1 /my_particlecloud/header
rosnode info /my_amcl | grep -A20 "Publications"
```

结果：

```txt
/my_amcl_pose frame_id=my_map
/my_particlecloud frame_id=my_map
```

### 5.7 粒子云更新和初步收敛

触发静止更新：

```bash
rosservice call /request_nomotion_update "{}"
```

初始统计：

```txt
MY_PARTICLECLOUD std_x=0.819 std_y=0.712
```

连续更新后：

```txt
MY_AMCL_POSE x=9.284 y=2.667 yaw=-74.2deg
MY_PARTICLECLOUD std_x=0.405 std_y=0.241
```

### 5.8 可视化验证

生成标图：

```txt
MARKED_MY_AMCL_POSE frame=my_map x=9.284 y=2.667 yaw_deg=-74.2 px=495 py=342 in_bounds=True pixel=254
```

解释：

```txt
红点在地图内部，且 pixel=254，属于白色可通行区域。
```

### 5.9 动态跟踪验证

结果：

```txt
MONITOR_RESULT samples=26 first=(9.284,2.667,-74.2deg) last=(9.737,1.403,-77.6deg) delta_xy=1.343
```

结论：

```txt
AMCL 能跟踪机器人运动。
```

### 5.10 固化原始启动脚本

脚本：

```bash
~/my_ws/src/my_robot/scripts/start_v02_amcl_isolated.sh
```

用途：

```txt
清理旧 my 节点 -> 启动 my_map_server -> 启动隔离 AMCL。
```

## 6. 验证脚本和验证体系

脚本：

```bash
~/my_ws/src/my_robot/scripts/validate_v02_localization.py
```

记录：

```txt
/my_amcl_pose       -> my_amcl_pose.csv
/my_particlecloud   -> my_particlecloud.csv
/odom               -> odom.csv
summary             -> summary.json
```

关键字段：

```txt
bad_frames：AMCL pose 是否混入非 my_map
bad_cloud_frames：particlecloud 是否混入非 my_map
jump_count：相邻 pose 是否大跳
path_length_m：AMCL 路径长度
odom_path_length_m：odom 路径长度
net_delta_m：AMCL 终点到起点距离
net_delta_yaw_deg：AMCL 终点到起点角度差
motion_check：是否真的移动到最小里程
return_position_check：是否回到距离阈值内
return_yaw_check：是否回到角度阈值内
```

严格闭环命令：

```bash
~/my_ws/src/my_robot/scripts/validate_v02_localization.py \
  --label loop_return_conservative_04_strict \
  --duration 180 \
  --min-odom-path 3.0 \
  --max-return-error 0.30 \
  --max-return-yaw-deg 10
```

## 7. 原始参数版验证结果

### 7.1 `static_01`

```txt
bad_frames=[]
bad_cloud_frames=[]
odom_net_delta_m=0.0000
odom_path_length_m=0.0000
jump_count=4
status=CHECK
```

结论：机器人没动，但 AMCL 静止大跳。

### 7.2 `static_02`

```txt
bad_frames=[]
bad_cloud_frames=[]
jump_count=0
status=OK
```

人工看图确认：标记位置正确。

### 7.3 `straight_push_01`

```txt
bad_frames=[]
bad_cloud_frames=[]
jump_count=0
status=OK
AMCL net_delta_m=1.6118
ODOM net_delta_m=1.6519
final_cloud_std_x_m=0.0418
final_cloud_std_y_m=0.0668
```

结论：直线推车跟踪通过。

### 7.4 `loop_return_01`

```txt
bad_frames=[]
bad_cloud_frames=[]
jump_count=0
status=OK
AMCL path_length_m=5.0417
AMCL net_delta_m=0.1174
AMCL net_delta_yaw_deg=-0.4829
final_cloud_std_x_m=0.0127
final_cloud_std_y_m=0.0172
```

结论：局部闭环通过。

### 7.5 `loop_return_02`

用户补充：这次走到了地图外。

结论：这是出地图压力测试，不计入地图内 V0.2 稳定性失败。AMCL 只在 first_map 覆盖范围内可信。

### 7.6 `loop_return_02_in_map`

```txt
bad_frames=[]
bad_cloud_frames=[]
jump_count=2
status=CHECK
jump_1=4.0418m
jump_2=5.1640m
```

人工标图确认：

```txt
跳变点都在建图范围内，但黄色点等位置用户没有真实跑过去。
```

结论：

```txt
AMCL 在 first_map 内部发生错误重定位，跳到了地图内但机器人没有真实到达的候选位置。
```

## 8. 保守版参数修复

脚本：

```bash
~/my_ws/src/my_robot/scripts/start_v02_amcl_conservative.sh
```

主要改动：

```txt
odom_alpha1-4=0.05
odom_alpha5=0.03
initial_cov_xx=0.15
initial_cov_yy=0.15
initial_cov_aa=0.08
recovery_alpha_slow=0.0
recovery_alpha_fast=0.0
laser_max_beams=120
laser_z_hit=0.9
laser_z_rand=0.1
laser_sigma_hit=0.12
laser_likelihood_max_dist=1.0
min_particles=5000
max_particles=18000
```

调参逻辑：

```txt
1. 降低 odom 噪声，让 AMCL 更相信连续运动。
2. 收紧初始协方差，减少无意义发散。
3. 关闭随机恢复，避免凭随机粒子跳到远处错误候选。
4. 增强激光匹配权重。
5. 增加粒子数，提高局部跟踪稳定性。
```

## 9. 保守版验证结果

### 9.1 `loop_return_conservative_01`

```txt
odom_path_length_m≈0
pose_count=1
```

结论：没有形成有效运动，只能说明静止不跳。

### 9.2 `loop_return_conservative_02`

用户确认没有回到起点。

```txt
motion_check=OK
jump_count=0
status=OK
ODOM path_length_m=10.1721
AMCL path_length_m=10.9216
```

结论：不是闭环测试，但证明保守版 10m 级运动无大跳。

### 9.3 `loop_return_conservative_03_strict`

```txt
motion_check=OK
jump_count=0
return_position_check=FAIL
return_yaw_check=OK
status=CHECK
AMCL net_delta_m=0.6991
ODOM net_delta_m=0.7112
```

结论：AMCL 和 odom 一致，无大跳，但没有回到 30cm 内。

### 9.4 `loop_return_conservative_04_strict`

```txt
bad_frames=[]
bad_cloud_frames=[]
motion_check=OK
jump_count=0
return_position_check=OK
return_yaw_check=OK
status=OK

AMCL path_length_m=18.2264
AMCL net_delta_m=0.1729
AMCL net_delta_yaw_deg=-4.5100

ODOM path_length_m=18.4046
ODOM net_delta_m=0.2204
ODOM net_delta_yaw_deg=-1.8344

final_cloud_count=18000
final_cloud_std_x_m=0.0130
final_cloud_std_y_m=0.0063
```

结论：

```txt
保守版 AMCL 通过 18m 级严格闭环验证。
```

## 10. 当前复现流程

启动保守版 AMCL：

```bash
ssh [OEM]@[INTERNAL_IP]
source /opt/ros/noetic/setup.bash
source ~/my_ws/devel/setup.bash
~/my_ws/src/my_robot/scripts/start_v02_amcl_conservative.sh
```

验证 topic：

```bash
rostopic echo -n 1 /my_amcl_pose/header
rostopic echo -n 1 /my_particlecloud/header
```

严格闭环验证：

```bash
~/my_ws/src/my_robot/scripts/validate_v02_localization.py \
  --label loop_return_conservative_strict \
  --duration 180 \
  --min-odom-path 3.0 \
  --max-return-error 0.30 \
  --max-return-yaw-deg 10
```

通过标准：

```txt
status=OK
motion_check=OK
return_position_check=OK
return_yaw_check=OK
jump_count=0
bad_frames=[]
bad_cloud_frames=[]
```

## 11. V0.3 前边界

V0.2 已经完成，但 V0.3 不能直接接管。

V0.3 前必须设计：

```txt
1. 安全停止方案。
2. 手动接管方案。
3. 开源 move_base 先输出到测试 topic，不直接发到底盘。
4. 目标点必须限制在 first_map 覆盖范围内。
5. 只有路径、costmap、速度输出都验证后，才考虑 TF 和 /cmd_vel 接管。
```

最终一句话：

```txt
V0.2 的核心成果是：在不停止原厂系统、不抢控制权的情况下，用开源 AMCL 在 first_map/my_map 中完成稳定旁路定位，并通过 conservative 参数完成 18m 严格闭环验证。
```