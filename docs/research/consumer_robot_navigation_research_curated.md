# 民用/消费级机器人导航技术综合研究 —— 对话记录整理

> **源文件**：`H:\逆向底盘\[OEM]\[OEM]Doc\MinerU_markdown_202605250927766_cb71f6f8.md`
> **整理时间**：2026-06-30
> **说明**：原文件为 402 行的"民用/消费级机器人导航技术：市场格局、技术现状与2024-2026发展趋势综合研究"，是研究综述而非工程对话记录。按用户要求改为"提问 → 分析/调研路径 → 调研结论"的对话形式整理。

---

## 【第一轮】2024-2026 机器人导航技术的整体市场格局与技术现状

### 1. 遇到的问题 / 想达到的目的？
想了解：到 2024-2026 年，民用与消费级机器人（扫地、配送、服务、割草、仓储 AMR）的导航技术已经收敛到什么形态？哪些技术路径正在被市场淘汰？哪些正在快速崛起？为后续 [OEM] 底盘的导航选型建立外部坐标系。

### 2. 分析 / 调研路径
按"品类 → 传感器组合 → 算法栈 → 算力平台 → 市场份额"五个维度，跨扫地机、配送车、服务机器人、割草机、仓储 AMR、伴随机器人共 6 大品类做横向对比，引用来源包括：
- Mordor Intelligence（2026-01 更新版，全球机器人吸尘器市场报告）
- Camsense（欢创）2025-09-29 港交所招股书
- TechNode、PR Newswire、BIKMAN TECH、Nuro/Serve Robotics/Pudu/Keenon/Amazon Robotics/Geek+ 官方 PR
- Nav2 官方文档、ROS 生态、Wikipedia

### 3. 调研结果 / 关键结论
**三大分层固化的技术格局已经形成：**
- **消费扫地**：LDS 三角测距 LiDAR + 3D 结构光/dToF + RGB AI 摄像头多传感器融合为事实标准（约 70% 扫地机以 LiDAR 为主感知方案，CIC 数据）。
- **商用配送/服务**：多线 LiDAR + 视觉 SLAM + IMU/UWB 融合方案为主（Pudu/Keenon 式）。
- **室外配送车**：车规级 LiDAR + 摄像头 + 雷达 + RTK GNSS，走 L4 自动驾驶路线（Nuro、美团魔袋、京东、Starship、Serve）。
- **割草机/农机**：RTK-GNSS + 视觉 + LiDAR（新增）取代埋线（Mammotion、Husqvarna、Ecovacs、Dreame）。

**2024-2026 三大可观察拐点：**
1. 旋转式 LDS 正在被 dToF 固态 LiDAR + 可升降式 LiDAR 替代（Dreame VersaLift/ProLeap、Roborock RetractSense），目标机身高度 89mm 以下。
2. VLM/VLA 大模型正式进入服务机器人：擎朗 XMAN-F1 搭载 KOM2.0 VLA；科沃斯 X8 Pro Omni 官方页明确写"VLM model" + YIKO-GPT LLM。
3. 边缘 AI 芯片格局清晰化：NVIDIA Jetson Orin/Thor 主导高端服务/配送机器人（Nuro、Serve、Amazon Robotics、Boston Dynamics、Figure 均确认采用）；Qualcomm RB3 Gen 2 (12 TOPS) 主要停留在开发板；地平线 RDK X5 (10 TOPS) 切入中低端。

**市场规模**：全球机器人吸尘器 2025 年规模 USD 62.1 亿，2031 年达 USD 132.9 亿，2026-2031 CAGR 13.52%（Mordor Intelligence）；亚太占 40.7% 份额。

---

## 【第二轮】消费级扫地机器人导航方案：6 大厂商旗舰横评

### 1. 遇到的问题 / 想达到的目的？
想知道 2024-2026 主流消费扫地机器人旗舰机型（Roborock、Dreame、Ecovacs、iRobot、Narwal、Mova/小米/360）分别用了什么主导航传感器、避障识别能力，以及关键创新点。

### 2. 分析 / 调研路径
按"厂商 → 旗舰机型 → 主导航传感器 → 避障/识别 → 关键创新"列表对照；技术报告来源 Roborock PR Newswire、Dreame 官方页、ECOVACS 官方页、BIKMAN TECH。

