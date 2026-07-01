# 自动配送机器人导航软件与控制系统完整实现指南

# TL;DR

- 架构选型:以 ROS 2 Humble/Jazzy + Nav2 为骨架,感知 10-20 Hz、定位 50-100 Hz、规划 1-5 Hz、控制 30-100 Hz,分进程隔离 + DDS 零拷贝 IPC;人行道机器人(差速,~6 km/h)使用 SmacPlanner2D + MPPI;道路级车辆(Ackermann,25-45 km/h)使用 Lanelet2 + SmacPlannerHybrid + Frenet/MPC。 

- 核心算法栈:LiDAR 用 Patchwork++ 地面分割 + PointPillars/CenterPoint 3D 检测、FAST-LIO2 LIO 定位(Xu et al., IEEE T-RO 2022,平均处理时间 9.52 ms/scan,Intel i7-10700K,MulRan 数据集)、ByteTrack 多目标跟踪、Trajectron++(Salzmann et al., ECCV 2020)轨迹预测;融合用 BEVFusion(Liu et al., NeurIPS 2022,camera-LiDAR LSS)+ EKF/iSAM2 因子图;控制差速用 PID + diff_drive_controller,Ackermann 用 Stanley/MPC + ackermann_steering_controller。 

- 远程接管:WebRTC + H.265 + 多链路绑定;DriveU.auto 100 系列声明 250 ms glass-to-glass,行业基准"低于 200-250 ms 可接管,超过则不可能";Open-RMF 做车队调度,Foxglove Bridge 做监控 UI;cmd_vel QoS 选 BEST_EFFORT + KEEP_LAST(depth=1) + VOLATILE。 

# Key Findings

1. Nav2 是事实标准的中间件:SmacPlanner(2D/Hybrid/Lattice)、MPPI 控制器、costmap_2d 分层架构、BT Navigator 行为树足以覆盖人行道机器人 100% 需求,以及道路车辆 60-70% 需求(剩余 30-40% 需自研 Frenet/Lanelet2 路径规划)。 

2. FAST-LIO2 + robot_localization EKF 双层定位是当前性价比最高的方案:FAST-LIO2 输出 100 Hz LIO,robot_localization 15 维 EKF 融合 GPS 输出全局位姿;GPS 拒止区切换到纯 LiDAR-to-Map(NDT/ICP)。 

3. 感知优先 BEV 化:BEVFusion(LSS lift-splat-shoot + PointPillars/VoxelNet 双流 → 共享 BEV → 多任务头),在 nuScenes 上以 PointPillars 为主干时相比单 PointPillars 提升 18.4 mAP;以 CenterPoint 为主干时提升 7.1 mAP,达到 69.2 mAP(超过 TransFusion 68.9 mAP)。人行道机器人可只用 PointPillars + YOLOv8 后融合。 

4. Frenet 帧 + 五次/四次多项式 是道路级车辆短时规划的工业标准,源自 Werling, Ziegler, Kammel, Thrun, "Optimal Trajectory Generation for Dynamic Street Scenarios in a Frenet Frame", ICRA 2010, Anchorage, AK, pp. 987-993, DOI 10.1109/ROBOT.2010.5509799。 (IEEE Xplore) 

5. 延迟控制是远程接管系统的生死线:DriveU.auto 公开数据表明 250 ms 以上 glass-to-glass 实质无法接管;必须用 H.265 + 多链路 bonding + 预测显示。学术独立实测(Univ. Luxembourg, arXiv 2503.14186) 显示商用 5G G2G 平均 202 ms,网络 RTT 47 ms。 DriveU arxiv 

# Details

# 1. 完整软件架构(顶层)

# 1.1 ROS 2 节点图

整体分 6 个域,按进程隔离运行,所有 inter-domain 通信走 DDS(默认 Cyclone DDS 或 Fast-DDS): 


传感器驱动域(独立进程,SCHED_FIFO)


```txt
| /lidar_driver → sensor_msgs/PointCloud2 /points_raw |
| /camera_driver_* → sensor_msgs/Image /cam_X/image |
| /imu_driver → sensor_msgs/Imu /imu/data |
| /gnss_driver → sensor_msgs/NavSatFix /gps/fix |
| /wheel_encoder → nav_msgs/Odometry /wheel_odom |
| /radar_driver → radar_msgs/RadarTracks /radar_tracks | 
```


感知域(Composable Container, 零拷贝)


```c
/point_cloud_preprocessor (运动畸变补偿 + 体素降采样) |
/patchworkpp_ground_seg /ground, /nonground
/euclidean_cluster
/pointpillars_detector /detections_3d
/yolov8_detector_node /detections_2d
/bevfusion_node /detections_fused (可选)
/multi_object_tracker /tracked_objects (ByteTrack)
/trajectron_predictor /predicted_trajectories
/lane_detector /lanes (道路车辆)
/traffic_light_classifier /tl_states 
```


定位 / 建图域


```txt
| /fast_lio2_node    /Odometry /cloud_registered |
| /ndt_localizer (online)    /ndt_pose    |
| /ekf_local_node    /odometry/filtered (odom>base) |
| /ekf_global_node    /odometry/filtered_map (map>odom) |
| /navsat_transform_node    GPS>UTM>map    | 
```


规划 / 决策域(Nav2)


```txt
| /bt_navigator Action: NavigateToPose, NavigateThroughPoses|
| /planner_server Service: ComputePathToPose |
| | — SmacPlanner2D / SmacPlannerHybrid |
| | — Custom: LaneletRoutePlanner（道路车辆） |
| /controller_server Action: FollowPath |
| | — MPPI（人行道） |
| | — MPC + Pure Pursuit（道路车辆） |
| /behavior_server Action: Spin, BackUp, Wait, AssistedTeleop|
| /global_costmap /global_costmap/costmap |
| /local_costmap /local_costmap/costmap |
| /smoother_server Action: SmoothPath |
| /velocity_smother /cmd_vel_smoothed |
| /lifecycle_manager_* 
```

```txt
控制 / 执行域(实时进程,SCHED_FIFO 90)
/controller_manager (ros2_control)
| — /diff_drive_controller (人行道)
| — /ackermann_steering_controller (道路车辆)
| — /joint_state_broadcaster
/safety_monitor 看门狗 + 紧急停车

远程运维域(可与机器人异地分布)
/foxglove_bridge Foxglove Studio 监控 / 遥操作
/webrtc_streamer 视频回传 + cmd_vel 下发
/fleet_adapter_node Open-RMF 接入
/rmf_traffic_schedule 全局调度 
```


1.2 数据流(原始传感器→电机指令)


```txt
LiDAR raw → 去畸变 → 体素+SOR → [Patchwork++] —
|→ [PointPillars] →
/detections_3d —
Camera raw → 去畸变 → YOLOv8 → /detections_2d —
|
▼
[BEVFusion / 后融合 Hungarian]
|
▼
[ByteTrack MOT] →
/tracked_objects
|
▼
[Trajectron++ 预测] →
/predicted_trajectories
LiDAR + IMU → [FAST-LIO2] → /Odometry (100 Hz, odom→base_link)
GPS + IMU + Wheel → [navsat_transform] → [EKF global] →
/odometry/filtered_map
| (map→odom TF)
[global costmap (静态+inflation)] 
```

![](images/c02a1d086f76681a49b32f9f0f3e119b99d3d9f3adc91e92ec24eb931252aceb.jpg)



1.3 频率分配表


<table><tr><td>模块</td><td>频率</td><td>备注</td></tr><tr><td>LiDAR 驱动</td><td>10 Hz (机械)/20Hz(固态)</td><td>中断驱动</td></tr><tr><td>Camera 驱动</td><td>30 Hz</td><td>与 LiDAR 硬同步 (PTP/PPS)</td></tr><tr><td>IMU 驱动</td><td>100-400 Hz</td><td>LIO 关键</td></tr><tr><td>点云预处理 + 地面分割</td><td>10-20 Hz</td><td>Patchwork++ 在 64 线 LiDAR 上 &gt;40 Hz(论文) IEEE Xplore</td></tr><tr><td>PointPillars /CenterPoint</td><td>10-20 Hz</td><td>Jetson Orin AGX TensorRT FP16</td></tr><tr><td>YOLOv8</td><td>30 Hz</td><td>TensorRT INT8。YOLOv8s INT8 在 Jetson AGX Orin 32GB 上 mean latency 3.2 ms(313 FPS,Seeed Studio 2023 基准);nanoSeeed Studio变体更快</td></tr><tr><td>BEVFusion (融合)</td><td>10 Hz</td><td>较重,可降至5 Hz</td></tr><tr><td>ByteTrack</td><td>与检测同步10-30 Hz</td><td></td></tr><tr><td>轨迹预测(Trajectron++)</td><td>2-5 Hz</td><td>仅confirmed轨迹</td></tr><tr><td>FAST-LIO2</td><td>100 Hz</td><td>平均9.52 ms/scan(64线MulRan,i7-10700K,Xu et al. T-RO 2022)</td></tr><tr><td>EKF(robot_localization)</td><td>30-50 Hz</td><td>frequency: 50.0</td></tr><tr><td>Global Costmap 更新</td><td>1 Hz</td><td>static+inflation主导</td></tr><tr><td>Local Costmap 更新</td><td>5 Hz</td><td>障碍+voxel</td></tr><tr><td>SmacPlanner(replan)</td><td>1 Hz</td><td>RateController(hz=1.0)</td></tr><tr><td>BT Navigator tick</td><td>100 Hz</td><td>bt_loop_duration: 10ms</td></tr><tr><td>MPPI Controller</td><td>30 Hz</td><td>controller_frequency: 30.0</td></tr><tr><td>MPC (道路车辆)</td><td>50-100 Hz</td><td>OSQP求解,典型1-3 ms warm-started(Stellato OSQP论文/Jackson ICRA 2021报告OSQP sub-millisecond时间于腿足MPCQP) Cmu</td></tr><tr><td>ros2_control update</td><td>100-200 Hz</td><td>实时进程</td></tr><tr><td>电机电流环</td><td>≥10 kHz</td><td>FOC板内</td></tr><tr><td>Watchdog 心跳</td><td>100 Hz</td><td>独立MCU</td></tr></table>

