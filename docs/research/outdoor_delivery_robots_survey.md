# 室外配送机器人自主导航与配送的深度技术综述（2026年版）

# TL;DR

- 室外配送机器人并非"统一物种": 路面级（Nuro / 美团魔袋 / 京东 VAN）走"汽车级 L4"路线，依赖多激光雷达 + 高精地图 + DRIVE Thor/Orin 算力；人行道级（Starship / Serve / Coco）走"低速视觉为主"路线，Starship 至今未装激光雷达，Serve 直到 Gen3 才引入 Ouster REV7 数字激光雷达。两者的感知—定位—规划栈在算法和约束上有本质差异。Awesome Robots 

- 2024-2026年的关键技术转折是"端到端AI基础模型"对模块化栈的部分替代：Nuro Driver采用统一基础感知模型+地理空间基础模型（geospatial foundation model）；Wayve、特斯拉走类似路线；而中国玩家（美团、京东）仍主要依赖LiDAR+HD Map的模块化L4栈，并通过4G/5G远程接管和"小脑"主动安全做冗余。Nuro China 

- 真正难的是"长尾"，不是平均：GPS失效（城市峡谷/桥下）、潮湿水泥、雨雪、路缘坡、半透明玻璃、电动两轮车混行——这些场景导致了Amazon Scout关停、阿里小蛮驴受困、美团魔袋20公开记录的撞车事故。技术应对依赖因子图（factor graph）优化、Velocity-Doppler雷达兜底、多帧时序融合与远程接管，而不仅仅是堆传感器。 

# Key Findings（核心结论）

1. 传感器配置存在"重感知/轻感知"两极分化：路面级配送车单车 LiDAR 数量从 3 颗（美团魔袋 20）到 7 颗（京东 VAN）不等，整车传感器接近 30-40 个；人行道机器人则以 10-12 颗相机为主，必要时加单颗 360° 激光雷达。 

2. 定位栈的事实标准是"三层冗余": RTK-GNSS 提供全局先验, IMU+轮式里程计提供高频航位推算, LiDAR/视觉到 HD Map 的扫描配准提供漂移修正。GPS 失效时由因子图优化 (GTSAM/iSAM2) 平滑跨时段约束。 

3. 高精地图正在从"人工标注 + 离线维护"转向"地理空间基础模型在线推断": Nuro 在 CVPR 2024 WAD 提出融合离线先验 + 在线感知的可扩展 HD Mapping 方案。Medium 

4. 感知主流仍是 BEV（鸟瞰图）多模态融合：PointPillars/CenterPoint（LiDAR）、YOLO 系列（相机 2D）、BEVFusion（中层融合）是事实标准。Nuro 用了"近 30 个传感器同步输入"的统一基础模型，跨任务共享 BEV 编码器。Medium 

5. 控制层算法保守：横向控制以 Pure Pursuit、Stanley、MPC 为主流；纵向以 PID + MPC 组合；ROS 2 Nav2（含 Behavior-Tree.CPP v4）已成为人行道级机器人的事实开源栈。arXiv 

6. Amazon Scout 的失败本质是"经济模型/客户价值不匹配"而非纯技术：Amazon 官方声明称"项目某些方面未能满足客户需求"，并未声称技术不可行；但其低速、单一包裹、视线内监督的形态在郊区低密度场景中边际效用低，遭遇了来自 Starship/Serve 的更聚焦解决方案的竞争。 

FreightWaves 

# Details（技术细节）

# 1. 室外配送机器人的完整自主导航技术栈

# 1.1 传感器套件架构

# 典型路面级车（以美团魔袋20为代表）：

- 3 颗激光雷达：顶部 1 颗 Hesai Pandar 系列长距 LiDAR（发布之初为 Pandar 64，64 线机械，约 200 m 探测距离），前部左右两侧各 1 颗中距 LiDAR（发布时为 Velodyne，2021 年 12 月禾赛—美团战略合作后切换为 Hesai XT 系列）。Qbit AI 

- 19颗摄像头：分布式部署，覆盖前向远焦、四角广角、侧向中距以及面向交通灯的两颗高分辨率摄像头。 

- 2颗毫米波雷达：前向中长距测速，弥补LiDAR在雨雾下的衰减。 

- 9颗超声波雷达：近场（5cm起测）泊车与防夹。 

- 整车感知范围：5 cm 到 150 m，360° 全覆盖。Pai Leiphone 

# 典型路面级车（京东 VAN 无人轻卡 2025）：

- 7颗Hesai激光雷达（3×AT128+4×FT120）+20颗摄像头+12颗毫米波雷达；Zhineng518 

- 比亚迪商用车定制线控底盘；36Kr Zhihu 

- 厂方宣称"感知性能提升 3 倍，检测范围扩大 19 倍"——这是与上一代相比的厂方口径，未独立验证。③6Kr Sina 

# 典型人行道机器人（Starship 6 轮 / 8 轮）：

• 10-12 颗摄像头（含立体相机、ToF 相机，覆盖 360°）； 

- 超声波传感器阵列（近场避障）； 

- 雷达（前向）； 

- GPS + IMU ; 

- 没有激光雷达——这是 Starship 在创立之初就坚持的工程选择，理由是 LiDAR 在低速、近场、人行道这种以视觉特征（路缘、斑马线、人行道边沿）为主的环境下成本/性能比不如多目相机 + 神经网络。 

# 典型人行道机器人（Serve Robotics Gen3，2024年发布）：

- 顶部1颗Ouster REV7数字激光雷达（360°，Ouster第二代数字ASIC）； 

- 多颗 RGB 相机 + ToF 相机（侧向、四角）； 

• NVIDIA Jetson Orin 主算力（相对 Gen2 提升 5 倍）；Electrek Futurride 

- GNSS + IMU + 轮式编码器； 

