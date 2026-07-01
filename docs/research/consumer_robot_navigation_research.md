# 民用/消费级机器人导航技术：市场格局、技术现状与2024-2026发展趋势综合研究

# TL;DR

- 导航技术正在分层固化：消费级扫地机器人以 LDS 三角测距 LiDAR + 3D 结构光/dToF + RGB AI 摄像头的多传感器融合成为事实标准（约 70% 扫地机以 LiDAR 为主感知方案，来源：欢创科技招股书引用 CIC 数据）；商用配送/服务机器人以多线 LiDAR + 视觉 SLAM + IMU/UWB 的 Pudu/Keenon 式融合方案为主；室外配送车（Nuro、美团魔袋、京东、Starship、Serve）以车规级 LiDAR + 摄像头 + 雷达 + RTK GNSS 走 L4 自动驾驶路线；割草机/农机以 RTK-GNSS + 视觉 + LiDAR(新增) 取代埋线。 

- 2024-2026 三大可观察拐点：(1) 旋转式 LDS 正被 dToF 固态 LiDAR + 可升降式 LiDAR (Dreame VersaLift/ProLeap、Roborock RetractSense) 替代以降低机身高度至 89mm 以下；(2) VLM/VLA 大模型正式进入服务机器人——擎朗 XMAN-F1 公开搭载自研 KOM2.0 VLA 大模型，科沃斯 X8 Pro Omni 官方页明确标注"VLM model"与 YIKO-GPT LLM；(3) 边缘 AI 芯片格局清晰化——NVIDIA Jetson Orin/Thor 主导高端服务/配送机器人（Nuro、Serve、Amazon Robotics、Boston Dynamics、Figure 均已确认采用），Qualcomm RB3 Gen 2 (QCS6490, 12 TOPS) 主要停留在开发板，地平线旭日 RDK X5 (10 TOPS) 切入中低端 AIoT 机器人。TechNode + 2 

- 决策性结论：若选型对象是消费级清洁/割草机器人，应优先选择已搭载 dToF 或可升降 LiDAR + AI VLM 识别的 2025/2026 旗舰（Roborock Saros 10R/20、Dreame X50 Ultra、Ecovacs X8 Pro Omni、Mammotion LUBA 3）；若是 B 端服务/配送应用，应跟随 Pudu/Keenon 的 LiDAR+VSLAM 双冗余 + 大模型决策路线；面向开发或工业部署，ROS 2 Nav2 已是全球 100 多家公司在用的生产级开源栈，配 NVIDIA Jetson Orin (NX/AGX) 是当前性价比最高的硬件平台。Nav2 

# 关键发现 (Key Findings)

1. 扫地机器人是导航技术消费化最彻底的赛道。据 Mordor Intelligence（2026 年 1 月更新版）数据，全球机器人吸尘器市场 2025 年规模 USD 62.1 亿，预计 2031 年达 USD 132.9 亿，2026-2031 年 CAGR 13.52%。亚太占 40.7% 份额（2025），中国厂商（石头、追觅、科沃斯、云鲸、小米、360）凭借 Camsense（欢创）等本土 LiDAR 供应商建立了全球性的成本优势。 

Camsense 2024 年扫地机 LiDAR 出货占全球 50%+（约 800 万台）。Mordor Intelligence iTiger 

2. 激光雷达在消费机器人中的代际跃迁正在发生。LDS 三角测距 LiDAR（机械旋转、用于 2015-2024 主流产品）正被两种新形态替代：(a) dToF 固态/半固态 LiDAR（更高精度、抗强光、更小盲区）；(b) 可升降/可缩回式 LiDAR（Dreame ProLeap/VersaLift、Roborock 

RetractSense)，使机身高度降至 89.5-89mm，可钻入家具底部。Camsense 招股书显示，其 dToF LiDAR 已于 2024 H2 商业化量产，2025 H1 线激光传感器开始量产，三角测距 LiDAR 收入占比已开始下降。iTiger 

3. 服务机器人开始把 LLM/VLM 装进机器人。擎朗 KEENON 在 2025 年 7 月发布的人形 XMAN-F1 搭载自研 KOM2.0 VLA (Visual-Language-Action) 大模型，并已在香格里拉酒店和 

Walmart 部署试点（来源：TechNode, 2025-10-31）。普渡 Pudu FlashBot Arm（2025-03 发布）明确说明"Leveraging advanced large language models"进行决策。科沃斯 Deebot X8 Pro Omni 官方页直接写明"AIVI 3D 3.0 Omni-Approach Technology powered by the VLM model"以及"YIKO-GPT" LLM 用于语音交互——这是消费级扫地机首次公开把 VLM 写入产品规格。TechNode + 2 