### 3. 调研结果 / 关键结论
| 厂商 | 旗舰机型 | 主导航传感器 | 避障/识别 | 关键创新 |
|---|---|---|---|---|
| Roborock 石头 | Saros Z70/10/10R/20 | Saros 10 RetractSense 可缩回 LDS；10R 双光 3D ToF+RGB；Z70 同 10R + 五轴机械臂 | Reactive AI 3.0 / StarSight Autonomous System 2.0 | 业界首个量产带机械臂扫地机；Saros 20 识别 300+ 种物体 |
| Dreame 追觅 | X40 Ultra/X50 Ultra | VersaLift 可升降 dToF LiDAR（89.5mm 收回）+ 3D 结构光 + RGB | AI RGB Camera + 3D Structured Light，识别 120-200+ 种物体 | ProLeap System 带"机械腿"过门槛 60mm；2024 Q4 量产 |
| Ecovacs 科沃斯 | Deebot X2/X8 Pro Omni/X11 Omni Cyclone | 方形机身 LiDAR + 前置摄像头 | AIVI 3D 3.0 由 **VLM 驱动**；YIKO-GPT LLM 语音交互 | 业内首个在产品规格页明确写出 VLM 与 LLM 的消费机器人厂商 |
| iRobot | Roomba Combo 10 Max+/j9+ | 视觉 + 红外，避免 LiDAR（被亚马逊收购后节奏变慢） | PrecisionVision AI | 2022 年被亚马逊收购后影响力下降 |
| Narwal 云鲸 | Freo X Ultra/J4 | 双 LiDAR（上+前）+ 双目 | DualFlow AI 算法 | 自清洁拖布 |
| Mova/小米/360 | 360 X100 Max/米家全能 Pro | LDS/dToF 不等，多采用 Camsense 模组 | AI 物体识别 | 高性价比中端市场 |

**核心算法**：消费级扫地机绝大多数用基于占据栅格的 2D SLAM（Cartographer 或自研变种 + AMCL）+ A* 全局规划 + DWA/弓字形覆盖路径规划，叠加 ToF/超声波/3D 结构光实时避障，加 CNN/Transformer 图像分类网络。

---

## 【第三轮】配送机器人：室内外两套技术栈

### 1. 遇到的问题 / 想达到的目的？
想知道以 Nuro、Starship、Serve Robotics、美团、京东为代表的配送机器人分别用了什么传感器、什么计算平台、当前部署规模如何。

### 2. 分析 / 调研路径
按"厂商 → 传感器套件 → 计算平台 → 部署规模"列表对照；数据源 Nuro 官方博客、Starship PR、Serve SEC 8-K、Hesai 官方 PR、TechNode 报道。

### 3. 调研结果 / 关键结论
| 厂商 | 产品 | 传感器套件 | 计算平台 | 部署规模 |
|---|---|---|---|---|
| Nuro | 第四代 Nuro Driver | 固态 LiDAR + 汽车级摄像头 + 成像雷达 | NVIDIA DRIVE Thor（1,000 TOPS, Blackwell） | 累计 170 万+英里无人驾驶；2024 业务转向 L4 软件授权；2025 Q3 与 Uber、Lucid 合作 robotaxi |
| Starship Technologies | 六轮人行道机器人 | 12 个立体相机 + ToF 摄像头 + 雷达 + 超声波 + GPS + IMU | 边缘 AI（车端自主） | 累计 1,000 万+次配送，3,000+ 机器人，8 国 300+ 站点，每天 125,000 次过马路 |
| Serve Robotics | Gen2 人行道配送车 | Ouster REV7 LiDAR + 多摄像头 + 雷达 | NVIDIA Jetson Orin（"5x more brain power"） | 目标 2025 Q3 末 1,000 台；与 Uber Eats 合作 |
| 美团 | 魔袋 20 / 无人机 | Hesai Pandar（长距）+ XT（中距）LiDAR 360° | NVIDIA DRIVE Orin（经 Pony.ai 集成） | 截至 2024 年底完成近 500 万订单；2024 年底全行业 6,000+ 配送车在 100+ 城市运营 |
| 京东 | L4 配送车 | Livox Mid-70 LiDAR（大疆旗下）+ 摄像头 | 未公开 | 已在常熟、北京亦庄、武汉部署；2025-10-27 宣布五年规划采购 300 万机器人 + 100 万辆自动驾驶车 + 10 万架无人机（**前瞻性承诺**） |
| Amazon Scout | （2022 已终止） | — | — | — |

---

## 【第四轮】服务机器人：Pudu 与 Keenon 路线对比

### 1. 遇到的问题 / 想达到的目的？
想知道以普渡 Pudu、擎朗 Keenon 为代表的服务机器人在传感器融合方案、是否已经集成 LLM/VLA 大模型、市场份额与定价如何。

### 2. 分析 / 调研路径
按厂商单独深挖：Pudu 引用 Intel RealSense 官方资料 + Frost & Sullivan《2023 全球商用服务机器人市场调研》+ 2026-04 PR；Keenon 引用 TechNode 2025-10-31、Origin of Bots。

### 3. 调研结果 / 关键结论
**Pudu Robotics**：
- 全线产品（BellaBot / KettyBot / PuduBot 2 / FlashBot / FlashBot Arm）采用自研 **PuduSLAM** 算法，融合 LiDAR + Intel RealSense 双 RGBD 深度摄像头 + 朝上摄像头（视觉 SLAM）+ UWB + IMU + 编码器。
- FlashBot Arm（2025-03 发布）首次明确"通过先进 LLM 进行自然对话与类人决策"。
- Frost & Sullivan 数据：**Pudu 以 23% 市场份额位居全球商用服务机器人第一**。
- 2026-04 PR：新一轮融资近 1.5 亿美元，估值超 15 亿美元；商业机型单价 6,500-25,000 美元（美国售价）。

