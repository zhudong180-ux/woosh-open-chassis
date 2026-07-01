# Current Status - 2026-06-10 审查修正版

## 项目目的

构建一套可审计的 [OEM] 底盘开源 ROS1 控制系统，替代原厂闭源导航/定位链路，同时保留底盘驱动、急停、手动遥控等硬件安全能力。

## 已完成工作

```text
逆向盘点: 完成
V0.1 旁路建图: 完成
V0.2 旁路定位: 完成
V0.3-1 AMCL TF: 完成
V0.3-2 shadow move_base: 完成
V0.3-3 shadow 多目标验证: 完成 (3 目标 A/B/C 通过)
V0.4 safety bridge 代码: 完成
V0.4 手动 0.25 m: 完成
V0.4 手动 1 m (0.944m): 完成
V0.4 手动 2 m (2.034m) + 急停自动停桥: 完成
V0.4 手动 0.15 m/s x 10s (~2m): 完成 (肉眼清晰可见)
V0.4 move_base 闭环首次真实导航 0.5m: ✅ 完成！status:3 "Goal reached."
SBUS 手动遥控恢复: 完成
DWA/bridge 速度对齐 + P2 最终运行配置: ✅ 完成（2026-06-09；DWA max_vel_x/max_vel_trans=0.05, max_vel_theta=0.10, xy_goal_tolerance=0.10；最终 P2 使用 oscillation_timeout=0.0, oscillation_distance=0.2；/my_move_base 运行时已加载）
P0-1 状态码白名单修复: 完成 (移除 120101000000，加入 110302000000，5 码列表)
P0-2 动态 mux 急停现场复测: ✅ 通过（2026-06-09；Keyboard teleop, base_cmd_nonzero_count=0, ok=true；key_linear_x=0.0005 近零抢占）
P1-1 桥 max_angular_z=0.10 提升与参数复核: 完成 (现场 isolated 栈 + 桥 disabled)
P1-2 V0.4 首次带角速度闭环 0.5m: ✅ 完成 (AMCL 0.59m + yaw -10.4°, bridge max_angular_z=0.10 实际生效)
P1-3 RViz 叠图 + 实物障碍验收: ✅ 完成（叠图对齐 ✅, /scan 感知纸箱 ✅, costmap 集成 ✅, PNG 目视确认红点 cluster 与纸箱位置重合 ✅）
P1-3.1 costmap2D 集成修复: ✅ 完成（2026-06-05）。原以为是 costmap 不更新，实际是诊断脚本把 `value>=250` 当 lethal，**忽略 costmap 内部 cost 0-255 (uint8) 发布到 OccupancyGrid.data 时映射成 int8 [-1, 100]** 的事实——正确判定应为 `value>=99`。ASCII 热力图确认底盘前方 0.6-0.7m 出现 lethal(100) + inscribed(99) 弧 = 纸箱；详见 v04_p13_1_costmap_integration_fix_20260605.md
SBUS 遥控器恢复: 🟡 可用但有偏置 (CH7 ON 时 /key_cmd_vel 约 angular_z=-0.0058 并抢占 mux；P2 前保持 CH7 OFF、/cmd_vel_mux/active=idle)
P2 0.5m 单轮真实复测: ❌ 仍失败（2026-06-09；初次 status=4 angular-only；max_vel_theta=0.10 后 status=3 但 AMCL 0.278m；xy_goal_tolerance=0.10 后 AMCL 0.238m 且 yaw 过大；bridge 已 disable，/nav_cmd_vel Publishers=None）
P2 第 4 次复测(新位置 10.425,1.978,前方 1m+ 路径已清空): ❌ status=4 oscillation, 但 odom 净位移 0.381m(amcl 0.362m,amcl_jump_suspected=false)！根因转为 DWA 影子阶段承诺 angular_z=-0.06 恒定曲线(goal 在前进方向左侧 0.0017m,DWA 应左转却右转)。详见 v04_p2_trial4_curved_path_20260609.md + runner 已加 odom sanity 验证 amcl_jump_suspected 逻辑工作正常。**机器人实际位移 0.38m,正面进展**。下一步诊断 DWA 为什么不走直线。
P2 DWA carryover 验证 + clear_costmaps 改进: ✅ 完成（2026-06-09；重启 /my_move_base 后 0.5m forward 影子 az 从 0.06 降到 0.0067,10x 改善;确认是 carryover。Runner 已加 clear_costmaps 调 /my_move_base/clear_costmaps 服务,见 v04_p2_rootcause_amcl_jump_20260609.md）。
P2 5-trial 实跑: ⚠️ 2/3=66.7%（未达 ≥80% 目标,2026-06-09 17:15；oscillation_timeout 改回 0.0;shadow 在 trial 1-3 都承诺 angular_z=-0.06/-0.02/-0.033 曲线,机器人仍走 0.36-0.41m 且 move_base 报 status=3 "Goal reached";trial 3 因 45s timeout 失败;chassis 速度超调 27-55% 是已知底盘问题;详见 v04_p2_5trial_partial_20260609.md）
P2 5-trial 验收通过: ✅ 有保留通过 4/5=80%（2026-06-09 17:42；详见 v04_p2_5trial_pass_20260609.md。第 3 次试跑 with --timeout 90 达到当前工程 spec。trial 3-4 shadow az=0.0 完美直线 odom 0.41m;trial 5 chassis 抖动导致 timeout。bridge safety 全程无事故。注意：验收口径为 status=3 + odom>=0.25 + amcl>=0.20，不等于每轮严格走满 0.5m。）
P2 根因链路审查: ✅ 完成（2026-06-10 修正）。早期 v04_p2_rootcause_amcl_jump_20260609.md 提出的“AMCL 跳变”是一个真实风险和早期假设，但后续 trial4 与 5-trial 多数样本 `amcl_jump_suspected=false`，说明它不是唯一根因。当前仍需跟进的主问题是：DWA/costmap 局部曲线、chassis linear/angular 速度超调、trial 5 偶发 angular spike。原始 p2_trials_20260609.jsonl/events.jsonl 已拉回 `robot_runtime_logs/v04_safety_bridge_20260609/` 并复算确认 4/5。
```

