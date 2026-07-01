# [OEM AMR Platform] 底盘完整软件控制架构说明文档

---

## 一、文档概述

本文档基于对 [OEM AMR Platform] 底盘的 SSH 实机探查结果，完整梳理其软件控制架构。包括系统环境、启动链路、硬件抽象、传感器驱动、状态估计、定位建图、导航规划、速度仲裁、底盘驱动、自动对接、应用层接口、系统服务、配置体系和当前运行状态。

**核心定性**：这是一套 **ROS1 Noetic + 厂商私有 `[OEM identifier]*` 封装的室内/园区 AMR 底盘导航控制栈**，不是 ROS2/Nav2 户外配送自动驾驶系统。

---

## 二、系统与环境

| 项目 | 值 |
|---|---|
| 主机名 | `[ROBOT_HOSTNAME]` |
| 用户 | `[OEM]` |
| 操作系统 | Ubuntu 20.04.6 LTS |
| 内核 | `6.8.0-79-generic x86_64` |
| ROS 版本 | ROS 1 Noetic |
| ROS Master URI | `http://[INTERNAL_IP]:11311` |
| ROS IP | `[INTERNAL_IP]` |
| 网络接口 | `lidarnet = [INTERNAL_IP]/24` |
| 工作区 | `~/catkin_ws`（厂商包入口），`~/my_ws`（用户覆盖包，当前仅 amcl） |
| 环境入口 | `~/[OEM rc]` → source `~/catkin_ws/devel/setup.bash` |

---

## 三、机器人本体信息

配置来自 `/home/[OEM]/robot_desc.xml`：

| 项目 | 值 |
|---|---|
| 型号 | [OEM AMR Platform] |
| URDF 模型 | `[OEM_MODEL]` |
| 序列号 | `[ROBOT_SN]` |
| 服务 ID | `[OEM_SERVICE_ID]` |
| 外形尺寸 | 700 × 500 × 340 mm |
| 空载质量 | 50 kg |
| 最大负载 | 100 kg |
| 运动模式 | `driver_method=1`（全向/横移运动） |

---

## 四、启动链路

底盘主控不是通过 systemd 直接拉起 ROS 进程，而是采用桌面自启动方案：

```
GNOME 桌面自动登录
  └── ~/.config/autostart/gnome-terminal.desktop
        └── gnome-terminal --full-screen -e "bash --rcfile /opt/ros/noetic/share/[OEM bringup]/startup.sh"
              └── source ~/.bashrc && source ~/[OEM rc]
                    └── roslaunch [OEM bringup] maxmal.launch
```

`maxmal.launch` 是整个底盘软件栈的顶层入口，它依次启动如下子 launch：

```
[OEM bringup]/maxmal.launch
├── rosbag.launch                       异常数据录制
├── minimal.launch                      底盘驱动 + URDF + EKF + cmd_vel_mux
├── laser_sensor.launch                 前后 2D 激光雷达驱动 + 滤波 + 融合
├── navigation.launch                   地图服务 + 定位 + move_base
├── slam.launch                         Cartographer 构图（条件启动）
├── camera_sensor.launch                深度相机驱动
├── 3D_obstacle_detect_bringup.launch   深度相机障碍物检测
├── move_avoid.launch                   里程计/避障动作控制
├── laser_backend_optimize.launch       雷达后端优化（对接精定位用）
├── auto_dock.launch                    自动对接/充电
├── laser_verify.launch                 雷达校验
├── system_agent.launch                 系统代理（电源/WiFi）
├── ar_track_charge.launch              充电桩 AR 识别
├── field_detector.launch               单机区域/场域检测
├── deployment_tool.launch              部署工具
├── ar_track_locate.launch              二维码复位定位
├── volume_control.launch               音量控制
├── non_ros_loader.launch               RobotControl 非 ROS 应用
├── voice.launch                        语音播报
├── sbus_rc.launch                      SBUS 遥控
└── linkname_remap.launch               TF/scan 名称重映射
```

---

## 五、硬件接口与传感器配置

### 5.1 硬件设备映射