**Keenon 擎朗**：
- DinnerBot T8 配 LiDAR + 2+1 双目视觉 + 3 个立体视觉传感器 + 触屏；55cm 窄道通行，0.8-1.2 m/s。
- 2025-07 发布双足人形 **XMAN-F1**，搭载自研 **KOM2.0 VLA (Visual-Language-Action) 大模型**，与香格里拉酒店、Walmart 试点。
- 配自研 KEENON 芯片（未公开具体规格）。

**其他**：Bear Robotics（被韩国 LG 注资，Servi/Servi Plus 餐厅机器人）；Aethon TUG、Diligent Robotics Moxi 在美国医院走廊基于地图运送药品/标本。

---

## 【第五轮】割草机器人："去埋线"革命已经完成

### 1. 遇到的问题 / 想达到的目的？
想知道 Mammotion、Husqvarna、Ecovacs、Dreame、EcoFlow 等割草机器人厂商用什么方案替代埋线，定位精度、坡度处理、AI 算力如何。

### 2. 分析 / 调研路径
按"厂商/型号 → 边界方案 → 定位/导航 → 关键算力"列表对比；引用 Renewable Outdoors、Mammotion 官方、Lowe's、Roborock。

### 3. 调研结果 / 关键结论
| 厂商/型号 | 边界方案 | 定位/导航 | 关键算力 |
|---|---|---|---|
| Mammotion LUBA 2 AWD / Mini AWD | 无埋线 | RTK-GNSS + 双目 3D 视觉 UltraSense AI Vision | 5 TOPS AI 芯片，识别 200+ 种障碍 |
| Mammotion LUBA 3 AWD | NetRTK (4G/Wi-Fi) + RTK + 双目 + LiDAR（新增） | Tri-Fusion positioning | 智能分区 100 区，3D lawn printing |
| Husqvarna Automower NERA EPOS | EPOS RTK（无埋线） | RTK + 边界传感 | 适合大草坪 |
| Ecovacs GOAT G1 | LiDAR + AIVI 双目视觉，无信标 | TrueMapping 2.0 | 2023 推出，持续迭代 |
| Dreame A1/A2 | 3D LiDAR + RTK + 双目 | OmniSense | 与扫地机共享 SLAM 栈 |
| EcoFlow BLADE | RTK + 视觉 | — | 高端价位 |

**关键技术指标**：LUBA 2 AWD 165W 四轮驱动，处理 80%（38°）斜坡；LUBA Mini LiDAR 版预定 2026 年发布。

---

## 【第六轮】仓储 AMR：路线收敛到自主导航 + 数字孪生

### 1. 遇到的问题 / 想达到的目的？
想知道 Amazon Robotics、极智嘉 Geek+、海柔创新 HAI、快仓 Quicktron 等仓储 AMR 当前规模、技术路线、是否已 IPO。

### 2. 分析 / 调研路径
引用 Scott Dresser (Amazon Robotics VP) 2025-07-01 官方博客、Geek+ 2025-07-09 港交所 PR、Robotics 24/7、Automation.com、ROBOTS 报道。

### 3. 调研结果 / 关键结论
**Amazon Robotics**：
- 2025 年 7 月正式跨越 **100 万台部署机器人里程碑**（覆盖全球 300+ 个履约中心，Scott Dresser 官方博客 2025-07-01）。
- 同期发布 **DeepFleet 生成式 AI 调度模型**。
- 从 Kiva AGV（二维码地标）进化到 Proteus AMR（全自主路径规划 + 动态避障，LiDAR + 摄像头 + IMU + 深度学习预测）。
- 用 **NVIDIA Omniverse/Isaac Sim** 数字孪生训练。

**极智嘉 Geek+ (2590.HK)**：
- P 系列（最大 1,200kg、4.5m/s）+ Robot Arm Picking Station（2025-10）+ Geek+ Brain 模型（万级 SKU 通用抓取）。
- 2025-07-09 **港交所 IPO**：发行价 HK$16.80/股，募资 HK$27.1 亿（约 USD 3.47 亿），香港公开超额认购 133.62 倍、国际配售 30.17 倍，市值超 HK$218 亿，**全球首家 AMR 仓储公司 IPO**。

**海柔创新 HAI Robotics**：业界首个 ACR（箱式拣选机器人）HAIPICK，年产 10,000 台，30+ 国部署。

**快仓 Quicktron**：上海，2025 在美国推出 QuickMix 套件，统一调度 G2P + QuickBin + QuickCube + 全向叉车。

**国际**：Locus Robotics、6 River Systems、Fetch Robotics（被 Zebra 收购）。

---

## 【第七轮】四足 / 伴随机器人：Unitree、Spot 的硬件与算法

### 1. 遇到的问题 / 想达到的目的？
想知道 Unitree Go2、Boston Dynamics Spot 等四足机器人的 LiDAR 配置、算力、价格、ROS 生态支持情况，以及 Boston Dynamics 2025 年的 VLM 集成进展。

### 2. 分析 / 调研路径
引用 Unitree 官方资料、Inrobots、TechEBlog、Standard Bots、Boston Dynamics 官方。

### 3. 调研结果 / 关键结论
**Unitree Go2 系列**（Air/Pro/X/EDU）：
- 售价 1,600-13,900 美元。
- 标配 Unitree 自研 **4D LiDAR L1/L2**（360°×96° 半球视场，最小盲区 0.05m）。
- EDU 版搭载 **NVIDIA Jetson Orin (40 TOPS) 或 Orin NX (100 TOPS)**。
- 支持 **ROS 2、Python SDK**；可基于 LiDAR 构建点云地图后指定路径自主巡航。

