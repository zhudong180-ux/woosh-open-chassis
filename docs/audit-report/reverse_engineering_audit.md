[OEM] OSH100 RangerPro

配送机器人底盘逆向工程报告

软硬件架构 · SLAM算法 · 控制链路 · 源码资产盘点

日期: 2026年5月18日

# 目录

# 1  项目概述

本报告记录了对一台 [OEM]（优刷/沃施）OSH100 RangerPro 配送机器人底盘进行的完整软硬件逆向工程。通过 SSH 远程接入底盘主控计算机（IP [INTERNAL_IP]），系统性地枚举了全部网络接口、硬件总线、ROS 节点拓扑、启动链、SLAM 算法参数、导航规划配置、SDK 协议接口以及源码资产分布。

最终通过自动化拉取脚本将 122 条路径成功拷贝到本机，12 条开发编译路径确认在部署机上不存在，0 条拉取失败。

## 1.1  底盘基本信息

| 项目 | 值 |
|---|---|
| Hostname | [ROBOT_HOSTNAME]（[OEM] 出厂镜像） |
| 操作系统 | Ubuntu 20.04.6 LTS，kernel 6.8.0-79 |
| CPU | Intel i5-12500H |
| 内存 | 7.5 GiB |
| 磁盘 | 32G / + 51G home + 32G log + 2G /config |
| ROS 版本 | Noetic |
| 机型 | [OEM AMR Platform]（全向驱动，700×500×340mm） |
| 空载/负载 | 50 kg / 100 kg |
| URDF | [OEM_MODEL] |
| 系统版本 | [OEM_BASECOL]-[OEM_REVISION] |
| SSH 登录 | [OEM]@[INTERNAL_IP]  密码: [REDACTED] |

# 2  网络与通信接口

## 2.1  网络拓扑

lidarnet 是一个桥接网络，子设备为 enp1s0（Realtek RTL8111 千兆网卡）。底盘和外部主控均挂在 [INTERNAL_SUBNET]/24 网段。DHCP 服务在 lidarnet:67（给雷达和主控分址）。

| 接口 | IP/状态 | 说明 |
|---|---|---|
| lo | 127.0.0.1/8 | 本地回环 |
| enp1s0 | UP, slaved to lidarnet | 物理网卡 |
| wlp2s0 | DOWN | Intel AX Wi-Fi |
| lidarnet | [INTERNAL_IP]/24 | 雷达/主控总线桥接 |

## 2.2  监听端口（关键）

| 端口 | 协议 | 服务 |
|---|---|---|
| 22 | TCP | sshd |
| 21 | TCP | vsftpd (FTP) |
| 5410 / 5411 | TCP | [OEM]-aggserver / [OEM]-commu（FlatBuffers SDK 主接口） |
| 5480 | TCP | [OEM_MainController] Web/HTTP 请求 |
| 5900 | TCP | VNC (noVNC 转发) |
| 8080 | TCP | [OEM web ui] HTTP（重定向到 HTTPS） |
| 8443 | TCP | [OEM web ui] HTTPS |
| 11311 | TCP | roscore (ROS Master) |
| 33001 | TCP | [OEM]-commu 子端点 |
| 35335, 60121 等 | TCP/UDP | ROS 节点动态端口 |

## 2.3  雷达 IP 约定

前雷达 ms500: [INTERNAL_IP_LASER_F]:6050；后雷达 ms500: [INTERNAL_IP_LASER_B]:6051；顶部雷达 r2000: [INTERNAL_IP_LASER_TOP] (disabled)。

# 3  硬件与传感器

## 3.1  USB 设备

| 设备 | VID:PID | 说明 |
|---|---|---|
| FTDI FT232 (UART) | 0403:6001 | 串口转换 |
| CH340 → /dev/[OEM serial device] | [OEM_VID]:[OEM_PID] | WOOSH USBSBUSv1 遥控接收 |
| [OEM] Controller → /dev/[OEM USB serial] | [OEM_VID]:[OEM_PID] | 底盘主控板 |
| Intel 蓝牙 | 8087:0032 | 蓝牙适配器 |

## 3.2  串口映射（udev 规则）