| 设备 | 路径/地址 | 说明 |
|---|---|---|
| 底盘主控串口 | `/dev/[OEM identifier]` → `/dev/ttyUSB0` | FTDI FT232 USB-Serial |
| SBUS 遥控串口 | `/dev/ttyACM0` | 遥控器 SBUS 信号输入 |
| 前激光雷达 | `[INTERNAL_IP_LASER_F]:6050` | Oradar MS500，网口连接 |
| 后激光雷达 | `[INTERNAL_IP_LASER_B]:6051` | Oradar MS500，网口连接 |
| 前深度相机 | USB（Orbbec 类） | `dabai_dcw`，序列号 `[OEM_CAMERA_SN]` |
| IMU | 底盘内置 | 通过 MRNodelet 驱动读取 |
| 超声/TOF | 底盘内置 | 通过 MRNodelet 输出 `/sonars` |

### 5.2 传感器启用状态（来自 robot_desc.xml）

| 传感器 | 状态 |
|---|---|
| 前 2D 激光（Oradar MS500） | **启用** |
| 后 2D 激光（Oradar MS500） | **启用** |
| 顶部激光 | 关闭 |
| 前深度相机 | **启用** |
| 后相机/左右相机/上层相机 | 关闭 |
| IMU | **启用** |

---

## 六、完整软件架构分层

底盘软件栈可分为 **8 层**。以下按从底层到上层的顺序展开。

### 第 1 层：传感器驱动层

负责采集所有原始数据。

**激光雷达驱动**：

```
/front_ms500 (oradar_ros)
  发布: /scan_raw_1  sensor_msgs/LaserScan

/back_ms500 (oradar_ros)
  发布: /scan_raw_2  sensor_msgs/LaserScan
```

**激光滤波**：

```
/laser_1 ([OEM laser filter])
  订阅: /scan_raw_1
  发布: /scan_1

/laser_2 ([OEM laser filter])
  订阅: /scan_raw_2
  发布: /scan_2
```

**激光融合**：

```
/laser ([OEM laser merger])
  订阅: /scan_1, /scan_2
  发布: /scan           sensor_msgs/LaserScan    (360° 融合扫描)
  发布: /merged_cloud   sensor_msgs/PointCloud2  (融合点云)

  参数:
    destination_frame: laser_link
    range_min: 0.01 m
    range_max: 50.0 m
    angle_min: -3.14
    angle_max: 3.14
```

**深度相机**：

```
/camera_1/camera_1 (dabai_dcw 驱动)
  发布: /camera_1/color/image_raw       sensor_msgs/Image
  发布: /camera_1/depth/image_raw       sensor_msgs/Image
  发布: /camera_1/depth/points          sensor_msgs/PointCloud2
  发布: /camera_1/depth_registered/points
```

**底盘驱动 / 传感器读取**：

```
/MRNodelet (nodelet, 加载于 /mobile_base_nodelet_manager)
  硬件接口: /dev/[OEM identifier] → /dev/ttyUSB0
  发布:
    /odom_raw           nav_msgs/Odometry       底盘编码器里程计
    /imu/data_raw       sensor_msgs/Imu         内置 IMU 数据
    /battery            [OEM msgs]/Battery      电池状态
    /driver_base/bms    [OEM msgs]/BMS          BMS 详情
    /sonars             [OEM msgs]/Ranges       超声/TOF 测距
    /cmd_vel_real       geometry_msgs/Twist     实际执行速度反馈
    /robot_status       [OEM msgs]/RobotStatus  底盘综合状态
    /scanner_status     [OEM msgs]/ScannerStatus
  订阅:
    /base_cmd_vel       geometry_msgs/Twist     (速度指令输入)
```

**SBUS 遥控**：

```
/sbus_serial_node
  设备: /dev/ttyACM0
  发布: /sbus

/sbus_speed_ctl_node
  订阅: /sbus
  发布: /key_cmd_vel   geometry_msgs/Twist

  参数:
    SBUS 消息频率: 100 Hz
    速度发布频率: 30 Hz
    最大线速度: 0.6 m/s
    最大角速度: 1.73 rad/s
```

---

### 第 2 层：状态估计层（里程计融合）

底盘使用厂商私有 EKF 节点（不是标准 `robot_localization`）：

```
/[OEM robot pose ekf]
  订阅:
    /odom_raw       (底盘编码器)
    /imu/data_raw   (IMU)
  发布:
    /odom           nav_msgs/Odometry
    TF: odom → base_footprint

  参数:
    output_frame: odom
    base_footprint_frame: base_footprint
    freq: 100.0 Hz
    odom_used: true
    imu_used: true
    vo_used: false   ← 视觉里程计未启用
```