- 整车顶速 11 mph、续航 14 小时 / 48 英里。 (Awesome Robots) 

# 传感器数据流（典型 ROS 2 实现）：

```txt
LiDAR/Camera/Radar 驱动节点
↓（以 PTP/PPS 进行硬同步，时间戳精度 < 1 ms）
预处理（去畸变、运动补偿、ROI 裁剪）
↓
特征提取（CNN backbone for image, PointPillars/Voxelization for LiDAR）
↓
BEV 融合编码器（中层融合）
↓
检测/分割/跟踪/占用预测 多任务头
↓
预测（行人/车辆轨迹）
↓
规划（全局 A*/Dijkstra → 局部 NMPC 或 DWA）
↓
控制（Pure Pursuit / MPC → 线控底盘 CAN 总线） 
```

# 1.2 感知流水线

# LiDAR 部分：

- 点云预处理：去除自车回波、地面分割（RANSAC或基于角度阈值）、运动畸变补偿（用IMU高频姿态对每个点进行插值）。 

- 3D 检测：PointPillars 是工业首选——它把点云栅格化为 BEV 上的 "柱" (pillar)，每个柱内用 PointNet 提取特征，输出伪图像送 2D CNN 检测头。其他常用模型包括 CenterPoint（基于关键点）、VoxelNet/SECOND（基于体素）。Polymath Robotics 公开称 PointPillars 是其默认 LiDAR 检测后端，因为它"被广泛研究、行为稳定"，且 MMDetection3D 和 ROS 2 中开源实现众多。Nature Polymathrobotics 

- 语义分割：RangeNet++（距离投影）、Cylinder3D（柱坐标卷积）用于路缘、可行驶区域等点云级别语义。Nature 

# 相机部分：

- 2D 检测：YOLO v8/v9 系列是当下主流——加拿大 CRC-2022-00480 项目 2025 年发表的论文明确用 YOLOv9 做配送机器人的行人检测，理由是"单阶段检测器在密集场景下能同时完成区域提议和分类，不牺牲精度即可保证实时性"。arXiv 

- 2D语义分割：YOLOP（hustvl，MIR 2022）做"全景驾驶感知"，单网络同步输出目标检测、车道线分割、可行驶区域分割。GitHub 

- 3D 提升：单目深度估计（MonoDepth）或多视相机 BEV 升维（BEVFormer/BEVDet/Lift-Splat-Shoot）。 

# 多模态融合：

- 早期融合（Early Fusion）：把点云投影到图像平面或反之，在原始数据级别拼接；优点是信息保留多，缺点是对外参标定极度敏感。 

- 中期融合（BEV 统一表示）：BEVFusion 是当下事实标准。NeurIPS 2022 的 BEVFusion 论文（arXiv:2205.13790，Liu et al.）原文报告："BEVFusion improves PointPillars and CenterPoint by 18.4% and 7.1% in mean average precision (mAP) respectively, and achieves a superior performance of 69.2% mAP"；在随机丢弃 LiDAR 点的鲁棒性测试中超过所有基线 15.7%。ICRA 2023 还有 MIT HAN Lab 的独立同名论文（arXiv:2205.13542）——两者为不同团队的不同工作，名称相同需区分。 $arXiv + 3$ 

- 后期融合（Late Fusion）：各模态独立检测后做卡尔曼/IoU级别的目标关联融合；适合做安全冗余与故障隔离。 

# 跟踪与预测：

- 多目标跟踪 (MOT)：SORT、ByteTrack、OC-SORT 在配送机器人上常用，基于检测框 + 卡尔曼滤波 + 匈牙利匹配。 

- 预测：美团 2019 年在 IROS 发表《StarNet: Pedestrian Trajectory Prediction using Deep Neural Network in Star Topology》(arXiv:1906.01797)，用星形拓扑神经网络做行人轨迹交互预测，是其魔袋系列的预测后端基础。Meituan 

# 1.3 定位方法

# RTK-GNSS 主线：

- 在 RTK 浮点解或固定解可用时，水平定位精度 1-3 cm。 

- 美团、京东、Nuro在开放路面均使用基站RTK+卫星基线（NTRIP协议接收差分改正）。 

# IMU + 轮式里程计的紧耦合：

- 误差状态 EKF (Error-State EKF): 以 IMU 预积分作为预测、轮式编码器做状态校正, 附加 ZUPT (零速更新) 和非完整约束 (车体侧向速度 ≈ 0) 作为伪测量。开源实现 robot_localization (ROS 1/2 的双 EKF: local EKF 输出连续里程计, global EKF 锚定到 GPS 帧) 已成为事实标准。arXiv Mowgli 

# LiDAR 到 HD Map 的配准：

- 离线建图阶段用LOAM/LeGO-LOAM/FAST-LIO2等LIO框架建出点云地图； 

- 运行时用 NDT (Normal Distributions Transform) 或 ICP/GICP 把当前帧扫描配准到先验地图，输出 6-DoF 位姿； 

- Apollo、Autoware 都采用类似管线。 

# 视觉定位：

- Starship 使用专有的视觉 SLAM (Visual SLAM)——预先用车队进行"地图采集运行"（mapping run），离线构建带有图像特征点云的稀疏地图，运行时将相机图像与地图特征匹配实现"厘米级"全局定位；公司公开声明定位精度 "to the nearest inch"。 

Robotics & Automation News Wevolver 

- Nuro 走"端到端学习定位"—见 Nuro 官方博客《Learned Localization: Bridging the Aerial-Ground Divide》：训练两个编码器，一个吃车载 LiDAR scan，一个吃航拍 DSM（数字表面模 型）+ USDA 卫星正射影像，把二者嵌入到同一表征空间，“通过在 x/y/θ 搜索窗内做互相关求峰值”实现定位。这是“地理空间基础模型”的核心实现。Nuro 

# 因子图融合 (Factor Graph Optimization, FGO):