4. 配送机器人在算力上集中迁移到 NVIDIA。Nuro 第四代 Nuro Driver 公开确认采用 NVIDIA DRIVE Thor (Blackwell 架构, 1,000 TOPS), 传感器套件含固态 LiDAR、汽车级摄像头与成像雷达, 并构建了"in-house geographic foundation model"用于车道与右行权识别（来源: Nuro 官方博客 2024-03、2025-06）。Serve Robotics Gen2 在 SEC 8-K 投资者材料中确认 Jetson Orin + Ouster REV7 LiDAR, 目标 2025 Q3 末扩到 1,000 台车队。美团魔袋 20 使用 Hesai Pandar + XT 系列远中近距 LiDAR 组合, 并经 Pony.ai 集成 NVIDIA DRIVE Orin 域控制器（来源: 禾赛官方 PR、TechNode 2023）。京东 L4 配送车采用 Livox Mid-70 (大疆旗下) LiDAR, 硬件成本相比传统方案降低 50% 以上。 $\text{sec} + 2$ 

5. 室外割草机器人完成"去埋线"革命。Mammotion LUBA 2/3、Husqvarna NERA EPOS、Ecovacs GOAT、Dreame A1 等均改用 RTK-GNSS + 双目/AI 视觉 + (LUBA 3 新增) LiDAR 的"Tri-Fusion"定位方案，定位精度达厘米级，slope 处理能力达 80%（38°）。LUBA 2 AWD 集成 5 TOPS AI 芯片实现 200+ 种障碍物识别，LUBA Mini LiDAR 版预定 2026 年发布。 

6. 仓储 AMR 路线已收敛到自主导航 + 数字孪生。Amazon 自 2012 收购 Kiva 起到 2025 年 7 月正式跨越 100 万台部署机器人里程碑（来源：Scott Dresser, VP Amazon Robotics, aboutamazon.com, 2025-07-01："We've just deployed our 1 millionth robot... This milestone robot was recently delivered to a fulfillment center in Japan, joining our global network that now spans more than 300 facilities worldwide.")，并同步发布 DeepFleet 生成式 AI 调度模型；其旗舰 Proteus AMR 已实现脱离磁条/二维码导航，通过 Isaac Sim 和 Omniverse 训练。极智嘉 Geek+ 于 2025-07-09 在港交所 IPO，发行价 HK$16.80/股，募资 HK$27.1 亿（约 USD 3.47 亿），市值超 HK$218 亿，香港公开发售超额认购 133.62 倍、国际配售 30.17 倍（来源：Geekplus 官方 PR），是全球首家 AMR 仓储公司 IPO；快仓推出 QuickMix 软件平台统一调度多类型机器人；海柔创新 (HAI) 以箱式 ACR 机器人差异化，全球已出货 30+ 国，年产能 10,000 台。ROBOTS + 4 

7. 开源导航栈 ROS 2 Nav2 成事实标准。Nav2 被 100+ 公司用于生产部署，提供 NavFn/SMAC（Hybrid-A*）全局规划、DWB/MPPI/RPP 控制器、AMCL/SLAM Toolbox 定位与行为树（Behavior Tree）orchestration（来源：Nav2 官方文档）。Nav2 OXMaint 

# 详细分析 (Details)

1. 市场细分与代表性产品 

1.1 家用扫地机器人 (Robot Vacuum) 

<table><tr><td>厂商</td><td>旗舰机型(2024-2026)</td><td>主导航传感器</td><td>避障/识别</td><td>关键创新</td></tr><tr><td>Roborock石头</td><td>Saros Z70/Saros 10 / Saros 10R / Saros 20</td><td>Saros 10:RetractSense 可缩回LDS;Saros10R:双光3D ToF+RGB;SarosZ70:同10R +五轴机械臂</td><td>Reactive AI 3.0(Saros 10)/StarSightAutonomousSystem 2.0(10R/20)</td><td>业界首个量产带机械臂的扫地机;SarosPR NewswireRoborock 20识别300+种物体(来源:RoborockPR NewswireFuture Market Insights)CES2025/2026官方PR)</td></tr><tr><td>Dreame追觅</td><td>X40 Ultra / X40Pro Ultra / X50Ultra</td><td>VersaLift可升降dToF LiDAR(89.5mm收回高度)+3D结构光+RGB</td><td>AI RGB Camera +3D StructuredLight,识别120-200+种物体BIKMAN TECH</td><td>ProLeap System 带&quot;机械腿&quot;过门槛60mm;Q4BIKMAN TECH Dreame 2024量产(来源:DreameDreame Dreame Store)</td></tr><tr><td>Ecovacs科沃斯</td><td>Deebot X2Omni / X8 ProOmni / X11OmniCyclone</td><td>方形机身LiDAR+前置摄像头</td><td>AIVI 3D 3.0由VLM驱动;YIKO-GPTECOVACSLLM语音交互ECOVACS(官方原文)</td><td>业内首个在产品规格页明确写出VLM与LLM的消费机器人厂商</td></tr><tr><td>iRobot</td><td>RoombaCombo 10Max+/j9+</td><td>视觉+红外,避免LiDAR(被亚马逊收购后产品节奏变慢)</td><td>PrecisionVision AI物体识别</td><td>2022年被亚马逊收购后影响力下降Marketreportanalytics</td></tr><tr><td>Narwal云鲸</td><td>Freo X Ultra/J4</td><td>双LiDAR(上+前)+双目</td><td>DualFlow AI算法</td><td>自清洁拖布</td></tr><tr><td>Mova/小米/360</td><td>360 X100 Max/米家全能Pro</td><td>LDS/dToF不等;多采用Camsense模组</td><td>AI物体识别</td><td>高性价比中端市场</td></tr></table>