# 1.4 进程隔离与 IPC

- 每个域单独 ROS 2 进程,避免回调阻塞跨域传播。 

- 同域内用 Composable Node + Component Container, 实现 intra-process zero-copy(LiDAR PointCloud2 单帧 1-4 MB, 序列化成本巨大)。 

- Topic 用于高频流式数据;Service 用于查询型同步调用;Action 用于长时任务,支持取消与反馈。 

- Shared memory:Cyclone DDS Iceoryx 共享内存可让本机点云传递降至 $< 100 \mu \mathrm{s}$ 。 

- QoS:传感器 BEST_EFFORT + KEEP_LAST(10) + VOLATILE;控制 cmd_vel BEST_EFFORT + KEEP_LAST(1) + VOLATILE;地图 RELIABLE + TRANSIENT_LOCAL。 

# 2. 感知软件流水线

# 2.1 点云处理

# 2.1.1 运动畸变补偿(IMU 反向传播)

LiDAR 帧周期 $T(10\ \mathrm{Hz} \rightarrow 100\ \mathrm{ms})$ ，帧内每点 $p_{i}$ 时间戳 $t_{i} \in [t_{0}, t_{0} + T]$ 。已知 IMU 高频角速度 $\omega(\tau)$ 与加速度 $a(\tau)$ 。从帧末位姿 $T_{e}$ （由 LIO 估计）反向积分至 $t_{i}$ ： 

$$
R (t _ {i}) = R _ {e} \cdot \prod_ {\tau = t _ {e}} ^ {t _ {i}} \exp \big (- [ \omega (\tau) - b _ {\omega} ] ^ {\wedge} \Delta \tau \big)
$$

$$
v (t _ {i}) = v _ {e} - \int_ {t _ {i}} ^ {t _ {e}} R (\tau) (a (\tau) - b _ {a}) - g d \tau
$$

$$
p (t _ {i}) = p _ {e} - v _ {e} (t _ {e} - t _ {i}) + \frac {1}{2} g (t _ {e} - t _ {i}) ^ {2} - \int \int R (\tau) (a - b _ {a}) d \tau^ {2}
$$

每个 LiDAR 点变换到帧末统一坐标: $L_{e}p_{i}=T_{L_{e}}^{-1}T(t_{i})T_{L}\cdot^{L_{i}}p_{i}$ 。此即 FAST-LIO2 的 "backward propagation"。 

# 2.1.2 Patchwork++ 地面分割

Lee, Lim, Myung, IROS 2022。处理顺序: 

1. RNR (Reflected Noise Removal): 基于 3D LiDAR 反射模型剔除来自地面镜面反射的虚假地下点。arXiv 

2. CZM (Concentric Zone Model): 俯视面按同心圆+扇形切成 bin, 近密远疏, 适配 LiDAR 分布。
ResearchGate 

3. R-GPF (Region-wise Ground Plane Fitting): 每 bin 对最低子集 PCA, 取最小特征向量作平面法向 $n, n^{T}(p - \bar{p}) = 0$ 。 

4. R-VPF (Region-wise Vertical Plane Fitting): 剔除墙面避免误判。ResearchGate 

5. A-GLE (Adaptive GLE): 用三特征评分 — uprightness $u = n_{z}$ 、elevation $e = \bar{p}_{z}$ 、flatness $f = \lambda_{3}/(\lambda_{1} + \lambda_{2} + \lambda_{3})$ , 阈值在线自适应。 

6. TGR (Temporal Ground Revert): 跨帧记忆历史 bin, 回补欠分。ResearchGate 

ROS 2 启动: ros2 launch patchworkpp patchworkpp.launch.py。GitHub 

# 2.1.3 RANSAC 备选

适合简单平地:随机抽3点拟合 $ax + by + cz + d = 0$ ,内点阈值 $\epsilon_d = 5 - 10\mathrm{cm}$ ,迭代次数 $N = \log (1 - p) / \log (1 - w^k) \approx 100 - 300(w = 0.5, k = 3, p = 0.99)$ 。PCL 

# 2.1.4 聚类与滤波

- Euclidean Cluster Extraction(PCL):KD-tree 半径搜索,典型 cluster_tolerance: 0.5 m、min/max_cluster_size: 10/25000。 

- DBSCAN:eps、min_pts,鲁棒于密度变化但慢。 

- VoxelGrid:leaf_size: 0.1 m,30万点→3-5万点。 

• Statistical Outlier Removal: mean_k: 50, stddev_mul_thresh: 1.0。 

- Radius Outlier Removal: radius_search: 0.5, min_neighbors: 5。 

# 2.2 目标检测

# 2.2.1 PointPillars 张量维度

依据 Lang et al., CVPR 2019 与 OpenPCDet 实现: 

<table><tr><td>阶段</td><td>张量形状</td><td>说明</td></tr><tr><td>输入</td><td>(N,4)</td><td>原始点(x,y,z,r)</td></tr><tr><td>离散化</td><td>(D=9,P=12000,N=100)</td><td>D=(x,y,z,r,xc,yc,zc,xp,yp)Patrick-Ilgc</td></tr><tr><td>Linear+BN+ReLU(1×1)</td><td>(C=64,P,N)</td><td></td></tr><tr><td>Max pool over N</td><td>(C=64,P)</td><td></td></tr><tr><td>Scatter</td><td>(64,H,W),KITTI H=W=432</td><td></td></tr><tr><td>Backbone Block1(stride 2)</td><td>(64,H/2,W/2),4层</td><td></td></tr><tr><td>Backbone Block2(stride 2)</td><td>(128,H/4,W/4),6层</td><td></td></tr><tr><td>Backbone Block3(stride 2)</td><td>(256,H/8,W/8),6层</td><td></td></tr><tr><td>Deconv &amp; 拼接</td><td>(384,H/2,W/2)</td><td></td></tr><tr><td>Detection Head (SSD)</td><td>(Na×(7+C),H/2,W/2)</td><td>7=(x,y,z,w,l,h,θ)</td></tr></table>

# 2.2.2 CenterPoint

Voxel/pillar backbone + 中心点 heatmap: 

- Heatmap head: $Y \in [0,1]^{C \times H \times W}$ , Focal Loss. 

- Regression heads: offset $(dx, dy)$ 、 $z$ 、 $\text{size}(w, l, h)$ 、旋转 $(\sin \theta, \cos \theta)$ 、速度 $(v_x, v_y)$ 。 

- Loss: $\mathcal{L} = \mathcal{L}_{hm} + \lambda \sum \mathcal{L}_{reg}^{L1}$ 

- 推理:heatmap 3×3 max-pool 找峰值,top-K=500,直接 3D box,无 anchor、无 NMS。 

# 2.2.3 YOLOv8/v9

- Backbone:CSPDarknet53,C2f 替换 C3。 

- Neck:PANet(自底向上+自顶向下 FPN)。 

- Head: Anchor-free decoupled head, 预测 cls/reg(DFL)/obj。 

• Loss:VFL + CIoU + DFL。 

# 2.2.4 Jetson Orin TensorRT 部署

```batch
PyTorch (.pt) → torch.onnx.export → ONNX (.onnx) →
trtexec --onnx=model.onnx --saveEngine=model.fp16.engine
--fp16 --workspace=4096 → TensorRT Engine 
```

ROS 2 推理节点: 

```cpp
cpp
class PointPillarsNode : public rclcpp::Node {
    IExecutionContext* ctx_;
    void cloud_cb(PointCloud2::ConstSharedPtr msg) {
    voxelize(msg, d_voxels_) ; // CUDA kernel
    cudaMemcpyAsync(d_input_, d_voxels_, ..., stream_) ;
    ctx_->enqueueV3(stream_) ; // TRT 推理
    cudaMemcpyAsync(h_output_, d_boxes_, ..., stream_) ;
    cudaStreamSynchronize(stream_) ;
    publish_detections(h_output_) ;
    }
}; 
```