- 工程上越来越多企业从 EKF 转向 FGO，因为后者支持延迟测量、回环闭合、非高斯噪声鲁棒化。RTKdata 

- GTSAM + iSAM2 是开源事实标准。arXiv:2511.23017 报告：在 UrbanNav 数据集（香港城市峡谷）上，紧耦合 GNSS-IMU 因子图（含 Barron 鲁棒损失）相对标准 FGO 降低定位误差 41%，相对 EKF 在城市峡谷场景下提升更大。arXiv 

- 实际部署的混合方案：默认 robot_localization 双 EKF；遇 RTK 浮点或 GPS 失效时切换到 iSAM2 因子图，叠加 LiDAR 扫描匹配 + 回环闭合因子。Mowgli 

# 1.4 建图：HD Map 内容与生产

# HD 地图典型层次：

- 道路网络层（中心线、连接关系、转弯曲率）； 

- 车道层（车道线、宽度、变道允许性）； 

- 标志层（限速、停止、让行）； 

- 信号层（红绿灯位置、相位关联）； 

- 物理特征层（路缘、护栏、井盖、人行道边界、坡道）； 

- 语义点层（停车点、人行横道）； 

- 点云图层（用于 LiDAR 配准的精细 3D 点云，常采用八叉树或 NDT 网格压缩）。 

# 离线生产：

- 专用采图车做多次重复采集（multi-pass）→ 多次 LIO 建图后做全局 BA（捆绑调整）； 

- 大量人工标注（lane marking、curb、crosswalk）； 

- 这种"传统 HD Map"成本高、更新慢，是 Cruise/Waymo/Nuro 早期共同的瓶颈。 

# 新一代"在线推断"建图：

- Nuro 在 CVPR 2024 WAD 报告《Exploring HD Mapping that Scales》提出三种范式： 

1. 纯离线先验 + 在线变化检测； 

2. 纯在线感知预测 HD 元素； 

3. 二者融合——在线模型既消费过时离线先验又消费实时感知，类似 Mind the Map、Neural Map Prior 的思路。Nuro 称这能让先验不准时仍稳健，并降低维护频率。Nuro 

- 学术界对应工作：MapFM（arXiv:2506.15313）用基础模型编码相机图像做端到端 HD 地图生成。 $\boxed{arxiv}$ 

# 地图更新机制：

- 美团/京东依赖车队"巡检"+远程指挥中心人工干预； 

- Nuro 用变化检测系统识别离线地图与现场感知的不一致并标记；Medium 

- 实际部署中，构造区/施工路段仍是高失败率场景——这是被多次提及的"长尾"问题。 

# 1.5 路径规划：三层结构

# 全局规划（route planning）：

- 在道路图（OpenStreetMap 或厂方私有路网）上跑 A* / Dijkstra / Contraction Hierarchies； 

- 输出一系列 waypoint 与车道级走廊。 

# 行为规划（behavior planning）：

- 通常基于有限状态机 (FSM)、行为树 (Behavior Tree) 或 POMDP； 

- ROS 2 Nav2 用 BehaviorTree.CPP 库（v4）执行 XML 描述的行为树，处理"何时让路、何时穿越、何时调头"等决策；GitHub ROS 2 Documentation 

- Nuro/Waymo 用神经网络生成"类人决策", 并配上"可验证安全逻辑"作为旁路 (safety logic 旁路是 Nuro 自描述)。Nuro 

# 局部规划（trajectory optimization）：

- DWA（Dynamic Window Approach）：在速度空间采样并打分，是 ROS Nav2 的传统首选；arXiv 

- TEB（Timed Elastic Band）：把轨迹建模成可形变弹簧并做非线性优化； 

- NMPC (Nonlinear Model Predictive Control): 在预测时域上联合优化避障 + 路径跟随 + 平顺度, 《Deep Learning-Based NMPC for Local Motion Planning of Last-Mile Delivery Robot》(PMC9655314) 证明 NMPC + 语义分割可行驶区域是配送机器人人行道局部规划的有效组合, 并能从仿真"零样本"迁移到真实环境; (nih) 

- MPPI（Model Predictive Path Integral）：用采样 + 信息论权重做控制，对动力学非线性鲁棒，正在被新一代 Nav2 集成。 

# 1.6 运动控制

# - 横向控制：

- Pure Pursuit + 其变体（Adaptive、Regulated）：几何方法，计算到前视点的弧线转向角，工业最常用。arXiv:2305.20026《Regulated Pure Pursuit》给出了 Nav2 中标准实现，并指出 "DWA、Pure Pursuit、MPC 是迄今为止最常部署的路径跟踪器"。GitHub arXiv 

- Stanley 控制器：用前轴几何偏差 + 航向偏差，适合阿克曼车型。 

- MPC（基于车辆运动学/动力学模型）：在高速或非线性显著时效果优于 Pure Pursuit，但计算量大。 

- 纵向控制：PID是默认；带前馈的MPC用于平顺刹车与启停。GitHub 

- 驱动类型差异： 

- 差速驱动 (differential drive): Starship 的 6 轮、Serve 的 4 轮、几乎所有人行道机器人——左右轮独立调速实现转向，原地旋转能力强； 

- 阿克曼 (Ackermann)：Nuro R2/R3、美团魔袋 20、京东 VAN——需要前轮转向，最小转弯半径受限但高速稳定性好。 

# 2. 主要玩家的技术实现细节

# 2.1 Nuro

# Nuro Driver 系统架构：

- 已从"自研零乘客配送车"转型为"L4自动驾驶系统授权方"（2024年9月宣布）。2025年7月与Lucid+Uber联合IR新闻稿原话："Uber aims to deploy 20,000 or more Lucid vehicles equipped with the Nuro Driver™ over six years in dozens of markets around the world." 2026年Lucid向SEC提交的Form 8-K披露Uber已将购车承诺升级至"at least 35,000 Lucid vehicles"，追加投资2亿美元（累计5亿美元）。Uber+2 