| 规则文件 | 触发条件 | 符号链接 |
|---|---|---|
| 90-[OEM]-controller | manufacturer=[OEM], product=Controller | /dev/[OEM controller device] |
| 90-[OEM]-sbusrc | manufacturer=WOOSH, product=USBSBUSv1 | /dev/[OEM device] sbusrc |
| 90-[OEM]-serhmirm | product=SerHMIRM | /dev/[OEM device] serhmirm |
| 91-[OEM]-lidar | WOOSH_FRONT/BACK_LIDAR | /dev/front_laser, /dev/back_laser |
| 92-[OEM]-elock | product=ELOCK | /dev/[OEM device] elock |
| 93-[OEM]-iccard-reader | IC Card Reader | /dev/[OEM device] iccard |
| 96-[OEM]-armjaw | product=ArmJaw | /dev/armjaw |

## 3.3  传感器配置（robot_desc.xml）

| 传感器 | 型号 | 连接方式 | 状态 |
|---|---|---|---|
| 前雷达 | ms500 | net [INTERNAL_IP_LASER_F]:6050 | enabled |
| 后雷达 | ms500 | net [INTERNAL_IP_LASER_B]:6051 | enabled |
| 顶雷达 | r2000 | net [INTERNAL_IP_LASER_TOP] | disabled |
| 相机 | dabai_dcw (Orbbec) | USB, SN=[OEM_CAMERA_SN] | enabled |
| IMU | imu0 | 下位机内置 | enabled |
| 遥控 | SBUS | /dev/[OEM device] sbusrc | enabled |

# 4  软件启动链

## 4.1  完整启动流程

整个 ROS 主控不是 systemd 启动的，而是通过图形会话自启：

GDM3 (AutomaticLogin=[OEM_USER]) → gnome-session

  └─ ~/.config/autostart/gnome-terminal.desktop

     └─ bash --rcfile /opt/ros/noetic/share/[OEM bringup]/startup.sh

        ├─ source ~/.bashrc → ~/[OEM]_rc

        └─ roslaunch [OEM bringup] maxmal.launch (PID 1918)

           ├─ rosmaster :11311 (PID 1928)

           └─ 40 个 ROS 节点

## 4.2  Systemd 守护服务（root，开机自启）

| 服务 | ExecStart | 说明 |
|---|---|---|
| [OEM system service] | systemagent --config /etc/[OEM]/systemagent.json | DBus com.[OEM].SystemAgent（WiFi/热点/虚显示器） |
| [OEM web ui] | python3 -m [OEM]_web_ui | Tornado Web UI, 8080/8443 |
| haproxy | 系统 haproxy | 前端反向代理 |
| x11vnc | VNC :5900 | 供 noVNC 客户端复用 |
| vsftpd | FTP :21 | 文件传输 |
| ssh | OpenSSH :22 | 远程管理 |

## 4.3  maxmal.launch 包含的 19 个子模块

| 子 launch | 启动的核心节点/功能 |
|---|---|
| minimal.launch | MRNodelet (下位机驱动) + joint_state + robot_state + EKF + cmd_vel_mux + diagnostics |
| laser_sensor.launch | 前/后 ms500 激光驱动 |
| navigation.launch | [OEM]_map_server + [OEM move_base] + [OEM localization] + scan_match |
| slam.launch | cartographer 建图 |
| camera_sensor.launch | dabai_dcw 3D 相机 |
| 3D_obstacle_detect_bringup.launch | 立体障碍物检测 |
| auto_dock.launch | 二次定位对接 |
| laser_backend_optimize.launch | 雷达后端优化 |
| move_avoid.launch | 二次对接避障 |
| system_agent.launch | ROS↔DBus 网关 |
| ar_track_charge.launch | 笼车二维码对接 |
| field_detector.launch | 单机域检测（窄通道） |
| non_ros_loader.launch | /usr/bin/[OEM_MainController] (=/ros_interface 网关) + UI loader |
| voice.launch | [OEM]_voice TTS 语音合成 |
| sbus_rc.launch | SBUS 遥控 |
| deployment_tool.launch | 部署工具 |
| ar_track_locate.launch | 二维码复位 |
| volume_control.launch | 音量控制 |
| linkname_remap.launch | TF 链路重命名 |

# 5  整车控制架构

## 5.1  架构概览

整车控制分四层：外部客户端/调度系统 → [OEM_MainController] SDK 网关层 → ROS Noetic 功能节点层 → 传感器/执行器驱动层。

### 5.1.1  SDK 网关层 - [OEM_MainController]

[OEM_MainController] 是底盘的核心主控程序（/usr/bin/[OEM_MainController]，PID 2147），以 ROS 节点 /ros_interface 运行。它一边通过 ZMQ+Protobuf 对外提供 SDK 接口，一边通过 ROS Action/Topic 与各功能节点通信。