参考数据:YOLOv8s TensorRT INT8 在 Jetson AGX Orin 32GB mean latency 3.2 ms(313 FPS,Seeed Studio 2023 基准);Ultralytics JetPack 6.2 文档报告 nano 变体 sub-3 ms。 

PointPillars(KITTI 范围)FP16≈15 ms/帧(经验值,具体随 ROI 与 voxel 大小)。(Seeed Studio) 

# 2.3 多传感器融合


2.3.1 BEVFusion(Liu et al., NeurIPS 2022)


```txt
- 多相机 N 视图 → Image Encoder (Swin-T/ResNet50+FPN) → F^cam
|
|    View Projector (LSS)
|    每像素预测离散深度分布 α(d), d∈{d_1,..,d_D}
|    Lift:像素特征 × α(d) → 截锥点云特征 |
|    Splat:用内/外参投影到 ego BEV 栅格 |
|    Shoot:沿 z 求和 → BEV^cam ∈ R^{C×H×W} →[Dynamic Fusion]
|
|    | 1×1 conv 学融
合权重
- LiDAR → VoxelNet/SECOND/PointPillars → BEV^lidar → BEV^fused
    Multi-task
heads:
    - 3D detection
(CenterPoint head)
    - BEV
segmentation
    - Motion
prediction 
```

在 nuScenes 上,以 PointPillars 为 LiDAR 主干时,BEVFusion 相对 PointPillars 单模态提升 18.4 mAP;以 CenterPoint 为主干时提升 7.1 mAP,达到 69.2 mAP(略超 TransFusion 68.9 mAP)。arXiv 

# 2.3.2 后融合 (Late Fusion)

各传感器独立检测,在跟踪层匹配: 

1. 各 $D_{i} = \{(x, y, z, w, l, h, \theta, c)\}$ , 投影到统一BEV。 

2. 代价 $C_{ij} = 1 - \mathrm{IoU}_{BEV}$ 。 

3. Hungarian $O(n^{3})$ 求最小代价匹配。 

4. 匹配对协方差加权融合: $\hat{\pmb{x}} = (\Sigma_l^{-1} + \Sigma_c^{-1})^{-1} (\Sigma_l^{-1} x_l + \Sigma_c^{-1} x_c)$ 

5. 未匹配检测以低置信度进入轨迹层。 

后融合工程更简单、模块解耦,但精度不及 BEVFusion;人行道机器人首选后融合,道路级首选 BEVFusion。 

# 2.4 多目标跟踪 (ByteTrack)

Zhang et al., ECCV 2022。核心:两阶段关联,低分检测也参与匹配以恢复遮挡。Tredence arxiv 

Kalman 状态(2D): $x = [c_{x}, c_{y}, a, h, \dot{c}_{x}, \dot{c}_{y}, \dot{a}, \dot{h}]^{T}, a = w/h$ , 恒速度模型。 

预测: $x_{k|k-1}=Fx_{k-1},F$ 是 $8\times8$ 恒速度矩阵。 

input: detections D, tracks T, $\tau_{high}=0.6$ , $\tau_{low}=0.1$ 1. D_high = {d | score(d) > $\tau_{high}$ }; D_low = {d | $\tau_{low}$ < score(d) ≤ $\tau_{high}$ }

2. for t in T: t.predict()

3. cost = 1 - IoU(D_high, T_active ∪ T_lost)
    matches_1, T_unmatch_1, D_unmatch = Hungarian(cost, thr=0.8)
    for (d,t) in matches_1: t.update(d)

4. cost2 = 1 - IoU(D_low, T_unmatch_1)
    matches_2, T_lost_new, _ = Hungarian(cost2, thr=0.5)
    for (d,t) in matches_2: t.update(d)

5. for d in D_unmatch where score> $\tau_{init}$ : create_track(d)

6. for t in T_lost_new: t.lost_frames += 1
    if t.lost_frames > 30: delete(t) 

3D 扩展:IoU3D 或 BEV IoU。ByteTrackV2 在 nuScenes LiDAR 70.1% AMOTA。Emergent Mind 

3D EKF for object tracking: $x = [p_x, p_y, p_z, v_x, v_y, v_z, \theta, \dot{\theta}, w, l, h]^T$ , 非线性来自旋转, 雅可比 $F_k = \partial f / \partial x$ 。 

# 2.5 轨迹预测

# 2.5.1 等速基线

$\hat{p}_{t+T}=p_{t}+v_{t}T$ 。<50 ms 可用,>500 ms 爆炸。 

# 2.5.2 Social Force(Helbing-Molnár)

$$
\frac {d v _ {i}}{d t} = \frac {v _ {i} ^ {0} - v _ {i}}{\tau} + \sum_ {j \neq i} f _ {i j} + \sum_ {W} f _ {i W}
$$

$$
f _ {i j} = A e ^ {(r _ {i j} - d _ {i j}) / B} \hat {n} _ {i j \circ}
$$

# 2.5.3 Trajectron++(Salzmann et al., ECCV 2020)

- 图结构:每帧节点=agent,边=邻近交互。 

- 编码器:agent 历史 → biLSTM;邻居 attention;可加地图 CNN。 (arXiv) 

- CVAE 潜变量 $z$ (离散 25 维分类): 训练时 future GT 经 biLSTM 编码得 $q(z|x, y)$ , 推理时从先验 $p(z|x)$ 采样。 

- 解码器 GRU 输出动力学控制 $(a, \dot{\delta})$ 而非位置, 经积分(行人=单积分器, 车=动态展开 unicycle) 得位置, 强制满足动力学。arXiv 

- Loss:CVAE ELBO = 重构 - $\log p(y|z,x) + \beta \mathrm{KL}(q||p)$ 。 Stanford Artificial Intelligence... 

# 2.5.4 喂给规划

/predicted_trajectories:每 agent K 条带概率 3 s 未来轨迹。可作 MPPI 的代价项,或注入时间切片 local costmap(自定义 STVO Layer)。 

# 3. 定位软件

# 3.1 FAST-LIO2(Xu, Cai, He, Lin, Zhang, IEEE T-RO 2022)

状态向量 24 维: 

$$
x = [ ^ {G} R _ {I}, ^ {G} p _ {I}, ^ {G} v _ {I}, b _ {\omega}, b _ {a}, ^ {G} g, ^ {I} R _ {L}, ^ {I} p _ {L} ]
$$

控制 $u = [\omega_m, a_m]$ , 噪声 $w = [n_\omega, n_a, n_{b\omega}, n_{ba}]$ 。 

前向传播(IMU 100-400 Hz): $\\begin{cases} { }^G\dot R_I = {}^G R_I (\omega_m-b_ \omega_n_\omega)^\wedge\{ }^G \dot p_I = {}^G v_I\{ }^G \dot v_I = {}^G R_I (a_m-b_a-n_a) + {}^G g\dot b_\omega = n_{b} \omega\},\dot b_a = n_{ba} \end{cases}$ 

名义 $\hat{x}_k = \hat{x}_{k - 1}$ 田 $(f\Delta t)$ ，协方差 $P_{k} = F_{x}P_{k - 1}F_{x}^{T} + F_{w}QF_{w}^{T}$ 。流形上 $R$ 田 $\delta \theta = R\mathrm{Exp}(\delta \theta)$ 

反向传播:见 §2.1.1。 

# IEKF on Manifold 更新:

- 残差 $r_j = n_j^T\big(^G T (^L p_j) - q_j\big)$ 。 

- 雅可比 $H = \partial r / \partial \delta x$ 。 

- $\delta x = -(H^T R^{-1} H + P^{-1})^{-1} H^T R^{-1} r, \hat{x} \leftarrow \hat{x}$ 田 $\delta x$ , 迭代到 $\| \delta x \| < \epsilon$ 或 4 次。 

- 等价 Kalman 增益 $K = (H^T R^{-1} H + P^{-1})^{-1} H^T R^{-1}$ , 维度=状态维度(24)而非测量(数千), 计算量降一级。 $\boxed{\text{arxiv}}$ 

ikd-Tree:增量 k-d 树,支持 insert/delete/box-query。失衡时并行后台重建,主线程不阻塞。支持 voxel downsample。FoV 跨越局部地图边界时,删除最远立方体。arXiv Scribd 

平均处理时间 9.52 ms/scan(64 线 MulRan,i7-10700K,论文报告)。 

# 3.2 NDT 扫描匹配

1. 地图体素化(1.0-2.0 m), 每体素拟合 $\mathcal{N}(\mu_{i}, \Sigma_{i})$ 。 

2. 当前扫描 $p_{k}$ 经 T 变换落入体素 i。 

3. 目标: 

$$
\mathcal {L} (T) = - \sum_ {k} \exp \left(- \frac {1}{2} (p _ {k} ^ {\prime} - \mu_ {i}) ^ {T} \Sigma_ {i} ^ {- 1} (p _ {k} ^ {\prime} - \mu_ {i})\right)
$$