系统同时运行了 `rf2o_laser_odometry`：

```
/rf2o_laser_odometry
  订阅: /scan
  发布: /odom_rf2o
```

但 EKF 中 `vo_used=false`，所以 `/odom_rf2o` **当前没有参与融合**，只是独立运行。

**TF 树**：

```
map
 └── odom
      └── base_footprint
           ├── laser_link
           ├── camera_1_link
           └── imu_link
```

---

### 第 3 层：定位层

全局定位由厂商私有节点承担（类 AMCL + 反光板匹配）：

```
/[OEM localization]
  订阅:
    /scan
    /initialpose
    /reflector_list
    /fields_info
    /tf
  发布:
    /amcl_pose          geometry_msgs/PoseWithCovarianceStamped
    /localization_state  std_msgs/Int32   (1=正常)
    /particlecloud
    /status_code
    TF: map → odom

  参数:
    粒子数: 500 ~ 2000
    激光模型: likelihood_field
    里程计模型: omni (全向)
    UWB: use_beacon=false (未启用)
    反光板: use_reflector=true (启用)
    初始定位接口: /initialpose
```

另有扫描匹配辅助节点：

```
/[OEM scan match node]
  订阅: /scan
  用途: 精确位姿校正
```

---

### 第 4 层：地图层

```
/map_server ([OEM identifier])
  地图路径: /home/[OEM]/.[OEM config]/maps/[OEM map]/[OEM map]
  发布:
    /map              nav_msgs/OccupancyGrid
    /map_metadata     nav_msgs/MapMetaData
    /map_path
    /keepout_map      禁行区地图
    /soft_guide_roadmap
    /fields_info
    /reflector_list   反光板位置列表
```

地图目录结构：

```
/home/[OEM]/.[OEM config]/maps/[OEM map]/[OEM map]/
├── map.yaml              栅格地图描述
├── map.png               栅格地图图像
├── localization_map.yaml 定位专用地图
├── localization_map.png
├── keepout.png           禁行区遮罩
├── traffic_keepout.png   交通禁行遮罩
├── scan_match.carmen     扫描匹配参考
├── path_info.data        路径信息
├── nav_area.data         导航区域
├── mark_info.data        标记点信息
└── map_info.data         地图元信息
```

SLAM 构图（按需启动）：

```
SLAM 方案: Cartographer (在 slam.launch 中配置)
用途: 新环境建图, 非常驻运行
```

---

### 第 5 层：感知层（障碍物检测）

当前底盘没有独立的 AI 感知模块（无 YOLO、无 PointPillars），障碍物检测完全依赖激光雷达和深度相机的几何处理。

**深度相机 3D 障碍物**：

```
/[OEM obstacle detect camera]
  订阅:
    /camera_1/depth/points
    /avoid_3d_trigger
    /trigger_field
    /tf
  发布:
    /camera_1/depth/cloud_without_planes   (去除地面后的障碍物点云)

  用途: 检测低矮障碍物、悬空障碍物等激光雷达盲区
  结果: 被 move_base costmap 的障碍物层消费
```

**激光雷达后端优化**（对接精定位用）：

```
/front_[OEM laser backend node]
/back_[OEM laser backend node]
  发布: /scan_backend_optimize_raw_1, /scan_backend_optimize_raw_2
  用途: 为自动对接提供高精度激光特征
```

**激光校验**：

```
/[OEM laser verify node]
  订阅: /scan
  用途: 运行时雷达数据一致性校验
```

---

### 第 6 层：导航与规划层

导航核心节点不是标准 `move_base`，而是厂商版本：

```
/move_base ([OEM move_base])
  package: [OEM move_base]
  type: [OEM move_base]

  全局规划器: [OEM global planner]/NavfnROS  (Navfn 类 A*/Dijkstra)
  局部规划器: [OEM local planner]/ODWAPlannerROS  (全向 DWA 变体)

  订阅:
    /scan
    /odom
    /map
    /camera_1/depth/cloud_without_planes
    /move_base/goal   (Action 目标)
    /move_base/cancel
  发布:
    /nav_cmd_vel       geometry_msgs/Twist
    /move_base/result
    /move_base/feedback
    /move_base/status
    /cmd_vel_real      (实际执行反馈)

  关键参数:
    controller_frequency: 12.0 Hz
    planner_frequency: 1.0 Hz
    nav_mode: 1 (精准避让导航)
    实时更新路径: 启用
    最大前进速度: 1.2 m/s
    最大后退速度: -1.2 m/s
    最大角速度: 0.8 rad/s
    目标容差 xy: 0.1 m
    目标容差 yaw: 0.05 rad
```

