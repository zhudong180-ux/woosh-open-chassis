[OEM] 底盘开源控制系统替换项目

——开发过程问题与解决方案完整总结——

项目周期: 2026-03 → 2026-06  |  作者: zhudong180-ux

# 前言

本报告完整记录了 [OEM] OSH100 RangerPro 全向移动底盘开源控制系统替换项目从立项到上线的全部问题及其解决方案。项目历时 4 个月，覆盖建图、定位、规划、安全桥、闭环导航 5 个阶段共 11 个里程碑。

整理形式：按问题出现的时间顺序分 7 大类，每条问题包含「症状 / 根因 / 解决方案 / 验证 / 教训」5 个维度。便于在写简历、面试复盘、或后续类似项目参考时直接调用。

# 问题概览

项目期间共遇到并解决 20 个核心问题，按阶段分布：

| 阶段 | 问题数量 |
|---|---|
| 一、建图与定位阶段 | 2 个 |
| 二、影子导航 V0.3 | 3 个 |
| 三、安全桥 V0.4 | 4 个 |
| 四、闭环导航 P1/P2 | 2 个 |
| 五、SBUS 遥控与外部干扰 | 1 个 |
| 六、文件整理与 GitHub 上传 | 4 个 |
| 七、文档与简历整理 | 3 个 |
| 总体教训 | 4 条 |

# 一、项目初期（建图与定位阶段）

## 问题 1：原厂地图坐标系不兼容

| 症状 | 原厂 /map 坐标系基于私有 [OEM localization] 发布，开源 AMCL 无法直接使用 |
|---|---|
| 根因 | 原厂地图坐标系绑死在闭源插件，与社区 amcl + move_base 不兼容 |
| 解决方案 | 自写 my_map_server.py，从 first_map.yaml/pgm 发布到 /my_static_map，建立独立的 my_map frame |
| 验证 | 开源 AMCL 在 my_map 坐标系下成功收敛，初始位姿估计可用 |
| 教训 | 逆向替换闭源栈首先要解决坐标系隔离问题；my_* 命名空间成为后续所有影子组件的统一前缀 |

## 问题 2：AMCL 初始位姿难估计

| 症状 | 机器人断电重启后，AMCL 找不到初始位姿，需要手动对齐 |
|---|---|
| 根因 | 没有可用的 /initialpose 来源；原厂没有初始位姿估计工具 |
| 解决方案 | 写 estimate_initial_pose.py，用激光 vs 地图的得分网格搜索，给出 top-8 候选位姿 |
| 公式 | score = 击中数 - 0.15 × 空闲数 - 0.25 × 越界数 |
| 验证 | 实测输出 top-8 候选位姿排序正确，最优候选与人工对齐位姿一致 |
| 教训 | AMCL 重定位是工程化部署的最大障碍；用网格搜索 + 7×7 像素膨胀掩码是简单有效的方案 |

# 二、影子导航阶段（V0.3）

## 问题 3：标准 navfn + DWA 不能直接用

| 症状 | 原厂 move_base 用私有 [OEM DWA] 全向规划器 + 软引导线，社区 DWA 不支持全向底盘 |
|---|---|
| 根因 | 开源 DWA 是差速模型，[OEM] 底盘是 4 轮全向（max_vel_x 和 max_vel_y 都需要） |
| 解决方案 | 先用社区 DWA 做影子（只观察不执行），参数对齐原厂速度上限，等价于先用开源栈把链路跑通 |
| 教训 | 逆向替换应分阶段：先用开源栈模拟，再用全向 DWA 替换；不要一次到位 |

## 问题 4：影子启动误接真实底盘

| 症状 | 怕 /my_move_base 误发到 /nav_cmd_vel，接管真车 |
|---|---|
| 根因 | topic 命名没隔离；如果影子误发布，会直接驱动真实底盘 |
| 解决方案 | 影子 move_base 输出到 /my_nav_cmd_vel_test（独立 topic）；validate_v03_shadow_goals.py 启动前检测 /nav_cmd_vel 是否已有 publisher，有则拒绝运行 |
| 验证 | 多次误启动测试都正确拒绝，没有出现误接管 |
| 教训 | 安全第一原则：影子栈绝不直接发布到 /nav_cmd_vel；启动前检查是必要的安全门 |