核心导航算法：消费级扫地机绝大多数采用基于占据栅格(Occupancy Grid)的2D SLAM（多为Cartographer或自研变种+粒子滤波AMCL）、A*全局规划+DWA/弓字形覆盖路径规划，叠加ToF/超声波/3D结构光的实时避障，以及基于CNN/Transformer的图像分类网络（识别鞋、宠物粪便、电线、袜子等）。 

# 1.2 配送机器人 (Delivery Robot)

<table><tr><td>厂商</td><td>产品</td><td>传感器套件</td><td>计算平台</td><td>部署规模</td></tr><tr><td>Nuro</td><td>第四代NuroDriver</td><td>固态LiDAR+汽车级摄像头+成像雷达Nuro+2</td><td>NVIDIA DRIVEThor (1,000 TOPS, Blackwell)NVIDIA Newsroom</td><td>累计170万+英里无人驾驶;2024 Nuro业务转向L4软件授权;2025 Wikipedia Q3与Uber、Lucid合作robotaxi</td></tr><tr><td>Starship Technologies</td><td>六轮人行道机器人</td><td>12个立体相机+ToF摄像头+雷达+超声波Starship Technologies+GPS+IMU</td><td>边缘AI(车端自主)</td><td>累计1,000万+次配送,3,000+机器人,8国300+站点,每天Robotics &amp; Automation News125,000次过马路(来源:StarshipRobotics &amp; Automation NewsRobotics &amp; Automation News2026-04 PR)</td></tr><tr><td>Serve Robotics</td><td>Gen2人行道配送车</td><td>Ouster REV7 LiDAR+多摄像头+雷达</td><td>NVIDIA JetsonOrin (&quot;5x more brain power&quot;,来源:Serve SEC 8-K)</td><td>目标2025Q3末1,000台;与sec Uber Eats合作</td></tr><tr><td>美团Meituan</td><td>魔袋20/无人机</td><td>Hesai Pandar(长距)+XT(中距)LiDAR 360°Hesai Technology</td><td>NVIDIA DRIVEOrin(经Pony.ai集成)TechNode</td><td>截至2024年底完成近500万订单;2024 Ashley Dudarenok年底全行业6,000+配送车在100+城市运营(来源:People&#x27;s Substack Daily 2025-10)</td></tr><tr><td>京东JD Logistics</td><td>L4配送车</td><td>Livox Mid-70 LiDAR(大疆旗下)+摄像头Livox</td><td>未公开</td><td>已在常熟、北京亦庄、武汉部署;2025-10-27宣布五年规划采购300万机器人+100万辆自动驾驶车+10万架无人机(来源:TechNode TechNode 2025-10-27,前瞻性承诺)</td></tr><tr><td>Amazon Scout</td><td>(已于2022终止)</td><td>—</td><td>—</td><td>—</td></tr></table>

# 1.3 服务机器人 (Service / Hospitality / Healthcare)

- 普渡 Pudu Robotics：核心产品 BellaBot / KettyBot / PuduBot 2 / FlashBot / FlashBot Arm 全线采用自研 PuduSLAM 算法，融合 LiDAR + Intel RealSense 双 RGBD 深度摄像头 + 朝上摄像头（视觉 SLAM）+ UWB + IMU + 编码器。FlashBot Arm（2025-03 发布）首次明确"通过先进 LLM 进行自然对话与类人决策"。据 Frost & Sullivan《2023 全球商用服务机器人市场调研》（PRNewswire, 2024-08-13), "Pudu Robotics 以 23% 的市场份额位居全球商用服务机器 人行业第一”。2026年4月公开PR显示，公司新一轮融资近1.5亿美元，估值超15亿美元。商业机型单价6,500-25,000美元（美国售价）。Intel RealSense + 6 

- 擎朗 Keenon：DinnerBot T8 配 LiDAR + 2+1 双目视觉 + 3 个立体视觉传感器 + 触屏，55cm 窄道通行，0.8-1.2 m/s。2025-07 发布双足人形 XMAN-F1，搭载自研 KOM2.0 VLA 大模型，与香格里拉酒店、Walmart 试点（TechNode 2025-10-31）。配自研 KEENON 芯片，未对外公布具体规格。Origin of Bots + 2 

- Bear Robotics：被韩国 LG 注资后扩展到全球；Servi / Servi Plus 餐厅服务机器人，主要采用 LiDAR + 3D 摄像头。 

- 医院机器人：Aethon TUG、Diligent Robotics Moxi 在美国医院走廊基于地图运送药品/标本，融合 LiDAR + 视觉 SLAM。 


1.4 割草机器人 (Robotic Lawn Mower)