| 字段 | 值 | 说明 |
|---|---|---|
| zmq_port | 5410 | 对外 protobuf 请求端口 |
| web_port | 5480 | 对外 web 请求端口 |
| work_mode | 2 | 1=部署 / 2=任务 / 3=调度 |
| nav_mode | 0 | 0=避让 / 1=停等 |
| schedule.ip:port | 127.0.0.1:5420 | 调度服务 |
| [OEM]_[OEM]_cap_version | [OEM_RC_VERSION] | RC 版本 |
| 配置目录 | ~/[OEM]_config_dir/[OEM_MainController]/ | config.xml, log.properties, pos.json, statistics.db |

### 5.1.2  SDK 库

| 库文件 | 包 | 版本 |
|---|---|---|
| lib[OEM]_robot.so.[OEM_SDK_VERSION] | [OEM]-robot | [OEM_SDK_VERSION] |
| lib[OEM]_proto.so.[OEM_SDK_VERSION] | [OEM]-robot | [OEM_SDK_VERSION] |
| lib[OEM]_custom.so.[OEM_SDK_VERSION] | [OEM]-robot | [OEM_SDK_VERSION] |
| lib[OEM]_aggserver.so.[OEM_AGG_VERSION] | [OEM]-aggserver | [OEM_AGG_VERSION] |
| lib[OEM]_commu.so.[OEM_COMMU_VERSION] | [OEM]-commu | [OEM_COMMU_VERSION] (基于 [OEM_NET_LIB]) |

### 5.1.3  Protobuf 协议命名空间

头文件位于 /usr/local/include/[OEM]/proto/，包含：robot/ (robot, robot_count, robot_pack, robot_setting)、task/ (task, [OEM]_task)、map/ (field, map_edit, map_pack, mark, path, storage_edit)、device/ (beacon, callbox, device, elevator, sensor)、dispatch/ (kanban, robot, robot_commu, system, taskexec, traffic_commu)、ros/ (action, ros_pack)、util/ (action, common, commu_pack, device, map, navigation, robot, task)、custom/custom.pb.h。

## 5.2  ROS 节点全景

当前共运行 40 个 ROS 节点，包括：MRNodelet、front/back_ms500、cartographer_mapping_interface、[OEM localization]、move_base、[OEM auto dock node]、ros_interface、[OEM]_field_detector、[OEM ar track charge]/locate、camera_1、sbus_serial_node、voice_synthesis、[OEM system agent] 等。

## 5.3  ROS Action 完整列表

| Action 名 | 消息类型 | 执行节点 | 功能 |
|---|---|---|---|
| /move_base | MoveBaseAction | [OEM move_base] | 主导航 |
| /navigation_mode | NavigationModeAction | move_base | 切换导航模式 |
| /cmd_vel_control | StepControlAction | MRNodelet | 步进速度控制 |
| /step_control | StepControlAction | MRNodelet | 单步精确移动 |
| /lift_control 1/2/3 | LiftControlAction | MRNodelet | 顶升控制 |
| /roller1/2/s_control | RollerControlAction | MRNodelet | 滚筒输送 |
| /tractor_control | TractorControlAction | MRNodelet | 牵引钩 |
| /charge_control | ChargeControlAction | charge_node | 充电 |
| /[OEM]_auto_dock | AutoDock2Action | [OEM]_auto_dock | 精准对接 |
| /[OEM ar track charge] | ArTrackChargeAction | ar_track_charge | 二维码充电桩 |
| /[OEM identifier] | - | move_avoid | 对接避障 |
| /xarm_base | ArmAction | arm控制 | 机械臂 |

# 6  SLAM 与定位算法

## 6.1  SLAM 选型

slam.launch 通过环境变量 SLAM 选择驱动，可选 4 种：cartographer（默认/当前在用）、gmapping、hector_mapping、slam_karto (aic_slam)。实际运行的是 cartographer，且是 [OEM] 二次封装版（节点名 cartographer_mapping_interface）。

## 6.2  Cartographer 关键参数 ([OEM identifier].lua)