## 问题 5：DWA carryover 残留

| 症状 | 连续 trial 试验时，前一次的轨迹残留在 costmap 里，影响下一次试验 |
|---|---|
| 根因 | /my_move_base 重启后 costmap 不自动清空 |
| 解决方案 | runner 加 clear_costmaps 服务调用，重启 /my_move_base 后 0.5m forward 影子 az 从 0.06 降到 0.0067（10x 改善） |
| 教训 | 重复试验时一定要清状态；clear_costmaps 服务是 ROS1 的隐藏但有效的能力 |

# 三、安全桥阶段（V0.4）

## 问题 6：底盘上报的状态码多达 70+ 种

| 症状 | 哪些状态码可以让桥 enable？哪些必须拒绝？没有文档 |
|---|---|
| 根因 | 原厂 StatusCode.h 没文档化，靠试验归纳 |
| 解决方案 | 维护白名单（5 码）：110201000000（driver normal 释放）/ 112101000022（相机通信 WARN）/ 110401000000（电源管理 normal）/ 112601000000（IMU normal）/ 110302000000（driver 释放后回归码） |
| 显式拒绝 | 120101000000（误判为正常）/ 110201000013（急停按下） |
| 教训 | 对未文档化的协议字段只能用现场试验归纳；白名单必须明确「接受」和「拒绝」两类，不能只列允许 |

## 问题 7：bridge 误把初始急停当成 normal

| 症状 | 按下急停后状态码 120101000000 被错放进白名单，bridge 不 disable |
|---|---|
| 根因 | 白名单归纳阶段没区分「按下瞬间」与「按下后稳态」 |
| 解决方案 | 移除 120101000000，加入 110302000000（释放后回归码），现场复测 base_cmd_nonzero_count=0 |
| 教训 | 安全相关代码必须现场复测，不能只看单元测试；白名单迭代要快、要小步、要可回滚 |

## 问题 8：bridge 速度上限过低

| 症状 | 默认 max_angular_z=0 导致 DWA 输出 angular 被 clip 到 0，机器人原地不动 |
|---|---|
| 根因 | 为保守起见初始值设 0，但实际全向底盘需要非零角速度 |
| 解决方案 | 提升到 max_angular_z=0.10 rad/s，参数复核通过（P1-1 阶段） |
| 教训 | 安全参数初始值设保守没问题，但要留出可调接口和文档化的「提升路径」 |

## 问题 9：bridge disable 后 /nav_cmd_vel 仍有 burst

| 症状 | bridge disable 那一瞬间还有最后一帧非零指令漏出去 |
|---|---|
| 根因 | publisher 关闭时 buffer 里的指令还会发出去 |
| 解决方案 | 5 道安全门：(1) 状态门 status_callback / (2) 速度门 sanitize_cmd / (3) 时序门 timer_callback / (4) Burst 门 start_zero_burst / (5) 注销门 unregister_output_publisher。disable 后先发 10 帧 zero burst，再注销 publisher |
| 验证 | 物理急停按下后，bridge 在 < 100ms 内 disable，零 burst 10 帧发出，publisher 注销，/nav_cmd_vel Publishers=None |
| 教训 | disable 不能只是「不再发送」，要主动「清空已有指令」+「注销 publisher」 |

# 四、闭环导航验证（P1/P2）

## 问题 10：RViz 叠图障碍物不显示

| 症状 | costmap 看上去没有 lethal cell，但 /scan 显示 0.6-0.7m 处有纸箱 |
|---|---|
| 根因（早期误判） | 以为是 costmap 不更新 |
| 根因（真实） | 诊断脚本把 value>=250 当 lethal，忽略了 costmap 内部 cost 0-255 (uint8) → OccupancyGrid.data 时映射成 int8 [-1, 100] 的事实 |
| 正确阈值 | value>=99（lethal=100, inscribed=99） |
| 验证 | ASCII 热力图确认底盘前方 0.6-0.7m 出现 lethal(100) + inscribed(99) 弧 = 纸箱 |
| 教训 | 诊断工具要懂内部数据编码；int8 [-1, 100] 映射是 ROS1 经常踩的坑 |