<table><tr><td>厂商/型号</td><td>边界方案</td><td>定位/导航</td><td>关键算力</td></tr><tr><td>Mammotion LUBA2 AWD / LUBA MiniAWD</td><td>无埋线, RTK-GNSS + 双目3D 视觉Renewable Outdoors</td><td>UltraSense AI Vision + RTK, 可在树荫下脱离Renewable OutdoorsGNSS 继续导航</td><td>5 TOPS AI芯片,识别200+种障碍</td></tr><tr><td>Mammotion LUBA3 AWD</td><td>NetRTK (4G/Wi-Fi) + RTK + 双目视觉 + LiDAR (新增)</td><td>Tri-Fusion positioning</td><td>智能分区100区, 3D lawn printing</td></tr><tr><td>HusqvarnaAutomower NERA EPOS</td><td>EPOS RTK (无埋线)</td><td>RTK + 边界传感</td><td>适合大草坪</td></tr><tr><td>Ecovacs GOAT G1</td><td>LiDAR + AIVI 双目视觉, 无信标</td><td>TrueMapping 2.0</td><td>推出于2023,持续迭代</td></tr><tr><td>Dreame A1 / A2</td><td>3D LiDAR + RTK + 双目</td><td>OmniSense</td><td>与扫地机共享SLAM 栈</td></tr><tr><td>EcoFlow BLADE</td><td>RTK + 视觉</td><td>—</td><td>高端价位</td></tr></table>

# 1.5 仓储/物流机器人

- Amazon Robotics：2025年7月部署量正式跨越100万台移动机器人（覆盖全球300+个履约中心，来源：Scott Dresser官方博客2025-07-01），同期发布DeepFleet生成式AI调度模型；从Kiva AGV(二维码地标)进化到Proteus AMR（全自主路径规划+动态避障，传感器为LiDAR+摄像头+IMU+深度学习预测)，用NVIDIA Omniverse/Isaac Sim数字孪生训练。 

Amazon + 2 

- 极智嘉 Geek+ (2590.HK)：P 系列（最大 1,200kg、4.5m/s）+ Robot Arm Picking Station （2025-10）+ Geek+ Brain 模型（万级 SKU 通用抓取）。2025-07-09 港交所 IPO，发行价 

HK$16.80/股，募资 HK$27.1 亿（约 USD 3.47 亿），香港公开认购超额 133.62 倍、国际配售 30.17 倍，市值超 HK$218 亿（Geekplus 官方 PR）。Geekplus + 3 

- 海柔创新 HAI Robotics：业界首个 ACR（箱式拣选机器人）HAIPICK，年产 10,000 台，30+ 国部署。Robotics 24/7 

- 快仓 Quicktron：上海，2025 在美国推出 QuickMix 套件，统一调度 G2P + QuickBin + QuickCube + 全向叉车。Automation.com 

- 国际：Locus Robotics、6 River Systems、Fetch Robotics（被 Zebra 收购）。 

# 1.6 四足/伴随机器人

- Unitree Go2 系列 (Air/Pro/X/EDU)：售价 1,600-13,900 美元；标配 Unitree 自研 4D LiDAR L1/L2 (360°×96° 半球视场, 最小盲区 0.05m)；EDU 版搭载 NVIDIA Jetson Orin (40 TOPS) 或 Orin NX (100 TOPS)；支持 ROS 2、Python SDK；可基于 LiDAR 构建点云地图后指定路径自主巡航。Inrobots + 4 

- Boston Dynamics Spot : Explorer Kit ~$75,000 ; 5 对立体相机覆盖 360° ; 可选 Velodyne LiDAR ; IP54 防水 ; 2025 年 Google Gemini VLM 集成升级 (来源 : TechEBlog)。
Standard Bots + 3 

- Unitree H1 / G1 人形机器人 / Figure 02 / 1X Neo 等：进入消费/家庭服务场景的早期阶段。 

# 2. 当前部署的核心导航技术

# 2.1 LiDAR SLAM

- 2D 三角测距 LDS (LDS04RR / LDS07RR 等模组): Roborock S 系列/Q 系列、Dreame、米家、360 大量采用 Camsense X1/X2/X3 模组。优点: 成本低 (量产单价数十美元)、技术成熟; 缺点: 机械旋转易磨损、机身高度 $\geqslant$ 95mm。Goods Scene 

- 2D dToF LiDAR：Dreame X40 Pro Ultra（VersaLift, 89.5mm 收回）/X50 Ultra、Roborock Saros 10R 双光 3D ToF。Camsense 2024 H2 开始 dToF 商业量产。 

- 多线 3D 机械式 LiDAR：用于配送车/无人车——禾赛 Pandar (40/64/128 线)、速腾聚创 RoboSense Helios/Bpearl/M1、Livox Mid-70/Mid-360（非重复扫描，半固态）、Ouster REV7 (Serve Robotics 用)。Livox 

- 算法：消费级多用自研 2D SLAM（基于 Cartographer/Karto）；服务/配送级用 LIO-SAM、FAST-LIO、LOAM 系变种；ROS 生态用 SLAM Toolbox（替代 Gmapping/Hector）。 

# 2.2 视觉 SLAM