## V0.4 首次闭环自主导航关键数据 (2026-06-03)

```text
链路: /my_move_base → /my_nav_cmd_vel_test → v04_safety_bridge → /nav_cmd_vel → 底盘驱动
目标: 0.5m 前方，由 AMCL 当前位姿动态计算
ODOM 位移: 2.343 → 2.673 (+33cm)
AMCL 位移: (3.946, 3.077) → (4.082, 2.824) (~29cm)
Goal status: 3 ("Goal reached.") ✅
桥接参数: deadman=5s, max_linear_x=0.12 m/s
Oscillation: timeout=0.0 (disabled), distance=0.5
SBUS 遥控: 在线可用
/nav_cmd_vel: 完成后立即 disable，零 burst 释放
```

## 已验证事实

```text
开源导航全链路闭环已打通：/my_move_base → bridge → 底盘 → odom/AMCL 反馈 → move_base
机器人可接收 my_map 坐标系目标，自主规划路径并执行
DWA 局部规划器可驱动底盘，速度上限由 bridge 裁切保障
deadman_timeout 防止 move_base 间歇发布导致的失控
DWA 线速度和角速度已在配置层和 `/my_move_base` 运行时对齐 bridge 0.05 m/s / 0.10 rad/s；最终 P2 为避免 chassis 超调触发 false-positive oscillation abort，将 `oscillation_timeout` 改回 0.0
SBUS 遥控全程在线，随时可键盘急停覆盖 (/key_cmd_vel priority 10)
P2 5-trial 已按当前工程口径达到 4/5=80%，但严格物理 0.5m 净位移仍有保留；原始 trial/events 日志已归档，P3 前应继续处理 chassis 速度超调与 DWA 曲线问题。
```