## 问题 11：P2 5-trial 首次只过 2/3

| 症状 | 5-trial 第一次只过 2/3 = 66.7% |
|---|---|
| 根因（早期假设） | 以为是 AMCL 跳变 |
| 根因（修正） | DWA carryover + chassis 速度超调（linear 32-46%, angular 27-55%） |
| 解决方案 | oscillation_timeout 改回 0.0（避免超调触发 false-positive abort）；xy_goal_tolerance=0.10 + max_vel_theta=0.10；clear_costmaps + odom sanity + 90s timeout |
| 结果 | 5-trial 第二次 4/5 通过（保留 80%，trial 5 因 chassis angular spike timeout） |
| 教训 | 根因会随试验数据演化；P2 的 rootcause_amcl_jump 文档自己降级说「不能再作为最终根因使用」是诚实的工程态度 |

# 五、SBUS 遥控与外部干扰

## 问题 12：SBUS CH7 ON 时 /key_cmd_vel 抢 mux

| 症状 | CH7 ON 时 /key_cmd_vel angular_z≈-0.0058 会持续抢占 mux |
|---|---|
| 根因 | SBUS 优先级 10 是设计上的最高优先级（永远可以接管），但任何遥控器漂移都会抢占 |
| 解决方案 | P2 前保持 CH7 OFF、/cmd_vel_mux/active=idle |
| 设计保证 | SBUS 优先级 10，永远高于导航优先级 3 |
| 教训 | 硬件优先级比软件优先级更可靠；调试时必须把所有遥控器通道关闭 |

# 六、文件整理与 GitHub 上传

## 问题 13：原厂敏感信息散落 200+ 文件

| 症状 | plugin 名、IP、邮箱、密码、hostname 散落在工作流、验证、对话、word 文档中 |
|---|---|
| 根因 | 开发过程中使用了真实 OEM 字段做调试 |
| 解决方案 | 写 sanitize.py + build_docs.py 脚本，自动正则替换 OEM 字段；50+ 规则覆盖：plugin 类名、内部 IP、子网、GitLab URL、APT URL、SDK 版本、maintainer 名、USB VID:PID、密码、SDK 路径；敏感字段全部替换为 [OEM ...] / [INTERNAL_IP] / [REDACTED] |
| 教训 | 整理是工程的一部分；不能等交付时才做，要从一开始就有「对外字段」的概念 |

## 问题 14：docx 目录字段（PAGEREF）残留 OEM 文本

| 症状 | Word TOC 的 PAGEREF 字段里保留了原始章节标题（含 OEM 字段），python-docx 默认不清理 |
|---|---|
| 根因 | TOC 字段存储在 word/document.xml 的隐藏 <w:fldChar> 节点中 |
| 解决方案 | 手动遍历 word/document.xml 的所有 <w:t> 节点并脱敏 |
| 教训 | docx 不是纯文本格式；要脱敏必须理解 Office Open XML 结构 |

## 问题 15：网络封锁 GitHub HTTPS 443

| 症状 | curl -I https://github.com 超时，git push 失败 |
|---|---|
| 根因 | GFW 间歇性干扰 HTTPS 端口；ICMP（ping）放行 |
| 解决方案 | 配代理 git config --global http.proxy http://127.0.0.1:7890 + https.proxy；调大 http.postBuffer=500MB |
| 教训 | 在中国大陆 push GitHub 要走代理；https.postBuffer 默认 1MB 太小 |

## 问题 16：proxy 切断 ARCHIVE 上传

| 症状 | MAIN 234 KB 推成功，ARCHIVE 2 MB 推到 559 KB/s 时断 |
|---|---|
| 根因 | 长连接 + 大包 + GFW 干扰三者叠加 |
| 解决方案 | 调大 http.postBuffer 到 500MB；重试脚本（do_push_archive_retry.sh），11.22 MiB/s 一口气传完 |
| 教训 | 大文件 push 要预留重试机制；postBuffer 是隐藏但关键的性能参数 |

# 七、文档与简历整理

## 问题 17：混淆两个仓库的区别

| 症状 | 用户困惑公开 vs 私有仓库的不同 |
|---|---|
| 解决方案 | 类比解释：公开 = 餐厅菜单，私有 = 厨房全部备菜记录 |
| 教训 | 面向非技术用户的解释要用类比；技术细节对用户是噪音 |