4. Newton 法: $\Delta T = -H^{-1}g, H, g$ 解析可得。 

5. 收敛准则: $\|\Delta T_{trans}\| < 10^{-4}$ 且 $\|\Delta T_{rot}\| < 10^{-4} rad$ 。 

6. 失败检测:似然下降到阈值以下、Hessian 非正定、多次迭代不收敛。 

适合"全局重定位"或低频(5-10 Hz)校正 LIO 漂移。Autoware ndt_scan_matchr 标准实现。 

# 3.3 robot_localization EKF(15 维)

状态: 

$$
\boldsymbol {x} = [ \boldsymbol {x}, \boldsymbol {y}, z, \phi , \theta , \psi , \dot {\boldsymbol {x}}, \dot {\boldsymbol {y}}, \dot {z}, \dot {\phi}, \dot {\theta}, \dot {\psi}, \ddot {\boldsymbol {x}}, \ddot {\boldsymbol {y}}, \ddot {z} ] ^ {T}
$$

过程模型(3D 全向): 

$\begin{aligned}$ p_{k+1} &= p_k + R(\phi, \theta, psi) v_k \Delta t + \tfrac{1}{2} R a_k \Delta t^2\
\theta_{k+1} &= \theta_k + \omega_k \Delta t\
v_{k+1} &= v_k + a_k \Delta t, \omega_{k+1} = \omega_k, a_{k+1} = a_k
\end{aligned}$ 

观测配置每传感器 15 维 bool: 

```yaml
yaml
ekf_filter_node:
    ros__parameters:
    frequency: 50.0
    two_d_mode: true
    publish_tf: true
    map_frame: map
    odom_frame: odom
    base_link_frame: base_link
    world_frame: odom
    odom0: /wheel_odom
    odom0_config: [false,false,false, false,false,false, true,true,false, false,false,
    # x,y,z, roll,pitch,yaw, vx,vy,vz, vroll,vpitch,vyaw, ax,ay,az
    imu0: /imu/data
    imu0_config: [false,false,false, false,false,true, false,false,false, true,true,
    imu0_differential: false
    imu0_remove_gravitational_acceleration: true 
```

双 EKF 架构:Local(world_frame=odom)融合 wheel+IMU+LIO,输出 odom→base_link;Global(world_frame=map)额外融合 GPS(经 navsat_transform),输出 map→odom。 

# 3.4 GTSAM iSAM2 因子图

节点:位姿 $X_{i}$ 、速度 $V_{i}$ 、IMU 偏置 $B_{i}$ 、(可选)地标 $L_{j}$ 。 

# 因子:

- PriorFactor: 初始位姿先验。 

- ImuFactor / CombinedImuFactor:Forster, Carlone, Dellaert, Scaramuzza, "On-Manifold Preintegration for Real-Time Visual-Inertial Odometry", IEEE T-RO, vol. 33, no. 1, 2017, DOI 10.1109/TRO.2016.2597321(arXiv:1512.02363)。连接 $(X_{i}, V_{i}, B_{i}, X_{i+1}, V_{i+1})$ 或加 $B_{i+1}$ 。arxiv 

- GPSFactor:绝对位置约束 PriorFactor<Point3>。 

- BetweenFactor<Pose3>:LIO/扫描匹配相对位姿。 

- LoopClosureFactor:回环。 

iSAM2增量优化:新因子加入,iSAM2找受影响子树,子树重线性化( $\boxed{relinearizeSkip:10}$ ),Bayes Tree回代求解,O(affected)而非全局。 

```asm
cpp
ISAM2Params p; p.setFactorization("CHOLESKY"); p.relinearizeSkip = 10;
ISAM2 isam(p);
NonlinearFactorGraph graph; Values initial;
// 每关键帧:
graph.add(ImuFactor(X(i-1), V(i-1), X(i), V(i), B(i-1), preintegrated));
graph.add(GPSFactor(X(i), gps_xyz, gps_noise));
isam.update(graph, initial);
Values result = isam.calculateEstimate(); 
```


EKF vs Factor Graph 选型:


<table><tr><td>维度</td><td>EKF</td><td>iSAM2</td></tr><tr><td>计算</td><td><eq>O(n^{2})</eq>/步</td><td><eq>O</eq>(affected)</td></tr><tr><td>可处理回环</td><td>否</td><td>是</td></tr><tr><td>时间一致性</td><td>仅最近</td><td>全局</td></tr><tr><td>适用</td><td>小机器人、人行道</td><td>道路车辆、长时建图</td></tr><tr><td>ROS 包</td><td>robot_localization</td><td>gtsam + 自研封装</td></tr></table>

人行道机器人用 robot_localization 双 EKF;道路车辆用 iSAM2(如 LIO-SAM)。 

# 3.5 GPS 拒止定位

- 纯LiDAR-to-Map:NDT/ICP对先验PCD;FAST-LIO切到localization mode,ikd-Tree锁定。 

- VPR:NetVLAD/CosPlace 词典,relocation 候选位姿;失败进入安全停车。 

- 漂移管理:LIO 直线长走廊累计偏航。30 s 无 GPS 且 covariance > 阈值,降速 + 触发回环搜索;>2 min 无定位,请求远程接管。 

# 4. 建图软件

# 4.1 离线建图管线

1. 数据采集: LiDAR+IMU+GPS+Camera, rosbag2(LZ4 压缩) 

2. SLAM: FAST-LIO-SAM 或 LIO-SAM 重放 → 关键帧位姿 + 局部地图 

3. 回环检测: Scan Context / SC++ 描述子 + ICP 精配 

4. 全局优化: GTSAM Levenberg-Marquardt 一次性优化所有因子 

5. 标注: Interactive SLAM (GUI) 手工添加回环; CloudCompare 清理动态残影 

6. 格式转换: 

- PCD(pcl::io::savePCDFileBinary)→ NDT/FAST-LIO 定位 

- OctoMap(.bt)→ 3D 占据查询 

- Nav2 占据栅格: map_server 接受 .pgm + .yaml, resolution: 0.05 m 

- Lanelet2 OSM XML → 车道、停车线、信号灯 

# 4.2 在线地图更新

变化检测:当前 LIO 配准点云与先验地图体素差异,阈值化得"新增"/"消失"。OctoMap 概率更新: $P(n|z_{1:t}) = \left[1 + \frac{1-P(n|z_t)}{P(n|z_t)} \cdot cdot \frac{1-P(n|z_{1:t-1})}{P(n|z_{1:t-1})} \cdot cdot \frac{P(n)}{1-P(n)} \right]^{-1}$ 

增量上传:每 N 米切片 + diff,MQTT 上传;后端聚合多车数据。 

版本管理:每地图 SHA + semver;客户端启动校验,差异区间下载;保留 N-1 版本过渡。 

# 5. 规划软件

# 5.1 全局规划

# 5.1.1 A* on Occupancy Grid (SmacPlanner2D)

$f(n) = g(n) + h(n), h$ 用欧氏或对角(Octile)。栅格0.05m(室内)/0.1-0.2m(室外)。Nav2 SmacPlanner2D默认cost-aware:g含costmap代价惩罚。priority queue+哈希闭集;8或16邻域。 

# 5.1.2 Hybrid A* (SmacPlannerHybrid)

适用 Ackermann。状态 SE(2): $(x, y, \theta)$ 。 

- 离散化角度 $\boxed{\text{angle_quantization_bins: 72}}$ 。 

- 运动模型motion_model_for_search: DUBIN(只前进)或REEDS_SHEPP(允许倒车)。 

```txt
minimum_turning_radius: :antCitation[]{citations="f12358ba-6c77-4738-982b-2b9b37938f18" injected="space"} 5.0}m(道路车辆)。 
```

- 沿6-10个primitive展开,每条弧≈1 grid。 

- 启发函数 max(2D obstacle-aware Dijkstra, non-holonomic Dubin/RS), 保持 admissible。 

- 解析展开:每 N 节点尝试 Dubins/Reeds-Shepp 直接到目标,无碰撞则接上。
analytic_expansion_ratio: 3.5。 

- 沿曲线 footprint 碰撞检查。 

```yaml
yaml
planner_server:
ros__parameters:
planner_plugins: ["GridBased"]
GridBased:
    plugin: "nav2_smac_planner::SmacPlannerHybrid"
    tolerance: 0.5
    motion_model_for_search: "REEDS_SHEPP"
    angle_quantization_bins: 72
    minimum_turning_radius: 0.40
    reverse_penalty: 2.0
    change_penalty: 0.0
    non_straight_penalty: 1.20
    cost_penalty: 2.0
    analytic_expansion_ratio: 3.5
    smooth_path: True 
```

# 5.1.3 SmacPlannerLattice

State Lattice:预生成 minimum control set(16 角度仓,转弯半径 0.5 m)。展开沿预定义 primitive,所有路径动力学可行。适合差速/全向。Nav2 ROS 2 Documentation 

