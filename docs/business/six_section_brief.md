ROS1 NOETIC · 移动机器人 · 逆向工程

[OEM AMR Platform]

底盘开源控制系统替换

全向移动底盘的闭源栈替换 / 影子导航 / 安全桥接 / 闭环真实运动

────────────────────────────────────────

  项目代号:  [OEM AMR Platform] · Open Chassis Control System

  硬件平台:  全向移动底盘 / Jetson 主控 / 双 Oradar MS500 激光 / Orbbec 深度相机

  操作系统:  Ubuntu 20.04.6 LTS · ROS 1 Noetic

  项目周期:  2026-03 → 2026-06 (4 个月)

  核心栈:  amcl + navfn + dwa_local_planner + costmap_2d (替换原厂 [OEM identifier]*)

  项目阶段:  V0.1 建图 → V0.2 AMCL → V0.3 影子 move_base → V0.4 safety bridge

  验收指标:  P2 5-trial 闭环 4/5 = 80% 通过 / 急停自动停桥 100% 验证

  文档作者:  【project owner / technical lead】

  输出日期:  2026-07-05

────────────────────────────────────────

【项目总结 · 技术复盘 · 业务讲解】

目      录

第一章  六段式业务讲解总览

    ① 业务需求(客户为什么要它)

    ② 数据形态(输入输出是什么)

    ③ 方案/算法(为什么选、原理是什么)

    ④ 关键实现(怎么做成系统)

    ⑤ 指标/效果(口径怎么定义)

    ⑥ 复盘(坑点、风险、下一步)

第二章  原厂背景痛点深度拆解

    痛点 ① 闭源黑盒

    痛点 ② 私有插件

    痛点 ③ 反光板依赖

    痛点 ④ 离线/部署困难

    痛点 ⑤ 售后黑盒

附录 A  关键文件清单

附录 B  一页式总结速查表

※ 提示:本目录为手写结构索引,所有章节正文紧随其后。

第一章  六段式业务讲解总览

本章按「业务需求 → 数据形态 → 方案/算法 → 关键实现 → 指标/效果 → 复盘」六段结构,系统讲解本次 [OEM AMR Platform] 底盘开源控制系统替换工作的全貌。每一段都从工程实录文件 ([OEM]/wooshDoc/[OEM identifier]/woosh底盘逆向仿制/对话记录整理 等) 中抽取证据,确保「可审计、可复盘」。

[项目定性]

本项目目标不是「让车运动」,而是在保留原厂底盘驱动 / 硬件急停 / SBUS 手动遥控等硬件安全链路的前提下,逐步旁路闭源导航/定位栈,建立一套可审计、可修改、可验证的 ROS1 软件控制系统。

[硬件基础]

底盘型号 [OEM AMR Platform](全向,500×700×340mm,50kg 空载,100kg 负载);Ubuntu 20.04.6 LTS + ROS 1 Noetic;工作空间 ~/catkin_ws(原厂)+ ~/my_ws(用户覆盖);ROS Master URI = http://[INTERNAL_IP]:11311;地图 first_map.pgm 911×661 @ 0.03 m/pixel。

①  业务需求(客户为什么要它)

1.1 直接的业务动机(为什么非做不可)

原厂栈把整套定位/规划逻辑封装在 [OEM identifier]* 私有包里([OEM localization]、[OEM move_base]、[OEM global planner]、[OEM_ODWA_planner] 等),并配合私有 costmap 层([OEM tof layer] / [OEM narrow layer] / [OEM depthcamera layer] / [OEM dynamic layer]),导致五个直接痛点:

① 闭源黑盒 — 出问题无法审计,改不动,无法适配自己的业务逻辑。

② 私有插件 — costmap 用了 [OEM] 私有 [OEM tof layer] / [OEM narrow layer],不能直接用社区 move_base 跑。

③ 反光板依赖 — [OEM localization] 用 use_reflector=true,新环境没贴反光板就跑不了。

④ 离线/部署困难 — 必须联网拉原厂 rosdep / package,改个 max_vel_x 都要回到原厂工程。

⑤ 售后黑盒 — 一旦原厂栈崩了,只有原厂能修,过保后每年维护费 + 现场定制费高昂。

1.2 用户的真实需求陈述

[需求原话 · 摘自 [OEM identifier]/README.md]

「构建一套可审计的 [OEM] 底盘开源 ROS1 控制系统,替代原厂闭源导航/定位链路,
同时保留底盘驱动、急停、手动遥控等硬件安全能力。」

「目标不是简单让车运动,而是在保留原厂底盘驱动和硬件安全链路的前提下,逐步旁路闭源导航/定位栈,建立一套可审计、可修改、可验证的 ROS1 软件控制系统。」

1.3 反向的业务非目标(也是关键约束)

✗ 不动 /MRNodelet(底盘下位机协议 / 安全策略不能改)

✗ 不动 [OEM cmd vel mux](10 级优先级仲裁保留,SBUS 优先级 10 永远能接管)

✗ 不绕过 /cmd_vel_mux(自主导航 /nav_cmd_vel 必须经 mux 才能到电机)

✗ 不让 robot 做米级以上闭环,直到影子栈 + AMCL + costmap + 手动遥控全部就位

✗ 不在桥 enabled 时调试 move_base 参数

✗ 不在桥 enabled 状态下跳到米级目标

②  数据形态(输入输出是什么)

2.1 系统级数据流图

以下是输入侧 → 输出侧的完整数据通路(基于 Woosh_[OEM AMR Platform]_底盘完整软件控制架构说明文档.md + v03_move_base_shadow.yaml 综合):

传感器输入:

前 MS500 ([INTERNAL_IP_LASER_F]:6050)  ── /scan_raw_1  ─┐
后 MS500 ([INTERNAL_IP_LASER_B]:6051)  ── /scan_raw_2  ─┤
编码器 /dev/[OEM USB serial]           ── /odom_raw    ─┤── [OEM laser filter]/merger/EKF
IMU (内置)                     ── /imu/data_raw ┤
前深度相机 Orbbec [OEM_CAMERA_SN]  ── /camera_1/depth/points (15-30Hz)
4 路超声/TOF (内置 MRNodelet) ── /sonars
SBUS /dev/[OEM serial device]              ── /sbus (100Hz) ── /key_cmd_vel