- 软硬件全栈： 

- 算力平台：NVIDIA DRIVE Thor（Blackwell 架构，1 000-2 000 TFLOPS FP8/INT8）；联想为 Nuro 代工的 AD1 域控制器是首批投产的 ISO 26262 ASIL D 候选自动驾驶域控制器；CPU 内核基于 Arm Neoverse V3AE。NVIDIA Blog + 4 

- 传感器：固态 LiDAR + 自动驾驶级相机 + 成像雷达，分布式安装；"下一代"架构（2025年6月公开）外形更低矮，并加入麦克风做警报声识别（救护车、警车）以及传感器自清洁系统。Nuro NVIDIA Blog 

- 感知：统一基础模型（Unified Perception Model），Nuro 自述"消费近 30 个传感器同步输入，单一模型同时输出检测/跟踪、定位/在线建图、占用 (occupancy) / 流 (flow)”。设计原则：跨平台兼容、并行编码器、可承受单传感器故障、可与其他基础模型对接。 $Nuro + 3$ 

- 地图与定位：地理空间基础模型把车载 LiDAR 与航拍 DSM/卫星正射影像对齐——这让 Nuro 能在新地理"零样本"上路（zero-shot autonomy）。其 2026 年 3 月在东京街头测试时未用任何日本本地训练数据，公司称之为"zero-shot autonomous driving"。Nuro + 2 

- 行为：端到端 AI 基础模型 + "可验证安全逻辑"旁路。包含未受保护转弯、施工区导航、自动变道、匝道汇流、应急回退模式等能力。Nuro Nuro 

- 测试与验证：分三层——封闭场地、公开道路（用工程原型 + 安全员监督，使用"影子模式"，模型仅计算建议，不发到执行器）、大规模仿真。TechCrunch 

- 安全成绩：累计100万+英里自动驾驶里程，零自身责任事故（公司自述）。NVIDIA Blog IoT Automotive News 

# 2.2 Starship Technologies

- 舰队规模与统计（Starship 2026 年 4 月 28 日官方新闻稿，CEO Ahti Heinla 原话："Ten million deliveries means we've moved beyond proving the technology — we're now scaling it.")：累计配送 1000 万+ 单，自主行驶 2200 万+ 公里，舰队 3000+ 台，部署在 8 国 300+ 地点，累计约 2 亿次道路穿越，每日 12.5 万+ 次过街。Starship Technologies + 3 

- 机器人本体：约 25 kg 自重，载荷 9 kg，最高 6 km/h（行人速度），18 小时电池，单日行驶约 40 km；6 轮 + 摇臂转向架 (bogie)，能上下路缘。Wikipedia + 2 

- 感知与导航栈： 

- 10-12 颗相机（含立体相机与 ToF）覆盖 360°；Starship Technologies Towards Data Science 

- 无LiDAR——这是与Serve的根本性差异； 

- 雷达 + 超声波；Starship Technologies Starship Technologies 

- 公司宣称"对象检测系统 2000+ fps"—这指 GPU 推理吞吐量，不是单相机帧率。
Wevolver 

- 视觉 SLAM：基于特征边缘检测构建专有地图，定位精度公开声明 "to the nearest inch"。 

Robotics & Automation News Wevolver 

- 感知模型：拼接 10 颗相机后送 CNN 输出轴对齐边界框检测动态/静态对象——前 Starship 感知工程师在 Towards Data Science 撰文披露：「a robot has around 10 cameras covering 360 degrees around the robot. The images from cameras are stitched together and fed into a convolutional neural network (CNN) that frames all dynamic (moving and stationary) objects with axis-aligned bounding boxes.」Towards Data Science 

- 自主率：公司声明 99%+ 自主（Level 4）；剩余 1% 由 24/7 远程助手接管，使用低分辨率相机画面。Starship Technologies + 4 

- 行为约束：法律上机器人被归为"第三类道路使用者"，路权低于行人和车辆——即使在无信号斑马线上，机器人也必须让车（而车不必让机器人），这驱动了对车辆来流方向的强视觉感知需求。Starship Technologies Towards Data Science 

- 路缘识别：基于边缘特征检测 + 神经网络判断"可通行地形适宜性", 6 轮设计让机器人能爬上爬下。Wikipedia 

# 2.3 Serve Robotics (前 Postmates X)

- Gen3 平台（2024 年 10 月发布）： 

• NVIDIA Jetson Orin 算力（5× Gen2）；Electrek (Investing.com) 

- Ouster REV7 数字激光雷达 360°；(Electrek) 

- 多颗 RGB + ToF 相机；Awesome Robots 

- GPS + 超声； 

- 顶速 $11 \mathrm{mph}$ (17.7 km/h, 相比 Gen2 +60%), 制动距离缩短 $40 \%$ ; Electrek 

- 续航 14 小时 / 48 英里（约 77 km）； 

- 货舱可装4块16寸披萨（+15%体积）。SmallBizTechnologyInvesting.com 

- 运营数据：舰队 2000+ 台，月均行驶 100 万英里，月均图像/点云样本 1700 亿，订单完成率 99.8%。Awesome Robots 

- 方法论：典型模块化 L4 栈，但用基础模型替换部分感知模块。CEO Ali Kashani 表述："running 5 times more AI and slashing costs by half is a true engineering feat." Electrek Futurride 

# 2.4 美团 (Meituan) — 魔袋系列

- 历史脉络：小袋（2018，Jetson AGX Xavier，NVIDIA 中国官方博客有夏华夏背书：「我们期待利用 Jetson AGX Xavier 强大的 AI 功能来提升小袋自主配送机器人的功能」）→魔袋 20（2021 年 4 月发布）→与毫末智行联合量产。CSDN + 2 