| 参数 | 值 | 含义 |
|---|---|---|
| tracking_frame | imu_link | SLAM 跟随 IMU 坐标系 |
| use_odometry | false | 不订阅外部 odom，靠 IMU+激光 |
| num_laser_scans | 1 (scan_1) | 单激光接入 |
| min_range / max_range | 0.3 / 20m | 激光有效范围 |
| use_online_correlative_scan_matching | true | Ceres 前做相关性扫描匹配 |
| linear_search_window | 0.1m | 粗配准搜索窗 |
| angular_search_window | 5° | 旋转搜索窗 |
| submaps.num_range_data | 60 | 每子图累积激光帧数 |
| optimize_every_n_nodes | 10 | 每10节点做后端图优化 |
| 占据栅格分辨率 | 0.03m | 3cm 栅格 |
| pose_publish_period_sec | 5e-3 (200Hz) | 位姿发布频率 |

## 6.3  定位算法 - [OEM localization]

[OEM] 建图用 Cartographer，定位用自研 [OEM localization]——实质是改造版 AMCL（全向轮 omni 模型 + 反光板/UWB/Beacon 融合）。

| 参数 | 值 | 含义 |
|---|---|---|
| 滤波器 | KLD 自适应粒子滤波 | min 500, max 2000 粒子 |
| 激光模型 | likelihood_field | 似然域，max_beams=100 |
| 里程模型 | omni (全向) | alpha1..5 = 0.2 0.2 0.2 0.2 0.1 |
| 反光板辅助 | use_reflector=true | DFS 阈值 0.2，全局匹配验证 4 个 |
| UWB 信标 | use_beacon=false | 已支持但未开启 |
| 更新阈值 | 0.25m / 0.2rad | 运动超过该值才更新 |

## 6.4  工作流

建图阶段跑 Cartographer → 保存到 ~/[OEM]_config_dir/maps/<scene>/<map>.pgm → 任务阶段加载 [OEM]_map_server + [OEM localization] (AMCL 衍生) + [OEM scan match node] 做姿态校正。

# 7  导航与运动控制

## 7.1  全局规划 - [OEM global planner]/[OEM_NavfnROS]

魔改版 navfn，支持软引导线。关键参数：use_softgui=true（软引导线走虚拟车道）、allow_avoid=true（引导线被挡时允许偏离避障）、near_road_distance=12m、default_tolerance=0.03、path_smooth_index=18.0、robot_radius_scale=1.2。

## 7.2  局部规划 - [OEM_ODWA_planner]

基于 DWA 的全向轮局部规划器，支持 xy_goal_tolerance=0.03m、yaw_goal_tolerance=0.05rad、max_vel_x=1.0m/s、max_vel_y=0.4m/s、max_vel_theta=1.0rad/s。还集成了形似 TEB 的引导线对接规划器 ([OEM identifier])。

## 7.3  数据流示例

一次典型的远程导航任务数据流：

Client SDK → [protobuf TaskProc] → tcp://[OEM_chassis]:[OEM_SDK_PORT]

  → [OEM_MainController] 解析 → /move_base/goal (MoveBaseAction)

    → move_base ([OEM_NavfnROS] + [OEM_ODWA_planner]) 计算路径

      → /nav_cmd_vel → cmd_vel_mux → /base_cmd_vel

        → MRNodelet → /dev/[OEM controller device] (115200)

          → 下位机 MCU 执行电机 + IMU 反馈

            → EKF + [OEM localization] → /tf (map→odom→base_footprint)

状态通过 :5411 SUB 推送回 Client (PoseSpeed/Battery/TaskProc/StatusCode)

# 8  源码资产盘点

## 8.1  类别① - 明文源码（已在底盘，可直接拉取）

解释型 Python / launch / yaml / lua / urdf / xacro，全部在 /opt/ros/noetic/{share,lib}/ 下：