定位层 (V0.2/V0.3 替换):

原厂:  [OEM localization] + reflector_list → /amcl_pose + map→odom TF
开源:  my_map_server.py → /my_static_map → rosrun amcl (5000-18000 粒子)
       → /my_amcl_pose (frame=my_map) + TF: my_map → odom

规划层 (V0.3 替换):

原厂:  /move_base ([OEM move_base]) → /nav_cmd_vel
开源:  /my_move_base (navfn + dwa_local_planner) → /my_nav_cmd_vel_test  ← 影子 topic,不接底盘

安全桥 (V0.4 自研):

/my_nav_cmd_vel_test ─→ /v04_safety_bridge ─→ /nav_cmd_vel
状态门 / 速度门 / 死区门 / 零 burst 门 / 注销门  共 5 道安全门

原厂保留: [OEM cmd vel mux] (10 优先级) → /base_cmd_vel → MRNodelet

2.2 核心数据结构(从 v04_safety_bridge.py:38-69 抽取)

self.input_topic       = '/my_nav_cmd_vel_test'      # 入
self.output_topic      = '/nav_cmd_vel'              # 出(直达 mux→MRNodelet→电机)
self.enable_topic      = '/v04_safety_bridge/enable' # 远程 enable/disable
self.enabled           = False                        # ★ 默认 disabled
self.max_linear_x      = 0.05  m/s                    # 速度门
self.max_angular_z     = 0.10  rad/s                  # 速度门
self.deadman_timeout_s = 0.5                          # 时序门(0.5s 无新命令触发)
self.zero_burst_count  = 10                           # disable 后发 10 帧 zero
self.allowed_status_codes = [                         # 状态门,显式 5 码白名单
    '110201000000',  # driver normal
    '112101000022',  # 相机通信 WARN
    '110401000000',  # 电源管理 normal
    '112601000000',  # IMU normal
    '110302000000',  # driver 释放后回归码
]

2.3 审计日志形态(events.jsonl)

路径: ~/my_maps/v04_safety_bridge/events.jsonl
格式: 每行一条 JSON
字段: {wall_time, event, ...}
事件: start / enable_change / status_code / relay / publish_zero /
      deadman_timeout / zero_burst_start / zero_burst_done /
      drop_disabled / output_publisher_created / output_publisher_unregistered /
      enable_rejected

③  方案 / 算法(为什么选、原理是什么)

3.1 总体技术路线:分层旁路 + 影子栈 + 桥接守护

把原厂 7 个软件层中「最容易黑盒化、最不需要硬件改动的 4 层」(定位 / 全局规划 / 局部规划 / costmap)用 ROS1 社区包 + my_ws 覆盖包替换,保留驱动 / 仲裁 / EKF / SBUS 这 3 个硬件安全层。通过自研 v04_safety_bridge 在开源栈输出和真实 /nav_cmd_vel 之间插入 5 道独立安全门。

3.2 五个关键算法决策

决策 1:为什么用「影子栈」而不是直接替换?
避免失控。直接替换会让第一次 DWA 输出错就底盘暴走;影子栈让 DWA 输出走 /my_nav_cmd_vel_test 不入底盘(Publishers=None 在底盘侧),影子成熟后再把桥的 input_topic 切到 /my_nav_cmd_vel_test。

决策 2:为什么自写 v04_safety_bridge 而不用现成 mux?
现成 [OEM cmd vel mux] 没有:状态码白名单、速度二次限幅、deadman timeout、zero burst、逐事件审计日志。桥的 5 道安全门(状态门 + 速度门 + 时序门 + Burst 门 + 注销门)互不耦合,任何一道独立触发都能 disable + 立刻发 10 帧 zero + 注销 publisher。

决策 3:DWA 参数为什么 max_vel_x=0.05 / max_vel_theta=0.10?
比桥的限幅再低一点,留 DWA 内部安全余量。0.05 m/s 在 5s 内只走 25cm,现场人眼能跟随、能急停;0.10 rad/s 在 5s 内只转 28.6°,角速度同样易控。教训:上游(DWA)cap 必须 ≤ 下游(bridge)cap,否则 DWA 模型认为可达但被 clip,会让机器人「放弃直线 → 只输出转向」。

决策 4:AMCL 参数为什么这么定?
omni 全向底盘 + likelihood_field(快 5x) + 5000-18000 大量粒子(补偿原厂用反光板的鲁棒性) + 初始位姿由 estimate_initial_pose.py 自动估计 + _tf_broadcast=true(关键,没这个开关 AMCL 不发 map→odom TF)。

决策 5:为什么 costmap 用 0.05m 分辨率 / 4m×4m 局部窗口?
全局 911×661 @ 0.03m 保留原始墙信息;局部 80×80 @ 0.05m 滚动窗口 4m×4m,只关心车周围;obstacle_range=3.0m, raytrace_range=6.0m;inflation_radius=1.0m, cost_scaling_factor=4.0。

3.3 本项目最有价值的算法发现:P1-3.1 costmap 阈值诊断

问题:用脚本判断「local costmap 没工作」因为 lethal(>=250)=0。

真相:costmap_2d 内部 cost 是 0-255 (uint8),但发布到 OccupancyGrid.data 时映射成 int8 [-1, 100]:

254 (LETHAL)   → 100
253 (INSCRIBED) → 99
252+            → 100
255             → -1  (未知)

正确判定:所以 value=100 才是 lethal, value=99 才是 inscribed。

诊断方法:用 8 象限极坐标 polar probe 把底盘周围 0.4-3.5m 分成 front_l / front_c / front_r / back_l / ...,每个象限统计 cells / max value;

[结果] front_l  911 cells, max=100 → 前方 0.6-0.7m 就是纸箱;同时把 costmap
渲染成 ASCII 热力图,R=chassis,X=100 lethal,I=99 inscribed,
a/b/o=20-98 通胀衰减。

3.4 V0.2 阶段的真实根因(坐标系混用)