**Boston Dynamics Spot**：
- Explorer Kit ~$75,000；5 对立体相机覆盖 360°；可选 Velodyne LiDAR；IP54 防水。
- 2025 年 **Google Gemini VLM 集成升级**。

**人形机器人**：Unitree H1/G1、Figure 02、1X Neo 进入消费/家庭服务场景的早期阶段。

---

## 【第八轮】当前部署的核心导航技术（按技术分类）

### 1. 遇到的问题 / 想达到的目的？
想横向看清楚 LiDAR SLAM、视觉 SLAM、多传感器融合、室外定位、路径规划五大技术门类的现状与代表算法。

### 2. 分析 / 调研路径
按 5 大技术分类汇总代表厂商/算法/硬件。

### 3. 调研结果 / 关键结论

**8.1 LiDAR SLAM**
- 2D 三角测距 LDS（LDS04RR / LDS07RR）：Roborock S/Q 系列、Dreame、米家、360 大量采用 Camsense X1/X2/X3 模组。优点：成本低（量产数十美元）、技术成熟；缺点：机械旋转易磨损、机身高度 ≥95mm。
- 2D dToF LiDAR：Dreame X40 Pro Ultra（VersaLift, 89.5mm 收回）/X50 Ultra、Roborock Saros 10R 双光 3D ToF。Camsense 2024 H2 dToF 商业量产。
- 多线 3D 机械式 LiDAR：配送车/无人车——禾赛 Pandar（40/64/128 线）、速腾聚创 Helios/Bpearl/M1、Livox Mid-70/Mid-360（非重复扫描，半固态）、Ouster REV7（Serve Robotics 用）。
- 算法：消费级用自研 2D SLAM（基于 Cartographer/Karto）；服务/配送级用 LIO-SAM、FAST-LIO、LOAM 系变种；ROS 生态用 **SLAM Toolbox**（替代 Gmapping/Hector）。

**8.2 视觉 SLAM**
- 学术主流：VINS-Mono / VINS-Fusion / ORB-SLAM3。
- 工业代表：Pudu PuduSLAM、Starship 纯视觉 SLAM。
- RGB-D 深度相机：Intel RealSense D415/D435/D455 是服务机器人事实标准；Orbbec 奥比中光在国内替代。
- 3D 结构光：Roborock S7 MaxV/S8 系列、Dreame X40/X50 用于近距离障碍物识别（<1m，精度高于 ToF）。

**8.3 多传感器融合典型配置层级**（成本由低到高）：
- 入门扫地机：陀螺仪 + 摄像头 + 红外（<$300，如早期 360）
- 中端：单线 LDS + IMU + 摄像头（$300-700）
- 高端：LDS/dToF + 3D 结构光 + RGB AI 相机 + IMU + 多 ToF + 超声波（$1,000-2,000）
- 商用服务：LiDAR + 双 RGBD + 朝上单目 + IMU + UWB（$5,000-25,000）
- 户外 L4：多线 LiDAR（3-5 个）+ 多摄像头（8-16 个）+ 毫米波雷达 + RTK-GNSS + IMU + 热成像（Nuro/美团/京东/Starship）

**8.4 室外定位**
- RTK-GNSS：Mammotion / Husqvarna EPOS / Ecovacs / Dreame；亚厘米级精度，依赖卫星可见度。
- GPS/IMU 紧耦合：自动驾驶/配送车常规手段。
- UWB：Pudu 在密集室内场景用 UWB 提供定位冗余；机场/医院常用。
- 磁条/二维码：旧式 AGV（Kiva 早期、AutoStore 类）。

**8.5 路径规划**
- 全局：A*、Dijkstra（NavFn）、SMAC Hybrid-A*（Nav2）、State Lattice、RRT/RRT*。
- 局部：DWA、TEB、DWB（Nav2）、MPPI（基于 Model Predictive Path Integral 的 GPU 加速控制器，Nav2 2023+ 主流升级）、Regulated Pure Pursuit（4,000Hz，用于高速 AMR）。
- 学习方法：Boston Dynamics Spot 后空翻、Unitree Go2 倒立行走用强化学习；端到端学习导航在自驾突破（Wayve、Tesla FSD），消费机器人仍以模块化栈为主。

---

## 【第九轮】2024-2026 三大趋势：dToF、VLM/VLA、边缘 AI 芯片

### 1. 遇到的问题 / 想达到的目的？
想识别出对 [OEM] 底盘选型有直接指导意义的三个最大产业拐点。

### 2. 分析 / 调研路径
分别从硬件（LiDAR 形态）、软件（大模型）、算力（Edge AI SoC）三轴展开调研。

### 3. 调研结果 / 关键结论

**9.1 从 2D LiDAR 向 dToF/3D LiDAR 跃迁**
- Camsense 招股书：dToF LiDAR 2024 H2 商业化，2025 H1 线激光传感器量产，三角测距 LiDAR 收入占比逐季下降。
- Roborock Saros 10R 用"双光 3D ToF"，Dreame X50 用 "Retractable dToF Sensor"。
- 根因：机身高度限制（89mm 以下才能钻进现代低矮家具）+ 抗强光、抗反光镜的鲁棒性。