- VINS-Mono / VINS-Fusion / ORB-SLAM3 是学界主流；工业上 Pudu 的 PuduSLAM、Starship 的纯视觉 SLAM 是已商业化代表。 

- RGB-D 深度相机：Intel RealSense D415/D435/D455 是服务机器人事实标准；Orbbec 奥比中光在国内大量替代。Intel RealSense 

- 3D 结构光：Roborock S7 MaxV/S8 系列、Dreame X40/X50 用于近距离障碍物识别（<1m，识别精度高于单纯 ToF）。 

# 2.3 多传感器融合

- 典型配置层级（成本由低到高）： 

- 入门扫地机：陀螺仪 + 摄像头 + 红外 (<$300, 如早期 360) 

- 中端：单线 LDS + IMU + 摄像头（$300-700） 

- 高端：LDS/dToF + 3D 结构光 + RGB AI 相机 + IMU + 多 ToF + 超声波 ($1,000 - 2,000) 

- 商用服务：LiDAR + 双 RGBD + 朝上单目 + IMU + UWB ($5,000 - 25,000) 

- 户外 L4：多线 LiDAR (3-5 个) + 多摄像头 (8-16 个) + 毫米波雷达 + RTK-GNSS + IMU + 热成像（Nuro/美团/京东 / Starship）ALLPCB 

# 2.4 室外定位

- RTK-GNSS：割草机器人 Mammotion / Husqvarna EPOS / Ecovacs / Dreame；亚厘米级精度，但依赖卫星可见度 Mammotion 

• GPS/IMU 紧耦合：自动驾驶/配送车的常规手段 

- UWB：Pudu 在密集室内场景用 UWB 提供定位冗余；机场/医院场景常用 RobotLAB 

- 磁条/二维码：旧式 AGV（Kiva 早期、AutoStore 类） 

# 2.5 路径规划

- 全局：A*、Dijkstra (NavFn)、SMAC Hybrid-A* (Nav2)、State Lattice、RRT/RRT*
  OXMaint 

- 局部：DWA、TEB、DWB (Nav2)、MPPI（基于 Model Predictive Path Integral 的 GPU 加速控制器，Nav2 2023+ 主流升级）、Regulated Pure Pursuit (4,000Hz，用于高速 AMR)
OXMaint OXMaint 

- 学习方法：强化学习应用于 Boston Dynamics Spot 后空翻、Unitree Go2 倒立行走等 locomotion；端到端学习导航在自驾领域取得突破（如 Wayve、Tesla FSD），消费机器人仍以模块化栈为主。TechEBlog UnitreeRobotics 

# 3.2024-2026 最新技术趋势

# 3.1 从 2D LiDAR 向 dToF/3D LiDAR 跃迁

Camsense 招股书披露其 dToF LiDAR 于 2024 下半年商业化，2025 H1 线激光传感器量产，三角测距 LiDAR 收入占比逐季下降。Roborock Saros 10R 使用"双光 3D ToF"，Dreame X50 用 "Retractable dToF Sensor"。这一代变革的根因是机身高度限制——89mm 以下才能钻进现代低矮家具——以及抗强光、抗反光镜的鲁棒性。iTiger BIKMAN TECH 

# 3.2 VLM/VLA/基础模型进入机器人导航

- 明确公开 VLM 集成的消费机器人：科沃斯 Deebot X8 Pro Omni 官方页"AIVI 3D 3.0 Omni-Approach Technology powered by the VLM model"+ YIKO-GPT LLM；这是行业第一次在消 

费机器人产品规格中明确写出 VLM。 

- 服务机器人 VLA：擎朗 XMAN-F1 公开自研 KOM2.0 (Visual-Language-Action) 大模型，已在香格里拉、Walmart 部署；普渡 FlashBot Arm 明确使用 LLM 决策。The Manila Times 

- 学术与开源映射：π0 (Physical Intelligence)、NVIDIA GR00T N1、Google Gemini Robotics / Robotics On-Device（2025-06 端侧版）、Hugging Face SmolVLA（450M 参数开源）、OpenVLA、Octo 等是当前 VLA 主流架构，多采用 flow matching/diffusion 输出连续动作，dual-system 架构（VLM 慢系统做规划，专门策略快系统做控制）成主流。Wikipedia + 4 

- 导航上的应用形态：目前消费机器人尚未把 VLA 用于底层 SLAM，而主要用于物体级语义识别 + 自然语言指令解析（如"去厨房收拾掉在地上的牛奶"）。 

# 3.3 边缘 AI 芯片格局

- NVIDIA: Jetson Orin (Nano/NX/AGX) 是当前服务/配送/四足机器人的事实标准; Unitree Go2 EDU 用 Jetson Orin (40 TOPS) / Orin NX (100 TOPS)。Jetson Thor (2025-08-25 发售, 开发套件 $3,499) 的早期客户包括 Agility Robotics、Amazon Robotics、Boston Dynamics、Caterpillar、Figure、Hexagon、Medtronic、Meta、1X、John Deere、OpenAI、Physical Intelligence。Roboticscenter + 2 