AMCL 在 y≈0 / y≈-6.7 之间跳,红点标到地图边缘/外面。根因:把原厂 [OEM localization] 的 map 坐标系和自己 Cartographer 建出来的 first_map 坐标系混用,导致初始位姿 (0.022, -6.792, 3.045) 用错。修复:用 my_map_server.py 独立发布 /my_static_map (frame=my_map),AMCL 也用 my_map frame,两者统一。

3.5 P2 5-trial 闭环控制的根因链路分析

挑战:DWA 影子阶段承诺 angular_z=-0.06 恒定曲线,机器人本应直线却走曲线。

调试路径:

trial 1-3: 都承诺 az=-0.06/-0.02/-0.033,机器人走 0.36-0.41m,
            status=3 「Goal reached」但物理应走 0.5m → chassis 速度超调 27-55%
trial 4  :  status=4 oscillation 但 odom 净位移 0.381m,不是 AMCL 跳变
            (amcl_jump_suspected=false)
trial 5  :  影子 az=0.06 → 0.0067(10x 改善)
            → DWA carryover:上一轮 plan 没清,污染下一轮
修复:在 v04_p2_repeated_motion_test.py 加 clear_costmaps 服务调用

最终验收口径:

status=3 (Goal reached) + odom >= 0.25 + amcl >= 0.20
5 trial: 4/5 = 80% 通过,达标

④  关键实现(怎么做成系统)

4.1 ROS 包结构

[OEM identifier]/ros_workspace/my_robot/
├── package.xml                    # catkin 包描述
├── CMakeLists.txt                 # 最小 catkin 安装规则
├── config/
│   ├── v03_move_base_shadow.yaml       # DWA + navfn + costmap 配置(114 行)
│   ├── [OEM]_cartographer_bypass.lua             # 底盘端 Cartographer 2D bypass 配置
│   └── v03_shadow_goals_5.json         # 多目标 shadow 测试
└── scripts/
    ├── my_map_server.py                       # 自定义 map_server(75 行)
    ├── estimate_initial_pose.py               # 激光 vs 地图打分(126 行)
    ├── validate_v02_localization.py           # V0.2 AMCL 闭环验证
    ├── start_v02_amcl_isolated.sh             # V0.2 隔离 AMCL 启动
    ├── start_v03_amcl_tf.sh                   # V0.3 TF-enabled AMCL 启动 + rollback(299 行)
    ├── start_v03_move_base_shadow.sh          # V0.3 shadow move_base 启动
    ├── validate_v03_shadow_goals.py           # 多目标 shadow 验证
    ├── v03_dynamic_mux_stop_test.py           # 验证 mux/停机行为
    ├── v04_safety_bridge.py                   # ★ 核心:安全桥(283 行)
    ├── v04_p2_repeated_motion_test.py         # P2 5-trial 闭环测试(457 行)
    ├── openloop_calib.py                      # 开环速度响应标定(645 行,P3 待跑)
    └── restore_factory.sh                     # 回滚原厂栈

4.2 核心代码 1:v04_safety_bridge.py(283 行,核心安全逻辑)

5 道安全门的实现位置:

| 门 | 函数 | 触发条件 | 动作 |
|---|---|---|---|
| 状态门 | status_callback :174 | /status_code 不在白名单 | disable_locked('status_code', ...) |
| 速度门 | sanitize_cmd :130 | 输入 Twist 超过 max_* | clamp(abs) → max_linear_x/max_angular_z + 有限性检查 |
| 时序门 | timer_callback :241 | now - last_relay > 0.5s | start_zero_burst('deadman_timeout') |
| Burst 门 | start_zero_burst :125 | disable 触发 | 发 zero_burst_count=10 帧 Twist() |
| 注销门 | unregister_output_publisher :114 | burst 结束 / disabled | output_pub.unregister() → /nav_cmd_vel Publishers=None |

3 个关键设计:

1) enabled 默认 False + 双重 enable 链路(enabled_service + enable_callback),任何 enable=True 都先查 status_code 白名单,不在则 enable_rejected 记 events.jsonl。

2) Publisher lazy 化:只在真正要发命令时才 rospy.Publisher,disable 后 unregister_output_publisher() 注销 → idle 时 /nav_cmd_vel 的 Publishers=None 状态一目了然。

3) 三处独立审计:每次 enable_change / status_code / relay / publish_zero / deadman_timeout / output_publisher_* / drop_disabled 全部 append 一行 JSON,支持事后重放。

4.3 核心代码 2:start_v03_amcl_tf.sh(299 行,启动编排)

start_shadow_amcl_tf() {
  source_ros                          # 1. 加载 ROS + factory + my_ws
  load_factory_environment            # 2. 从 /proc/$pid/environ 偷 MOBILE_BASE 等
  stop_my_shadow_nodes                # 3. kill /my_amcl /my_move_base /my_map_server
  stop_factory_full_stack             # 4. pkill roslaunch [OEM bringup] maxm
  stop_v03_base_stack                 # 5. pkill minimal.launch + laser_sensor.launch
  stop_ros_master                     # 6. pkill rosmaster + roscore
  start_v03_base_stack                # 7. 重启 roscore + minimal + laser_sensor
  assert_base_stack_ready             # 8. 等 /odom /scan / TF 就绪
  assert_factory_navigation_stopped   # 9. 确保 /[OEM localization] /move_base 都死了
  my_map_server.py _frame_id:=my_map  # 10. 启动 my_map_server
  rosrun amcl amcl \                  # 11. TF-enabled AMCL
    _tf_broadcast:=true \
    _initial_pose_x:=9.539 _initial_pose_y:=2.648 _initial_pose_a:=-1.309 \
    _min_particles:=5000 _max_particles:=18000 \
    _laser_model_type:=likelihood_field \
    _odom_model_type:=omni \
    __name:=my_amcl
}

配套 restore_factory.sh 一键回滚:

kill my_* 节点 → 清残留 → 重启 maxmal.launch → 等 /mobile_base_nodelet_manager 就绪 → 状态可见。任何时候一键回到原厂栈,为前 3 道安全门提供「逃生通道」。

4.4 核心代码 3:v03_move_base_shadow.yaml(114 行,DWA 调优)