- 魔袋 20 关键参数：长 2450 mm，载重 150 kg，货箱 550 L，最高 45 km/h（实际限速 20 km/h），续航 120 km。Baidu Baike + 4 

- 传感器（多源交叉证实）：3 LiDAR + 19 摄像头 + 2 毫米波雷达 + 9 超声波 ≈ 30 + 传感器。
Chinaautoms + 2 

- 顶部主激光雷达：发布之初为Hesai Pandar 64（64线机械，约 $200\mathrm{m}$ 探测）；Qbit AI 

- 前侧补盲：发布时为 Velodyne，2021 年 12 月与 Hesai 战略合作后切换为 Hesai XT 系列中距固态 LiDAR； 

- Hesai 官方公告确认了"Pandar series long-range lidar and XT series medium-range lidar"组合，"为 360 度感知方案消除所有盲区"。Hesai Technology 

- 算力：上一代小袋公开使用 Jetson AGX Xavier（NVIDIA 中国博客有夏华夏背书）；魔袋 20 公开材料只说"几百 TOPS"，并未公开切换到 Orin 的声明。CSDN 

- 5重安全保障体系（夏华夏陈述，搜狐、量子位现场报道）： 

1. L4 自动驾驶； 

2. 后台安全员通过 4G/5G 接管，~100 ms 内收到 360° 视频，下行指令~20 ms 抵达；Chedongxi + 2 

3. "小脑系统"——"一套独立、更可靠的自动驾驶系统。如果自动驾驶系统的传感器漏掉了部分场景，并且威胁到行驶安全，小脑系统的主动安全模块会介入，并及时刹停"; Sohu Chedongxi 

4. 被动安全：前保险杠碰撞触发自动刹停；Qbit AI Leiphone 

5. 近场安全员紧急停车按钮。Qbit AI 

- 预测算法：StarNet（IROS 2019，arXiv:1906.01797）做行人轨迹星形拓扑预测。 

- 中国城市场景挑战：电动两轮车混行、湿水泥、施工等场景。澎湃新闻、新出行、汽车之家等独立媒体记录的魔袋20公开撞车事故共2起：2021年10月在北京顺义白马路口与私家车相撞（交警认定美团全责）；2022年6月在同地追尾公交车。这暴露了在非机动车道上L4路权的法规真空与感知长尾。Maiche ThePaper 

- V2X 与远程：单车装 6 个 4G 调制解调器以保证不同运营商覆盖下的远程链路（夏华夏在 china.org.cn 访谈中披露：“combines six 4G chips to send information back to the control center to ensure remote monitoring”）；5G 普及后切换到 5G/4G 多链路融合。China 

# 2.5 京东物流 (JD Logistics)

- 第五代智能快递车 (2020 常熟首发)——孔旗在公开访谈中描述："一个 16 线激光雷达加 4 个硬件同步的 360 度摄像头，另外还有 4 个半固态激光雷达组成的 360 无盲区的传感器方案，外加两个高清红绿灯摄像头": Zhihu 

- 1×16线机械LiDAR + 4×半固态LiDAR + 4×硬件同步360°相机 + 2×高清交通灯相机； 

- 半固态 LiDAR 为 Livox Mid-70（Livox 自有案例研究确认："the JD logistics vehicles are equipped with... the Livox Mid-70 LiDAR system... multiple Mid-70 sensors can be connected in series for $100\%$ coverage without blind spots around the entire 

vehicle body.") ——非重复式扫描，多个 Mid-70 串联可实现 $360^{\circ}$ 无盲区；(livoxtech)
Livox 

- 算力公开为"自研计算单元 + 自动驾驶系统", 能耗"仅相当于一只普通灯泡"-孔旗访谈表述。Zhihu 

- 2024 年第六代 / "感知大模型": JD 自述"检测范围扩大 19 倍、感知性能提升 3 倍", 2024 年 618 期间在近 30 城常态化运营, 配送站一小哥一无人车的"人机 CP"模式。IT之家 Chinaagv 

- 京东物流 VAN 无人轻卡 (2025 年 7 月发布)： 

- $24\mathrm{m}^3$ 载货空间，载重 $1000\mathrm{kg}$ ，最高 $60\mathrm{km / h}$ ，续航 $400\mathrm{km}$ ；③ $6\mathrm{Kr} + 2$ 

- 7颗Hesai激光雷达 $= 3 \times$ Hesai AT128 + 4×Hesai FT120 + 20摄像头 + 12毫米波雷达；Zhineng518 + 2 

- 比亚迪定制线控底盘；全冗余车规级设计（制动、转向、通讯、电源）； $36\mathrm{Kr} + 3$ 

- 厂方称比传统 4.2 米货车节省约 60% 运营成本；Cehome 36Kr 

- 在30城试运营，2026年规划1000+台规模化部署。③6Kr Sina 

- 独狼 6.0 智能配送车：L4，60 km/h，1 000 kg 载重，4 m³ 货箱，160 km 续航——具体传感器型号官方未公开。Ofweek Sina 

# 2.6 Amazon Scout (2019-2022, 已关停)

- 历史：2019年华盛顿州 Snohomish县首发，扩张至加州 Irvine、佐治亚 Atlanta、田纳西 Franklin；起源于2017年低调收购的 Dispatch 公司。Wikipedia The Robot Report 

- 配置：6 轮人行道机器人，配相机 + ML 导航（Amazon 自述"GPS 在郊区不够精细可靠"）；每辆车在测试期由 "Scout Ambassador" 人员陪同。Wikipedia TechCrunch 

- 关停：2022年10月停止现场测试，约400人团队解散——Amazon发言人Alisa Carroll声明："During our Scout limited field test, we worked to create a unique delivery experience, but learned through feedback that there were aspects of the program that weren't meeting customers' needs." (Supply Chain Dive + 2) 

