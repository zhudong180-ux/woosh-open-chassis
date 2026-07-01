# V0.4 P1-3 验证记录 — 2026-06-05

## 任务
- 现场 RViz 叠图验收（静态地图 + global costmap + local costmap + /scan + AMCL）
- 实物障碍响应：底盘前方 0.5-1.0m 放纸箱，观察 local costmap lethal 出现

## 现场状态（验证时刻）
- chassis AMCL: (12.725, 0.237), yaw=0.40 rad
- 桥 enabled=false；/nav_cmd_vel Publishers=None
- /status_code=112101000022（在白名单内）
- SBUS：/key_cmd_vel 30Hz zero，/cmd_vel_mux/active="Keyboard teleop"
- 节点：/my_amcl + /my_map_server + /my_move_base + /v04_safety_bridge + /sbus_serial_node + /sbus_speed_ctl_node

## 接受度结论

### 1. 静态 + global costmap 叠图 ✅
- /my_static_map 来自 first_map.yaml，origin=(-5.58, -6.89), res=0.030, w=911 h=661
- /my_move_base/global_costmap/costmap：frame=my_map, 同 origin/res/w/h
- 边对齐 ✅
- 渲染 PNG: `p13_static_map_20260605_151920.png`, `p13_global_overlay_20260605_151920.png`

### 2. local costmap 配置 ✅
- 帧 odom, 4m×4m rolling, res=0.05, w=80 h=80
- update_frequency=5.0, publish_frequency=2.0
- obstacle_layer: marking=true, clearing=true, obstacle_range=3.0, raytrace_range=6.0, /scan 订阅
- inflation_layer: inflation_radius=1.0, cost_scaling_factor=4.0
- 配置完全符合路线图要求

### 3. /scan 实时响应 ✅
- 基线（无纸箱）: front_min=2.00m, front_mean=2.76m, <1.5m 点数 0
- 放纸箱后: front_min=0.63m @ +5.1°, **<1.5m 点数 147**（距离 0.63-0.71m，角度 -23.3° ~ +27.4°）
- /scan 完整识别纸箱，147 个激光点形成锥形覆盖

### 4. local costmap 响应 /scan ❌
- 5 次采样 5 个时间点全部返回 size=6400, lethal=0, inflated=0, free=6400, unknown=0
- 全 0 意味着 costmap 当前显示"无任何障碍"，**与 /scan 看到 147 个近点严重不一致**
- 静态层（global）也全部 0，理论上 first_map 有墙，costmap 应有 lethal/inflated cells

### 5. global costmap 响应 ❌
- 3 次采样全部 size=602171, lethal=0, inflated=0, free=602171, unknown=0
- 即使 first_map 静态层应有墙，costmap 全部置 0

## 根因诊断

| 尝试 | 结果 |
|---|---|
| 检查 obstacle_layer 完整 params | obstacle_range=3.0 marking=true clearing=true /scan 已订阅 |
| 尝试关闭 clearing（rosparam set scan.clearing=false）| 等 4s 后 costmap 仍全 0 |
| 强制 clear_costmaps 服务 | /my_move_base/local_costmap/clear_costmaps 服务不存在 |
| 检查 /my_move_base 订阅 | 含 /my_static_map、/odom、/scan（按间接） |

**结论：costmap2D 集成 bug 单独存在，独立于 P1-3 任务**。多次跑 v03 多目标 shadow 验证时 costmap 一直全 0，未引起注意因为那些测试只关心 DWA 路径规划和 base_cmd 输出，未要求 costmap 实际标记障碍。

可能根因（待后续单独排查）：
1. costmap2D 内部 master costmap 缓存异常，每次 publish 仍报 0
2. TF chain laser_link→base_footprint→odom 在 costmap_update 时被卡（但 /odom 在更新）
3. footprint 设置异常导致 footprint_clearing 把所有 cells 清 0
4. costmap_layers combine 顺序或 combination_method 配置错误
5. costmap2D 在 isolated 栈下 publish 路径上的 publisher 缓存被禁

## 实物障碍响应

`/scan` 实际看到了纸箱（147 近点，0.63-0.71m，±28°锥角）—— **传感器层 ✅**。
`local_costmap` 没把 /scan 转入 lethal cells —— **集成层 ❌**。

P1-3 acceptance 中"实物障碍响应 5s 内 lethal 出现"**未通过**。

## RViz 叠图渲染（数据驱动替代 RViz GUI）

Jetson 无 DISPLAY，用 matplotlib 直接渲染 costmap 到 PNG：

| 文件 | 内容 |
|---|---|
| `p13_static_map_20260605_151920.png` (29KB) | /my_static_map 全图 + AMCL 标记 |
| `p13_global_overlay_20260605_151920.png` (25KB) | static + global costmap 叠加 |
| `p13_local_costmap_20260605_151920.png` (18KB) | local costmap 4m×4m + 中心 chassis |
| `p13_scan_base.png` (~20KB) | /scan 散点（base 帧，红点=近障碍）|

位置：`/home/[OEM]/my_maps/v04_safety_bridge/render/`

由于当前 AI 模型无图像输入能力，PNG 需用户用 feh/eog/PC 浏览器本地查看。

## 任务结论

| 子项 | 通过 |
|---|---|
| 静态 + global 叠图对齐 | ✅ |
| /scan 实时感知实物障碍 | ✅（147 近点，0.63-0.71m）|
| local costmap 实时响应 | ❌（5 次采样全 0）|
| global costmap 静态层加载 | ❌（应有墙但全 0）|

**P1-3 部分通过 — 必须把 costmap2D 集成 bug 列为独立 P1-3.1 修复项**。

## 下一步

1. **P1-3.1（独立修复项）**：排查 costmap2D 为何不标记障碍 / 不加载 static_layer
2. **P2**：先把纸箱移开（costmap 不感知障碍，若不拿开 P2 闭环会撞上），V0.4 0.5-1.0m 重复 5 次，成功率 ≥ 80%
3. P3 V0.5 软引导线

## 落档清单
- 此文档：`docs/validation/v04_p13_rviz_obstacle_check_20260605.md`
- 4 张 PNG：`/home/[OEM]/my_maps/v04_safety_bridge/render/p13_*.png`