**Costmap 架构**：

全局 Costmap：

```
坐标系: /map
robot_base_frame: base_footprint
update_frequency: 1.5 Hz
publish_frequency: 0.5 Hz

图层:
  ├── static_layer        静态地图
  ├── keepout_layer       禁行区
  ├── obstacle_layer      激光障碍物
  ├── [OEM tof layer]    超声/TOF 障碍物
  ├── inflation_layer     膨胀层
  └── [OEM narrow layer]        窄通道专用层
```

局部 Costmap：

```
坐标系: odom
robot_base_frame: base_footprint
update_frequency: 5.0 Hz
publish_frequency: 2.0 Hz
width: 8.0 m
height: 8.0 m
resolution: 0.03 m
rolling_window: true

图层:
  ├── static_layer        静态地图
  ├── obstacle_layer      激光 + 深度相机障碍物
  ├── [OEM tof layer]    超声/TOF
  └── inflation_layer     膨胀层

数据来源:
  /scan                                   (融合激光)
  /camera_1/depth/cloud_without_planes    (深度相机去地面点云)
  /camera_2/depth/cloud_without_planes    (预留, 当前仅 1 个相机)
  /sonars                                 (超声)
```

**机器人 footprint**（八边形近似）：

```
[[0.35, 0.222], [0.321, 0.251], [-0.321, 0.251], [-0.35, 0.222],
 [-0.35, -0.222], [-0.321, -0.251], [0.321, -0.251], [0.35, -0.222]]
footprint_padding: 0.025 m
```

---

### 第 7 层：速度仲裁与底盘输出层

速度仲裁是整个底盘安全性的关键环节。

**速度仲裁节点**：

```
/cmd_vel_mux ([OEM cmd vel mux])
  输出: /base_cmd_vel → MRNodelet → 电机
```

**优先级表**（数值越大优先级越高）：

| 优先级 | 话题 | 来源 |
|---:|---|---|
| 0 | `/default_cmd_vel` | 默认/空闲 |
| 1 | `/mobile_base/commands/velocity` | 兼容接口 |
| 2 | `input/teleop` | 基础遥控 |
| 3 | `/nav_cmd_vel` | 自主导航 |
| 4 | `/dock_cmd_vel` | 自动对接 |
| 8 | `/pair_cmd_vel` | 配对遥控 |
| 9 | `/joy_cmd_vel` | 手柄遥控 |
| 10 | `/key_cmd_vel` | 键盘/SBUS 遥控 |

**控制核心逻辑：遥控 > 自动对接 > 自主导航 > 默认**

最终控制链路：

```
/move_base → /nav_cmd_vel ─┐
/auto_dock → /dock_cmd_vel ─┤
/sbus     → /key_cmd_vel  ─┤
/joy      → /joy_cmd_vel  ─┤
                            ↓
                    /cmd_vel_mux
                            ↓
                    /base_cmd_vel
                            ↓
                    /MRNodelet
                            ↓
                    /dev/[OEM identifier] (/dev/ttyUSB0)
                            ↓
                    底盘下位机 → 电机驱动器 → 全向轮电机
```

---

### 第 8 层：自动对接/充电 + 应用层 + 系统服务

#### 8.1 自动对接/充电

配置（来自 robot_desc.xml）：

```
auto_charge: enabled=true
docking: back (后向对接)
guide: lidar_fixed_fb (激光固定前后引导)
charge_connector: 0
```

运行节点：

```
/[OEM auto dock node]         主对接逻辑
/[OEM auto dock guiway]       GUI/路径对接模式
/dock_velocity_smoother       对接速度平滑
/[OEM passages control]       通道/窄道控制
/[OEM ar track charge]        充电桩 AR 识别
/[OEM ar track locate]        二维码复位定位
```

对接控制链路：