- 真正原因（综合 The Robot Report、TechCrunch、Bloomberg 报道）： 

- 郊区低密度配送的经济模型边际效用低； 

- 单包裹/低速/视线内安全员意味着规模化成本下不去； 

- 与 Starship/Serve 的竞争中 Scout 缺乏聚焦——Amazon 还在同期收购 iRobot（17 亿美元）和投资 Zoox，资源分散；The Robot Report 

- 2022 年 Amazon 整体业绩放缓后对实验性项目的财务忍耐度下降。 (FreightWaves) 

- 技术教训：郊区上下坡 driveway、四季草地/落叶/积雪、入户最后 10 米等场景的长尾远比城市人行道更深。 

# 3. 室外机器人导航的关键技术挑战

1. GPS 拒止环境：城市峡谷、桥下、树荫——典型对策是切换到 GNSS+IMU+LiDAR/视觉的紧耦合因子图（arXiv:2511.23017 在 UrbanNav 上验证 41% 误差降低）。Nuro 的地理空间基础模型让 LiDAR 与航拍图像匹配，规避了对实时卫星可见性的依赖。arXiv 

2. 动态障碍物避障：行人、自行车、宠物、其他机器人——主流方案是 BEVFusion + ByteTrack/OC-SORT + 轨迹预测（StarNet / Trajectron++）+ NMPC 局部规划。Starship 的"awareness bubble"将"有物体在侧—减速""有物体在前—停止"作为硬规则，这在低速人行道场景下可靠性高。Starship Technologies 

3. 天气： 

- 雨：LiDAR 出现伪点（rain return），需要时序滤波；相机有镜面反光。 

- 雪：LiDAR 信号衰减；轮式里程计在雪地打滑。Starship 公开称会在重大降雪时暂停服务直到人行道被清扫。Starship Technologies 

- 雾：LiDAR 衰减剧烈；毫米波雷达兜底。 

- 强光直射：相机 HDR + 自动曝光是必备；Nuro 在下一代架构中加入了传感器自清洁系统。 

4. 地形：路缘、坡道、坑洼、草地/泥土过渡——Starship 6 轮 + 摇臂 bogie；Serve Gen3 加入悬挂系统并采用更大轮径。阿里小蛮驴 2022 年在河南大学因未识别施工湿水泥地面而陷车，是这一长尾问题的典型案例。Xiaomi 

5. 交通交互：过马路、让车、识别交通灯——Starship 在地图上预定义穿越点 (crossing points), 机器人只在批准的过街点穿越；魔袋 20 的 2 颗专用红绿灯相机做远距高分辨识别；Nuro 用基础模型做 "right-of-way" 推理。Starship Technologies 

6. 长程导航 vs 局部机动：长程依赖 HD Map + RTK；近场依赖局部代价图（costmap）与避障。 

7. 人行道 vs 机动车道：见第 6 章对比。 

8. 夜间与低光：相机依赖外部照明 + ISP 的低光增强；ToF 与 LiDAR 在夜间反而表现稳定（不依赖环境光）。Starship 默认"日出到日落"运营。Wevolver 

9. 长距离定位漂移：LIO 系统普遍漂移 0.5-2% of distance traveled；通过 GPS 锚定或回环闭合修正，因子图框架内回环闭合是标准操作。 

10. 地图新鲜度：构造区、新装路桩、临时围栏——Nuro 的"变化检测"系统和京东"道路巡检 + 地图实时更新"运营体系是工业做法。Sznews 

# 4. 传感器融合技术细节

# 4.1 LiDAR + 相机融合层级

- Early Fusion：例如 PointPainting——把图像语义分割结果"涂"到点云上再做 3D 检测。简单有效但对外参敏感。 

- Mid-level / BEV Fusion : BEVFusion 是标杆——两条独立编码路径在 BEV 空间汇合，多任务头共享 BEV 特征。Nuro 的统一感知模型即此范式的工业级实现。 

- Late Fusion：各模态独立输出对象列表，再做加权关联。优点：故障隔离强（任何一路失效不致命）；缺点：失去信息互补。 

# 4.2 GPS / IMU / 轮式里程计 / LiDAR / 视觉的滤波融合

- EKF：标准方案，robot_localization 的双 EKF 拓扑（local EKF 输出连续 odom→base_link；global EKF 输出 map→odom 通过 GPS 锚定）已是 ROS 2 事实标准。Mowgli 

- UKF：在强非线性（如快速横摆）时优于 EKF，但计算量略大。RTKdata 

- 粒子滤波 (Particle Filter)：多假设定位（如 AMCL）在已知地图下的事实标准。RTKdata 

- 因子图优化 (FGO)：iSAM2 增量优化让因子图可在线运行；GTSAM 是事实开源标准。FGO 优势：天然支持延迟测量、回环、非高斯噪声鲁棒化（如 Barron loss、M-estimator）。RTKdata arXiv 

# 4.3互补关系

- LiDAR 强 / 相机弱：3D 几何精度、夜间、低纹理。Robotics & Automation News 

- 相机强 / LiDAR 弱：语义（颜色、文字、交通灯状态）、远距（>100 m 时相机像素 < LiDAR 点数）。 

- 毫米波雷达强：直接 Doppler 速度、雨雾穿透；弱点：角分辨率低。Robotics & Automation News
Robotics & Automation News 

- 超声波：近场（<3 m）泊车与防夹。DPV transportation 

# 4.4 时序同步

- 硬件 PTP (IEEE 1588) 或 PPS（脉冲秒同步）让所有传感器共享 <1 ms 时间戳精度； 

- 软件层 ROS 2 通过 message_filters::TimeSynchronizer 做近邻时间匹配； 

- Nuro在其统一感知模型中明确强调"同步输入"为前提； 