base_global_planner: navfn/[OEM_NavfnROS]              # 不用 [OEM global planner]
base_local_planner: dwa_local_planner/[OEM_DWA_planner]  # 不用 [OEM DWA] 全向 DWA
recovery_behavior_enabled: false                 # 关掉 recovery
oscillation_timeout: 0.0                         # P2 改回 0.0
oscillation_distance: 0.2

[OEM_DWA_planner]:
  max_vel_x: 0.05          # 与 bridge max_linear_x 对齐
  max_vel_trans: 0.05
  max_vel_theta: 0.10      # P1-1 从 0.25 降到 0.10
  xy_goal_tolerance: 0.10  # P2 收紧到 0.10
  holonomic_robot: false   # 全向底盘但走差速模式
  acc_lim_theta: 0.3
  sim_time: 1.5
  path_distance_bias: 32.0
  goal_distance_bias: 24.0

global_costmap:
  global_frame: my_map
  plugins: [static_layer, obstacle_layer, inflation_layer]   # 只用 3 层
  static_layer: { map_topic: /my_static_map, lethal_threshold: 100 }
  obstacle_layer: { observation_sources: scan }
  inflation_layer: { inflation_radius: 1.0, cost_scaling_factor: 4.0 }

local_costmap:
  global_frame: odom
  rolling_window: true
  width: 4.0  height: 4.0
  resolution: 0.05       # 避开 0.03m 的内存压力
  footprint: [[0.35, 0.222], ..., [0.35, -0.222]]   # 八边形

4.5 my_ws 编译史(my_map_server.py 为何存在)

Jetson 上下载 ROS 官方 navigation 源码 → 传到底盘 ~/my_ws/src/ → map_server 因缺 SDL 开发库编译失败 → 删掉,只编译 amcl,成功生成 ~/my_ws/devel/lib/amcl/amcl → 于是自写 Python 版 my_map_server.py(75 行)读 first_map.yaml + .pgm 发布 /my_static_map。

4.6 P0/P1 阶段硬化的关键补丁

| 阶段 | 补丁 | 解决的问题 |
|---|---|---|
| P0-1 | 状态码白名单移除 120101000000 + 加入 110302000000 (sha256 01a510c8) | 急停码误入白名单导致 bridge 不 disable |
| P0-2 | 动态 mux 急停脚本现场复测 (sha256 1df9def3) | keyboard teleop 不会漏发 |
| P1-1 | bridge max_angular_z=0.10 提升 + 参数复核 | DWA 输出 angular 不再被 clip 到 0 |
| P1-2 | V0.4 首次带角速度闭环 0.5m ✅ | AMCL 0.59m + yaw -10.4° |
| P1-3 | RViz 叠图 + 实物障碍验收 + PNG 目视确认 | 验证 front_l 0.6-0.7m 是纸箱,与 /scan 的 147 个近点对得上 |
| P1-3.1 | costmap 阈值修正 value>=99 = lethal | OccupancyGrid uint8→int8 映射理解正确 |
| Pre-P2 | DWA/bridge 速度对齐 + oscillation_timeout=0.0 + timeout=90s | 避开 chassis 超调引起的 false-positive oscillation |
| P2 | 5-trial runner 加 clear_costmaps + odom sanity + amcl_jump_suspected 复算 | DWA carryover 修复 → 4/5=80% |

4.7 安全工程纪律(SAFETY_RULES.md 硬约束)

6 项禁止:

✗ 禁止直接向 /base_cmd_vel 发布非零速度

✗ 禁止在 /nav_cmd_vel 已有 publisher 时 enable bridge

✗ 禁止在 bridge enabled 时调试 move_base 参数

✗ 禁止在未确认急停可用、手动遥控可用时做真实运动

✗ 禁止在前方/后方有障碍时做闭环目标测试

✗ 禁止从未验证状态直接跳到米级闭环运动

真实运动前检查清单(8 项):

人站车旁 / 急停在手 / 遥控器可接管 / 前后左右空旷
速度上限 ≤ 0.05 m/s / bridge 初始 disabled
/nav_cmd_vel Publishers: None / /odom_twist: zero / /status_code: allowed

4.8 openloop_calib.py 的 4 轮安全增强迭代(P3 准备)

openloop_calib.py 是 v04_p2_repeated_motion_test.py 的下一阶段版本,经过 4 轮对话迭代,从 v0 草案演进到 P3 待跑版本:  - 第 1 轮 安全骨架(finally 关桥、不 rerun、前置门)

  - 第 2 轮 注入循环结尾加显式零尾:桥 enabled 时发 ~0.5s Twist(0,0)(20Hz),再进 finally 关桥。让底盘在桥通的时候就收到明确零命令。

  - 第 3 轮 加 --duration-s 覆盖(默认 6.0)允许现场先 2~3s 试水。加 --interactive:Run 后 input() 问 dX_phys / dY_phys / dTheta_phys,写进 openloop_calib_summary.jsonl。

  - 第 4 轮 加 --rosbag 选项:开则同步 rosbag record /odom /odom_twist /my_nav_cmd_vel_test /nav_cmd_vel /status_code;summary 加 operator_note 字段。

⑤  指标 / 效果(口径怎么定义)

5.1 阶段完成度指标

| 阶段 | 状态 | 关键证据 |
|---|---|---|
| V0.1 旁路建图 | ✅ 完成 | my_map_server.py 加载 first_map.yaml → /my_static_map (911×661 @ 0.03m) |
| V0.2 旁路定位 | ✅ 完成 | validate_v02_localization.py 通过 |
| V0.3-1 AMCL TF | ✅ 完成 | /my_map → odom → base_footprint TF 链 |
| V0.3-2 shadow move_base | ✅ 完成 | /my_nav_cmd_vel_test 影子输出 |
| V0.3-3 shadow 多目标验证 | ✅ 完成 | 5 目标 A/B/C 通过 |
| V0.4 safety bridge 代码 | ✅ 完成 | 283 行,5 道安全门 |
| V0.4 手动真实运动 | ✅ 完成 | 0.25m / 0.944m / 2.034m + 急停自动停桥 |
| V0.4 move_base 闭环首次真实导航 0.5m | ✅ 完成 (2026-06-03) | status:3 "Goal reached." |
| SBUS 手动遥控恢复 | ✅ 完成 | /key_cmd_vel 抢占 mux priority=10 |
| 急停自动停桥 | ✅ 真实验证 | 按下后 110201000013 → bridge disable → zero_burst x10 → unregister |
| P2 5-trial 闭环 | ⚠️ 4/5=80% 有保留通过 (2026-06-09 17:42) | 见下表 |