# 5.1.4 Lanelet2 + Dijkstra(道路车辆)

Lanelet2.osm 路网定义 Lanelet, 含拓扑(左右邻接、前后续)、属性(限速、类型)、停止线、信号灯。 

```txt
cpp 
```

```cpp
auto routing_graph = RoutingGraph::build(map, traffic_rules);
auto route = routing_graph->getRoute(start_lanelet, end_lanelet);
auto shortest_path = route->shortestPath(); // Dijkstra 
```

输出车道序列后,再用 SmacPlannerHybrid 或 Frenet 优化生成几何路径。 

# 5.2 局部规划

# 5.2.1 DWA

1. 动态窗口 $V_{d}:(v,\omega)$ 在加速度可达范围内。 

2. 可行窗口 $V_{a}:v \leq \sqrt{2\operatorname{dist}(v,\omega)\dot{v}_{max}}$ (能在撞前停下)。 

3. 采样 $V_{d} \cap V_{a}$ , 正向仿真 $T_{sim} = 1.5 \mathrm{~s}$ 。 

4. 目标函数: 

$$
G (v, \omega) = \sigma (\alpha \text {   heading   } + \beta \text {   dist   } + \gamma \text {   velocity })
$$

典型 $\alpha = 0.15, \beta = 1.0, \gamma = 0.1$ 。Nav2 DWB 是 DWA 的 ROS 2 模块化重写, critics 可插拔。 

# 5.2.2 TEB(Timed Elastic Band)

- 决策:位姿序列 $\{s_i = (x_i, y_i, \theta_i)\}$ + 时间间隔 $\{\Delta T_i\}$ 。 

- g2o hyper-graph:每 $s_i$ 是 vertex,边为约束: (ROS) 

- 障碍: $e_{obs} = \max (0, \rho - d(s_i, o))^2$ 

- 差速速度: $v_{i}=\left\|s_{i+1}-s_{i}\right\|/\Delta T_{i}\leq v_{max}$ 

- 加速度: $|v_{i+1} - v_i| / \Delta T_i \leq a_{max}$ 

- Ackermann 转弯半径: $\| s_{i+1} - s_i\| / (\theta_{i+1} - \theta_i) \geq r_{min}$ 

- 时间最优: $\sum \Delta T_{i}^{2}$ 

- LM 优化,稀疏 Hessian。 

# 5.2.3 MPPI(Nav2 默认推荐)

1. 采样 $K = 2000$ 条控制序列 $u_{k}^{(j)} = u_{k}^{*} + \epsilon_{k}^{(j)}, \epsilon \sim \mathcal{N}(0, \Sigma)$ 。 

2. rollout: 运动模型仿真 T = 56 步 × $\Delta t = 0.05 \, s = 2.8 \, s$ 。 

3. 代价: $S^{(j)} = \sum_{c} w_{c} \cdot c(\tau^{(j)})^{p_{c}}$ 。critics:GoalCritic、GoalAngleCritic、PathAlignCritic、PathFollowCritic、PathAngleCritic、ObstacleCritic/CostCritic、PreferForwardCritic、ConstraintCritic。 

4. soft-max: 

$$
u _ {k} ^ {*} = \frac {\sum_ {j} \exp (- S ^ {(j)} / \lambda) u _ {k} ^ {(j)}}{\sum_ {j} \exp (- S ^ {(j)} / \lambda)}
$$

```txt
temperature: 0.3。 
```

5. GPU/SIMD 并行:Nav2 MPPI 用 xtensor SIMD/OpenMP,Macenski 报告 Intel i5(4 代)上 100+ Hz。Nav2 


Nav2 默认:


```python
yaml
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
    critics: ["ConstraintCritic", "CostCritic", "GoalCritic", "GoalAngleCritic", "PathAlignCritic", "PathFollowCritic", "PathAngleCritic", "PreferForwardCrt 
```

costmap 半径约束:预测水平×最大速度 ≤ costmap 半径(Nav2 文档)。例 60 步×0.05 s×0.5 m/s = 1.5 m,要求 local costmap ≥ 3 m 宽。ROS 

# 5.2.4 Frenet 帧规划(Werling et al., ICRA 2010 Anchorage AK, pp. 987-993, DOI 10.1109/ROBOT.2010.5509799)

参考路径 Cartesian → Frenet $(s, d)$ : s 弧长, d 横偏。GitHub 

横向五次(jerk 连续): 

$$
d (t) = a _ {0} + a _ {1} t + a _ {2} t ^ {2} + a _ {3} t ^ {3} + a _ {4} t ^ {4} + a _ {5} t ^ {5}
$$

6 BC: $d(0)$ , $d'(0)$ , $d''(0)$ , $d(T)$ , $d'(T)$ , $d''(T)$ . 

纵向四次(速度保持): 

$$
s (t) = b _ {0} + b _ {1} t + b _ {2} t ^ {2} + b _ {3} t ^ {3} + b _ {4} t ^ {4}
$$

BC: $s(0)$ , $s'(0)$ , $s''(0)$ , $s'(T)$ , $s''(T)$ 。MathWorks 

采样:横向终点 $d_{T} \in \{-3, -2, ..., 3\}$ m, 纵向终速 $\dot{s}_{T} \in \{0.7, 0.85, 1.0, 1.15\} v_{ref}$ , 时间 $T \in \{2, 3, 4, 5\}$ s。 

代价: 

$$
J = k _ {j} \int_ {0} ^ {T} (d ^ {\prime \prime \prime}) ^ {2} d t + k _ {t} T + k _ {d} (d _ {T} - d _ {r e f}) ^ {2} + k _ {v} (\dot {s} _ {T} - v _ {r e f}) ^ {2} + k _ {o b s} 1 [ \mathrm{collision} ]
$$

PythonRobotics FrenetOptimalTrajectory 是参考实现。GitHub 

# 5.3 行为规划

# 5.3.1 FSM

```txt
states: {IDLE, CRUISING, FOLLOWING, YIELDING, STOPPING,
CROSSWALK_WAIT, CROSSWALK_TRAVERSE, DOCKING, RETURN_TO_BASE,
TELEOP, EMERGENCY_STOP}

transitions:
IDLE --goal_received--> CRUISING
CRUISING --leader_detected--> FOLLOWING [guard: in_lane && rel_v<0.5]
CRUISING --crosswalk_ahead<5m--> CROSSWALK_WAIT
CROSSWALK_WAIT --no_pedestrian_in_cone--> CROSSWALK_TRAVERSE
ANY --collision_imminent--> EMERGENCY_STOP
ANY --teleop_request--> TELEOP
CRUISING --near_dest--> DOCKING 
```

# 5.3.2 Behavior Tree(Nav2 默认)

Nav2 BT Navigator 用 BehaviorTree.CPP v4。简化 XML: 

xml 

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
    <ClearEntireCostmap service_name="global_costmap/clear_entirely_global</ReactiveFallback>
    </RecoveryNode>
    </RateController>
    <RecoveryNode number_of_retries="1" name="FollowPath">
    <FollowPath path="{path}" controller_id="FollowPath"/>
    <ReactiveFallback>
    <GoalUpdated/>
    <ClearEntireCostmap service_name="local_costmap/clear_entirely_local_cos</ReactiveFallback>
    </RecoveryNode>
    </PipelineSequence>
    <ReactiveFallback name="RecoveryFallback">
    <GoalUpdated/>
    <RoundRobin name="RecoveryActions">
    <Sequence><ClearEntireCostmap/<Wait wait_duration="1"/></Sequence>
    <Spin spin_dist="1.57"/>
    <Wait wait_duration="5"/>
    <BackUp backup_dist="0.30" backup_speed="0.05"/>
    </RoundRobin>
    </ReactiveFallback>
    </RecoveryNode>
    </BehaviorTree>