```
雷达后端优化 → scan_backend_optimize_raw
  → 对接特征提取
  → /dock_cmd_vel
  → /cmd_vel_mux (优先级 4, 高于导航)
  → /base_cmd_vel
  → 底盘电机
```

Action 接口：

```
/[OEM identifier]                    主对接 Action
/[OEM auto dock guiway]/gui_way     GUI 路径对接
/[OEM auto dock guiway]/nav_way     导航路径对接
/[OEM ar track charge]              AR 充电 Action
```

#### 8.2 应用层桥接

`/ros_interface` 是上层任务系统和 ROS 底层之间的总桥节点：

```
/ros_interface
  导航控制:
    发布 /move_base/goal         导航目标
    发布 /initialpose            初始位姿
  速度控制:
    发布 /key_cmd_vel            遥控/应用层速度
  充电/对接:
    发布 /charge_control/goal
    发布 /[OEM identifier]/goal
  外设控制:
    发布 /lift_control*          升降机构
    发布 /roller*_control        滚筒机构
    发布 /tractor_control        牵引机构
    发布 /xarm_base              机械臂
  人机交互:
    发布 /voice_synthesis        语音播报
    发布 /rgbled                 灯光控制
  状态聚合:
    发布 /robot_status           聚合状态
  任务入口:
    服务 /exec_task              任务执行接口
```

#### 8.3 非 ROS 应用

```
/usr/bin/RobotControl
  启动方式: non_ros_loader.launch → [OEM identifier]/RobotControl.sh
  监听端口: 5480, 5410, 5411
```

#### 8.4 系统服务

| 服务 | 路径 | 功能 |
|---|---|---|
| `[OEM system service]` | `/usr/lib/[OEM system service]/systemagent` | 电源管理(关机/重启) + WiFi 控制 |
| `[OEM web ui]` | Python venv: `[OEM identifier]` | Web 管理界面 |
| `x11vnc` | VNC port 5900 | 远程桌面 |
| `ssh` | port 22 | SSH 远程登录 |

ROS 层系统代理：

```
/[OEM system agent]
  服务:
    /system_agent/system/PowerOff    关机
    /system_agent/system/Reboot      重启
    /system_agent/wifi/scan          扫描 WiFi
    /system_agent/wifi/forget        忘记 WiFi
    /system_agent/wifi/reconnect     重连
  发布:
    /system_agent/wifi/status        WiFi 状态
    /voice_synthesis                 语音通知
```

监听端口汇总：

| 端口 | 服务 |
|---:|---|
| 11311 | ROS Master |
| 8080 | Web/HAProxy 入口 |
| 5480/5410/5411 | RobotControl |
| 5900 | VNC |
| 22 | SSH |

---

## 七、完整数据流总图

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         传 感 器 硬 件 层                                   │
│  前 MS500 ([INTERNAL_IP_LASER_F])  后 MS500 ([INTERNAL_IP_LASER_B])  dabai_dcw  IMU  编码器│
└────────────┬──────────────────────┬──────────────────────┬───────┬──────────┘
             ↓                      ↓                      ↓       ↓
       /scan_raw_1             /scan_raw_2          /depth/points  /odom_raw
             ↓                      ↓                      ↓       /imu/data_raw
       [OEM laser filter]    [OEM laser filter]             ↓           ↓
             ↓                      ↓               obstacle_detect     ↓
          /scan_1               /scan_2                    ↓           ↓
             ↓                      ↓            cloud_without_planes   ↓
             └────────┬─────────────┘                      ↓           ↓
                      ↓                                    ↓     [OEM identifier]
                [OEM laser merger]                         ↓     pose_ekf
                      ↓                                    ↓           ↓
                    /scan                                   ↓        /odom
                      ↓                                    ↓         + TF
         ┌────────────┼─────────────┐                      ↓
         ↓            ↓             ↓                      ↓
  [OEM localization]  │     rf2o_laser_odom                 ↓
    ↓                 ↓        (备用, 未融合)                ↓
  /amcl_pose          ↓                                    ↓
  map→odom TF         ↓                                    ↓
         └────────────┼────────────────────────────────────┘
                      ↓
              [OEM move_base]
              ├── global: NavfnROS
              ├── local:  ODWAPlannerROS
              ├── global_costmap (static + keepout + obstacle + tof + inflation + narrow)
              └── local_costmap  (static + obstacle + tof + inflation)
                      ↓
                /nav_cmd_vel
                      ↓
         ┌────────────┼──────────────────────────────┐
         ↓            ↓            ↓                 ↓
    /dock_cmd_vel  /pair_cmd_vel  /joy_cmd_vel  /key_cmd_vel
         ↓            ↓            ↓                 ↓
         └────────────┴────────────┴─────────────────┘
                      ↓
                [OEM cmd vel mux]
                      ↓
                /base_cmd_vel
                      ↓
                  MRNodelet
                      ↓
              /dev/[OEM identifier]
                      ↓
              底盘下位机 → 全向轮电机
