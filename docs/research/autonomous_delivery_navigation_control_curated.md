# 自动配送机器人导航软件与控制系统 —— 对话记录整理

> **源文件**：`[OEM]_docs/MinerU_markdown_202605250927729_583f6576.md`
> **整理时间**：2026-06-30
> **整理说明**：本文档将原研究型长文档按照"问题/目的 → 代码/脚本 → 运行结果"三段式拆分为 9 轮"对话"主题，便于后续按主题检索与复用。

---

## 目录

- [第 1 轮：完整软件架构（ROS 2 节点图与数据流）](#第-1-轮完整软件架构ros-2-节点图与数据流)
- [第 2 轮：感知软件流水线（点云、检测、融合、跟踪、预测）](#第-2-轮感知软件流水线点云检测融合跟踪预测)
- [第 3 轮：定位软件（FAST-LIO2 / NDT / EKF / iSAM2）](#第-3-轮定位软件fast-lio2--ndt--ekf--isam2)
- [第 4 轮：建图软件（离线 / 在线）](#第-4-轮建图软件离线--在线)
- [第 5 轮：规划软件（全局 / 局部 / 行为 / Costmap）](#第-5-轮规划软件全局--局部--行为--costmap)
- [第 6 轮：控制软件（横向 / 纵向 / 运动学 / ros2_control / E-stop）](#第-6-轮控制软件横向--纵向--运动学--ros2_control--e-stop)
- [第 7 轮：远程监控与遥操作（WebRTC / ROS 2 协议 / 延迟补偿 / 车队）](#第-7-轮远程监控与遥操作webrtc--ros-2-协议--延迟补偿--车队)
- [第 8 轮：完整 ROS 2 实现（包结构 / Launch / 关键参数）](#第-8-轮完整-ros-2-实现包结构--launch--关键参数)
- [第 9 轮：测试验证与建议（指标 / Rosbag / 实施路线）](#第-9-轮测试验证与建议指标--rosbag--实施路线)

---

## 第 1 轮：完整软件架构（ROS 2 节点图与数据流）

### 1.1 遇到的问题 / 想达到的目的？
> 想要搭建一套覆盖"传感器 → 感知 → 定位 → 规划 → 控制 → 远程运维"的完整 ROS 2 软件栈；分别需要确定 6 大域的节点划分、Topic/Service/Action 选型，以及各模块的运行频率与 QoS 策略；并要分清楚人行道（差速 ~6 km/h）与道路级（Ackermann 25-45 km/h）两种平台的差异。

### 1.2 针对问题目的的代码 / 脚本

**（1）节点图（按 6 域拆分）**

```txt
# ====== 传感器驱动域（独立进程，SCHED_FIFO）======
/lidar_driver        → sensor_msgs/PointCloud2   /points_raw
/camera_driver_*     → sensor_msgs/Image         /cam_X/image
/imu_driver          → sensor_msgs/Imu           /imu/data
/gnss_driver         → sensor_msgs/NavSatFix     /gps/fix
/wheel_encoder       → nav_msgs/Odometry         /wheel_odom
/radar_driver        → radar_msgs/RadarTracks    /radar_tracks

# ====== 感知域（Composable Container，零拷贝）======
/point_cloud_preprocessor  → /points_nonground
/patchworkpp_ground_seg    → /ground, /nonground
/euclidean_cluster
/pointpillars_detector     → /detections_3d
/yolov8_detector_node      → /detections_2d
/bevfusion_node            → /detections_fused（可选）
/multi_object_tracker      → /tracked_objects  (ByteTrack)
/trajectron_predictor      → /predicted_trajectories
/lane_detector             → /lanes           （道路车辆）
/traffic_light_classifier  → /tl_states

# ====== 定位 / 建图域 ======
/fast_lio2_node            → /Odometry, /cloud_registered
/ndt_localizer            → /ndt_pose
/ekf_local_node           → /odometry/filtered
/ekf_global_node          → /odometry/filtered_map
/navsat_transform_node    → GPS→UTM→map

# ====== 规划 / 决策域（Nav2）======
/bt_navigator             Action: NavigateToPose, NavigateThroughPoses
/planner_server           Service: ComputePathToPose
   ├─ SmacPlanner2D
   ├─ SmacPlannerHybrid
   └─ Custom: LaneletRoutePlanner（道路车辆）
/controller_server        Action: FollowPath
   ├─ MPPI（人行道）
   └─ MPC + Pure Pursuit（道路车辆）
/behavior_server          Action: Spin, BackUp, Wait, AssistedTeleop
/global_costmap           → /global_costmap/costmap
/local_costmap            → /local_costmap/costmap
/smoother_server          Action: SmoothPath
/velocity_smoother        → /cmd_vel_smoothed
/lifecycle_manager_*

# ====== 控制 / 执行域（实时进程，SCHED_FIFO 90）======
/controller_manager (ros2_control)
   ├─ /diff_drive_controller        （人行道）
   ├─ /ackermann_steering_controller（道路车辆）
   └─ /joint_state_broadcaster
/safety_monitor   看门狗 + 紧急停车

# ====== 远程运维域（可异地）======
/foxglove_bridge    Foxglove Studio 监控 / 遥操作
/webrtc_streamer    视频回传 + cmd_vel 下发
/fleet_adapter_node Open-RMF 接入
/rmf_traffic_schedule 全局调度
```

**（2）数据流：原始传感器 → 电机指令**

```txt
LiDAR raw → 去畸变 → 体素+SOR → [Patchwork++] ─┐
                                                 ├→ [PointPillars] → /detections_3d ─┐
Camera raw → 去畸变 → YOLOv8 → /detections_2d ─┘                                    │
                                                                                    ▼
                                                          [BEVFusion / 后融合 Hungarian]
                                                                                    │
                                                                                    ▼
                                                                [ByteTrack MOT] → /tracked_objects
                                                                                    │
                                                                                    ▼
                                                   [Trajectron++ 预测] → /predicted_trajectories

LiDAR + IMU → [FAST-LIO2] → /Odometry (100 Hz, odom→base_link)
GPS  + IMU + Wheel → [navsat_transform] → [EKF global] → /odometry/filtered_map
                                                                  │ (map→odom TF)
                                                                  ▼
                                                       [global costmap (静态+inflation)]
```

**（3）QoS 策略（关键 Topic）**

```yaml
# 传感器（LiDAR/IMU/Camera）
reliability: BEST_EFFORT
history:    KEEP_LAST
depth:      10
durability: VOLATILE

# 控制命令 cmd_vel
reliability: BEST_EFFORT
history:    KEEP_LAST
depth:      1
durability: VOLATILE   # 防抖动期旧命令堆积；延迟到达的旧速度比 0 还危险

# 地图 / 静态代价地图
reliability: RELIABLE
durability: TRANSIENT_LOCAL
```

### 1.3 代码 / 脚本运行后输出 / 过程中结果

**（1）频率分配表（实测目标 / 论文报告值）**

| 模块 | 频率 | 来源 / 备注 |
|---|---|---|
| LiDAR 驱动 | 10 Hz（机械）/ 20 Hz（固态） | 中断驱动 |
| Camera 驱动 | 30 Hz | 与 LiDAR 硬同步（PTP/PPS） |
| IMU 驱动 | 100–400 Hz | LIO 关键 |
| 点云预处理 + 地面分割 | 10–20 Hz | Patchwork++ 在 64 线 LiDAR 上 > 40 Hz（IROS 2022 论文） |
| PointPillars / CenterPoint | 10–20 Hz | Jetson Orin AGX + TensorRT FP16 |
| YOLOv8 | 30 Hz | TensorRT INT8；YOLOv8s INT8 在 Jetson AGX Orin 32GB 上 mean latency 3.2 ms（313 FPS，Seeed Studio 2023 基准） |
| BEVFusion | 10 Hz | 较重，可降至 5 Hz |
| ByteTrack | 10–30 Hz | 与检测同步 |
| 轨迹预测（Trajectron++） | 2–5 Hz | 仅 confirmed 轨迹 |
| FAST-LIO2 | 100 Hz | 平均 9.52 ms/scan（64 线 MulRan，i7-10700K，IEEE T-RO 2022） |
| EKF（robot_localization） | 30–50 Hz | frequency: 50.0 |
| Global Costmap 更新 | 1 Hz | static + inflation 主导 |
| Local Costmap 更新 | 5 Hz | 障碍 + voxel |
| SmacPlanner（replan） | 1 Hz | RateController(hz=1.0) |
| BT Navigator tick | 100 Hz | bt_loop_duration: 10 ms |
| MPPI Controller | 30 Hz | controller_frequency: 30.0 |
| MPC（道路车辆） | 50–100 Hz | OSQP 求解，1–3 ms warm-started（Stellato OSQP 论文 / Jackson ICRA 2021） |
| ros2_control update | 100–200 Hz | 实时进程 |
| 电机电流环 | ≥ 10 kHz | FOC 板内 |
| Watchdog 心跳 | 100 Hz | 独立 MCU |

**（2）进程隔离 / 零拷贝实测收益**

- 每个域单独 ROS 2 进程：避免回调阻塞跨域传播。
- 同域内用 Composable Node + Component Container：实现 **intra-process zero-copy**；LiDAR PointCloud2 单帧 1–4 MB，序列化成本巨大，零拷贝必选。
- Cyclone DDS Iceoryx 共享内存：本机点云传递 < 100 µs。

**（3）架构选型结论**

| 维度 | 人行道机器人（差速 ~6 km/h） | 道路级车辆（Ackermann 25–45 km/h） |
|---|---|---|
| 规划 | SmacPlanner2D + MPPI | Lanelet2 + SmacPlannerHybrid + Frenet/MPC |
| 覆盖度 | Nav2 现成满足 100% | Nav2 现成满足 60–70%，剩 30–40% 需自研 Frenet/Lanelet2 |

---

## 第 2 轮：感知软件流水线（点云、检测、融合、跟踪、预测）

### 2.1 遇到的问题 / 想达到的目的？
> 想搞清楚从 LiDAR 原始点云 → 检测 → 跟踪 → 轨迹预测的完整处理链，包括：(1) LiDAR 运动畸变补偿如何用 IMU 反向传播；(2) Patchwork++ 地面分割六步流程；(3) PointPillars / CenterPoint / YOLOv8 的张量维度；(4) BEVFusion 与后融合的差异；(5) ByteTrack 两阶段关联算法；(6) Trajectron++ 预测如何喂给规划。

### 2.2 针对问题目的的代码 / 脚本

**（1）运动畸变补偿（IMU 反向传播公式，FAST-LIO2 "backward propagation"）**

$$
R(t_i) = R_e \cdot \prod_{\tau=t_e}^{t_i} \exp\big(-[\omega(\tau)-b_\omega]^\wedge \Delta\tau\big)
$$

$$
v(t_i) = v_e - \int_{t_i}^{t_e} R(\tau)(a(\tau)-b_a) - g\,d\tau
$$

$$
p(t_i) = p_e - v_e(t_e-t_i) + \tfrac{1}{2}g(t_e-t_i)^2 - \iint R(\tau)(a-b_a)\,d\tau^2
$$

**（2）Patchwork++ 启动（ROS 2）**

```shell
# 依赖：url-kaist/patchwork-plusplus
ros2 launch patchworkpp patchworkpp.launch.py
```

**（3）PointPillars TensorRT 部署流程**

```shell
# PyTorch → ONNX → TensorRT FP16 Engine
trtexec --onnx=model.onnx \
        --saveEngine=model.fp16.engine \
        --fp16 \
        --workspace=4096
```

**（4）PointPillars 推理 ROS 2 节点（CUDA 零拷贝）**

```cpp
class PointPillarsNode : public rclcpp::Node {
    IExecutionContext* ctx_;
    void cloud_cb(PointCloud2::ConstSharedPtr msg) {
        voxelize(msg, d_voxels_);                          // CUDA kernel
        cudaMemcpyAsync(d_input_, d_voxels_, ..., stream_);
        ctx_->enqueueV3(stream_);                          // TRT 推理
        cudaMemcpyAsync(h_output_, d_boxes_, ..., stream_);
        cudaStreamSynchronize(stream_);
        publish_detections(h_output_);
    }
};
```

**（5）ByteTrack 两阶段关联伪代码**

```text
input:  detections D, tracks T
params: τ_high = 0.6, τ_low = 0.1

1. D_high = {d | score(d) > τ_high}
   D_low  = {d | τ_low < score(d) ≤ τ_high}

2. for t in T: t.predict()

3. cost   = 1 - IoU(D_high, T_active ∪ T_lost)
   matches_1, T_unmatch_1, D_unmatch = Hungarian(cost, thr=0.8)
   for (d,t) in matches_1: t.update(d)

4. cost2  = 1 - IoU(D_low, T_unmatch_1)
   matches_2, T_lost_new, _ = Hungarian(cost2, thr=0.5)
   for (d,t) in matches_2: t.update(d)

5. for d in D_unmatch where score > τ_init: create_track(d)

6. for t in T_lost_new:
       t.lost_frames += 1
       if t.lost_frames > 30: delete(t)
```

**（6）3D 跟踪状态向量（EKF）**

$$
x = [p_x, p_y, p_z, v_x, v_y, v_z, \theta, \dot\theta, w, l, h]^T
$$

**（7）Trajectron++ 喂给规划**

```
/predicted_trajectories: 每 agent K 条带概率 3 s 未来轨迹
   ├─ 作 MPPI 的代价项
   └─ 注入时间切片 local costmap（自定义 STVO Layer）
```

### 2.3 代码 / 脚本运行后输出 / 过程中结果

**（1）PointPillars 张量维度表（KITTI，OpenPCDet 默认）**

| 阶段 | 张量形状 | 说明 |
|---|---|---|
| 输入 | (N, 4) | 原始点 (x,y,z,r) |
| 离散化 | (D=9, P=12000, N=100) | D=(x,y,z,r,xc,yc,zc,xp,yp) |
| Linear+BN+ReLU (1×1) | (C=64, P, N) | |
| Max pool over N | (C=64, P) | |
| Scatter | (64, H, W) | KITTI H=W=432 |
| Backbone Block1 (stride 2) | (64, H/2, W/2) | 4 层 |
| Backbone Block2 (stride 2) | (128, H/4, W/4) | 6 层 |
| Backbone Block3 (stride 2) | (256, H/8, W/8) | 6 层 |
| Deconv & 拼接 | (384, H/2, W/2) | |
| Detection Head (SSD) | (Na×(7+C), H/2, W/2) | 7 = (x,y,z,w,l,h,θ) |

**（2）感知推理延迟实测（Jetson）**

| 模型 | 精度 | 平台 | 延迟 / 吞吐 |
|---|---|---|---|
| YOLOv8s | INT8 | Jetson AGX Orin 32GB | mean 3.2 ms / 313 FPS（Seeed Studio 2023-03-30） |
| YOLOv8 nano | INT8 | Jetson AGX Orin | sub-3 ms（Ultralytics JetPack 6.2 文档） |
| PointPillars（KITTI 范围） | FP16 | Jetson Orin | ~15 ms / 帧（经验值，随 ROI/voxel 而变） |

**（3）BEVFusion 精度（nuScenes 基准）**

| LiDAR 主干 | 单模态 → BEVFusion 增益 | BEVFusion 终值 |
|---|---|---|
| PointPillars | +18.4 mAP | — |
| CenterPoint  | +7.1 mAP  | **69.2 mAP**（超 TransFusion 68.9） |

**（4）融合选型**

- 道路级：BEVFusion（精度优先）。
- 人行道：LiDAR-only PointPillars + YOLOv8 后融合（工程简单 / 模块解耦）。
- ByteTrack 3D 版：ByteTrackV2 在 nuScenes LiDAR 70.1% AMOTA。

---

## 第 3 轮：定位软件（FAST-LIO2 / NDT / EKF / iSAM2）

### 3.1 遇到的问题 / 想达到的目的？
> 想要在 GPS 良好 / 拒止两种条件下都拿到高频（≥50 Hz）、低漂移（<1%/100 m）的全局位姿；需要选择最合适的"高频 LIO + 低频全局校正"方案；同时支持回环和长时建图。

### 3.2 针对问题目的的代码 / 脚本

**（1）FAST-LIO2 状态向量（24 维）**

$$
x = [{}^G R_I,\; {}^G p_I,\; {}^G v_I,\; b_\omega,\; b_a,\; {}^G g,\; {}^I R_L,\; {}^I p_L]
$$

**（2）FAST-LIO2 IEKF on Manifold 更新（核心迭代）**

```text
残差:   r_j = n_j^T ( {}^G T({}^L p_j) - q_j )
雅可比: H   = ∂r / ∂δx
更新:   δx  = -(H^T R^{-1} H + P^{-1})^{-1} H^T R^{-1} r
        x̂ ← x̂ ⊞ δx
        迭代到 ||δx|| < ε 或 4 次

等价 Kalman 增益维度 = 状态维度（24）而非测量（数千），计算量降一级。
```

**（3）NDT 扫描匹配（全局重定位 / 5-10 Hz 校正 LIO）**

```text
1. 地图体素化（1.0-2.0 m），每体素拟合 N(μ_i, Σ_i)
2. 当前扫描 p_k 经 T 变换落入体素 i
3. 目标: L(T) = -Σ_k exp(-½ (p'_k - μ_i)^T Σ_i^{-1} (p'_k - μ_i))
4. Newton 法: ΔT = -H^{-1} g
5. 收敛: ||ΔT_trans|| < 1e-4 且 ||ΔT_rot|| < 1e-4 rad
6. 失败: 似然下降 / Hessian 非正定 / 多次不收敛
```

**（4）robot_localization 双 EKF 配置（15 维）**

```yaml
ekf_filter_node:
  ros__parameters:
    frequency: 50.0
    two_d_mode: true
    publish_tf: true
    map_frame: map
    odom_frame: odom
    base_link_frame: base_link
    world_frame: odom            # local EKF → odom→base_link
    odom0: /wheel_odom
    odom0_config: [false,false,false, false,false,false, true,true,false, false,false,
                   true, false,false,false]
    # 顺序: x,y,z, roll,pitch,yaw, vx,vy,vz, vroll,vpitch,vyaw, ax,ay,az
    imu0: /imu/data
    imu0_config: [false,false,false, false,false,true, false,false,false, true,true,
                  true, true,true,false]
    imu0_differential: false
    imu0_remove_gravitational_acceleration: true
```

**（5）GTSAM iSAM2 因子图（C++ 关键帧更新）**

```cpp
ISAM2Params p;
p.setFactorization("CHOLESKY");
p.relinearizeSkip = 10;
ISAM2 isam(p);

NonlinearFactorGraph graph;
Values initial;

// 每关键帧:
graph.add(ImuFactor(X(i-1), V(i-1), X(i), V(i), B(i-1), preintegrated));
graph.add(GPSFactor(X(i), gps_xyz, gps_noise));

isam.update(graph, initial);
Values result = isam.calculateEstimate();
```

**（6）GPS 拒止降级策略**

```text
- 纯 LiDAR-to-Map: NDT/ICP 对先验 PCD；FAST-LIO 切 localization mode
- VPR: NetVLAD / CosPlace 词典，relocation 候选位姿
- 漂移管理:
    30 s 无 GPS 且 cov > 阈值 → 降速 + 触发回环搜索
    >2 min 无定位            → 请求远程接管
```

### 3.3 代码 / 脚本运行后输出 / 过程中结果

**（1）FAST-LIO2 性能（论文 IEEE T-RO 2022）**

- 平均处理时间：**9.52 ms/scan**（64 线 MulRan 数据集，Intel i7-10700K）。
- 100 Hz LIO 输出（odom → base_link）。
- ikd-Tree 增量 k-d 树：insert/delete/box-query；后台并行重建；FoV 跨越边界时删除最远立方体。

**（2）EKF vs iSAM2 对比**

| 维度 | EKF | iSAM2 |
|---|---|---|
| 计算 | O(n²) / 步 | O(affected) |
| 回环 | 否 | 是 |
| 时间一致性 | 仅最近 | 全局 |
| 适用 | 小机器人 / 人行道 | 道路车辆 / 长时建图 |
| ROS 包 | robot_localization | gtsam + 自研封装 |

**（3）双 EKF 输出 / 选型建议**

- Local EKF（world_frame=odom）：wheel + IMU + LIO → odom→base_link。
- Global EKF（world_frame=map）：local 输出 + GPS（经 navsat_transform）→ map→odom。
- 人行道机器人：robot_localization 双 EKF。
- 道路车辆：iSAM2（如 LIO-SAM）。

---

## 第 4 轮：建图软件（离线 / 在线）

### 4.1 遇到的问题 / 想达到的目的？
> 需要一条"数据采集 → SLAM → 回环 → 全局优化 → 标注 → 格式转换"的离线建图流水线；同时支持在线增量更新（OctoMap 概率更新 + 增量上传 + 版本管理）。

### 4.2 针对问题目的的代码 / 脚本

**（1）离线建图管线（脚本流程）**

```bash
# Step1: 数据采集（rosbag2 + LZ4 压缩）
ros2 bag record -o map_run \
    /points_raw /imu/data /gps/fix /cam/image

# Step2: SLAM（FAST-LIO-SAM 或 LIO-SAM 重放）
# Step3: 回环检测 (Scan Context / SC++ 描述子 + ICP 精配)
# Step4: 全局优化 (GTSAM Levenberg-Marquardt)
# Step5: 标注 (Interactive SLAM / CloudCompare)
# Step6: 格式转换
```

**（2）格式转换（伪代码）**

```cpp
// PCD
pcl::io::savePCDFileBinary("map.pcd", cloud);

// OctoMap (.bt) → 3D 占据查询
// Nav2 占据栅格: map_server 接受 .pgm + .yaml
//   resolution: 0.05 m
// Lanelet2 OSM XML → 车道、停车线、信号灯
```

**（3）OctoMap 概率更新（在线）**

$$
P(n|z_{1:t}) = \left[1 + \frac{1-P(n|z_t)}{P(n|z_t)} \cdot
                        \frac{1-P(n|z_{1:t-1})}{P(n|z_{1:t-1})} \cdot
                        \frac{P(n)}{1-P(n)}\right]^{-1}
$$

**（4）在线地图更新策略**

```text
变化检测: 当前 LIO 配准点云 vs 先验地图体素差异 → 阈值化得"新增 / 消失"
增量上传: 每 N 米切片 + diff，MQTT 上传；后端聚合多车数据
版本管理: 每地图 SHA + semver；客户端启动校验，差异区间下载；保留 N-1 版本过渡
```

### 4.3 代码 / 脚本运行后输出 / 过程中结果

**（1）产物清单**

| 格式 | 用途 |
|---|---|
| PCD（binary） | NDT / FAST-LIO 定位 |
| OctoMap（.bt） | 3D 占据查询 |
| Nav2 占据栅格（.pgm + .yaml） | Nav2 costmap 静态层（resolution 0.05 m） |
| Lanelet2 OSM XML | 车道、停止线、信号灯 |

**（2）选型收益**

- 离线一次性建图：手工加回环 + 清理动态残影 → 高质量先验地图。
- 在线增量：多车众包更新 → 地图"活"起来，但要靠版本管理避免边走边裂。

---

## 第 5 轮：规划软件（全局 / 局部 / 行为 / Costmap）

### 5.1 遇到的问题 / 想达到的目的？
> 既要全局可达（A* / Hybrid A* / Lanelet2），又要局部可执行（DWA / TEB / MPPI / Frenet）；还要把行为决策（FSM / BT）和 Costmap（多层代价地图）整合进 Nav2 行为树。

### 5.2 针对问题目的的代码 / 脚本

**（1）SmacPlannerHybrid YAML（道路车辆 / Ackermann）**

```yaml
planner_server:
  ros__parameters:
    planner_plugins: ["GridBased"]
    GridBased:
      plugin: "nav2_smac_planner::SmacPlannerHybrid"
      tolerance: 0.5
      motion_model_for_search: "REEDS_SHEPP"
      angle_quantization_bins: 72
      minimum_turning_radius: 5.0     # 道路车辆
      reverse_penalty: 2.0
      change_penalty: 0.0
      non_straight_penalty: 1.20
      cost_penalty: 2.0
      analytic_expansion_ratio: 3.5
      smooth_path: true
```

**（2）Lanelet2 Dijkstra 路线（C++）**

```cpp
auto routing_graph = RoutingGraph::build(map, traffic_rules);
auto route         = routing_graph->getRoute(start_lanelet, end_lanelet);
auto shortest_path = route->shortestPath();   // Dijkstra
```

**（3）MPPI Nav2 配置（人行道）**

```yaml
FollowPath:
  plugin: "nav2_mppi_controller::MPPIController"
  time_steps: 56
  model_dt: 0.05
  batch_size: 2000
  vx_std: 0.2; vy_std: 0.2; wz_std: 0.4
  vx_max: 0.5; vx_min: -0.35; wz_max: 1.9
  iteration_count: 1
  temperature: 0.3
  gamma: 0.015
  motion_model: "DiffDrive"
  critics: ["ConstraintCritic", "CostCritic", "GoalCritic", "GoalAngleCritic",
            "PathAlignCritic", "PathFollowCritic", "PathAngleCritic", "PreferForwardCritic"]
```

**（4）MPPI 软最大更新（公式）**

$$
u_k^* = \frac{\sum_j \exp(-S^{(j)}/\lambda)\, u_k^{(j)}}{\sum_j \exp(-S^{(j)}/\lambda)}
$$

**（5）Frenet 五次 / 四次多项式（道路车辆短时规划，Werling ICRA 2010）**

横向五次（jerk 连续）：$d(t) = a_0 + a_1 t + a_2 t^2 + a_3 t^3 + a_4 t^4 + a_5 t^5$，6 BC：$d(0), d'(0), d''(0), d(T), d'(T), d''(T)$

纵向四次（速度保持）：$s(t) = b_0 + b_1 t + b_2 t^2 + b_3 t^3 + b_4 t^4$，BC：$s(0), s'(0), s''(0), s'(T), s''(T)$

代价：

$$
J = k_j\!\int_0^T (d''')^2 dt + k_t T + k_d(d_T-d_{ref})^2 + k_v(\dot s_T - v_{ref})^2 + k_{obs}\,\mathbf{1[collision]}
$$

采样：$d_T \in \{-3,-2,\ldots,3\}$ m，$\dot s_T \in \{0.7,0.85,1.0,1.15\}\,v_{ref}$，$T \in \{2,3,4,5\}$ s

**（6）FSM 状态机**

```text
states: {IDLE, CRUISING, FOLLOWING, YIELDING, STOPPING,
         CROSSWALK_WAIT, CROSSWALK_TRAVERSE, DOCKING, RETURN_TO_BASE,
         TELEOP, EMERGENCY_STOP}

transitions:
  IDLE     --goal_received-->            CRUISING
  CRUISING --leader_detected-->          FOLLOWING      [guard: in_lane && rel_v<0.5]
  CRUISING --crosswalk_ahead<5m-->       CROSSWALK_WAIT
  CROSSWALK_WAIT --no_ped_in_cone-->     CROSSWALK_TRAVERSE
  ANY      --collision_imminent-->       EMERGENCY_STOP
  ANY      --teleop_request-->           TELEOP
  CRUISING --near_dest-->                DOCKING
```

**（7）Behavior Tree XML（Nav2 默认）**

```xml
<root main_tree_to_execute="MainTree">
  <BehaviorTree ID="MainTree">
    <RecoveryNode number_of_retries="6" name="NavigateRecovery">
      <PipelineSequence name="NavigateWithReplanning">
        <RateController hz="1.0">
          <RecoveryNode number_of_retries="1" name="ComputePathToPose">
            <ComputePathToPose goal="{goal}" path="{path}" planner_id="GridBased"/>
            <ReactiveFallback>
              <GoalUpdated/>
              <ClearEntireCostmap service_name="global_costmap/clear_entirely_global"/>
            </ReactiveFallback>
          </RecoveryNode>
        </RateController>
        <RecoveryNode number_of_retries="1" name="FollowPath">
          <FollowPath path="{path}" controller_id="FollowPath"/>
          <ReactiveFallback>
            <GoalUpdated/>
            <ClearEntireCostmap service_name="local_costmap/clear_entirely_local_costmap"/>
          </ReactiveFallback>
        </RecoveryNode>
      </PipelineSequence>
      <ReactiveFallback name="RecoveryFallback">
        <GoalUpdated/>
        <RoundRobin name="RecoveryActions">
          <Sequence><ClearEntireCostmap/><Wait wait_duration="1"/></Sequence>
          <Spin spin_dist="1.57"/>
          <Wait wait_duration="5"/>
          <BackUp backup_dist="0.30" backup_speed="0.05"/>
        </RoundRobin>
      </ReactiveFallback>
    </RecoveryNode>
  </BehaviorTree>
</root>
```

**（8）Inflation 代价曲线**

```text
cost(d) =
   254                         d = 0
   253                         d ≤ r_insc
   ⌊252 · exp(k_cs (d - r_insc))⌋   r_insc < d ≤ r_infl
   0                           d > r_infl
```

其中 `r_insc` = footprint 内切圆半径，`r_infl` = inflation_radius（人行道 0.55 m / 道路 1.5 m），`cost_scaling_factor` = 3.0。

### 5.3 代码 / 脚本运行后输出 / 过程中结果

**（1）DWB / DWA 目标函数与默认权重**

$$
G(v,\omega) = \sigma(\alpha \cdot heading + \beta \cdot dist + \gamma \cdot velocity)
$$

典型权重：$\alpha=0.15,\ \beta=1.0,\ \gamma=0.1$。

**（2）MPPI 性能与 costmap 半径约束**

- Nav2 MPPI 使用 xtensor SIMD/OpenMP，Intel i5（4 代）实测 100+ Hz。
- costmap 半径约束：预测水平 × 最大速度 ≤ costmap 半径。例如 60 步 × 0.05 s × 0.5 m/s = 1.5 m，要求 local costmap ≥ 3 m 宽。

**（3）BT Navigator 性能**

- `bt_loop_duration: 10 ms` → 100 Hz tick。
- 节点返回 SUCCESS / FAILURE / RUNNING；Blackboard key-value 共享上下文。

**（4）Costmap 各层参数**

| 层 | 关键参数 | 行为 |
|---|---|---|
| static_layer | 来自 /map | RELIABLE + TRANSIENT_LOCAL |
| obstacle_layer | obstacle_max_range 2.5 m (local)，raytrace_max_range 3.0 m | 终点 LETHAL_OBSTACLE(254) |
| voxel_layer | z_voxels 16，z_resolution 0.05 m | 3D raytrace，投影到 2D |
| inflation_layer | inflation_radius 0.55 (人行道) / 1.5 (道路)，cost_scaling_factor 3.0 | 指数衰减 |
| semantic_layer | /sidewalk_mask | 非人行道区域高代价 (200) + keepout_filter |

**（5）Costmap 频率**

- Global：update_frequency 1.0 Hz，O(N)。
- Local：update_frequency 5.0 Hz，rolling 3×3 m，毫秒级。

**（6）行为 / 选型结论**

- 斑马线：Lanelet2 polygon → IsCrosswalkAhead → 等 NoPedestrianInCone（扇形 ROI）。
- 行人让行：Trajectron++ 预测 3 s 进入 ego corridor → 减速/停车；TTC<2 s 紧急。
- 避障 vs 借道：障碍长度>阈值 + 邻车道可用 → 借道。
- 配送点泊车：DockAtWaypoint BT + 低速 Pure Pursuit + AprilTag/反光板视觉伺服。
- 返回基地：复用主导航，goal = base_pose。

---

## 第 6 轮：控制软件（横向 / 纵向 / 运动学 / ros2_control / E-stop）

### 6.1 遇到的问题 / 想达到的目的？
> 横向选 Pure Pursuit / Stanley / MPC，纵向选 PID / Feedforward + 速度曲线；差速 vs Ackermann 运动学要分清；最终通过 ros2_control 与下层驱动器（ODrive / VESC / ECU）对接；紧急停车要软硬协同并满足功能安全（ISO 13849 PL-d / IEC 62061 SIL2）。

### 6.2 针对问题目的的代码 / 脚本

**（1）Pure Pursuit（自适应前视，CMU Snider 2009）**

$$
\delta = \arctan\!\left(\frac{2L\sin\alpha}{L_d}\right)
$$

$$
L_d = k_{ld}\,v + L_{d,\min},\quad k_{ld}\approx 0.5\text{s},\ L_{d,\min}\approx 1\text{m},\ L_d \in [3, 25]\text{ m}
$$

**（2）Stanley（DARPA Grand Challenge）**

$$
\delta = \psi + \arctan\!\left(\frac{k\,e}{k_s + v}\right)
$$

$k = 0.5\sim 2.5$；$k_s$ 防止低速奇异。

**（3）MPC QP（OSQP / qpOASES）**

$$
\min_{u_{0:N-1}} \sum_{k=0}^{N-1}\Big(\|x_k - x_k^{ref}\|_Q^2 + \|u_k\|_R^2 + \|u_k - u_{k-1}\|_{R_d}^2\Big) + \|x_N - x_N^{ref}\|_{Q_f}^2
$$

约束：$u_{min}\le u_k\le u_{max},\ |\delta_{k+1}-\delta_k|\le \dot\delta_{max}\Delta t$，$x$ 上下界。
预测水平 $N=20$，$\Delta t = 0.05$ s（= 1 s）。

**（4）PID + Ziegler-Nichols（1942）调参**

$$
u(t) = K_p e + K_i\!\int e\,d\tau + K_d \dot e
$$

增 $K_p$ 至持续振荡，记 $(K_u, T_u)$ → PID：$K_p=0.6K_u,\ K_i=2K_p/T_u,\ K_d=K_p T_u/8$。或用 Relay feedback (Åström-Hägglund) 安全测 $K_u, T_u$。

**（5）Feedforward + Feedback**

$$
u = K_p(v_{ref}-v) + K_i\!\int + m\hat a_{ref} + F_{roll} + F_{grade} + F_{drag}
$$

**（6）差速运动学**

```text
正运动学: v = (vR + vL)/2,        ω = (vR - vL)/d_track
逆运动学: vR = v + ω d_track/2,   vL = v - ω d_track/2
```

**（7）Ackermann 自行车模型**

$$
\dot x = v\cos\psi,\quad \dot y = v\sin\psi,\quad \dot\psi = \frac{v\tan\delta}{L}
$$

$R = L/\tan\delta$；$R_{min} = L/\tan\delta_{max}$。$\dot\delta_{max} \approx 0.5$ rad/s（舵机限制）。

**（8）ros2_control URDF 片段**

```xml
<ros2_control name="DeliveryBot" type="system">
  <hardware>
    <plugin>my_robot/CanBusHardware</plugin>
    <param name="can_interface">can0</param>
  </hardware>
  <joint name="left_wheel_joint">
    <command_interface name="velocity"/>
    <state_interface name="position"/>
    <state_interface name="velocity"/>
  </joint>
</ros2_control>
```

**（9）紧急停车（软 + 硬 + 看门狗）**

```text
软 E-stop:  lifecycle controller_manager → inactive，所有 controller 释放，/cmd_vel 上游清零
硬 E-stop:  独立 MCU（STM32 等）接 24V 急停按钮 + 心跳线，直接切电机电源 + 拉机械制动
碰撞响应:  safety_monitor 检测 LiDAR 点云 footprint 0.3 m 内 → emergency_brake (v=0, 绕过规划)
           1 s 后反向 0.2 m → 重新规划
看门狗:    MCU 100 Hz 心跳；ROS 2 端 100 ms 无更新自动 E-stop
合规:      急停线必须硬连线 + 独立电源，ISO 13849 PL-d 或 IEC 62061 SIL2
```

### 6.3 代码 / 脚本运行后输出 / 过程中结果

**（1）横向控制选型**

| 速度 / 平台 | 推荐 |
|---|---|
| < 1 m/s 差速 | DWB / MPPI |
| < 5 m/s Ackermann | Pure Pursuit + 自适应 lookahead |
| 5–15 m/s | Stanley |
| > 10 m/s | MPC + OSQP |

**（2）Stanley 跟踪性能**

- DARPA Grand Challenge RMS 横向误差 < 0.1 m。
- Junior Passat（Stanford）Urban Challenge 跑到 71 mph。

**（3）MPC 求解器性能**

- OSQP（Stellato et al., Math. Prog. Computation 2020；Jackson et al. ICRA 2021）：leg MPC QP sub-millisecond；汽车级（horizon ~20，state ~6）1–3 ms warm-started。
- Apollo / Autoware 默认 OSQP。

**（4）PID 经验**

- 经验法：每米 1–3% 横向偏差、每周转 1–5° 偏航；100 m 直走可达 1–3 m 误差 → 必须 IMU/LIO 校正。

**（5）驱动器对比**

| 驱动器 | 电压 / 电流 | 接口 | 适用 |
|---|---|---|---|
| ODrive | 24–60 V，40–120 A | USB / CAN / UART | 通用 |
| VESC | 开源 FOC | — | 小型化 |
| Bosch / Continental Tier-1 ECU | ISO 26262 ASIL-D | — | 道路车辆必需 |

**（6）电流 / 速度 / 位置环频率**

- FOC 电流环 10–20 kHz；速度环 1–2 kHz；位置环 200 Hz–1 kHz（驱动器内）；主控只下外层目标。

**（7）CAN 总线**

- 1 Mbps；CANopen DSP402 或厂商自定义（ODrive / VESC）。

---

## 第 7 轮：远程监控与遥操作（WebRTC / ROS 2 协议 / 延迟补偿 / 车队）

### 7.1 遇到的问题 / 想达到的目的？
> 远程接管必须 glass-to-glass < 200–250 ms（行业基准），否则无法接管。要解决：H.265 硬编解、多链路绑定（LTE + 5G + WiFi）、TURN 中继 / STUN 打洞、降级时的预测显示（PD）/ AR 叠加 / Shared autonomy；以及在 ROS 2 端用 twist_mux 做"自主 vs 遥操"切换，最终把多车统一进 Open-RMF 调度。

### 7.2 针对问题目的的代码 / 脚本

**（1）WebRTC 视频架构**

```text
车载 GPU H.265 硬编码（NVENC / Jetson NVENC）
  → SRTP / WebRTC PeerConnection
  → ICE: STUN 打洞；失败回落 TURN
  → 多链路绑定（LTE + 5G + WiFi）
  → 边缘 MEC / 云中继 (SFU)
  → 操作员端 H.265 硬解 + AR 叠加
```

**（2）cmd_vel QoS（5G 实战）**

```yaml
reliability: BEST_EFFORT
history:    KEEP_LAST
depth:      1
durability: VOLATILE
```

> 理由：防止抖动期命令积压；延迟到达的旧速度比 0 还危险。
> 警示：Fast DDS / Cyclone / Connext 在 BEST_EFFORT 订阅者侧仍可能限速，部署必须 iperf + ROS 2 联调。

**（3）自主 / 遥操切换（twist_mux）**

```yaml
nominal:  BT 主导，/cmd_vel 来自 controller_server
takeover: teleop 进入 lifecycle "active"；controller_server 转 "inactive"
          twist_mux 切换 cmd_vel 源，优先级 [teleop > safety_brake > nav2]
exit:     teleop 释放，nav2 BT 从当前位姿 replan
```

> twist_mux（Bence Magyar）事实标准，YAML 定义 topic 优先级。

**（4）ROS 2 遥操作工具链**

- `teleop_twist_keyboard`：官方包，/cmd_vel Twist，repeat_rate + key_timeout 防失控。
- `joy_node` → `teleop_twist_joy`：手柄。
- `rosbridge_suite`：Tornado WebSocket + JSON（uint8[] base64，带宽节省 60–65%）+ rosapi 元信息。
- Foxglove Bridge：C++ ROS 2 节点，ws://host:8765，支持 .msg/.idl schema、参数、图 introspection；Foxglove 官方推荐优于 rosbridge；Teleop 用 Publish panel 发 Twist。

**（5）延迟补偿策略**

```text
预测显示 (PD):   车端高频低延迟信号（GPS+IMU）前推几百毫秒，合成"未来一帧"覆盖延迟视频
AR 叠加:        叠加轨迹、自由空间锥、速度/航向
Shared autonomy: 远端只下"高层意图"（车道、速度档），低层闭环本地（Vay 核心理念）
```

### 7.3 代码 / 脚本运行后输出 / 过程中结果

**（1）glass-to-glass 延迟公开基准**

| 方案 | 延迟 | 备注 |
|---|---|---|
| DriveU.auto 100 系列 | 250 ms | H.265 + 多调制解调器 bonding，glass-to-glass |
| DriveU 行业基准 | < 200–250 ms 可遥操，超过则不可能 | 行业经验值 |
| Voysys（Serve Robotics 子） | 50 ms | 异构 4G/LTE/5G，厂商自述，需独立验证 |
| Halo.Car（Las Vegas） | T-Mobile 5G 主链 + AT&T + Verizon 备份 | 平均 325 Mbps，峰值 1 Gbps |
| phntm Bridge（开源 ROS 2 WebRTC） | LAN RTT 5–10 ms / TURN 20–50 ms | H.264 |
| 学术 5G 实测（Univ. Luxembourg, arXiv 2503.14186） | G2G 平均 202 ms，RTT 47 ms | G2G 编解码是瓶颈 |
| arXiv 2507.20438 | H.265 + RTSP，仅 0.487% 帧 > 100 ms 总延迟 | |
| Meituan 顺义 | 6 个 4G 调制解调器绑定 | 2020-02 起 11000+ 单 |
| Vay Technology | MWC 2023 Barcelona→Berlin teledrive | L4S ECN + NVIDIA DRIVE AGX |
| Einride Pod | Ericsson + Telia 5G | 单操作员→多 Pod |

**（2）PD 实测（NTNU 受试研究 N=57）**

- 简单 PD 在加延迟下人机绩效提升 ~20%。
- U.S. Army TARDEC（Brudnak）前馈车辆模型驱动 PD，高延迟下显著改善。

**（3）Codec 警示**

- WebRTC 主线支持 VP8/VP9/H.264 通用。
- H.265 在 WebRTC 需 Chrome 136+ 且硬解协商。
- 生产环境（DriveU / Voysys / phntm）通常绕开标准 WebRTC libs。

**（4）车队管理 Open-RMF**

- ROS 2 基础，提供 Fleet Adapter（每厂商一份）、全局 Traffic Schedule、任务分配、资源（电梯、门）调度。
- free_fleet 用 Zenoh 做传输，支持 topic 级限速。
- Tartu 大学医院已部署异构机器人血样运输（PMC9445435）。
- 商业 fallback 接管层：DriveU.auto / Ottopia / Fernride / Roboauto（Waymo / Cruise / Aptiv / Zoox / Denso 使用）。

---

## 第 8 轮：完整 ROS 2 实现（包结构 / Launch / 关键参数）

### 8.1 遇到的问题 / 想达到的目的？
> 想要一个"克隆即可跑"的 ROS 2 工作空间结构（包划分、依赖顺序）、一份主 launch 入口（composable container + zero-copy），以及 Nav2 / robot_localization / SmacPlannerHybrid 三大关键 YAML 配置文件。

### 8.2 针对问题目的的代码 / 脚本

**（1）包结构（工作空间）**

```text
delivery_robot_ws/src/
├── delivery_bringup/        # launch、URDF/Xacro、参数总入口
│    ├── launch/{bringup,perception,localization,navigation,teleop}.launch.py
│    ├── config/*.yaml
├── delivery_msgs/           # 自定义消息/服务/动作
├── delivery_drivers/
│    ├── lidar_driver/        (厂商 SDK 封装)
│    ├── camera_driver/
│    ├── imu_driver/
│    ├── gnss_driver/
│    └── can_hardware_interface/  (ros2_control plugin)
├── delivery_perception/
│    ├── point_cloud_preprocessor/
│    ├── patchworkpp_ros/         (url-kaist/patchwork-plusplus)
│    ├── pointpillars_trt/
│    ├── yolov8_trt/
│    ├── bevfusion_trt/           (可选)
│    ├── multi_object_tracker/    (ByteTrack)
│    ├── trajectron_predictor/
│    └── lane_detection/
├── delivery_localization/
│    ├── fast_lio2/               (hku-mars/FAST_LIO)
│    ├── ndt_localizer/
│    ├── gtsam_isam2_wrapper/
│    └── ekf_config/              (robot_localization 参数)
├── delivery_planning/
│    ├── nav2_params/
│    ├── behavior_tree_xml/
│    ├── lanelet2_route_planner/  (道路车辆)
│    ├── frenet_planner/          (道路车辆)
│    └── custom_bt_nodes/         (自定义行为)
├── delivery_control/
│    ├── ros2_control_config/
│    ├── mpc_lateral_controller/  (Ackermann 高速)
│    ├── velocity_smoother/
│    └── safety_monitor/
├── delivery_teleop/
│    ├── webrtc_streamer/
│    ├── twist_mux_config/
│    └── predictive_display/
└── delivery_fleet/
     ├── rmf_fleet_adapter/
     └── delivery_dashboard/      (Web UI)
```

> **依赖顺序**：msgs → drivers → localization → perception → planning → control → bringup → teleop/fleet

**（2）主 Launch（带 Composable Node Container）**

```python
def generate_launch_description():
    use_sim_time = LaunchConfiguration('use_sim_time')
    ld = LaunchDescription()
    ld.add_action(GroupAction([
        SetRemap('cmd_vel', 'cmd_vel_nav'),
        IncludeLaunchDescription(... drivers.launch.py ...),
        IncludeLaunchDescription(... localization.launch.py ...),
        IncludeLaunchDescription(... perception.launch.py ...),
        ComposableNodeContainer(  # zero-copy 容器
            name='perception_container',
            package='rclcpp_components',
            executable='component_container_mt',
            composable_node_descriptions=[...]
        ),
        IncludeLaunchDescription(... navigation.launch.py ...),
        IncludeLaunchDescription(... teleop.launch.py ...),
    ]))
    return ld
```

**（3）Nav2 params.yaml（差速人行道精简版）**

```yaml
bt_navigator:
  ros__parameters:
    bt_loop_duration: 10
    default_nav_to_pose_bt_xml: ".../delivery_bt.xml"

controller_server:
  ros__parameters:
    controller_frequency: 30.0
    FollowPath:
      plugin: "nav2_mppi_controller::MPPIController"
      time_steps: 56
      model_dt: 0.05
      batch_size: 2000
      vx_max: 1.5; vx_min: -0.5; wz_max: 1.5
      vx_std: 0.2; wz_std: 0.4
      temperature: 0.3; gamma: 0.015
      motion_model: "DiffDrive"
      critics: ["ConstraintCritic", "CostCritic", "GoalCritic", "GoalAngleCritic",
                "PathAlignCritic", "PathFollowCritic", "PathAngleCritic", "PreferForwardCritic"]
      CostCritic:        { cost_weight: 3.81, critical_cost: 300.0, collision_cost: 1.4 }
      GoalCritic:        { cost_weight: 5.0, threshold_to_consider: 1.4 }
      PathFollowCritic:  { cost_weight: 5.0, offset_from_furthest: 5 }
      PathAlignCritic:   { cost_weight: 14.0 }

planner_server:
  ros__parameters:
    planner_plugins: ["GridBased"]
    GridBased:
      plugin: "nav2_smac_planner::SmacPlanner2D"
      tolerance: 0.5
      use_final_approach_orientation: false

global_costmap:
  global_costmap:
    ros__parameters:
      resolution: 0.05
      robot_radius: 0.30
      plugins: ["static_layer", "obstacle_layer", "inflation_layer"]
      inflation_layer:
        plugin: "nav2_costmap_2d::InflationLayer"
        inflation_radius: 0.55
        cost_scaling_factor: 3.0

local_costmap:
  local_costmap:
    ros__parameters:
      update_frequency: 5.0
      publish_frequency: 2.0
      rolling_window: true
      width: 3; height: 3; resolution: 0.05
      plugins: ["voxel_layer", "inflation_layer"]
      voxel_layer:
        plugin: "nav2_costmap_2d::VoxelLayer"
        z_voxels: 16; z_resolution: 0.05
        observation_sources: lidar
        lidar: { topic: /points_nonground, data_type: PointCloud2, max_obstacle_height: 2.0 }
```

**（4）robot_localization 双 EKF**

```yaml
ekf_local_node:
  ros__parameters:
    frequency: 50.0; two_d_mode: true; world_frame: odom
    odom0: /wheel_odom
    odom0_config: [F,F,F, F,F,F, T,T,F, F,F,T, F,F,F]
    imu0: /imu/data
    imu0_config: [F,F,F, F,F,T, F,F,F, T,T,T, T,T,F]
ekf_global_node:
  ros__parameters:
    frequency: 30.0; two_d_mode: true; world_frame: map
    odom0: /odometry/filtered    # 来自 local
    odom1: /odometry/gps         # 来自 navsat_transform
navsat_transform_node:
  ros__parameters:
    magnetic_declination_radians: 0.07
    yaw_offset: 0.0
    zero_altitude: true
```

**（5）SmacPlannerHybrid（道路车辆）**

```yaml
GridBased:
  plugin: "nav2_smac_planner::SmacPlannerHybrid"
  motion_model_for_search: "REEDS_SHEPP"
  angle_quantization_bins: 72
  minimum_turning_radius: 5.0
  reverse_penalty: 2.0
  cost_penalty: 2.0
  analytic_expansion_ratio: 3.5
  smooth_path: true
```

### 8.3 代码 / 脚本运行后输出 / 过程中结果

**（1）零拷贝效果**

- ComponentContainer（同进程） + Iceoryx 共享内存：单帧点云传递 < 100 µs；避免 LiDAR PointCloud2（1–4 MB / 帧）序列化开销。

**（2）配置清单与默认值速查**

| 模块 | 关键默认值 |
|---|---|
| BT Navigator | bt_loop_duration=10 ms, 100 Hz |
| MPPI | time_steps=56, model_dt=0.05, batch=2000, T=0.3, γ=0.015, DiffDrive |
| SmacPlanner2D | tolerance=0.5 |
| Global costmap | res 0.05 m, robot_radius 0.30 m, inflation 0.55 m, k_cs 3.0 |
| Local costmap | 3×3 m rolling, voxel z=16 / 0.05 m |
| EKF local | 50 Hz, 2D, world_frame=odom |
| EKF global | 30 Hz, 2D, world_frame=map |
| SmacPlannerHybrid | 72 bins, R=5 m, REEDS_SHEPP, analytic_ratio=3.5 |

---

## 第 9 轮：测试验证与建议（指标 / Rosbag / 实施路线）

### 9.1 遇到的问题 / 想达到的目的？
> 需要一套可量化、可回归的测试体系：单元（gtest / pytest）+ 集成（launch_testing / nav2_system_tests）+ Rosbag 回放（evo APE / RPE），并定义"上路门槛"指标（定位 ATE、检测召回、接管延迟、cross-track RMS）。同时给出分阶段（MVP / 量产 / 道路车辆）实施路线与"不要做"清单。

### 9.2 针对问题目的的代码 / 脚本

**（1）单元 / 集成测试**

```text
# C++: gtest；ROS 2 节点用 rclcpp::Node mock + spin_some
# Python: pytest + rclpy.executors.SingleThreadedExecutor fixture
# 算法层（无 ROS 依赖）单独 lib + gtest，覆盖率 ≥ 80%

# launch_testing: Python 描述 launch，断言节点上线、topic 出现、TF 树健康
# nav2_system_tests: Nav2 自带，gazebo + smacplanner + DWB 端到端
```

**（2）Rosbag 回放 + evo 评估**

```bash
# 录包
ros2 bag record -o run1 /points_raw /imu/data /gps/fix /cam/image

# 回放（带 /clock）
ros2 bag play run1 --clock

# 检视定位
ros2 topic echo /odometry/filtered --field pose.pose

# evo 评估
evo_ape bag run1 /gt_pose /odometry/filtered
```

**（3）性能剖析命令**

```bash
# 延迟剖析
ros2 topic hz /topic
ros2 topic delay /topic
# tracetools LTTng trace

# GPU / CPU
tegrastats        # Jetson
nvidia-smi

# DDS
ros2 doctor
ros2 topic info -v /topic     # QoS 匹配

# 回归基准库: 每 commit 跑 N 段 rosbag（直道、路口、人群、雨天），自动 evo 报告
```

**（4）实施路线（推荐）**

```text
# MVP（2 个月内，人行道机器人）
- 硬件: Jetson Orin Nano + 16-32 线 LiDAR + ZED2/RealSense + IMU + RTK GPS
- 栈:   Ubuntu 22.04 + ROS 2 Humble + Nav2 + FAST-LIO2 + robot_localization
        + Patchwork++ + YOLOv8 + ByteTrack + SmacPlanner2D + MPPI
        + diff_drive_controller
- 目标: 先在园区跑通端到端

# 量产前（6 个月）
- 加入 PointPillars（3D 检测）、Trajectron++（预测）
- Foxglove Bridge 监控、Open-RMF 车队、WebRTC 接管
- 建立至少 100 km rosbag 回归库

# 道路车辆（12 个月）
- 硬件: Orin AGX 64 GB + 多相机 + 128 线 LiDAR + 4D 雷达
- 栈:   SmacPlannerHybrid + Frenet planner + OSQP-MPC + Lanelet2 高精地图
        + BEVFusion + GTSAM iSAM2 + ackermann_steering_controller
- 流程: 功能安全 ISO 26262
```

**（5）"不要做"清单**

```text
- 不要把 perception / planning / control 跑在同一进程
- 不要把 cmd_vel 设 Reliable QoS
- 不要跳过单元测试期望"在车上调"
- 不要把 LIO 输出直接当 map→base_link，必须经 EKF 平滑
- 不要用未 IoU3D 加固的 ByteTrack 跑 3D
```

### 9.3 代码 / 脚本运行后输出 / 过程中结果

**（1）关键指标阈值**

| 指标 | 测量 | 阈值（参考） |
|---|---|---|
| 定位绝对位置误差 (ATE) | evo_ape vs RTK | < 0.1 m（人行道）/ < 0.3 m（道路） |
| 定位相对位姿误差 (RPE) | evo_rpe | < 1% drift / 100 m |
| 规划延迟 | ComputePathToPose 计时 | < 200 ms |
| 控制跟踪误差 | cross-track RMS | < 0.1 m（Stanley 基准） |
| 检测召回 | 人工标注 IoU>0.5 | ≥ 0.95（行人 30 m 内） |
| 检测精度 | 同上 | ≥ 0.90 |
| 端到端遥操延迟 | 操作员握把动作→执行+视频回显 | < 200 ms（DriveU 行业基准 250 ms） |
| BT tick 抖动 | BT loop duration | std < 5 ms |
| MPPI 频率 | controller_frequency 实测 | ≥ 25 Hz |

**（2）门槛触发动作（硬卡）**

| 触发 | 动作 |
|---|---|
| 定位 ATE > 0.5 m/km | 不允许上路 |
| 行人 30 m 内召回 < 0.93 | 必须重训检测 |
| 端到端接管延迟 > 250 ms | 禁用 disengagement 接管模式 |
| cross-track RMS > 0.15 m | 重整 MPC 权重或回切 Stanley |

**（3）Caveats（注意事项汇总）**

- Nav2 参数名跨版本（Humble → Jazzy → Kilted）有小变化，本文以 Humble/Iron 为基；升级前对照 docs.nav2.org。
- PointPillars 张量维度取自 OpenPCDet 默认；实际尺寸取决于 ROI 与 voxel 大小，KITTI 与 nuScenes 默认不同。
- FAST-LIO2 状态维度：论文 24 维（含 LiDAR 外参）；若不估外参可降至 18 维；开源包 FAST_LIO 默认估外参。9.52 ms/scan 数据来自 IEEE T-RO 2022 MulRan 数据集 / i7-10700K。
- BEVFusion 工程化：mit-han-lab/bevfusion 在 Jetson Orin 上 FP16 优化后帧率有限；算力受限可降级回 LiDAR-only + 后融合。
- DDS 选型：Cyclone DDS 默认稳定；Fast-DDS 在大消息时偶有抖动；车队 > 10 车考虑 Zenoh-router。
- 遥操作延迟数据警示：Voysys 50 ms / Halo.Car 等多为厂商自述；学术独立测量给出更保守的 ~200 ms 量级（arXiv 2503.14186 / 2507.20438）；**不要在没有独立实测的情况下复用 50 ms 类宣称**。
- 法规：北京顺义 / 深圳坪山等有自动配送车试点法规，跨省差异大；欧盟 GDPR 对相机回传画面有合规要求；California PUC 对 robotaxi 监管严格。
- EKF vs Factor Graph 边界：实际选型需评估硬件算力；Jetson Nano 跑 iSAM2 + 大型回环图可能掉帧。
- OSQP 时间数据：1–3 ms warm-started 来自 Stellato OSQP 论文 / Jackson ICRA 2021；实际跨硬件、跨问题尺寸有差异。
- YOLOv8 INT8 数据（3.2 ms YOLOv8s，Jetson AGX Orin 32GB）来自 Seeed Studio 2023-03-30 基准；nano 变体可达 sub-3 ms（Ultralytics JetPack 6.2）。Jetson 型号、JetPack 版本、INT8 校准数据集均影响实测。
- 本指南不替代功能安全工作：ISO 26262 ASIL-D 道路车辆需要 STPA/FMEA、冗余架构、形式化验证，本文仅覆盖功能软件层。

---

## 附录 A：原文档关键算法 / 文献索引

| 序号 | 主题 | 文献 / 实现 | 关键数据 |
|---|---|---|---|
| 1 | 自动驾驶参考线（Frenet） | Werling, Ziegler, Kammel, Thrun. "Optimal Trajectory Generation for Dynamic Street Scenarios in a Frenet Frame". ICRA 2010, Anchorage, AK, pp. 987-993. DOI 10.1109/ROBOT.2010.5509799 | 5 次横向 + 4 次纵向多项式 |
| 2 | 地面分割 | Lee, Lim, Myung. Patchwork++. IROS 2022 | 64 线 LiDAR > 40 Hz |
| 3 | LIO | Xu, Cai, He, Lin, Zhang. FAST-LIO2. IEEE T-RO 2022 | 9.52 ms/scan，64 线 MulRan，i7-10700K |
| 4 | 3D 融合 | Liu et al. BEVFusion. NeurIPS 2022 | nuScenes 69.2 mAP（CenterPoint 主干） |
| 5 | 跟踪 | Zhang et al. ByteTrack. ECCV 2022 | τ_high=0.6, τ_low=0.1，IoU 两阶段 |
| 6 | 跟踪 3D | ByteTrackV2 | nuScenes LiDAR 70.1% AMOTA |
| 7 | 预测 | Salzmann et al. Trajectron++. ECCV 2020 | CVAE，25 维离散潜变量 |
| 8 | 横向控制（Stanley） | Hoffmann, Tomlin, Montemerlo, Thrun. ACC 2007, New York, pp. 2296-2301 | DARPA RMS < 0.1 m，Junior 71 mph |
| 9 | QP 求解 | Stellato et al. OSQP. Math. Prog. Computation 2020；Jackson et al. ICRA 2021 | sub-ms（腿 MPC QP）；汽车级 1–3 ms warm-start |
| 10 | IMU 预积分 | Forster, Carlone, Dellaert, Scaramuzza. "On-Manifold Preintegration for Real-Time Visual-Inertial Odometry". IEEE T-RO 33(1) 2017. DOI 10.1109/TRO.2016.2597321 | arXiv:1512.02363 |
| 11 | 5G 遥操 | Univ. Luxembourg, arXiv 2503.14186 | 商用 5G G2G 平均 202 ms，RTT 47 ms |
| 12 | H.265 + RTSP 遥操 | arXiv 2507.20438 | 仅 0.487% 帧 > 100 ms 总延迟 |

## 附录 B：缩略词

- ATE / RPE：Absolute / Relative Pose Error
- BEV：Bird's-Eye View
- BT：Behavior Tree
- CZM / R-GPF / R-VPF / A-GLE / TGR：Patchwork++ 子模块
- DDS：Data Distribution Service
- EKF / iSAM2：Extended Kalman Filter / incremental Smoothing And Mapping
- FOC：Field Oriented Control
- LIO / LIO-SAM / FAST-LIO2：LiDAR-Inertial Odometry
- NDT：Normal Distributions Transform
- PCD / PGM：Point Cloud Data / Portable Gray Map
- PCL / OpenPCDet：Point Cloud Library / Open Pillar Detection
- QP：Quadratic Programming
- QoS：Quality of Service
- ROS 2 Humble / Iron / Jazzy / Kilted：发行版代号
- RPE / APE：Relative / Absolute Pose Error
- SFU：Selective Forwarding Unit（WebRTC）
- TEB：Timed Elastic Band
- TURN / STUN：Traversal Using Relays / Session Traversal Utilities for NAT
- VPR：Visual Place Recognition
- WSS：WebSocket Secure

---

> **整理者备注**：本整理文档严格保留原研究文档的"问题—方案—结果"语义，仅做了结构化拆分与命名空间归一；所有引文与数值均来自原文件，未做改写或推断。