- NVIDIA DRIVE 系列：Orin (用于美团魔袋 20 经 Pony.ai)、Thor (Nuro 第四代 Nuro Driver, 1,000 TOPS Blackwell 架构)。TechNode Medium 

- Qualcomm：RB3 Gen 2 (QCS6490,12 TOPS) 于 2024 MWC 发布；目前仍以开发板为主，未见明确名义的量产消费机器人采用。早期 RB3 平台被 Anki Vector、ElliQ、Sony Aibo 等使用（来源：The Robot Report 2019）。Neowin The Robot Report 

- 地平线 Horizon Robotics：旭日 (Sunrise) 系列面向 AIoT，最新 RDK X5 (Sunrise 5) 提供 10 TOPS BPU，支持 Transformer/RWKV/Occupancy/Stereo Perception，是国产消费机器人替代方案。Spotpear 

- 国内其他：瑞芯微 (Rockchip) RK3588、全志 (Allwinner) 在低端扫地机大量使用；MediaTek Genio 系列；Ambarella CV5 (扫地机视觉 ISP 主流)。 

# 3.4 语义导航与场景理解

- 从"避障"演进到"懂场景": Roborock Saros 20 识别 300+ 物体; Dreame X50 识别 200+ ; LUBA 2 识别 200+ 草坪外物体。PR Newswire 

- 自动建立"无人区"（pet zones、儿童区）、识别地板类型（毛毯/瓷砖/木）切换吸力/拖布。
Roborock 

- 数字孪生/3D 重建：Amazon Proteus 用 NVIDIA Omniverse 训练；Roborock 在 2025 CES 称引入"Multimodal Perception 创建家庭 3D 模型"。 Nextrongroup Pocket-lint 

# 3.5 多机协同与车队管理

- 仓储 AMR 已经成熟：Geek+/Quicktron/HAI 的 RCS (Robot Control System) 调度数千台机器人。 

- 配送：Starship 单网 3,000+ 机器人在 8 国 300+ 站点统一调度。Robotics & Automation News
Robotics & Automation News 

- 服务：Pudu 多机互让、寻路一致性已是基本功能。 

# 3.6 云-端混合导航

- 美团魔袋等配送车采用车端自主 + 云端远程接管的混合架构。 

- Starship 99% 自主驾驶，远程人工监控待命接管。Starship Technologies 

- Mammotion NetRTK 把 RTK 修正信号经 4G/Wi-Fi 传输，减少卫星可见度约束。 

# 3.7 用户自定义约束（虚拟墙、禁区）

- 消费机器人 App 普遍提供 No-Go Zones / Virtual Walls / Pet Zones。 

- Roborock S8 MaxV Ultra 可自动建议 No-Go Zones（防止从楼梯跌落）。Roborock 

# 3.8 实时 3D 建图与数字孪生

- NVIDIA Omniverse / Isaac Sim 已成为 Amazon、Figure、Apptronik 等的标准模拟训练平台。 

- 消费机器人 App 普遍提供 3D 地图视图（Roborock、Dreame、Ecovacs）。Vacuum Wars 

# 3.9 SLAM-free / end-to-end 学习导航

- 学术上 NoMaD、ViNT、Octo 等正在做"无地图导航"。 

- 消费市场尚未规模商用——可靠性与可解释性仍是阻碍。 

# 3.10 动态环境与非结构化地形

- Boston Dynamics Spot 通过强化学习获得后空翻、与轮胎摔跤等动作。 

- Unitree Go2 在 IsaacLab 中训练适应崎岖地形与对抗扰动。TechEBlog 

• LUBA 2 AWD 165W 四轮驱动，处理 80% (38°) 斜坡。Lowe's 

# 4. 关键技术对比

# 4.1 不同品类导航方案对比

<table><tr><td>维度</td><td>扫地机器人</td><td>服务/配送机器人(室内)</td><td>室外配送车</td><td>割草机</td></tr><tr><td>主感知</td><td>LDS/dToF + RGB</td><td>LiDAR + RGBD</td><td>3D 多线 LiDAR + 摄像头 + 雷达</td><td>RTK-GNSS + 视觉 (+LiDAR)</td></tr><tr><td>SLAM</td><td>2D Grid SLAM</td><td>VSLAM + LiDAR SLAM 融合</td><td>HD Map + 实时定位</td><td>几何地图 + 视觉补丁</td></tr><tr><td>算力</td><td>1-5 TOPS</td><td>5-30 TOPS</td><td>200-1,000 TOPS</td><td>5 TOPS</td></tr><tr><td>BOM 估算</td><td>$300-2,000</td><td>$5,000-25,000</td><td>$30,000-100,000+</td><td>$1,000-6,000</td></tr></table>

# 4.2 为何不同品类选择不同方案

- 扫地机用 LiDAR SLAM 而非纯视觉：低光环境（沙发底）、夜间清扫、隐私顾虑（不传图像云端）、激光对地毯/瓷砖不敏感。 

- 配送车用 GPS + LiDAR 而非纯 SLAM：户外环境无固定地标，需要绝对定位；高速场景需要长距感知；多车协调依赖统一坐标系。 