```

---

## 八、配置目录体系

主配置根目录：`/home/[OEM]/.[OEM config]/robot_param/`

```
robot_param/
├── driver_base_param/          底盘驱动、mux、诊断、SBUS、里程记录
│   └── mux.yaml                速度仲裁优先级配置
├── laser_param/                激光过滤、校验、3D 转 scan、后端优化
├── camera_param/               dabai / astra / feynman / gemini 相机参数
├── mobile_base_param/          footprint、URDF、前后激光/相机标定
├── nav_param/
│   ├── move_base_param/        move_base 参数、costmap、ODWA、TEB 备选
│   ├── localization_param/     定位参数、scan_match 参数
│   ├── slam_param/             Cartographer 配置
│   └── follow_param/           跟随/局部导航配置
├── auto_dock_param/            自动对接、AR tag、TEB 平滑器
└── rosbag_param/               录制话题列表
```

---

## 九、当前运行状态快照

以下为实机探查时抓到的状态样本：

| 指标 | 值 |
|---|---|
| `/cmd_vel_mux/active` | `idle`（无速度源激活） |
| 电池电量 | 94% |
| 电压 | ~51.76 V |
| 电流 | ~18.2 A |
| 温度 | 34~35 ℃ |
| `robot_info` 激光数量 | 2 |
| `robot_info` 相机数量 | 1 |
| `robot_state` | 1 |
| `robot_mode` | 1 |
| `work_mode` | 2 |
| `/odom` | 正常输出，当前速度 0 |
| `/imu/data_raw` | 正常输出 |
| `/localization_state` | 1（正常） |

---

## 十、关键话题频率

| 话题 | 预期频率 |
|---|---|
| `/scan_raw_1`, `/scan_raw_2` | ~15 Hz (MS500 出厂) |
| `/scan` | ~15 Hz |
| `/odom_raw` | ~50 Hz |
| `/imu/data_raw` | ~100 Hz |
| `/odom` (EKF 输出) | 100 Hz |
| `/camera_1/depth/points` | ~15-30 Hz |
| 局部 costmap 更新 | 5 Hz |
| 全局 costmap 更新 | 1.5 Hz |
| 局部规划器 (ODWA) | 12 Hz |
| 全局规划器 (NavfnROS) | 1 Hz |
| SBUS 输入 | 100 Hz |
| SBUS → `/key_cmd_vel` | 30 Hz |

---

## 十一、底盘能力总结

**已具备的能力**：

这台底盘已经是一套功能完整的室内/园区 AMR 平台，具备：双 2D 激光 SLAM/定位/避障、深度相机 3D 障碍物检测、EKF 里程计融合、全向底盘控制、多优先级速度仲裁、自动对接充电、SBUS 遥控、Web 管理、语音播报、灯光控制、升降/滚筒/牵引/机械臂等外设接口、系统电源/WiFi 管理、rosbag 录制。

**如果目标是室外配送机器人，当前缺少的关键模块**：

这台底盘是完整室外配送机器人架构中的 "底层运动平台 + 基础导航层"。要升级到完整的室外配送系统，需要在其上叠加：GNSS/RTK 室外定位、3D LiDAR + 多相机感知、AI 目标检测与语义分割（行人/车辆/路沿/红绿灯等）、行为决策引擎（过路口/让行/绕障策略）、远程接管系统（WebRTC 视频 + 低延迟遥控）、云端车队调度与订单系统、配送柜/货箱用户交互系统、OTA 升级与运维安全体系。

---

*文档生成日期：2026-05-25*
*数据来源：SSH 实机探查 + 厂商配置文件 + robot_desc.xml + maxmal.launch 及子 launch 分析*