## 问题 18：六段式业务讲解是 .docx 不便上传

| 症状 | docx 不能直接在 GitHub 上渲染 |
|---|---|
| 解决方案 | 写 docx_to_markdown() 自动转换 + 保留 docx 兼容 Word 用户；两个格式同时上传 |
| 教训 | GitHub 友好格式（md）和人类可读格式（docx）要双修 |

## 问题 19：逆向工程报告含 122 条源码路径 + 12 个开发路径

| 症状 | 原文档详细列出了每个 .so/.cpp/.h 的开发机路径，对 OEM 极度敏感 |
|---|---|
| 解决方案 | 脱敏版隐藏具体路径、SDK 二进制名、VID:PID、GitLab URL；只展示通用方法论 |
| 教训 | 「逆向能力」是简历亮点，「逆向结果」是商业机密；公开版只保留方法论 |

## 问题 20：原始 1.4 GB OEM 闭源代码包不能入 git

| 症状 | 原厂快照包含 3059 个文件、1.39 GiB 的闭源 ROS 包（[OEM bringup]、[OEM]_ar_track、[OEM identifier] 等） |
|---|---|
| 解决方案 | 保留本地磁盘 + 生成 OEM_SNAPSHOT_SHA256_INDEX.md（3059 个文件的 SHA-256 + 大小清单）入 git |
| 教训 | Git LFS 不是万能的；商业敏感资产最安全的做法是「不入 git + 用 hash 证明完整性」 |

# 八、总体教训（4 条）

## 教训 1：安全设计要「白名单 + 默认禁用 + 多道门」

单道防线不够。桥用 5 道安全门（状态门 / 速度门 / 时序门 / Burst 门 / 注销门）才能保证真实急停一定生效。任何一道门失效，其他门仍能兜底。

## 教训 2：静态检查替代不了现场试验

5 个状态码（110201000000 / 112101000022 / 110401000000 / 112601000000 / 110302000000）都是 SSH 进车 + 现场按急停 + 记录状态码归纳出来的。代码写得再漂亮，没在真车上跑过都不知道对不对。

## 教训 3：数据可视化要懂内部编码

uint8 → int8 映射不搞清楚，诊断脚本会给出完全错误结论（costmap 误判）。调试 ROS1 时要熟悉 OccupancyGrid、TF、time 的内部表示。

## 教训 4：OEM 机密保护要贯穿所有交付物

一次不脱敏就全功尽弃——脱敏脚本要扫遍 .md / .yaml / .docx / .docx 内的隐藏字段。本项目共写 50+ 条脱敏规则，覆盖 plugin 类名、IP、子网、GitLab URL、APT URL、SDK 版本、maintainer 名、USB VID:PID、密码、SDK 路径。

# 九、项目最终成果

| 公开仓库 | https://github.com/zhudong180-ux/[OEM]-open-chassis |
|---|---|
| 私有仓库 | https://github.com/zhudong180-ux/[OEM]-reverse-engineering-journal |
| 公开文件数 | 66 个 |
| 私有文件数 | 158 个 |
| 覆盖阶段 | V0.1 建图 → V0.2 AMCL → V0.3 影子 move_base → V0.4 safety bridge → P0-1 / P0-2 / P1-1 / P1-2 / P1-3 / P1-3.1 / P2 |
| 验证指标 | P2 5-trial 闭环 4/5 = 80% 通过；急停自动停桥 100% 验证 |
| 核心技术栈 | ROS1 Noetic + Python + Bash + AMCL + move_base + DWA + costmap_2d + LiDAR + 深度相机 + SBUS 遥控 |
| 累计代码 | 12 个 Python/Shell 脚本 + 3 个 YAML/JSON 配置 + catkin 包 |
| 总文档量 | 25 个工程文档（4 工作流 + 12 验证 + 1 状态 + 1 MANIFEST + 1 CURRENT_STATUS + 1 DEPLOYMENT + 1 SAFETY_RULES + 1 PACKAGE_AUDIT + 4 README）+ 6 篇技术综述 + 2 份业务/审计文档 |