**9.2 VLM/VLA/基础模型进入机器人导航**
- 明确公开 VLM 集成的消费机器人：**科沃斯 Deebot X8 Pro Omni** 官方页"AIVI 3D 3.0 Omni-Approach Technology powered by the VLM model" + YIKO-GPT LLM；行业首次在消费机器人规格中明确写出 VLM。
- 服务机器人 VLA：**擎朗 XMAN-F1** 自研 KOM2.0 VLA，已在香格里拉、Walmart 部署；**普渡 FlashBot Arm** 明确使用 LLM 决策。
- 学术与开源映射：π0 (Physical Intelligence)、NVIDIA GR00T N1、Google Gemini Robotics / Robotics On-Device（2025-06 端侧版）、Hugging Face **SmolVLA**（450M 参数开源）、OpenVLA、Octo 等是当前 VLA 主流架构，多采用 flow matching/diffusion 输出连续动作，dual-system 架构（VLM 慢系统做规划，专门策略快系统做控制）成主流。
- 当前应用形态：消费机器人尚未把 VLA 用于底层 SLAM，而主要用于物体级语义识别 + 自然语言指令解析（如"去厨房收拾掉在地上的牛奶"）。

**9.3 边缘 AI 芯片格局**
- **NVIDIA**：Jetson Orin (Nano/NX/AGX) 是当前服务/配送/四足机器人的事实标准；Unitree Go2 EDU 用 Jetson Orin (40 TOPS) / Orin NX (100 TOPS)。**Jetson Thor**（2025-08-25 发售，开发套件 $3,499）早期客户包括 Agility Robotics、Amazon Robotics、Boston Dynamics、Caterpillar、Figure、Hexagon、Medtronic、Meta、1X、John Deere、OpenAI、Physical Intelligence。
- **NVIDIA DRIVE 系列**：Orin（用于美团魔袋 20 经 Pony.ai）、Thor（Nuro 第四代 Nuro Driver, 1,000 TOPS Blackwell）。
- **Qualcomm**：RB3 Gen 2 (QCS6490, 12 TOPS) 2024 MWC 发布；目前仍以开发板为主。早期 RB3 平台被 Anki Vector、ElliQ、Sony Aibo 使用。
- **地平线 Horizon Robotics**：旭日系列面向 AIoT，最新 **RDK X5 (Sunrise 5)** 提供 10 TOPS BPU，支持 Transformer/RWKV/Occupancy/Stereo Perception，国产消费机器人替代方案。
- **国内其他**：瑞芯微 RK3588、全志（低端扫地机大量使用）；MediaTek Genio 系列；Ambarella CV5（扫地机视觉 ISP 主流）。

---

## 【第十轮】语义导航、多机协同、云端混合等 7 项次级趋势

### 1. 遇到的问题 / 想达到的目的？
除了三大主趋势，还有哪些次级趋势值得在 [OEM] 系统中预留接口？

### 2. 分析 / 调研路径
按 Roborock / Dreame / LUBA 2 / Amazon / Starship / Mammotion / NVIDIA Omniverse 等案例逐项归纳。

### 3. 调研结果 / 关键结论

**3.4 语义导航与场景理解**
- 从"避障"演进到"懂场景"：Roborock Saros 20 识别 300+ 物体；Dreame X50 识别 200+；LUBA 2 识别 200+ 草坪外物体。
- 自动建立"无人区"（pet zones、儿童区）、识别地板类型（毛毯/瓷砖/木）切换吸力/拖布。
- 数字孪生/3D 重建：Amazon Proteus 用 NVIDIA Omniverse 训练；Roborock 在 2025 CES 称引入"Multimodal Perception 创建家庭 3D 模型"。

**3.5 多机协同与车队管理**
- 仓储 AMR 已成熟：Geek+/Quicktron/HAI 的 RCS (Robot Control System) 调度数千台机器人。
- 配送：Starship 单网 3,000+ 机器人在 8 国 300+ 站点统一调度。
- 服务：Pudu 多机互让、寻路一致性已是基本功能。

**3.6 云-端混合导航**
- 美团魔袋等配送车采用车端自主 + 云端远程接管的混合架构。
- Starship 99% 自主驾驶，远程人工监控待命接管。
- Mammotion NetRTK 把 RTK 修正信号经 4G/Wi-Fi 传输，减少卫星可见度约束。

**3.7 用户自定义约束（虚拟墙、禁区）**
- 消费机器人 App 普遍提供 No-Go Zones / Virtual Walls / Pet Zones。
- Roborock S8 MaxV Ultra 可自动建议 No-Go Zones（防止从楼梯跌落）。

**3.8 实时 3D 建图与数字孪生**
- NVIDIA Omniverse / Isaac Sim 已成为 Amazon、Figure、Apptronik 等的标准模拟训练平台。
- 消费机器人 App 普遍提供 3D 地图视图（Roborock、Dreame、Ecovacs）。