- 工程经验：时间戳漂移是 ROS 2 系统中最常见的"幽灵故障"来源（OXMaint 2026 年报告将其列为配送机器人车队的主要可观测性维度）。 

# 5. 软件架构

# 5.1 ROS / ROS 2 使用

- 人行道机器人（Starship 早期、Serve、众多创业公司）几乎全在 ROS 2 上，Nav2 是事实标准导航栈： 

- 全局规划器：NavFn (Dijkstra)、SmacPlanner (A*/Hybrid A*); 

- 控制器：DWB (DWA 改进版)、TEB、Regulated Pure Pursuit、MPPI； 

- 行为树：nav2_bt_navigator + BehaviorTree.CPP v4，从 XML 加载行为树，运行时可视化用 Groot2；ROS+2 

- 生命周期管理：Lifecycle Nodes 让节点可启停可重配置； 

- 中间件：DDS (Fast DDS 默认，Cyclone DDS 可选)。 

- 路面级 L4（Nuro、Waymo、Cruise、京东 VAN）多用 ROS 启发的自研中间件（如 Apollo CyberRT），原因是 ROS 2 在确定性实时与安全认证（ISO 26262/SOTIF）方面仍有差距。 

# 5.2 实时性

- 控制环路100-500 Hz（PID/MPC在MCU或实时Linux上）； 

- 感知推理 10-30 Hz（GPU/Orin/Thor）； 

- 规划 5-20 Hz； 

- 优先级与 CPU 隔离（cpuset/cgroup）、PREEMPT_RT 内核或 QNX 是常规手段。 

# 5.3 安全监控与降级

- Nuro 下一代加入麦克风做警报声识别；NVIDIA Blog 

- 美团"小脑系统"独立感知—独立刹停； 

- Serve "fail-safe mechanical braking" 物理冗余；(Investing.com) 

- 远程安全员是所有玩家共有的最后兜底。 

# 5.4 远程接管

- 上行：传感器数据（视频、点云压缩后）经4G/5G/5GNR-V2X上传； 

- 下行：方向、速度、应急刹停指令； 

- 端到端目标延迟：5G上行≤100 ms、下行≤20 ms（美团公开数据）；(arxiv) 

- arXiv:2507.20438 在明尼阿波利斯实测发现，商用 5G 上行延迟不稳定，是当前 ToD（Tele-operated Driving）的主要瓶颈； 

- 京东宣称单个远程安全员可同时监管50台运行中的配送机器人。TechCrunch 

# 5.5 OTA 升级

- 行业普遍采用A/B双分区固件 $+$ 增量包 $+$ 回滚机制； 

- Nuro 强调其 DRIVE Thor + DriveOS 软件定义架构支持持续可升级（continuously upgradable）。 

# 5.6 仿真与测试

- NVIDIA Isaac Sim：物理真实、渲染逼真，配合 Isaac Lab 做端到端 RL 训练； 

- CARLA：开源城市仿真，是研究界标杆； 

- 私有仿真：Nuro 公开称"在仿真中重放真实数据 + 边缘案例评估"；Waymo 的 SimulationCity 类似；Nuro Self Drive News 

- 影子模式 (Shadow Mode)：上路时人工驾驶，AI 在后台运行但不接管，对比 AI 决策 vs 人类决策——Nuro 在日本东京 2026 年 3 月测试就用了此方法。TechCrunch 

# 6. 人行道机器人 vs 路面级配送车对比

<table><tr><td>维度</td><td>人行道机器人(Starship/Serve)</td><td>路面级配送车(Nuro/美团/京东)</td></tr><tr><td>速度</td><td>4-11 mph (6-18 km/h)</td><td>25-45 mph (40-72 km/h)</td></tr><tr><td>重量</td><td>25-45 kg</td><td>500-2 500 kg</td></tr><tr><td>法律地位</td><td>行人/“非机动车”/特殊类别</td><td>机动车(低速L4)</td></tr><tr><td>LiDAR</td><td>0-1颗(Starship无;Serve Gen3有Ouster REV7)</td><td>3-7颗(混合长/中/短距)</td></tr><tr><td>相机</td><td>10-12颗</td><td>19-20+颗</td></tr><tr><td>计算</td><td>Jetson Orin级(~200 TOPS)</td><td>DRIVE Orin/Thor级(254-2000 TOPS)</td></tr><tr><td>路权与让让规则</td><td>让所有人("第三类道路使用者")</td><td>与机动车相同,需遵守交规</td></tr><tr><td>制动距离</td><td>1-3m(典型6km/h)</td><td>10-30m(典型45km/h)</td></tr><tr><td>主要风险</td><td>撞行人/自身被偷/上下路缘失败</td><td>与车辆碰撞/误识别红绿灯/横穿过马路决策</td></tr><tr><td>算法复杂度焦点</td><td>行人意图预测、路缘检测、地形通过性</td><td>车流让让、未受保护转弯、长尾物体</td></tr><tr><td>监管批准</td><td>多州/市级法规("个人配送装置PDD"立法)</td><td>国家级FMVSS/中国CMP/路权立法</td></tr></table>

# 7.AI/深度学习的角色

# 7.1 目标检测

- 2D 图像：YOLO 系列（v8/v9/v10）是工业首选；CenterNet、DETR 在精度敏感场景使用。 

- 3D 点云：PointPillars（Polymath Robotics 默认）、CenterPoint、TransFusion；最先进的 BEVFusion 系列模型在 nuScenes 上 mAP 69.2%（NeurIPS 2022 BEVFusion 原文报告）。 

Polymathrobotics arXiv 

# 7.2 语义分割

- 2D：YOLOP、PSPNet、Mask2Former用于车道线、可行驶区域、人行道边界。 

- 3D：RangeNet++、Cylinder3D、PolarNet用于点云级语义。Nature 

- 配送机器人专用：PMC9655314 报告的 NMPC + 语义分割可行驶区域，从仿真"零样本"迁移到真实人行道。 