</root> 
```

Tick: bt_loop_duration: 10 ms, 100 Hz; 节点返回 SUCCESS/FAILURE/RUNNING; Blackboard 是 key-value 共享上下文。ROS 

# 5.3.3 具体行为

- 斑马线:Lanelet2 polygon → 触发 IsCrosswalkAhead; 子树等待 NoPedestrianInCone (扇形 ROI, pedestrian + $v_{lateral} > 0.3$ m/s)。 

- 交通信号灯: TrafficLightCondition 查 /tl_states, 红 → HoldAtStopLine, 绿 → 续。 

- 行人让行:Trajectron++ 预测 3 s 内进入 ego corridor → 减速/停车;TTC<2 s 紧急。 

- 避障 vs 借道:障碍长度>阈值 + 邻车道可用(Lanelet2)→借道。 

- 配送点泊车: DockAtWaypoint BT,低速 Pure Pursuit + AprilTag/反光板视觉伺服。 

- 返回基地:复用主导航,goal=base_pose。 

# 5.4 Costmap 架构

static_layer:从 /map 取静态占据;RELIABLE + TRANSIENT_LOCAL。 

obstacle_layer(2D 投影):订阅 LaserScan/PointCloud2,过滤高度,raytrace 清空,终点 mark
LETHAL_OBSTACLE(254)。obstacle_max_range: 2.5(local);raytrace_max_range: 3.0。
Nav2 

voxel_layer(3D):W × H × Z 体素([z_voxels: :antCitation[]{citations="76809f5e-57ef-4f9d-977e-fc74a0b852f1" injected="space"} 16, z_resolution: 0.05]m)。raytrace 保留 3D;unknown_threshold: 15, mark_threshold: 0]。投影到 2D 用于规划。 

inflation_layer:从 LETHAL 起在 \(\text{cost}(d)=\begin{cases} 254 & d=0\ 253 & d\le r_{insc}\ \lfloor 252\cdote^{k_{cs}(d-r_{insc})}\rfloor \rfloor \rfloor \rfloor \rfloor \rfloor <d\le r_{infl}\ 0 & d>r_{infl}\ \end{cases}$r_{insc}$ = footprint 内切圆,$r_{circ}$ = 外切圆。典型 cost_scaling_factor: 3.0, inflation_radius: 0.55 (人行道)/1.5 (道路)。 Nav2 

custom semantic_layer:订阅 /sidewalk_mask(分割结果),非人行道区域高代价(200);配合keepout_filter。 

频率:Global update_frequency: 1.0, O(N); Local update_frequency: 5.0, rolling 3×3 m, 毫秒级。 

# 6. 控制软件

# 6.1 横向控制

# 6.1.1 Pure Pursuit

后轴坐标系下,前视点 $(x_{ld},y_{ld}),L_{d}=\sqrt{x_{ld}^{2}+y_{ld}^{2}}$ ，前视点相对车头夹角 $\alpha$ ,轴距L。曲率 $\kappa=2\sin\alpha/L_{d}$ : 

$$
\boxed {\delta = \arctan \left(\frac {2 L \sin \alpha}{L _ {d}}\right)}
$$

自适应前视: $L_d = k_{ld}v + L_{d,\min},$ k_{ld}\approx 0.5s, $L_{d,\min} \approx 1$ m, $L_d \in [3, 25]$ m(CMU Snider 2009)。arxiv Carnegie Mellon University 

# 6.1.2 Stanley(Hoffmann, Tomlin, Montemerlo, Thrun, "Autonomous Automobile Trajectory Tracking for Off-Road Driving", ACC 2007, New York, pp. 2296-2301)

参考点 $=$ 前轴中心； $\psi =$ 路径切向与车头差； $e =$ 前轴到最近点距离(有符号); $v =$ 车速; $k =$ 增益(0.5-2.5); $k_{s}$ 防 

低速奇异。Carnegie Mellon University 

$$
\boxed {\delta = \psi + \arctan \left(\frac {k e}{k _ {s} + v}\right)}
$$

Stanley 在 DARPA Grand Challenge RMS 横向误差 < 0.1 m; Junior Passat 在 Urban Challenge 用此控制器跑到 71 mph (Stanford AI Lab 论文)。 Stanford Artificial Intelligence... Stanford Artificial Intelligence... 

# 6.1.3 MPC

自行车运动学: 

$$
\dot {x} = \left[ \begin{array}{c} v \cos \psi \\ v \sin \psi \\ v \tan \delta / L \\ a \end{array} \right]
$$

离散 $x_{k + 1} = A_k x_k + B_k u_k, u = [\delta, a]$ 。 

**QP**: 

$$
\min _ {u _ {0: N - 1}} \sum_ {k = 0} ^ {N - 1} \left(\| x _ {k} - x _ {k} ^ {r e f} \| _ {Q} ^ {2} + \| u _ {k} \| _ {R} ^ {2} + \| u _ {k} - u _ {k - 1} \| _ {R _ {d}} ^ {2}\right) + \| x _ {N} - x _ {N} ^ {r e f} \| _ {Q f} ^ {2}
$$

约束: $u_{min} \leq u_k \leq u_{max}, |\delta_{k+1} - \delta_k| \leq \dot{\delta}_{max} \Delta t, x$ 上下界。 

求解器:OSQP(Stellato et al., Math. Prog. Computation 2020; Jackson et al. ICRA 2021 报告 OSQP sub-millisecond 于腿足 MPC QP;汽车级 horizon~20、state~6 典型 1-3 ms warm-started)。或 qpOASES(active-set,适合控制突变)。Apollo/Autoware 默认 OSQP。Stanford University Cmu 

预测水平 N = 20 步, $\Delta t = 0.05 \, s = 1 \, s$ 。 

# 6.1.4 选型

<table><tr><td>速度</td><td>推荐</td></tr><tr><td>&lt;1 m/s 差速</td><td>DWB/MPPI</td></tr><tr><td>&lt;5 m/s Ackermann</td><td>Pure Pursuit + 自适应 lookahead</td></tr><tr><td>5-15 m/s</td><td>Stanley</td></tr><tr><td>&gt;10 m/s</td><td>MPC + OSQP</td></tr></table>

# 6.2 纵向控制

# 6.2.1 PID

$$
u (t) = K _ {p} e + K _ {i} \int e d \tau + K _ {d} \dot {e}
$$

Ziegler-Nichols(1942):增 $K_{p}$ 至持续振荡( $K_{u}$ 临界增益, $T_{u}$ 周期);PID: $K_{p} = 0.6K_{u}, K_{i} = 2K_{p}/T_{u}, K_{d} = K_{p}T_{u}/8$ 。Relay feedback(Åström-Hägglund):bang-bang 安全测 $K_{u}, T_{u}$ 。 

# 6.2.2 Feedforward + Feedback

$u = K_{p}(v_{ref} - v) + K_{i}\int +m\hat{a}_{ref} + F_{roll} + F_{grade} + F_{drag},\hat{a}_{ref}$ 来自规划速度曲线微分。 

# 6.2.3 速度曲线

- 梯形:加速→匀速→减速。jerk 不连续。 

- S 曲线: 加加速段限 $j_{max}$ , 分段三次。 

- Jerk-limited 7 段: $j \to a \to v \to s, 7$ 段 (+j, j = 0 @ $a_{max}$ , -j, j = 0 @ $v_{max}$ , -j, j = 0 @ - $a_{max}$ , +j), 最大舒适。 

# 6.3 差速运动学

正运动学: $v=(v_{R}+v_{L})/2,\omega=(v_{R}-v_{L})/d_{track}$ 。逆运动学: $v_{R}=v+\omega d_{track}/2,v_{L}=v-\omega d_{track}/2$ 。 

Odometry(每步 $\Delta t$ ): 

$$
\Delta s = (s _ {R} + s _ {L}) / 2, \Delta \theta = (s _ {R} - s _ {L}) / d _ {\text {track}}
$$

$$
x _ {k + 1} = x _ {k} + \Delta s \cos (\theta_ {k} + \Delta \theta / 2)
$$

$$
y _ {k + 1} = y _ {k} + \Delta s \sin (\theta_ {k} + \Delta \theta / 2)
$$

$$
\theta_ {k + 1} = \theta_ {k} + \Delta \theta
$$

误差累积:经验上每米 1-3% 横向偏差、每周转 1-5° 偏航;100 m 直走可达 1-3 m 误差,必须 IMU/LIO 校正。 

# 6.4 Ackermann 运动学

自行车模型(后轴参考): 

$$
\dot {x} = v \cos \psi , \dot {y} = v \sin \psi , \dot {\psi} = \frac {v \tan \delta}{L}
$$

$L =$ 轴距, $\delta =$ 前轮平均转角。 $R = L / \tan \delta ;R_{min} = L / \tan \delta_{max}$ ，乘用车5-6m,small last-mile 2-3m。 

最大转向速率 $\dot{\delta}_{max} \approx 0.5\mathrm{rad / s}$ (舵机限制), MPC 约束体现。 

高速滑移(>10 m/s):需 Pacejka 轮胎模型(Magic Formula, Pacejka & Bakker 1992): 

$$
F _ {y} = D \sin (C \arctan (B \alpha - E (B \alpha - \arctan (B \alpha))))
$$

$\alpha =$ 滑移角。 


6.5 ros2_control 接口


```xml
xml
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

- diff_drive_controller:订阅 /cmd_vel,发布 /odom 和 odom→base_link
TF;wheel_separation、wheel_radius、publish_rate::antCitation[]
{citations="d20c3fa4-e2c4-46cb-8177-d59388fab860" injected="space"} 50.0、linear.x.max_acceleration。 

- ackermann_steering_controller(ros2_controllers steering_controllers_library)):两驱动+两转向 joint;wheelbase、front_wheel_track、rear_wheel_track。ROS 

CAN bus:1 Mbps;CANopen DSP402 或厂商自定义(ODrive/VESC)。 

电流/速度/位置环(驱动器内):FOC 电流 10-20 kHz、速度 1-2 kHz、位置 200 Hz-1 kHz。主控只下外层目标。 