**3.9 SLAM-free / end-to-end 学习导航**
- 学术上 NoMaD、ViNT、Octo 等正在做"无地图导航"。
- 消费市场尚未规模商用——可靠性与可解释性仍是阻碍。

**3.10 动态环境与非结构化地形**
- Boston Dynamics Spot 通过强化学习获得后空翻、与轮胎摔跤等动作。
- Unitree Go2 在 IsaacLab 中训练适应崎岖地形与对抗扰动。
- LUBA 2 AWD 165W 四轮驱动，处理 80%（38°）斜坡。

---

## 【第十一轮】关键技术对比与品类选型逻辑

### 1. 遇到的问题 / 想达到的目的？
想知道：扫地机、配送车、服务机器人、割草机为什么选择各自不同的传感器组合？室内与室外导航的本质差异是什么？

### 2. 分析 / 调研路径
按"维度 → 扫地机 → 服务/配送（室内）→ 室外配送车 → 割草机"列表对比 BOM、SLAM、算力，再做归因分析。

### 3. 调研结果 / 关键结论

**不同品类导航方案对比表：**

| 维度 | 扫地机器人 | 服务/配送机器人（室内） | 室外配送车 | 割草机 |
|---|---|---|---|---|
| 主感知 | LDS/dToF + RGB | LiDAR + RGBD | 3D 多线 LiDAR + 摄像头 + 雷达 | RTK-GNSS + 视觉（+LiDAR） |
| SLAM | 2D Grid SLAM | VSLAM + LiDAR SLAM 融合 | HD Map + 实时定位 | 几何地图 + 视觉补丁 |
| 算力 | 1-5 TOPS | 5-30 TOPS | 200-1,000 TOPS | 5 TOPS |
| BOM 估算 | $300-2,000 | $5,000-25,000 | $30,000-100,000+ | $1,000-6,000 |

**为何不同品类选择不同方案：**
- 扫地机用 LiDAR SLAM 而非纯视觉：低光环境（沙发底）、夜间清扫、隐私顾虑（不传图像云端）、激光对地毯/瓷砖不敏感。
- 配送车用 GPS + LiDAR 而非纯 SLAM：户外环境无固定地标，需要绝对定位；高速场景需要长距感知；多车协调依赖统一坐标系。
- 割草机用 RTK 替代埋线：埋线成本高、维护麻烦，且大面积草坪 RTK 更便宜；视觉处理"草/非草"边界。
- 仓储 AMR 早期用二维码：环境受控、便宜可靠；新一代脱离二维码，因为多 SKU、动态布局让二维码维护成本飙升。

**室内 vs 室外导航本质差异：**
- 室内：依赖结构化地标（墙、门、家具）、依靠 SLAM 自建图、对绝对定位无需求。
- 室外：依赖全球定位（GNSS/RTK）+ 高精地图、需应对天气与光照变化、需法规允许（人行道/机动车道）。

---

## 【第十二轮】产业链格局：LiDAR 供应商与计算芯片

### 1. 遇到的问题 / 想达到的目的？
想梳理 LiDAR 供应商、计算芯片、软件栈三个产业链层级的关键玩家。

### 2. 分析 / 调研路径
按"产业链层级 → 代表厂商 → 市场份额/关键产品"列表归纳。

### 3. 调研结果 / 关键结论

**12.1 LiDAR / 传感器供应商**
- **Camsense 欢创**：扫地机 LiDAR 全球出货 #1（2024, ~50% 份额, ~800 万台）；累计出货 25M+ 单元；2025-09-29 港交所递表。
- **Hesai 禾赛**：美团魔袋、众多 robotaxi/配送车主供（Pandar/XT/AT 系列）；车规级 + 机器人级双线。
- **RoboSense 速腾聚创**：与多家 OEM/Tier1 合作，自研芯片。
- **Livox 览沃（大疆）**：京东配送车、低成本非重复扫描方案。
- **Ouster（Velodyne 合并）**：REV7 用于 Serve Robotics。
- **Sick / Hokuyo / SLAMTEC（思岚）**：工业/AMR LiDAR。

**12.2 计算芯片**
- NVIDIA：Jetson Orin/Thor 在服务/配送/四足/人形机器人主导。
- Qualcomm：RB3 Gen 2 (QCS6490, 12 TOPS) 当前以开发板为主。
- Horizon 地平线：旭日 RDK X5 (10 TOPS) 与征程 J 系列（汽车）。
- Intel RealSense：Pudu/Keenon 等服务机器人 RGBD 标配。
- Ambarella：扫地机视觉 ISP 主流。
- 国产替代：瑞芯微、全志、爱芯元智。

**12.3 软件栈**
- 开源：ROS / ROS 2 **Nav2**（100+ 公司商用）、SLAM Toolbox、Cartographer、ORB-SLAM3、Open3D。
- 商业 SLAM 中间件：Slamtec 思岚、SLAMcore、ANYbotics 提供商业授权。
- 大模型/VLA 平台：NVIDIA Isaac (Sim+ROS)、Physical Intelligence π0、Google Gemini Robotics、Hugging Face LeRobot（含 SmolVLA）、OpenVLA。

---

## 【第十三轮】仍存在的技术瓶颈、监管环境、成本趋势

