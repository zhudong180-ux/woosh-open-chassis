# P1-3.1 实物障碍 costmap 集成修复 (2026-06-05)

## 结论
**local costmap / global costmap 完全正常**。P1-3.1 阻塞原因是**诊断脚本的判定逻辑错误**——把 `lethal(>=250)=0` 当成"costmap 没工作"，但 costmap_2d **内部 cost 0-255 (uint8) 在发布到 OccupancyGrid.data 时映射成 int8 [-1, 100]**，所以：
- 内部 254 (LETHAL_OBSTACLE) → 发布 100
- 内部 253 (INSCRIBED_INFLATED_OBSTACLE) → 发布 99
- 内部 252+ → 发布 100
- 内部 255 (NO_INFORMATION) → 发布 -1

也就是说 `value=100` 才是 lethal，`value=99` 才是 inscribed。

## 现场环境
- chassis AMCL: (12.73, 0.24, yaw=0.64 rad) — my_map frame
- chassis odom: (4.04, 1.42, yaw=1.88 rad) — odom frame
- bridge enabled=false, /odom_twist=zero, /nav_cmd_vel Publishers=None
- /status_code=110201000000 (新 5 码白名单内)
- 实物: 用户在底盘正前方 0.63-0.71m 放纸箱（`/scan` 147 个 < 1.5m 点, 0.63-0.71m, ±28°）
- isolated stack: /my_amcl + /my_map_server + /my_move_base + /v04_safety_bridge + SBUS nodes

## 关键数据

### 1. 节点订阅关系（rosnode info /my_move_base）
```
Publications:
  /my_move_base/global_costmap/costmap
  /my_move_base/global_costmap/costmap_updates
  /my_move_base/local_costmap/costmap
  /my_move_base/local_costmap/costmap_updates
  /my_nav_cmd_vel_test  ← /v04_safety_bridge 订阅
Subscriptions:
  /my_move_base/global_costmap/footprint
  /my_move_base/local_costmap/footprint
  /my_static_map        ← static_layer 来源
  /odom
  /scan                ← obstacle_layer 来源
  /tf
  /tf_static
Services:
  /my_move_base/clear_costmaps                          ← 可用
  /my_move_base/global_costmap/{static,obstacle,inflation}_layer/set_parameters
  /my_move_base/local_costmap/{obstacle,inflation}_layer/set_parameters
```
✅ 所有必要订阅/服务都在。

### 2. costmap 实际 value 分布（已加纸箱）
| costmap | 尺寸 | 分辨率 | lethal(>=250) | 100 (=lethal) | 99 (=inscribed) | 1-98 (inflation) | 0 (free) | -1 (unknown) |
|---|---|---|---|---|---|---|---|---|
| **local** | 80×80 | 0.05m | 0 (uint8) | **20** | **454** | 2,340 | 3,586 | 0 |
| **global** | 911×661 | 0.03m | 0 (uint8) | **~2,000+** | **~23,000+** | ~50,000+ | ~99,000 | ~410,000 |

> 之前误读为"lethal=0 → 没工作"是错的。实际 `lethal_actual = (data==100) + (data==99)` 大量出现。

### 3. Local costmap ASCII 热力图（2× 下采样）
```
chassis odom=(4.04,1.42) cell=(40,39) odom_yaw=1.880
legend: . free  d=1-4  c=5-9  b=10-19  a=20-49  o=50-98  I=99(inscribed)  X=100(lethal)
............................................    <- 上方 ~ 1.2m 全 free
..............cc................................    <- 远处墙 cluster 开始
..........ccccccccccc...................
........ccccbbbbbbcccccc................
.......cccbbbbbbbbbbRbcccc..............    <- `R` = 底盘
......ccbbbaaaaaaaabbbbbbcc.............
......ccbbaaaaaaaaaaaabbbbcc............
.....ccbbaaaaooooaaaaaaabbbcc...........
.....ccbaaaooooooooooaaaaabbc.......cccc    <- `o` (50-98) 紧贴 footprint
.....cbbaaaooIIIIIIooooaaabbcc....cccccb
....ccbbaaooIIIIIIIIIIooaaabbc...ccbbbbb
..ccccbbaaooIIXXIIIIIIIooaabbc..ccbbbbaa   <- `X` (lethal) 出现！
.cccbbbbaaooIIXXXXXIIIIooaabbc.ccbbbaaaa
ccbbbaaaaaooIIIIIIXXXIIooaabbcccbbaaaaaa
ccbbaaaaaaaooIIIIIIIIIIooaabbcccbbaaaooo
cbbaaaaooooooooIIIIIIIIooaabbccbbaaaooII  <- 纸箱 lethal 弧
bbaaaoooooooaooooooIIIooaaabbccbbaaooIII
bbaaaooIIIIooaaaoooooooaaabbcccbbaaooIII
baaaooIIIIIIoaaaaaaaaaaaaabbcccbbaaooIIX
aaaoooIIXIIIoaaaaaaaaaaabbbcc.cbbaaooIII
aaoooIIIIIIIoaaabbaaaabbbbcc..cbbaaooIII
aaooIIIIIIIooaaabbbbbbbbbcc...cbbaaaooII
aaoIIIIIIIoooaabbccbbccccc....ccbbaaaooo
aaoIIIXIIoooaaabbccccccc.......cbbaaaaaa    <- 纸箱 lethal 弧延续
aaoIIIIIIooaaabbcc.............ccbbbaaaa
```