驱动器:ODrive(24-60 V,40-120 A,USB/CAN/UART),VESC(开源 FOC),Bosch/Continental Tier-1 ECU(ISO 26262 ASIL-D,道路车辆必需)。 

# 6.6 紧急停车

- 软 E-stop:lifecycle controller_manager → inactive,所有 controller 释放,/cmd_vel 上游清零。 

- 硬 E-stop:独立 MCU(STM32 等)接 24 V 急停按钮 + 心跳线,直接切电机电源 + 拉机械制动。 

- 碰撞响应: safety_monitor 检测 LiDAR 点云 footprint 0.3 m 内 → emergency_brake (v = 0, 绕过规划); 1 s 后反向 0.2 m → 重新规划。 

- 看门狗:MCU 100 Hz 心跳;ROS 2 端 100 ms 无更新自动 E-stop。 

- 急停线必须硬连线 + 独立电源,符合 ISO 13849 PL-d 或 IEC 62061 SIL2。 

# 7. 远程监控 & 遥操作

# 7.1 WebRTC 视频架构

车载 GPU H.265 硬编码（NVENC/Jetson NVENC） 

→ SRTP/WebRTC PeerConnection 

→ ICE: STUN 打洞;失败回落 TURN 服务器 

→ 多链路绑定（LTE+5G+WiFi） cellular bonding 

→ 边缘 MEC / 云中继 (SFU) 

→ 操作员端 H.265 硬解 + AR 叠加 

# 实测/公开延迟基准:

- DriveU.auto 100 系列(driveu.auto/teleoperation/driveu-100/):声明 250 ms glass-to-glass,H.265 + 多调制解调器 bonding。DriveU 

- DriveU.auto 行业基准:"低于 200-250 ms 可遥操作,超过则不可能"。DriveU 

- Voysys(Serve Robotics 子公司,原 Phantom Auto;Serve Robotics 收购公告):异构 4G/LTE/5G 上 glass-to-glass 低至 50 ms(厂商自述,需独立验证)。 Serve Robotics 

- Halo.Car(Las Vegas):6 路相机经 T-Mobile 5G 主链 + AT&T + Verizon 备份;T-Mobile Ultra Capacity 5G 平均 325 Mbps、峰值 1 Gbps。Halo + 3 

- phntm Bridge(开源 ROS 2 WebRTC):LAN RTT 5-10 ms, TURN 中继 20-50 ms; H.264。
(Phntm) 

- 学术 5G 实测(Univ. Luxembourg, arXiv 2503.14186):商用 5G G2G 平均 202 ms,RTT 47 ms,G2G 编解码是瓶颈。 $\boxed{\mathrm{arxiv}}$ 

- arXiv 2507.20438:H.265 + RTSP,仅 $0.487\%$ 帧超过 $100 \mathrm{~ms}$ 总延迟。 (arXiv) 

- Meituan(顺义, china.org.cn): 单车 6 个 4G 调制解调器绑定;2020 年 2 月起 11000+ 单。 (China) 

- Vay Technology(Ericsson/NVIDIA 报道):MWC 2023 Barcelona→Berlin teledrive,基于 L4S (Low Latency Low Loss Scalable) ECN 拥塞信号 + NVIDIA DRIVE AGX。Deutsche Telekom NVIDIA Blog 

- Einride Pod:Ericsson + Telia,5G,单操作员→多 Pod。 VentureBeat 

Codec 警示:WebRTC 主线支持 VP8/VP9/H.264 通用,H.265 在 WebRTC 需 Chrome 136+ 且硬解协商。生产环境(DriveU、Voysys、phntm)绕开标准 WebRTC libs。 

# 7.2 ROS 2 遥操作协议

- teleop_twist_keyboard: 官方包, /cmd_vel Twist, repeat_rate + key_timeout 防失控。
ROS 

- joy_node $\rightarrow$ teleop_twist_joy 手柄。 

- rosbridge_suite:Tornado WebSocket + JSON(uint8[] base64,带宽节省 60-65%)+ rosapi 元信息。GitHub 

- Foxglove Bridge:C++ ROS 2 节点,ws://host:8765,支持 .msg/.idl schema、参数、图 introspection;Foxglove 官方推荐优于 rosbridge。Teleop 用 Publish panel 发 Twist。Foxglove Docs + 2 


cmd_vel QoS over 5G(实战验证):


```yaml
yaml
reliability: BEST_EFFORT
history: KEEP_LAST
depth: 1
durability: VOLATILE 
```

理由:防止抖动期命令积压;延迟到达的旧速度比0还危险。Medium 

警示:某些 DDS 实现(Fast DDS、Cyclone、Connext)在 best_effort 订阅者侧仍可能限速;实际部署需 iperf+ROS 2 联调。GitHub 

# 7.3 延迟补偿

- 预测显示(PD):用车端高频低延迟信号(GPS+IMU)前推几百毫秒,合成"未来一帧"覆盖延迟视频。NTNU受试研究(N=57)报告简单PD在加延迟下人机绩效提升~20%。ResearchGate 

• U.S. Army TARDEC(Brudnak)前馈车辆模型驱动 PD,高延迟下显著改善。SAE 

- AR叠加:Ottopia等叠加轨迹、自由空间锥、速度/航向。Ottopia 

- Shared autonomy:远端只下"高层意图"(车道、速度档),低层闭环本地;Vay 核心理念。 

# 7.4 自主/遥操作切换

```yaml
nominal: BT 主导,/cmd_vel 来自 controller_server
takeover: teleop 进入 lifecycle "active";controller_server 转 "inactive"
twist_mux 切换 cmd_vel 源,优先级 [teleop > safety_brake > nav2]
exit: teleop 释放,nav2 BT 从当前位姿 replan 
```

twist_mux(Bence Magyar)是事实标准,YAML定义topic优先级。 

# 7.5 车队管理

Open-RMF:ROS 2 基础,提供 Fleet Adapter(每厂商一份)、全局 Traffic Schedule(预测所有机器人时空轨迹)、任务分配、资源(电梯、门)调度。free_fleet 用 Zenoh 做传输,支持 topic 级限速。Tartu 大学医院已部署异构机器人血样运输(PMC9445435)。UI 通常自研(Ekumen andino_rmf 公开示例)。Readthedocs + 4 

商业方案:DriveU.auto、Ottopia、Fernride、Roboauto 等被 Waymo/Cruise/Aptiv/Zoox/Denso 用作 fallback 接管层。Onoff 

# 8. 完整 ROS 2 实现

# 8.1 包结构

```txt
delivery_robot_ws/src/
├── delivery_bringup/    # launch、URDF/Xacro、参数总入口
│    ├── launch/{bringup,perception,localization,navigation,teleop}.launch.py
│    ├── config/*.yaml
├── delivery_msgs/    # 自定义消息/服务/动作
├── delivery_drivers/
│    ├── lidar_driver/    (厂商 SDK 封装)
│    ├── camera_driver/
│    ├── imu_driver/
│    ├── gnss_driver/
│     └ can_hardware_interface/ (ros2_control plugin)
├── delivery_perception/
│    ├── point_cloud_preprocessor/
│    ├── patchworkpp_ros/    (第三方 url-kaist/patchwork-plusplus)
│    ├── pointpillars_trt/
│    ├── yolov8_trt/
│    ├── bevfusion_trt/    (可选)
│    ├── multi_object_tracker/ (ByteTrack)
│    ├── trajectron_predictor/
│     └ lane_detection/
├── delivery_localization/
│    ├── fast_lio2/    (hku-mars/FAST_LIO)
│    ├── ndt_localizer/
│    ├── gtsam_isam2_wrapper/
│     └ ekf_config/    (robot_localization 参数)
├── delivery_planning/
│    ├── nav2_params/
│    ├── behavior_tree_xml/
│    ├── lanelet2_route_planner/ (道路车辆)
│     └ frenet_planner/    (道路车辆) 
```

```txt
| └ custom_bt_nodes/ (自定义行为)
| └ delivery_control/
| └ ros2_control_config/
| └ mpc_lateral_controller/ (Ackermann 高速)
| └ velocity_smoother/
| └ safety_monitor/
| └ delivery_teleop/
| └ webrtc_streamer/
| └ twist_mux_config/
| └ predictive_display/
| └ delivery_fleet/
| └ rmf_fleet_adapter/
| └ delivery_dashboard/ (Web UI) 
```

依赖顺序: msgs → drivers → localization → perception → planning → control → bringup → teleop/fleet。 

# 8.2 Launch 架构

```python
python
def generate_launch_description():
    use_sim_time = LaunchConfiguration('use_sim_time')
    ld = LaunchDescription()
    ld.add_action(GroupAction([
    SetRemap('cmd_vel', 'cmd_vel_nav'),
    IncludeLaunchDescription(... drivers.launch.py ...),
    IncludeLaunchDescription(... localization.launch.py ...),
    IncludeLaunchDescription(... perception.launch.py ...),
    ComposableNodeContainer( # zero-copy 容器
    name='perception_container',
    package='rclcpp_components',
    executable='component_container_mt',
    composable_node_descriptions=[...]),
    IncludeLaunchDescription(... navigation.launch.py ...),
    IncludeLaunchDescription(... teleop.launch.py ...),
],
]) )
return ld 
```