### 1. 遇到的问题 / 想达到的目的？
想知道当前导航技术仍未解决的问题、监管障碍、成本下降趋势。

### 2. 分析 / 调研路径
按"瓶颈/监管/成本"三类归纳，引用 CPSC、欧盟法规、People's Daily、Mordor Intelligence、IndexBox、Indianaheadlines 等。

### 3. 调研结果 / 关键结论

**13.1 仍存在的技术瓶颈**
- **复杂动态环境的稳健性**：餐厅服务机器人在反光地砖、玻璃桌面、孩子奔跑场景仍会卡死或撞车（参见 Pudu 餐厅机器人多次卡死报道，WebProNews 2024）。
- **小物体识别**：扫地机虽然可识别 100-300 类，但仍漏检细线（充电线、藤蔓）；2024 年用户报告 Roborock 卷死绿萝（"the great plant massacre of summer 2024"）。
- **多楼层/多家庭场景**：扫地机大多 2D 地图，跨楼层需手动切换。
- **VLM 推理延迟**：当前大模型推理延迟 ~73ms（50Hz），仍需 action chunking 来掩盖（Black et al. 2025）。
- **算力 vs 功耗**：消费品需在 5W 内运行，限制大模型本地部署。

**13.2 监管环境**
- **美国**：CPSC 2024 因多起锂电火灾召回，对扫地机/配送车均加强电池安规；自动驾驶配送车在加州、得州、亚利桑那已允许部分商业运营。
- **欧盟**：电池可追溯、热安全、可回收性强制规定，合规成本上升约 15%。
- **中国**：美团/京东配送车在北京亦庄、苏州、深圳等设有试点路权；2025 People's Daily 数据显示全行业 6,000+ 车在 100+ 城市运营。
- **隐私**：欧美对带 RGB 摄像头的扫地机有数据存储顾虑，催生"无摄像头" SKU（Roborock 部分型号）。

**13.3 成本下降趋势**
- 量产摊薄 LiDAR/电池/IC 成本，使高端旗舰功能下沉到 $500-1,500（Mordor Intelligence）。
- 平均售价从 2020 年 ~$380 升至 2025 年 $430-460；$600+ 高端段从 35%（2024）增至预计 45%（2030）（IndexBox）。
- Camsense 单台 LiDAR 出厂价低于早期欧美产品 50%+（Indianaheadlines）。

**13.4 不同品类导航技术的趋同与分化**
- **趋同点**：VLM/VLA 大模型 + 多传感器融合 + Edge AI 芯片（Jetson 系或国产 NPU）成为各品类共同方向。
- **分化点**：成本结构（消费 $300-2,000、商用 $5,000-100,000+）、感知冗余度、安全等级（功能安全 ASIL/SIL）仍因品类差异显著。
- **可预期未来 2-3 年**：
  - (a) 消费扫地机普及 dToF + 可升降 LiDAR + 200+ 物体识别 + 部分支持语义指令；
  - (b) 配送/服务机器人普及 VLA 大模型 + 自然语言任务下达；
  - (c) 室外配送车的 L4 在更多中国城市与美国/中东特定区域规模商业化。

---

## 【第十四轮】选型建议（阶段一 / 阶段二 / 关键观察阈值）

### 1. 遇到的问题 / 想达到的目的？
基于上述调研结果，给出具体的消费/商用/开发选型建议，以及"什么时候进入下一代"的判断阈值。

### 2. 分析 / 调研路径
分阶段、分角色（消费选型 / 割草选型 / B 端服务 / 开发集成 / 企业部署 AMR）给出建议。

### 3. 调研结果 / 关键结论

**阶段一（立刻，2025-2026 上半年）**
- **消费选型**：购买扫地机优先考虑 **Roborock Saros 10R/Saros 20、Dreame X50 Ultra、Ecovacs X8 Pro Omni** 三款，关注 dToF/可升降 LiDAR + AI 摄像头 + 已写入产品规格的 VLM/LLM；预算 $1,500+ 时这些机型的实际体验显著超过 3 年前旗舰。
- **割草机选型**：>1/4 英亩草坪选 **Mammotion LUBA 2 AWD** 系列（RTK + 视觉），>1 英亩或大坡度选 **LUBA 3 AWD**（Tri-Fusion 含 LiDAR）；坚持不要再买埋线机型。
- **B 端服务**：餐饮/酒店选 Pudu BellaBot / Keenon T8 双供应商比价；预算允许时跟进擎朗 XMAN-F1 (KOM2.0 VLA) 与 Pudu FlashBot Arm 试点，但需注意 VLA 大模型当前仍在早期验证，不要把核心业务流程直接绑死。

**阶段二（2026 下半年-2027）**
- **开发/集成方**：把 **ROS 2 Nav2 + NVIDIA Jetson Orin (Nano/NX)** 作为默认基线；评估 Jetson Thor 用于含 VLA 推理的下一代产品；同时观察 Qualcomm RB3 Gen 2 / 地平线 RDK X5 的成本-性能更新。
- **企业部署 AMR**：等待 2025 Geek+ 上市后产品/价格透明化；与 Quicktron / HAI 比价；关注 Amazon Robotics Proteus 类自由穿行 AMR 在第三方场景的复制可能。
- **关注 VLA 大模型成熟度阈值**：当端侧 VLA 推理延迟 <30ms、参数量 ~1B 可在 <20W 跑通，且开源生态稳定（如 LeRobot SmolVLA 进入 v1）时，进入消费机器人主流的拐点将到来。