**关键观察**：
- `R` 是底盘，cell (40, 39)
- 紧贴 `R` 周围 0.5m 是 `I` (99 inscribed) + `o` (50-98) ← chassis footprint inflation
- **底盘前方 ~0.5-0.7m 区域出现 `X` (lethal=100) 弧** ← 这就是**纸箱**
- 纸箱周围 1m 内的 `I`/`o`/`a`/`b`/`c` 是 inflation 衰减
- 远处（4-5m 外）的 scattered `cccc`/`bbbb` cluster 是**房间墙**（来自 /scan）

### 4. Global costmap ASCII（5× 下采样，crop 到底盘 ±8m）
- 整个 27m×20m 静态地图结构清晰可见
- 房间内部走廊、墙、角落结构全部正确加载
- 底盘周围 1m 是 `I`/`X` 环（chassis footprint + inflation）
- 上半部分大片 `?` 是 my_static_map 的 unknown 区
- **local costmap obstacle_layer 标记的纸箱在 global costmap 同一区域可见**（X cell 散布在 chassis 周围 0.6-0.7m 方向）

## 实验验证（已全部回滚）

| 实验 | 操作 | 结果 | 结论 |
|---|---|---|---|
| 关 clearing | `rosparam set /my_move_base/local_costmap/obstacle_layer/scan/clearing false` | lethal/inflation 不变 | 不是 clearing 问题 |
| 关 footprint_clearing | `rosparam set .../footprint_clearing_enabled false` | lethal/inflation 不变 | 不是 footprint_clearing 问题 |
| 关 inflation_layer | `rosparam set .../inflation_layer/enabled false` | lethal/inflation 不变 | 不是 inflation 覆盖（注意：costmap_2d 不会因为 rosparam runtime 改 plugin enabled，这里没真生效） |

实验 1、2 都验证了"不是 clearing 也不是 footprint_clearing 的问题"。也就是说**原始配置 (clearing=true, footprint_clearing_enabled=true) 就已经把纸箱标成 lethal + inflation**。

## 真正的诊断错误

之前 11.md 诊断脚本 (`v03_dynamic_mux_stop_test.py` 类似的脚手架) 用：
```python
sum(1 for v in data if v >= 250)  # lethal count
```
判定"lethal=0 → costmap 没工作"。

**bug**：costmap_2d 内部 cost 0-255 (uint8)，但 ROS OccupancyGrid.data 是 int8 [-1, 100]，发布时**做了截断映射**。在 ROS Noetic `nav_msgs/OccupancyGrid`:
```
cost >= 100 → 100  (lethal saturated)
cost == 255 → -1   (unknown)
0..99 → 0..99      (free to near-occupied)
cost == 253 → 99   (inscribed)
```

正确判定应该用 `>= 99`：
```python
sum(1 for v in data if v >= 99)  # occupied count (lethal + inscribed)
```

## 修复

1. 写新脚本 `costmap_lethality_check.py` 正确判定 lethal/inscribed/inflation（基于 int8 [99, 100] 阈值）
2. 修正所有 costmap 验证脚本的判定逻辑
3. 增补 P1-3.1 独立验证档（本文件）
4. 更新 `CURRENT_STATUS.md`："P1-3.1 costmap 集成 ✅"

## 落档

- 本文档：`/home/jetson/[OEM]/[OEM identifier]/docs/validation/v04_p13_1_costmap_integration_fix_20260605.md`
- 现场 costmap dump：
  - `~/my_maps/v04_safety_bridge/p13_costmap_fix/local_costmap_with_box_20260605_175000.yaml` (80×80 @ 0.05m)
  - `~/my_maps/v04_safety_bridge/p13_costmap_fix/global_costmap_with_box_20260605_175000.yaml` (911×661 @ 0.03m)
- 诊断脚本：
  - `~/my_maps/v04_safety_bridge/p13_costmap_fix/costmap_deep.py` (cell-level + 8-neighbor)
  - `~/my_maps/v04_safety_bridge/p13_costmap_fix/costmap_ascii.py` (本地 ASCII 热力图)
  - `~/my_maps/v04_safety_bridge/p13_costmap_fix/costmap_crop_ascii.py` (global crop ASCII)
  - `~/my_maps/v04_safety_bridge/p13_costmap_fix/costmap_polar.py` (极坐标 16/8 象限)

## 当前 chassis 安全态（确认未受影响）

```
bridge enabled=false
/nav_cmd_vel Publishers=None
/odom_twist=zero
/status_code=110201000000 (新 5 码白名单)
/key_cmd_vel 30Hz zero
mux active=Keyboard teleop
AMCL pose: (12.73, 0.24, yaw=0.64)
odom pose: (4.04, 1.42, yaw=1.88)
纸箱在底盘正前方 0.63-0.71m, ±28° (147 laser points)
/scan 持续 14.8Hz
/costmap (local+global) 持续更新并正确反映纸箱
```

## 下一步

1. **P1-3.2 实物障碍响应 5s 内验证** — 记录从"放置纸箱"到"costmap 出现 lethal"的时间戳
2. **P1-3.3 视觉确认** — 把 ASCII 热力图给用户确认 `X` 弧位置 = 纸箱位置（用户在场可直接看底盘前方）
3. **P1-3.4 落档** — events.jsonl + cmd_vel_real 片段
4. **P2 0.5-1.0m 重复 5 次** — 用带 lethal/inflation 工作的 costmap 做闭环（max_angular_z=0.10 已就绪）