# 8.3 关键参数

Nav2 params.yaml(差速人行道精简版) 

yaml 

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
    critics: ["ConstraintCritic", "CostCritic", "GoalCritic", "GoalAngleCritic", "PathAlignCritic", "PathFollowCritic", "PathAngleCritic", "PreferForward"
    CostCritic: { cost_weight: 3.81, critical_cost: 300.0, collision_cost: 1.4 }
    GoalCritic: { cost_weight: 5.0, threshold_to_consider: 1.4 }
    PathFollowCritic: { cost_weight: 5.0, offset_from_furthest: 5 }
    PathAlignCritic: { cost_weight: 14.0 }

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
```

```yaml
update_frequency: 5.0
publish_frequency: 2.0
rolling_window: true
width: 3; height: 3; resolution: 0.05
plugins: ["voxel_layer", "inflation_layer"]
voxel_layer:
    plugin: "nav2_costmap_2d::VoxelLayer"
    z_voxels: 16; z_resolution: 0.05
    observation_sources: lidar
    lidar: { topic: /points_nonground, data_type: PointCloud2, max_obstacle_heig 
```


robot_localization 双 EKF


```yaml
yaml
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
    odom0: /odometry/filtered # 来自 local
    odom1: /odometry/gps # 来自 navsat_transform
navsat_transform_node:
    ros__parameters:
    magnetic_declination_radians: 0.07
    yaw_offset: 0.0
    zero_altitude: true 
```


SmacPlannerHybrid(道路车辆)



yaml


```yaml
GridBased:
    plugin: "nav2_smac_planner::SmacPlannerHybrid"
    motion_model_for_search: "REEDS_SHEPP"
    angle_quantization_bins: 72
    minimum_turning_radius: 5.0
    reverse_penalty: 2.0
    cost_penalty: 2.0
    analytic_expansion_ratio: 3.5
    smooth_path: True 
```

# 9. 测试与验证

# 9.1 单元测试

- C++: gtest;ROS 2 节点用 rclcpp::Node mock + spin_some。 

- Python: pytest + rclpy.executors.SingleThreadedExecutor fixture. 

- 算法层(无 ROS 依赖)单独 lib + gtest, 覆盖率 $\geqslant 80\%$ 。 

# 9.2 集成测试

- launch_testing:Python 描述 launch,断言节点上线、topic 出现、TF 树健康。 

- $\boxed{\text{nav2_system_tests}}$ :Nav2 自带,gazebo + smacplanner + DWB 端到端。 

# 9.3 Rosbag 回放

```shell
bash
ros2 bag record -o run1 /points_raw /imu/data /gps/fix /cam/image
ros2 bag play run1 --clock
ros2 topic echo /odometry/filtered --field pose.pose 
```

用 evo: [evo_ape bag run1 /gt_pose /odometry/filtered]。 

# 9.4 关键指标阈值

<table><tr><td>指标</td><td>测量</td><td>阈值(参考)</td></tr><tr><td>定位绝对位置误差 (ATE)</td><td>evo_ape vs RTK</td><td>&lt;0.1 m(人行道)/&lt;0.3 m(道路)</td></tr><tr><td>定位相对位姿误差 (RPE)</td><td>evo_rpe</td><td>&lt;1% drift / 100 m</td></tr><tr><td>规划延迟</td><td>ComputePathToPose 计时</td><td>&lt;200 ms</td></tr><tr><td>控制跟踪误差</td><td>cross-track RMS</td><td>&lt;0.1 m(Stanley基准)</td></tr><tr><td>检测召回</td><td>人工标注 IoU&gt;0.5</td><td>≥0.95(行人30m内)</td></tr><tr><td>检测精度</td><td>同上</td><td>≥0.90</td></tr><tr><td>端到端遥操作延迟</td><td>操作员握把动作→执行+视频回显</td><td>&lt;200 ms(DriveU行业基准250ms)</td></tr><tr><td>BT tick抖动</td><td>BT loop duration</td><td>std&lt;5 ms</td></tr><tr><td>MPPI频率</td><td>controller_frequency实测</td><td>≥25 Hz</td></tr></table>

# 9.5 性能基准

- 延迟剖析: ros2 topic hz/delay, tracetools LTTng trace。 

• GPU/CPU:tegrastats(Jetson)、nvidia-smi。 

- DDS: ros2 doctor、ros2 topic info -v (QoS 匹配)。 

- 回归基准库:每 commit 跑 N 段 rosbag(直道、路口、人群、雨天),自动 evo 报告。 

# Recommendations

1. MVP(2个月内,人行道机器人):Jetson Orin Nano + 16-32 线 LiDAR + ZED2/RealSense + IMU + RTK GPS。栈:Ubuntu 22.04 + ROS 2 Humble + Nav2 + FAST-LIO2 + robot_localization + Patchwork++ + YOLOv8 + ByteTrack + SmacPlanner2D + MPPI + diff_drive_controller。先在园区跑通端到端。 

2. 量产前(6个月):加入 PointPillars(3D 检测)、Trajectron++(预测)、Foxglove Bridge 监控、Open-RMF 车队、WebRTC 接管。建立至少 100 km rosbag 回归库。 

3. 道路车辆(12个月):Orin AGX 64 GB + 多相机 + 128 线 LiDAR + 4D 雷达;迁移到 SmacPlannerHybrid + Frenet planner + OSQP-MPC + Lanelet2 高精地图 + BEVFusion + GTSAM iSAM2 + ackermann_steering_controller。功能安全 ISO 26262 流程。 

4. 门槛触发动作: 

- 定位 $\mathrm{ATE} > 0.5 \mathrm{~m} / \mathrm{km} \rightarrow$ 不允许上路; 

- 行人 $30 \mathrm{~m}$ 内召回 $< 0.93 \rightarrow$ 必须重训检测; 

- 端到端接管延迟 $>250 \mathrm{~ms} \rightarrow$ 禁用 disengagement 接管模式(DriveU 行业基准); 

- cross-track RMS > 0.15 m → 重整 MPC 权重或回切 Stanley。 

5. 不要做的事:不要把 perception/planning/control 跑在同一进程;不要把 cmd_vel 设 Reliable QoS;不要跳过单元测试期望"在车上调";不要把 LIO 输出直接当 map→base_link,必须经 EKF 平滑;不要用未 IoU3D 加固的 ByteTrack 跑 3D。 

# Caveats

- 算法引文版本敏感:Nav2 参数名跨版本(Humble→Jazzy→Kilted)有小变化,本文以 Humble/Iron 为基;升级前对照 docs.nav2.org。 

- PointPillars 张量维度取自 OpenPCDet 默认;实际尺寸取决于 ROI 与 voxel 大小,KITTI 与 nuScenes 默认不同。 

- FAST-LIO2 状态维度:论文 24 维(包含 LiDAR 外参);若不估外参可降至 18 维;开源包 FAST_LIO 默认估外参。FAST-LIO2 平均 9.52 ms/scan 数据来自 IEEE T-RO 2022 论文 MulRan 数据集、i7-10700K CPU。 

- BEVFusion 工程化:开源 MIT mit-han-lab/bevfusion 在 Jetson Orin 上 FP16 优化后帧率有限;若车端算力受限可降级回 LiDAR-only + 后融合。 

- DDS 选型:Cyclone DDS 默认稳定;Fast-DDS 在大消息时偶有抖动;车队 >10 车考虑 Zenoh-router。 

- 遥操作延迟数据警示:Voysys 50 ms、Halo.Car 等多为厂商自述,学术独立测量(arXiv 2503.14186 / 2507.20438)给出更保守的 ~200 ms 量级;不要在没有独立实测的情况下复用 50 ms 类宣称。Serve Robotics 

- 法规:北京顺义、深圳坪山等地有自动配送车试点法规,跨省差异大;欧盟 GDPR 对相机回传画面有合规要求;California PUC 对 robotaxi 监管严格。 

- EKF vs Factor Graph 边界:经验法则,实际选型需评估硬件算力。Jetson Nano 跑 iSAM2 + 大型回环图可能掉帧。 

- OSQP 时间数据:1-3 ms warm-started 数据来自 Stellato OSQP 论文(Math. Prog. Computation 2020)与 Jackson 等 ICRA 2021 报告,实际跨硬件、跨问题尺寸有差异。 

- YOLOv8 INT8 数据(3.2 ms YOLOv8s,Jetson AGX Orin 32GB):来自 Seeed Studio 2023-03-30 基准;Ultralytics JetPack 6.2 文档报告 nano 变体可达 sub-3 ms。Jetson 型号、JetPack 版本、INT8 校准数据集均会影响实测。 

- 本指南不替代功能安全工作:ISO 26262 ASIL-D 道路车辆需要 STPA/FMEA、冗余架构、形式化验证,本文仅覆盖功能软件层。 