5.2 P2 5-trial 详细数据(工程验收口径)

工程验收口径(严格执行):

terminal_status=3  +  odom 净位移 ≥ 0.25m
+  amcl 净位移 ≥ 0.20m  +  amcl_jump_suspected=false
+  chassis 超调 ≤ 60%  +  bridge 收尾零速

| Trial | start pose (x, y, yaw) | odom(m) | amcl(m) | shadow az | chassis max_az | status | ok |
|---|---|---|---|---|---|---|---|
| 1 | (8.554, 1.643, 2.75) | 0.407 | 0.368 | 0.0467 | 0.0599 | 3 | ✓ |
| 2 | (8.222, 1.802, 2.69) | 0.367 | 0.408 | 0.0600 | 0.1167 | 3 | ✓ |
| 3 | (7.869, 2.006, 2.64) | 0.410 | 0.412 | 0.0 | 0.1300 | 3 | ✓ |
| 4 | (7.522, 2.229, 2.52) | 0.407 | 0.403 | 0.0 | 0.1723 | 3 | ✓ |
| 5 | (7.198, 2.469, 2.71) | 0.208 | 0.209 | 0.0600 | 0.1912 (spike) | null timeout | ✗ |

5 个安全检查全部通过:

✓ bridge enable/disable 都 success

✓ end_odom_twist_zero: true(收尾干净)

✓ amcl_jump_suspected: false(没有定位跳变)

✓ dwa_reset costmap_reset_ok: true(每次 trial 前清空 costmap)

✓ 整个过程无安全事故

原始日志归档:robot_runtime_logs/v04_safety_bridge_20260609/p2_trials_20260609.jsonl 已从机器人拉回并复算,确认 4/5 通过。

5.3 V0.4 首次闭环关键数据(2026-06-03)

链路: /my_move_base → /my_nav_cmd_vel_test → v04_safety_bridge → /nav_cmd_vel → 底盘驱动
目标: 0.5m 前方(由 AMCL 当前位姿动态计算)
ODOM 位移: 2.343 → 2.673 (+33cm)
AMCL 位移: (3.946, 3.077) → (4.082, 2.824) (~29cm)
Goal status: 3 ("Goal reached.") ✅
桥接参数: deadman=5s, max_linear_x=0.12 m/s(早期版本,后改回 0.5s + 0.05 m/s)
Oscillation: timeout=0.0 (disabled), distance=0.5
SBUS 遥控: 在线可用
/nav_cmd_vel: 完成后立即 disable,零 burst 释放

5.4 关键验证测试清单

| 测试 | 脚本 | 验证内容 |
|---|---|---|
| V0.2 AMCL 闭环 | validate_v02_localization.py | AMCL 位姿 vs 真实坐标一致 |
| V0.3 shadow 多目标 | validate_v03_shadow_goals.py | 5 目标 shadow 不入底盘,仅观察 |
| V0.3 键盘停机 | v03_dynamic_mux_stop_test.py | Keyboard teleop 立即抢占 mux (priority=10) |
| V0.4 首次 0.5m | v04_p2_repeated_motion_test.py | 见上表 5-trial 数据 |
| 急停真实链路 | SAFETY_RULES.md | 110201000013 → enable_change false → zero_burst_start count=10 → publish_zero x10 → zero_burst_done → output_publisher_unregistered |

⑥  复盘(坑点、风险、下一步)

6.1 真实踩过的坑(7 个关键)

坑 1:把 odom 位移当成物理运动确认
症状:首次 Odom 有约 5.4 cm 增量,但现场肉眼无法确认车体移动。
根因:cmd_vel → mux → nodelet → 串口 → 电机 → 轮胎 → 地面 6 层抽象,odom 只反映电机编码器积分,不反映轮胎是否打滑。
修复:新增「必须三方核对(odom + AMCL + 现场肉眼)」作为证据链。
教训:每跨过一层抽象都必须有独立证据。

坑 2:状态码白名单被「初始按下急停」误放进来(120101000000)
症状:早期白名单里有 120101000000,意味着按急停后桥还能 enable。
根因:只用「未列出 = 拒绝」的反向策略,但急停的初始/持续两种状态码都需要显式拒绝。
修复:从白名单移除,加入 110302000000 (driver 释放后回归码)。
教训:白名单要按 StatusCode.h 头文件语义逐条 round-trip,并且要在真实 2 m 测试中按下急停验证 disable 链路。

坑 3:AMCL「跳变」最初被假定为唯一根因
症状:trial 1-3 时怀疑 AMCL 跳变导致 odom 不对齐 amcl。
真相:5-trial 多数样本 amcl_jump_suspected=false,根因其实是 DWA/costmap 曲线 + 底盘速度超调。
修复:v04_p2_repeated_motion_test.py 加 amcl_jump_threshold + 复算逻辑,以及 clear_costmaps 服务调用。
教训:对单一根因假设用 sanity check 复算。

坑 4:costmap 阈值误判
症状:/scan 看到 147 个纸箱点,但 costmap 死活是全 0。
根因:OccupancyGrid.data 由 uint8 [0-255] 在发布时被映射成 int8 [-1, 100]。
修复:value>=99 当 lethal, value=99 当 inscribed;8 象限 polar probe + ASCII 热力图。
教训:任何 ROS 字段跨语言/跨模块的数据契约容易踩坑。

坑 5:原厂参数不能直接作为开源 move_base 的运行配置
症状:[OEM global planner]、[OEM tof layer]、[OEM narrow layer] 是私有 plugin。
修复:reference/factory_move_base_param/ 只作为参数改造来源,正式运行参数仍在 config/v03_move_base_shadow.yaml 中维护,只用 3 层开源 plugin + 社区 navfn + DWA。
教训:任何「参数迁移」先看 plugin 名是否在开源包内。