**关键观察阈值（"何时进入下一代"的信号）：**
- 当某主流扫地机厂商公开声明"端侧运行某具体名称的开源 VLA 模型（如 SmolVLA、OpenVLA）"时，行业进入下一代竞争；
- 当 dToF LiDAR 单台 BOM < $20 时，2D LDS 将快速淘汰；
- 当 NVIDIA Thor 出现在某消费扫地机/服务机器人正式规格中（目前只在 Nuro/Figure/Boston Dynamics 等高端），意味着中高端机器人算力进入 1,000 TOPS 时代；
- 当美国/欧盟出台针对人行道配送机器人的统一法规框架（目前各州各市差异极大），Starship/Serve 的扩张速度将翻倍。

---

## 【第十五轮】数据可信度声明（Caveats）

### 1. 遇到的问题 / 想达到的目的？
需要明确哪些数据/结论可信度较高、哪些应该谨慎使用。

### 2. 分析 / 调研路径
按"声明项 → 影响范围 → 可信度"列表。

### 3. 调研结果 / 关键结论

1. **VLM/VLA 在消费机器人中的"实际能力"仍受市场宣传影响**：当前能在产品规格页明确写出 VLM 名称的仅 Ecovacs（AIVI 3D 3.0 VLM）与 Keenon（KOM2.0 VLA）；Roborock、Dreame、Pudu 大多数表述为"AI-driven"，缺乏对底层模型架构、参数量、训练数据的披露，应将相关宣传以**中等可信度**对待。

2. **消费机器人的边缘 AI 芯片厂家普遍不公开**：Roborock、Dreame、Ecovacs、Narwal 等均未在官方规格页或主流评测（Tom's Guide、Vacuum Wars、TechHive、6 Months Later、RTINGS）中明确写出 SoC 厂家。本报告中所有具名的芯片采用关系，仅指 Nuro/Serve/Meituan/Unitree EDU/John Deere 等已经在 SEC 文件、官方博客或 NVIDIA 联合 PR 中明确披露的产品。

3. **市场数据存在分歧**：Mordor Intelligence（2026-01 更新）给出 2025 年规模 USD 62.1 亿、CAGR 13.52%；其他机构估算范围 USD 54-70 亿/年。本报告以 Mordor Intelligence 为优先可追溯来源；其他第三方机构（如 Intel Market Research、Coherent Market Insights）数据未与官方渠道交叉验证，应谨慎使用。

4. **京东 2025-10-27 公布的"5 年 300 万机器人 + 100 万自动驾驶车 + 10 万无人机"是前瞻性采购计划**，不应视为已完成事实。Nuro 业务重心已于 2024-09 从配送转向 L4 软件授权（与 Lucid/Uber 合作 robotaxi）。

5. **学术文献与产品落地有 1-2 年差**：本报告专注于已商用部署，未涵盖论文级研究（如 NoMaD/ViNT 等学术性 SLAM-free 导航在消费机器人的可能未来路径）。

6. **价格与具体规格随产品代次快速变化**，截至撰写日（2026-05-22）有效；3 个月内重新核验官方页与最近评测。

---

## 整理小结

本对话记录整理自研究报告 `MinerU_markdown_202605250927766_cb71f6f8.md`（共 402 行）。原报告是一篇**综述型研究文档**（不是工程对话），不包含代码、脚本或终端输出，因此本整理采用"提问 → 调研路径 → 调研结论"的对话形式，按 15 轮主题归纳：

| 轮次 | 主题 | 来源章节 |
|---|---|---|
| 1 | 市场格局总览 | TL;DR / 关键发现 1-7 |
| 2 | 扫地机旗舰横评 | 1.1 |
| 3 | 配送机器人横评 | 1.2 |
| 4 | 服务机器人 Pudu vs Keenon | 1.3 |
| 5 | 割草机去埋线革命 | 1.4 |
| 6 | 仓储 AMR 路线收敛 | 1.5 |
| 7 | 四足/伴随机器人 | 1.6 |
| 8 | 核心导航技术 5 大门类 | 2.1-2.5 |
| 9 | 三大主趋势（dToF / VLM / Edge AI） | 3.1-3.3 |
| 10 | 7 项次级趋势 | 3.4-3.10 |
| 11 | 品类选型逻辑 | 4.1-4.3 |
| 12 | 产业链格局 | 5.1-5.3 |
| 13 | 瓶颈/监管/成本 | 6.1-6.4 |
| 14 | 选型建议 | Recommendations |
| 15 | 数据可信度声明 | Caveats |

> 重要提示：原文件中所有"代码/脚本"位置均为空白——因为它是一篇研究综述而非工程实现。本整理已用"调研路径/分析方法"替代原格式中的代码/脚本环节。如需进一步将某轮次细化为可执行验证脚本（如复现 Camsense dToF LiDAR 数据采集、SmolVLA 模型跑通等），可基于本整理的结论另开任务。