| 包 | 关键源文件 |
|---|---|
| [OEM bringup] | launch/*.launch (24个) + include/{camera,laser,nav,slam}/*.launch.xml |
| [OEM system agent] | lib/.../main.py (877行) + wifi_tester.py (148行) |
| [OEM]_sbus_serial | sbus_speed_ctl.py (426行) |
| [OEM web ui] | main.py (679行) + webroot/{templates,static,locales,novnc} |
| [OEM teleop] | keyboard_teleop.py (222行) |
| [OEM]_volume_control | [OEM]_volume_control (103行 Python) |
| [OEM]_wifi_roam_helper | wifi_roam.py (126行) |
| [OEM]_linkname_remap | linkname_remap.py (88行) |
| [OEM model] * (21个车型) | urdf/index.urdf.xacro + meshes/robot.DAE + config/*.yaml |
| [OEM msgs] | action/*.action + srv/*.srv + msg/*.msg |
| Cartographer Lua | ~/[OEM]_config_dir/.../[OEM identifier].lua |
| robot_param (git) | [OEM_GITLAB_HOST]/[OEM config]/robot_param.git |

## 8.2  类别② - C++ 已编译二进制（源码在内网 GitLab）

从二进制 strings 提取，所有 ROS C++ 包均在 maintainer [OEM_Maintainer] 的开发机 ~/catkin_ws/src/<pkg>/ 编译：

| 包 | 二进制 | 编译时源码路径 |
|---|---|---|
| [OEM global planner] | lib[OEM]_global_planner.so | [OEM identifier].cpp + _ros.cpp + _softguide.cpp |
| [OEM local planner] | lib[OEM]_local_planner.so | [OEM identifier]/*.cpp + [OEM identifier]/*.cpp |
| [OEM move_base] | lib[OEM move_base].so | move_base.cpp |
| [OEM localization] | [OEM localization]_node | Localization.cpp + pf.c + amcl_laser/beacons/reflactor.cpp |
| 其余 ~40 个 C++ 包 | 各自 .so / binary | ~/catkin_ws/src/<同名>/src/... |

## 8.3  类别③ - 闭源 SDK/主控（仅头文件公开）

| 组件 | 二进制 | 编译时源码路径 | 维护者 |
|---|---|---|---|
| [OEM_MainController] | /usr/bin/[OEM_MainController] ([OEM_RC_VERSION]) | /home/[OEM_Maintainer]/[OEM_MainController]/ | [OEM_Maintainer] |
| [OEM]-robot SDK | lib[OEM]_robot.so ([OEM_SDK_VERSION]) | 已 strip | [OEM] |
| [OEM]-commu | lib[OEM]_commu.so ([OEM_COMMU_VERSION]) | 已 strip (基于 [OEM_NET_LIB]) | [OEM] |
| [OEM]-aggserver | lib[OEM]_aggserver.so ([OEM_AGG_VERSION]) | 已 strip | [OEM] |
| systemagent | systemagent (C/C++) | 已 strip | [OEM_Maintainer_2] |

## 8.4  类别④ - 第三方开源（可直接克隆）

| 包 | 上游仓库 |
|---|---|
| cartographer + cartographer_ros | github.com/cartographer-project/ ([OEM] 内部 fork) |
| [OEM identifier] | 直接 fork github.com/wjwwood/serial |
| [OEM_NET_LIB] | 异步网络框架 github.com/ithewei/[OEM_NET_LIB] |
| [OEM_CRYPTO_LIB] | 加密库 github.com/weidai11/cryptopp |
| [OEM_NET_LIB] | 网络库 github.com/chenshuo/muduo |
| [OEM_S7_LIB] | S7/Modbus 串口库 (自研) |

# 9  二进制逆向提取的编译路径

## 9.1  [OEM_MainController] 源码结构

从 /usr/bin/[OEM_MainController] 的 strings 提取，maintainer [OEM_Maintainer] 的原始源码树结构如下：

/home/[OEM_Maintainer]/[OEM_MainController]/

  main.cpp

  base/ ─ nav.cpp, nav_elevator.cpp, nav_field.cpp, nav_narrow.cpp,

          nav_qrcode.cpp, charge_or_park.cpp, ctrl_grasp.cpp,

          ctrl_lift.cpp, ctrl_lift3.cpp, ctrl_roller.cpp,

          ctrl_traction.cpp, dock_lidar.cpp, dock_mag.cpp,

          map.cpp, step.cpp, tool.cpp

  commu/ ─ robot_commu.cpp, robot_commu_pub.cpp, robot_commu_rep.cpp,

           ros_commu_rep.cpp, server_commu.cpp, server_commu_req.cpp,

           server_commu_sub.cpp, package_log.cpp

  ctrl/ ─ controller.cpp, robot_fsm.cpp, robot_task.cpp

  data/ ─ global_data.cpp, global_file.cpp, global_sql.cpp

  ros/ ─ ros_interface.cpp, ros_interface_req.cpp

  toolkit/ ─ elevator_base.cpp

## 9.2  导航核心包源码路径

/home/[OEM]/[OEM]_catkin_ws/src/[OEM global planner]/src/

  [OEM identifier].cpp, [OEM identifier].cpp, [OEM identifier].cpp

/home/[OEM]/[OEM]_catkin_ws/src/[OEM local planner]/src/

  [OEM identifier]/[OEM identifier].cpp, [OEM identifier].cpp

  [OEM identifier]/[OEM identifier].cpp

/home/[OEM]/[OEM]_catkin_ws/src/[OEM move_base]/src/move_base.cpp

/home/[OEM]/[OEM]_catkin_ws/src/[OEM localization]/src/

  Localization.cpp, [OEM localization]_node.cpp, pf/pf.c

  sensors/amcl_beacons.cpp, amcl_laser.cpp, amcl_reflactor.cpp

## 9.3  Cartographer 定制版源码路径

/home/[OEM]/cartographer_custom/cartographer/common/...

/home/[OEM]/cartographer_custom/cartographer/mapping/...

/home/[OEM]/cartographer_ros_custom/cartographer_ros/...

# 10  文件拉取结果

## 10.1  拉取概况

| 类别 | 数量 |
|---|---|
| 成功拉取 | 122 条路径 |
| 拉取失败 | 0 条 |
| 远端缺失 | 12 条（开发编译路径，部署机上不存在） |

## 10.2  缺失的 12 条路径（仅存在于开发环境）

| 序号 | 路径 | 性质 |
|---|---|---|
| 1 | /home/[OEM_Maintainer]/[OEM_MainController] | 核心源码 |
| 2 | /home/[OEM]/[OEM]_catkin_ws/src/[OEM global planner] | 核心源码 |
| 3 | /home/[OEM]/[OEM]_catkin_ws/src/[OEM local planner] | 核心源码 |
| 4 | /home/[OEM]/[OEM]_catkin_ws/src/[OEM move_base] | 核心源码 |
| 5 | /home/[OEM]/[OEM]_catkin_ws/src/[OEM localization] | 核心源码 |
| 6 | /home/[OEM]/cartographer | Cartographer 定制版 |
| 7 | /home/[OEM]/cartographer_ros | Cartographer 定制版 |
| 8 | /home/[OEM_Maintainer]/[OEM_S7_LIB] | 串口库 |
| 9 | /home/[OEM]/Downloads/TM | 第三方依赖 |
| 10 | /home/[OEM]/Downloads/[OEM_CRYPTO_LIB] | 第三方依赖 |
| 11 | /home/[OEM_alt]/.[OEM config]/[OEM identifier] | 多机器人配置 |
| 12 | /home/[OEM_alt]/.[OEM config]/reflector_graph | 多机器人配置 |

# 11  关键路径速查表

| 层 | 文件/路径 |
|---|---|
| 启动入口 | /opt/ros/noetic/share/[OEM bringup]/launch/maxmal.launch |
| SLAM Lua | ~/[OEM]_config_dir/robot_param/nav_param/slam_param/.../[OEM identifier].lua |
| 定位 | ~/[OEM]_config_dir/.../localization_param/{localization,scan_match}.yaml |
| 规划 | ~/[OEM]_config_dir/.../move_base_param/{move_base,costmap_*,smoother}.yaml |
| 车体模型 | ~/[OEM]_config_dir/.../mobile_base_param/{mobile_base.yaml,urdf/} |
| 下位机 | ~/[OEM]_config_dir/.../driver_base_param/{base,diagnostics,mux}.yaml |
| 整车描述 | ~/[OEM]_robot_desc.xml |
| [OEM_MainController] | ~/[OEM]_config_dir/[OEM_MainController]/{config.xml,pos.json,statistics.db} |
| 地图 | ~/[OEM]_config_dir/maps/<scene>/<map>.{pgm,yaml} |
| 日志 | ~/[OEM]_log/[OEM_MainController]/logs/ + ~/.ros/log/ |
| SDK | /usr/local/include/[OEM]/ + /usr/local/lib/lib[OEM]_* |
| APT 源 | http://packages.[OEM_DOMAIN]/ros/ubuntu focal main |
| GitLab | https://[OEM_GITLAB_HOST]/[OEM config]/robot_param.git |

# 12  对接建议

## 12.1  三种控制方式

1) SDK/Python 客户端（推荐，生产）：[OEM]::Robot bot("[INTERNAL_IP]", 5410, 5411); 然后用 protobuf 消息收发。

2) ROS 直连：export ROS_MASTER_URI=http://[INTERNAL_IP]:11311，然后直接发 /move_base_simple/goal、订阅 /robot_status 等。

3) Web UI 维护：浏览器访问 https://[INTERNAL_IP]:8443/，用户 [OEM]。

## 12.2  安全注意事项

SSH 密码为默认弱密码 [REDACTED]；Web UI 使用自签 TLS 证书；FTP 服务监听全网；热点 PSK 为 [OEM_HOTSPOT_PSK]。生产环境建议立即更换所有默认凭据。