坑 6:maxmal.launch 中断后 ROS master 会掉线
症状:必须手动重启 roscore 才能恢复。
真相:桌面自启动方案 (gnome-terminal.desktop → /opt/ros/noetic/share/[OEM bringup]/startup.sh) 稳定性差。
教训:桌面自启动是下一个阶段的工程债,下一步要在 systemd 层做 watchdog。

坑 7:SBUS CH7 ON 时会向 /key_cmd_vel 发布 angular_z ≈ -0.0058
症状:持续抢占 mux 与 bridge。
根因:SBUS 旋钮 CH7 默认开关置位时,持续发出一个微小 angular 偏置。
修复:P2 前保持 CH7 OFF / /cmd_vel_mux/active=idle。
教训:任何「优先级更高的源」都要在预检中禁止非零。

6.2 仍存的风险

| 风险 | 严重度 | 触发条件 | 缓解 / 待办 |
|---|---|---|---|
| Chassis 速度超调 linear 32-46% / angular 27-55% | 🟡 中 | DWA cap=0.05/0.10 vs chassis 实际响应 0.07-0.19 | P3 开环标定 openloop_calib.py (已写 4 轮,但 Jetson 本机连不上底盘串口,需底盘端 SSH 上去跑) |
| DWA 局部曲线 trial 1-2 影子 az=-0.06 恒定 | 🟡 中 | /my_move_base 启动后 carryover | 部分已通过 clear_costmaps 修复;P3 考虑加 reset_plugin |
| Trial 5 chassis spike max_odom_angular=0.1912 | 🟡 中 | chassis 偶发抖动 → timeout | 需要 chassis 单独治理,不在本项目范围 |
| 桌面自启动不稳 maxmal.launch 崩后要手动 | 🟠 中 | 当前是 GNSS 桌面 + gnome-terminal 串联 | 需 systemd watchdog |
| SBUS CH 偏置 CH7 ON 时抢占 mux | 🟢 低 | 用户操作 CH7 | 当前保持 OFF;P3 加启动时 CH7 自检 |
| P2 严格 0.5m 净位移未达到 实际 0.41m | 🟡 中 | chassis 超调 + DWA 曲线 | 已工程验收 80%;P3 + chassis 标定后可能提升 |

6.3 下一步(P3 + V0.5 路线图)

立即可做:

  ① 把 4/5 验证通过做成自动化回归:v04_p2_repeated_motion_test.py 加上 batch 模式

  ② 给桥加 metric export(success rate, disable reason count)

  ③ 把 costmap 阈值诊断做成 costmap_audit 工具,防止下次再踩坑

P3 路线图(V0.4 补完):

  ① chassis 速度标定:开环注入标定 linear/angular 实际响应(openloop_calib.py 已写 4 轮 645 行,但 Jetson 本机连不上底盘串口,需要在底盘端 SSH 上去跑)

  ② SBUS 旋钮零位标定

  ③ DWA carryover 进一步根治(考虑加 reset_plugin)

V0.5 路线图(从 下一步执行方案_V0.4-补完与V0.5路线图.md):

  • P3 软引导线(navfn 插入中间点,current path:ROS1 Navigation + TEB Planner 替换 DWA)

  • P3 V0.5 多次重复试验(≥10 次成功率统计)

  • P4 V0.5 自动对接(保留原厂 [OEM]_auto_dock 行为,纯调度层重构)

  • RViz 交互式目标发布

  • 远程接管(WebRTC + SBUS 复用)

  • 多底盘协作(fleet management)

  • 最后一阶段:串口协议完全替代

6.4 工程教训总结(9 条铁律)

1. [安全第一] 任何让真实底盘动的 PR 必须有 5 项安全门 + 现场急停就绪 + 人站车旁。

2. [审计日志] events.jsonl 必须包含所有状态变更 + 输入/输出 + 拒绝原因,用于事后复盘。

3. [影子模式] 新算法先走影子 topic (/my_*),验证通过再切到 /nav_cmd_vel。

4. [白名单显式拒绝] 不要用「未列出 = 拒绝」反向策略,危险码必须显式拒绝。

5. [上游限幅 ≤ 下游限幅] 否则会让控制器持续偏离预期。

6. [状态机清理] 跨 trial 的状态必须显式清理(clear_costmaps),不能假设 fresh start。

7. [三方核对] 物理运动必须 odom + AMCL + 现场肉眼三方一致才能确认。

8. [数据诊断优先] 排查预设方向往往错,真实根因要靠 polar probe / ASCII 热力图等可视化诊断。

9. [跨模块数据契约] OccupancyGrid.data 是 int8 [-1, 100] 不是 uint8 [0, 255],跨模块数据契约容易踩坑。

────────────────────────────────────────

[六段式总结] 本项目核心是「把可控性拿回来」。原厂栈把所有控制权藏在 .so 里,你只能「用」,不能「改、查、审」。开源替换不是单纯为了「用免费」,而是为了让每一行 ROS 消息、每一个 enable/disable、每一次急停都「有迹可循、可重放、可复盘」。

第二章  原厂背景痛点深度拆解

本章把前文 ① 业务需求 中提到的「原厂背景痛点」逐条深讲。每条都包含:① 这条痛点到底卡在哪(技术细节)、② 它怎么具体卡死你的工作、③ 真实证据从 [OEM] 文件夹哪里来。

痛点 ①  闭源黑盒

1.1 这条到底卡在哪

原厂栈的私有命名空间 — 你整套控制平面全在 [OEM identifier]* 包里,根本不是社区 ROS:

/move_base ([OEM move_base])
  package: [OEM move_base]
  type:    [OEM move_base]
  全局规划器: [OEM global planner]/[OEM_NavfnROS]    ← 私有 plugin
  局部规划器: [OEM local planner]/[OEM_ODWA_planner]  ← 私有 plugin

如果想改 max_vel_x,你有三种选择,但全都不爽:

选择 1:改 .yaml 文件,重启节点 → 原厂 .yaml 在 /home/[OEM]/[OEM_config_dir]/robot_param/nav_param/move_base_param/。改了 max_vel_x=0.15 → 0.10 后,原厂内部 transform 把它怎么变成最终轮速?不知道。