- 割草机用 RTK 替代埋线：埋线成本高、维护麻烦，且大面积草坪 RTK 更便宜；视觉处理"草/非草"边界。 

- 仓储AMR早期用二维码：环境受控、便宜可靠；新一代脱离二维码，因为多SKU、动态布局让二维码维护成本飙升。 

# 4.3 室内 vs 室外导航本质差异

- 室内：依赖结构化地标（墙、门、家具）、依靠SLAM自建图、对绝对定位无需求； 

- 室外：依赖全球定位（GNSS/RTK）+ 高精地图、需应对天气与光照变化、需法规允许（人行道/机动车道）。 

# 5. 产业链 / 竞争格局

# 5.1 LiDAR/传感器供应商

- Camsense 欢创：扫地机 LiDAR 全球出货 #1 (2024, ~50% 份额, ~800 万台)；累计出货 25M+ 单元；2025-09-29 港交所递表 iTiger 

- Hesai 禾赛：美团魔袋、众多 robotaxi/配送车主供 (Pandar/XT/AT 系列)；车规级 + 机器人级双线 (Hesai Technology) 

- RoboSense 速腾聚创：与多家 OEM/Tier1 合作，自研芯片 The Wire China 

- Livox览沃(大疆)：京东配送车、低成本非重复扫描方案Livox 

- Ouster (Velodyne 合并): REV7 用于 Serve Robotics 

- Sick / Hokuyo / SLAMTEC (思岚)：工业/AMR LiDAR 

# 5.2 计算芯片

• NVIDIA：Jetson Orin/Thor 在服务/配送/四足/人形机器人主导 

• Qualcomm : RB3 Gen 2 (QCS6490,12 TOPS) 当前以开发板为主 

- Horizon 地平线：旭日 RDK X5 (10 TOPS) 与征程 J 系列（汽车） 

- Intel RealSense：Pudu/Keenon 等服务机器人 RGBD 标配 

- Ambarella：扫地机视觉ISP主流 

- 国产替代：瑞芯微、全志、爱芯元智 

# 5.3 软件栈

- 开源：ROS / ROS 2 Nav2 (100+ 公司商用)、SLAM Toolbox、Cartographer、ORB-SLAM3、Open3D 

- 商业SLAM中间件：Slamtec思岚、SLAMcore、ANYbotics提供商业授权 

- 大模型/VLA 平台：NVIDIA Isaac (Sim+ROS)、Physical Intelligence π0、Google Gemini Robotics、Hugging Face LeRobot (含 SmolVLA)、OpenVLA 

# 6. 挑战与展望

# 6.1 仍存在的技术瓶颈

- 复杂动态环境的稳健性：餐厅服务机器人在反光地砖、玻璃桌面、孩子奔跑场景仍会卡死或撞车（参见 Pudu 餐厅机器人多次卡死报道，WebProNews 2024）。 

- 小物体识别：扫地机虽然可识别100-300类，但仍漏检细线（充电线、藤蔓）；2024年用户报告Roborock卷死绿萝（"the great plant massacre of summer 2024"）。⑥Months Later 

- 多楼层/多家庭场景：扫地机大多2D地图，跨楼层需手动切换。 

- VLM 推理延迟：当前大模型推理延迟 ~73ms (50Hz)，仍需 action chunking 来掩盖（来源：Black et al. 2025）。Rohit Bandaru 

- 算力 vs 功耗：消费品需在 5W 内运行，限制大模型本地部署。 

# 6.2 监管环境

- 美国：CPSC 2024 因多起锂电火灾召回，对扫地机/配送车均加强电池安规；自动驾驶配送车在加州、得州、亚利桑那已允许部分商业运营。Mordor Intelligence 

- 欧盟：电池可追溯、热安全、可回收性强制规定，合规成本上升约 $15\%$ 。Intelmarketresearch 

- 中国：美团/京东配送车在北京亦庄、苏州、深圳等设有试点路权；2025 People's Daily 数据显示全行业 6,000+ 车在 100+ 城市运营。People's Daily Substack 

- 隐私：欧美对带 RGB 摄像头的扫地机有数据存储顾虑，催生"无摄像头"SKU（Roborock 部分型号）。 

# 6.3 成本下降趋势

- 量产摊薄 LiDAR/电池/IC 成本，使高端旗舰功能下沉到 $500-1,500（Mordor Intelligence）。
Mordor Intelligence 

- 平均售价从 2020 年 ~$380 升至 2025 年 $430-460，主要原因是基础功能升级抵消价格侵蚀，而 $600+ 高端段从 35% (2024) 增至预计 45% (2030)（来源： IndexBox）。 

- Camsense 单台 LiDAR 出厂价低于早期欧美产品 50%+。 (Indianaheadlines) 

# 6.4 不同品类导航技术的趋同

- 趋同点：VLM/VLA 大模型 + 多传感器融合 + Edge AI 芯片（Jetson 系或国产 NPU）成为各品类共同方向。 

- 分化点：成本结构（消费 $300-2,000$ 、商用 $5,000-100,000+$ ）、感知冗余度、安全等级（功能安全 ASIL/SIL）仍因品类差异显著。 