# 7.3 行为预测

- 美团 StarNet（IROS 2019）； 

- 学界主流：Trajectron++、AgentFormer、MultiPath++； 

- Nuro 的统一基础模型直接输出预测层，与检测/跟踪共享 backbone。 

# 7.4 端到端 vs 模块化

- 模块化（Waymo 大部分历史、所有中国玩家）：可解释、易调试、安全验证容易、但堆叠复杂； 

- 端到端基础模型（Wayve、Nuro 2024 后、特斯拉 FSD v12+）：单模型从感知到规划，依赖大数据；Nuro 声明这让其在东京"零样本"上路（"zero-shot autonomous driving"）。 

- 混合（Nuro 实际做法）：端到端 AI + 可验证安全旁路（rule-based safety bypass）。 

# 7.5 基础模型 / VLM 集成

- Nuro 公开称使用"地理空间基础模型"做地图先验，并产生"human-like driving decisions coupled with natural language reasoning"; Nuro 

- 学术界：MapFM (arXiv:2506.15313) 用基础模型做 HD 地图生成；DriveGPT、DriveVLM 等仍主要在研究阶段。 

# Recommendations（建议）

给关注配送机器人技术选型的读者（按角色分层）： 

# 1. 如果你在做创业或概念验证（POC）：

- 起步建议人行道型 + ROS 2 + Nav2 + Jetson Orin + 单颗 Ouster/Hesai 360° LiDAR + 多目相机； 

- 用 PointPillars + YOLOv9 + Regulated Pure Pursuit 这套"经过广泛验证"的栈作为基线,避免一上来就追端到端； 

- 仿真用 Isaac Sim 或 CARLA。 

- 触发升级的指标：当 $99\%+$ 自主率成为瓶颈、单车日运营成本占订单价 $>30\%$ 时，才考虑切到BEVFusion/端到端模型。 

# 2. 如果你在路面级 L4 配送方向：

- 算力直接上 NVIDIA DRIVE Orin（短期）或 Thor（中期）； 

- LiDAR 套件采用"1×长距机械/转镜（200 m+）+ 多颗中距固态（XT/AT128/FT120/Mid-70）补盲"; 

- 必须从一开始就设计独立的"小脑/影子安全栈"-美团的事故案例证明，没有独立硬件刹停回路的"伪L4"在真实路况下成本极高。 

- 触发暂停部署的红线：年化100万公里以下出现2次以上自身责任事故，必须停服回滚。 

# 3. 如果你是城市/监管方：

- 学习 Estonia / 英国 Milton Keynes / 美国 PDD 立法的做法，把"机器人路权"明确化（人行道使用、过街规则）； 

- 要求厂方提交"小脑/独立安全通道"的设计文档作为运营前置条件； 

- 要求实时遥测数据的可监管接口（5G + 标准协议）。 

# 4. 如果你做技术研究：

- 最未充分研究的"长尾"是湿地/雪地的多模态融合鲁棒性和电动两轮车混行下的意图预测——这两类场景中外开源数据集贫乏，发表空间大。 

# Caveats（注意事项与不确定项）



1. Nuro 在 2024 年 9 月正式宣布从"自营配送车"转型为"自动驾驶系统授权方"——本报告中关于"Nuro 配送车"的描述更多是其历史 R2/R3 平台；当前的 Nuro Driver 主要授权给 Lucid 等 OEM 用于 robotaxi 和乘用车。配送场景在 Nuro 战略中已退居次要。 





2. 魔袋 20 的 NVIDIA Orin 化未经美团官方确认：可公开验证的仅有上一代小袋使用 Jetson AGX Xavier。任何"魔袋 20 已切换到 Orin"的说法均无第一手来源。 





3. 京东"独狼6.0"的具体传感器型号未公开披露；网上流传的"7 LiDAR + 11相机"说法实际属于京东VAN无人轻卡（ $3 \times$ Hesai AT128 + $4 \times$ Hesai FT120 + 20摄像头 + 12毫米波）的混淆。 





4. Starship "99% 自主率"是公司自我口径；不同地点、不同天气下实际数据可能差异显著，独立审计数据未公开。 





5. Serve "99.8% 完成率"是订单完成率而非自主率——这两个指标常被混淆。 





6. 美团魔袋 20 撞车事故的准确数量：依据澎湃新闻、新出行、汽车之家等独立媒体记录，公开记录共 2 起（2021-10 北京顺义白马路口撞私家车，交警认定美团全责；2022-06 同地追尾公交车）；并非数十起。但这两起的传播效应表明，路权界定与场景长尾对路面级 L4 配送是真正的工程瓶颈。 





7. BEVFusion 命名冲突：NeurIPS 2022 的 BEVFusion (arXiv:2205.13790, Liu et al.) 与 ICRA 2023 的 BEVFusion (arXiv:2205.13542, MIT HAN Lab Liu et al.) 是两个不同团队的不同工作，仅是命名相同；引用时需区分。 





8. Amazon Scout 关停原因：Amazon 官方仅用"未满足客户需求"的模糊措辞；本报告对"经济模型边际效用低"的解释是综合分析师与媒体观点的二次推断，非官方表述。 





9. 5G 远程接管的实测延迟与厂方承诺存在差距：arXiv:2507.20438 在 Minneapolis 的实测显示，商用 5G 上行延迟波动较大，难以稳定在 100 ms 以下。 





10. 行业进入门槛与生存率：Coco Robotics、Tortoise、Kiwibot、Cartken 等众多人行道机器人公司未在本报告详述；其技术栈与 Starship/Serve 总体相近，但商业化进度差异大。 





11. 本报告所述时间点：截至 2026 年 5 月 23 日；DRIVE Thor 在 Nuro 项目上的实际投产尚未公开确认，部分内容为厂方 2024-2025 公告。 