选择 2:看原厂 C++ 源码 → /opt/ros/noetic/lib/[OEM move_base]/[OEM move_base] 是二进制 → /opt/ros/noetic/share/[OEM move_base]/ 只有 launch + yaml → 真正的逻辑在 .so 里,没有源码。

选择 3:跑 rosnode info /move_base 看它动态加载了什么 plugin → 是能看到 pluginlib 列表,但 plugin 内部代码看不到 → [OEM dwa planner] 对全向底盘的特殊处理(holonomic_robot=true + 4 轮独立控制)怎么把 linear.x + linear.y + angular.z 转成 4 个轮速?完全黑盒。

1.2 业务含义

客户要做的是「我自己的业务逻辑」,比如「机器人只在某些区域允许走」或者「看到特定二维码就停」。这些用原厂黑盒做不了 — 你只能调原厂给的 .yaml 字段,加新业务规则要么找原厂定制(贵 + 慢 + 闭源),要么从栈底换掉。

痛点 ②  私有插件

2.1 costmap 的 7 层,4 层是私有 plugin

# === 公开标准 layer (社区 costmap_2d 有) ===
static_layer        # 静态地图
obstacle_layer      # 激光 / 深度相机障碍
inflation_layer     # 障碍物膨胀

# === 原厂私有 layer (社区 costmap_2d 没有) ===
[OEM depthcamera layer]   # 深度相机专用
[OEM tof layer]    # 超声/TOF
[OEM narrow layer]        # 窄通道专用
[OEM dynamic layer]       # 动态地图

私有 layer 实例:[OEM tof layer]

[OEM tof layer]:
  topic: sonars
  sensor_frame: laser_link
  obstacle_range: 1.0
  raytrace_range: 20.0
  max_range: 0.35
  reject_sonar_frames: ultra_B_L_link ultra_B_R_link ultra_F_L_link ultra_F_R_link
  inflate_rate: 0.1                              # 私有参数,不知道干嘛的

它怎么卡死你(4 个具体问题):

问题 1:你不能直接拿社区 costmap_2d 跑原厂 launch — [OEM tof layer] 是原厂自己写的 costmap_2d::Layer 子类,编译成 lib[OEM]_layers.so。

问题 2:开源 shadow move_base 必须把私有 layer 拿掉,换成等价开源实现或干脆不用。

问题 3:那些私有 layer 实际做了啥,你只能猜([OEM tof layer] 把 < 1m 单独成层;[OEM depthcamera layer] 处理盲区)。

问题 4:你的 loss 函数变了 — 原厂 costmap 累加了 7 层,你换成 3 层后:障碍物感知范围缩小 / 没有超声的近距离安全网 / 没有窄通道的强制居中。这就是为什么后面要做 v04_safety_bridge + 速度限幅 + deadman — 因为没有原厂那么多层保险,你得自己造一层。

痛点 ③  反光板依赖

3.1 [OEM localization] 增强版 AMCL,关键差异 use_reflector=true

/[OEM localization]
  订阅: /scan /initialpose /reflector_list(私有) /fields_info(私有) /tf
  参数: 粒子数 500~2000, 激光模型 likelihood_field, 里程计 omni(全向),
         UWB use_beacon=false, 反光板 use_reflector=true  ← 关键!

反光板机制 vs 普通 AMCL

[普通 AMCL]            激光 vs 地图, 找到最像地图的位姿
                       弱点:走廊里所有位置扫描数据很像,容易混淆(perceptual aliasing)

[原厂 + 反光板]        激光 vs 地图 + 激光 vs 反光板列表
                       反光板是「绝对坐标」,看到反光板(id, x, y)就知道当前位姿
                       抗 perceptual aliasing 强很多

它的解法 — 改用纯激光开源 AMCL

rosrun amcl amcl \
    _use_map_topic:=true \
    _global_frame_id:=my_map \
    _laser_model_type:=likelihood_field \
    _laser_max_beams:=120 \
    _laser_sigma_hit:=0.12 \
    _laser_likelihood_max_dist:=1.0 \
    _min_particles:=5000 _max_particles:=18000 \
    _tf_broadcast:=true \
    _initial_pose_x:=9.539 _initial_pose_y:=2.648 _initial_pose_a:=-1.309

痛点 ④  离线 / 部署困难

原厂工程的「耦合」问题 — 所有配置都绑在一个 ros 工程里,maxmal.launch 串联 20+ 子 launch,改一处要重启整个系统。

4 个具体场景:

场景 A 改 max_vel_x → 必须 pkill roslaunch [OEM bringup] maxm 后 nohup 重启 maxmal.launch

场景 B 改路径策略 → 找原厂定制 ¥¥¥ + 1 个月 + 闭源;你的开源做法:costmap keepout_filter,1 行 yaml

场景 C 没网络 → 重装介质找不到,只有找原厂;开源栈你的 my_ws 包都打包好了,离线可装

场景 D rosdep 依赖冲突 → 原厂 .so 针对 Noetic 2022 编译;升级 2025 版,ABI 兼容但行为差异

痛点 ⑤  售后黑盒

4 个业务成本场景:

出货后运维:5 年 TCO = 硬件 + 原厂软件维护费(过保后 ¥X 万/年)

适配新业务(机械臂):原厂 [OEM move_base] 不知道机械臂,需找原厂 ¥XX 万 + 2-3 月;你的开源:改 footprint + 自定义 layer,1 周

跨平台迁移:原厂只控制 [OEM] 单一型号;你的 my_ws 改 5 个参数(URDF / 雷达 IP / footprint / TF / costmap 范围)可复用

学术研究:原厂算法层私有,没法发论文;开源 AMCL/DWA/navfn 可直接基于发论文

你的解法 — 全栈可审计:

① events.jsonl:每次 enable/disable/限幅/急停都写一行 JSON
② SHA256 校验:P0-1 白名单修改有 sha256 01a510c8 验证
③ 影子栈模式:任何 DWA 改动先在 /my_nav_cmd_vel_test 上观察,不入底盘
④ 回滚脚本:restore_factory.sh + start_v03_amcl_tf.sh rollback,一键回原厂
⑤ 文档链:25+ 个 docs/validation/*.md,每步验证都有留档
⑥ 三方核对:odom + AMCL + 现场肉眼,任何物理运动结论都需要三方一致

附录 A  关键文件清单

本附录列出 [OEM] 文件夹中,支撑本项目业务讲解的核心证据文件。所有路径相对 H:\逆向底盘\ 根目录。

A.1 正式控制系统整理包 ([OEM identifier]/)

[OEM identifier]/
├── README.md                                  # 总入口
├── MANIFEST.md                                # 文件清单与用途
├── CURRENT_STATUS.md                          # 2026-06-10 审查修正版状态
├── DEPLOYMENT.md                              # 部署与启动流程
├── SAFETY_RULES.md                            # 安全规则与急停链路
├── PACKAGE_AUDIT_20260528.md                  # 完整性审计
├── ros_workspace/my_robot/                    # 完整 my_robot 包
├── maps/first_map.{yaml,pgm}                  # 当前 AMCL 地图 (911×661 @ 0.03m)
├── reference/factory_move_base_param/         # 原厂参数快照
├── robot_chassis_snapshot_20260528/           # Jetson 端文件镜像
├── docs/workflows/                            # 工作流文档
├── docs/validation/                           # 验证日志(25+ 文件)
├── docs/status/                               # 状态快照
└── docs/reverse_engineering/                  # 架构分析文档

A.2 架构文档 (woosh底盘逆向仿制/)

Woosh_[OEM AMR Platform]_底盘完整软件控制架构说明文档.md   # 758 行 8 层架构
MinerU_markdown_202605211440504_5fe9f5ab.md              # 逆向资产盘点
MinerU_markdown_202605211440910_390ced8e.md              # V0.1 → V0.2 实操日志
MinerU_markdown_202605261057171_1d47d26a.md              # 逆向文本摘录

A.3 对话记录整理 (对话记录整理/)

[OEM identifier].2_对话记录整理.md            # V0.2 调试 11 件事
[OEM identifier]对话记录整理.md              # V1 完整对话
[OEM identifier]-3_1_costmap_integration_fix_对话记录整理.md  # costmap 阈值修复
v04_影子栈shadow_bringup_方案起草{1-7}_对话记录整理.md  # 7 阶段方案演变
[OEM identifier]安全增强与功能迭代_对话记录整理.md  # 4 轮增强
woosh_阶段0对齐与环境核对_对话记录整理.md  # 阶段0 对齐核对

A.4 历史阶段会话文件 ([OEM]/)

session-ses_145b.md (278KB)             # 主线 V0.2 → V0.3
session-ses_145b22.md (278KB)           # 主线重复
session-ses_1074.md (46KB)              # openloop_calib 起源
session-ses_154a.md (199KB)             # P0 状态码白名单
session-ses_168f.md (139KB)             # safety bridge 调试
session-ses_1695.md (615KB)             # 最大对话集
session-ses_169b.md (179KB)             # restore_factory.sh 起源
v04 影子栈shadow bringup 方案起草{1-7}.md  # 7 阶段方案(300KB+)
openioop_calib.py安全增强与功能迭代{1-4}.md  # openloop_calib 4 轮
阶段0对齐与环境核对{1-6}.md             # 阶段0 多轮对齐
开环底盘速度响应标定修订版任务.md         # 标定任务书
CURRENT_STAGE.md (3KB)                   # 当前阶段速查
P1_3_1_costmap_fix_log.md (1.4KB)        # costmap 修复简版

A.5 其他

woosh1/                                  # 早期快照(5 月底)
[OEM]-main/                              # GitHub 镜像候选
[OEM]-archive/                           # GitHub 归档
output/                                  # 已生成的 docx 报告(v1/v2)
do_push*.sh / push_to_github.sh          # 推送脚本

附录 B  一页式总结速查表

B.1 六段式一页式总结

| 项目属性 | 内容 |
|---|---|
| 项目名称 | [OEM AMR Platform] 底盘开源控制系统替换 |
| 时长 | 2026-03 至 2026-06(4 个月) |
| 性质 | ROS1 Noetic 室内 AMR 导航控制栈,用社区 amcl + navfn + dwa_local_planner 完整替换原厂闭源栈 |
| 硬件 | 全向移动底盘(500×700×340mm,50kg 空载,100kg 负载) + Jetson 主控 + 双 Oradar MS500 激光 + Orbbec 深度相机 |
| 核心交付物 | v04_safety_bridge.py(283 行,5 道独立安全门) + start_v03_amcl_tf.sh(299 行,TF-enabled AMCL 启动) + v04_p2_repeated_motion_test.py(457 行,5-trial runner) |
| 验收状态 | P2 5-trial 4/5=80% 工程验收通过(2026-06-09 17:42),原始 jsonl 已归档 |
| 下一步 | P3 chassis 标定 + V0.5 软引导线 + 多目标连续导航 + 远程接管 + 多底盘协作 |

B.2 5 大痛点一页式速查

| 痛点 | 卡点 | 解决思路 |
|---|---|---|
| ① 闭源黑盒 | C++ 代码在 .so / lib[OEM]_layers.so 里,无源码 | 用社区 amcl + navfn + dwa + costmap_2d 替换 |
| ② 私有插件 | [OEM tof layer] / [OEM narrow layer] / depthcamera / dynamic 4 层私有 plugin | 只用静态 + 障碍 + 膨胀 3 层开源 + 自写 safety_bridge 补偿 |
| ③ 反光板依赖 | use_reflector=true,搬到新场地要重新贴板 | 改用纯激光 AMCL + 5000-18000 大量粒子 + estimate_initial_pose 自动估计 |
| ④ 离线/部署困难 | 改一处 max_vel_x 要重启 maxmal.launch | my_ws 覆盖包 + 模块化脚本 + events.jsonl 审计日志 |
| ⑤ 售后黑盒 | 栈崩了只有原厂能修,过保后维护费高昂 | 全栈可审计(events / SHA256 / 影子栈 / 一键回滚 / 文档链 / 三方核对) |

────────────────────────────────────────

「让每一行 ROS 消息都可审计, 让每一次急停都可复盘」

— 文档结束 —