- 可预期未来 2-3 年：(a) 消费扫地机普及 dToF + 可升降 LiDAR + 200 + 物体识别 + 部分支持语义指令；(b) 配送/服务机器人普及 VLA 大模型 + 自然语言任务下达；(c) 室外配送车的 L4 在更多中国城市与美国/中东特定区域规模商业化。 

# 建议 (Recommendations)

# 阶段一（立刻，2025-2026 上半年）

- 消费选型：购买扫地机优先考虑 Roborock Saros 10R/Saros 20、Dreame X50 Ultra、Ecovacs X8 Pro Omni 三款，关注 dToF/可升降 LiDAR + AI 摄像头 + 已写入产品规格的 VLM/LLM；预算 $1,500+ 时这些机型的实际体验显著超过 3 年前旗舰。 

- 割草机选型：>1/4 英亩草坪选 Mammotion LUBA 2 AWD 系列（RTK + 视觉），>1 英亩或大坡度选 LUBA 3 AWD（Tri-Fusion 含 LiDAR）；坚持不要再买埋线机型。 

- B端服务：餐饮/酒店选Pudu BellaBot / Keenon T8双供应商比价；预算允许时跟进擎朗XMAN-F1 (KOM2.0 VLA)与Pudu FlashBot Arm试点，但需注意VLA大模型当前仍在早期验证，不要把核心业务流程直接绑死。 

# 阶段二（2026下半年-2027）

- 开发/集成方：把 ROS 2 Nav2 + NVIDIA Jetson Orin (Nano/NX) 作为默认基线；评估 Jetson Thor 用于含 VLA 推理的下一代产品；同时观察 Qualcomm RB3 Gen 2 / 地平线 RDK X5 的成本-性能更新。 

- 企业部署 AMR：等待 2025 Geek+ 上市后产品/价格透明化；与 Quicktron / HAI 比价；关注 Amazon Robotics Proteus 类自由穿行 AMR 在第三方场景的复制可能。 

- 关注 VLA 大模型成熟度阈值：当端侧 VLA 推理延迟 <30ms、参数量 ~1B 可在 <20W 跑通，且开源生态稳定（如 LeRobot SmolVLA 进入 v1）时，进入消费机器人主流的拐点将到来。 



- 当某主流扫地机厂商公开声明"端侧运行某具体名称的开源 VLA 模型（如 SmolVLA、OpenVLA）"时，行业进入下一代竞争； 





- 当 dToF LiDAR 单台 BOM < $20 时，2D LDS 将快速淘汰； 





- 当 NVIDIA Thor 出现在某消费扫地机/服务机器人正式规格中（目前只在 Nuro/Figure/Boston Dynamics 等高端），意味着中高端机器人算力进入 1,000 TOPS 时代； 





- 当美国/欧盟出台针对人行道配送机器人的统一法规框架（目前各州各市差异极大），Starship/Serve的扩张速度将翻倍。 



# 局限与说明 (Caveats)



1. VLM/VLA 在消费机器人中的"实际能力"仍受市场宣传影响。当前能在产品规格页明确写出 VLM 名称的仅 Ecovacs (AIVI 3D 3.0 VLM) 与 Keenon (KOM2.0 VLA); Roborock、Dreame、Pudu 大多数表述为"AI-driven"，缺乏对底层模型架构、参数量、训练数据的披露，应将相关宣传以中等可信度对待。 





2. 消费机器人的边缘 AI 芯片厂家普遍不公开。Roborock、Dreame、Ecovacs、Narwal 等均未在官方规格页或主流评测（Tom's Guide、Vacuum Wars、TechHive、6 Months Later、RTINGS）中明确写出 SoC 厂家。本报告中所有具名的芯片采用关系，仅指 Nuro/Serve/Meituan/Unitree EDU/John Deere 等已经在 SEC 文件、官方博客或 NVIDIA 联合 PR 中明确披露的产品。 





3. 市场数据存在分歧。Mordor Intelligence（2026-01 更新）给出 2025 年规模 USD 62.1 亿、CAGR 13.52%；其他机构估算范围 USD 54-70 亿/年。本报告以 Mordor Intelligence 为优先可追溯来源；其他第三方机构（如 Intel Market Research、Coherent Market Insights）数据未与官方渠道交叉验证，应谨慎使用。Mordor Intelligence 





4. 京东 2025-10-27 公布的"5 年 300 万机器人 + 100 万自动驾驶车 + 10 万无人机"是前瞻性采购计划，不应视为已完成事实。Nuro 业务重心已于 2024-09 从配送转向 L4 软件授权（与 Lucid/Uber 合作 robotaxi）。Wikipedia 





5. 学术文献与产品落地有1-2年差。本报告专注于已商用部署，未涵盖论文级研究（如NoMaD/ViNT等学术性SLAM-free导航在消费机器人的可能未来路径）。 





6. 价格与具体规格随产品代次快速变化，截至撰写日（2026-05-22）有效；3个月内重新核验官方页与最近评测。 

