# P0-2 动态 mux 急停测试脚本修复 - 2026-06-05

## 背景

`v03_shadow_navigation_validation_20260527.md` 记录的 `v03_dynamic_mux_stop_test.py` 第一次跑结果为 `base_cmd_nonzero_count=2`，即 `/key_cmd_vel` 零速度没能完全压制 `/nav_cmd_vel` 非零速度。

3 个可能原因：

1. `key_cmd_vel` 发布频率 10Hz 间隔 100ms，期间 nav 速度被短暂透传
2. `key_cmd_vel` 在 nav 速度后到达，mux 已发布 nav 速度
3. mux timeout 配置 0.1s 释放后回到 idle，下一帧又切到 nav

## 修复

按 `下一步执行方案_V0.4-补完与V0.5路线图.md` 第 3.3 节修改脚本：

| 项 | 旧值 | 新值 |
|---|---|---|
| `--rate` 默认 | `10.0` Hz | `20.0` Hz |
| Subscriber `queue_size` | `100` | `200` |
| Publisher `queue_size` | `1` | `200` |
| near-zero key override | 无 | `--key-linear-x/--key-angular-z`，绝对值必须 <= `1e-3` |
| active 判定窗口 | 测试窗口开始后 | warmup 开始后（避免漏掉 Keyboard active 只发布一次） |
| 测试窗口循环顺序 | key 先发、nav 后发 | key 先发、nav 后发（**已存在**） |
| warmup / tail 循环顺序 | 未明确 | key 先发、nav 后发（**显式标注**） |

queue_size 加大是为了在 20Hz 高频下避免丢帧；key 先发是为了在每个 loop tick 内 mux 切换优先级更稳。

## 改动文件

```text
[OEM identifier]/ros_workspace/my_robot/scripts/v03_dynamic_mux_stop_test.py
v03_scripts/v03_dynamic_mux_stop_test.py
  + 文件头增加 P0-2 注释，标注每个改动来源
  + --rate 默认 10.0 → 20.0
  + 新增 --key-linear-x / --key-angular-z 近零抢占参数，绝对值必须 <= 1e-3
  + 两个 Publisher queue_size 1 → 200
  + 两个 Subscriber queue_size 100 → 200
  + warmup / test_window / tail 三段均显式按 key 先发、nav 后发
  + saw_keyboard_active 从 warmup 开始观察，避免 active 只在 warmup 阶段发布导致误判
  + result dict 增加 p0_2_changes 字段记录本次改动
```

## 验证

### 本地 Python 静态验证

```bash
$ PYTHONDONTWRITEBYTECODE=1 python3 -m py_compile \
    [OEM identifier]/ros_workspace/my_robot/scripts/v03_dynamic_mux_stop_test.py
$ echo $?
0
```

### 单元测试（mock rospy）

```text
rate default: 20.0
linear_x default: 0.03
angular_z default: 0.0
zero_tail default: 2.0
allow_real_nav_cmd default: False
onsite_estop_ready default: False
safety gate exit: REFUSING: pass --allow-real-nav-cmd and --onsite-estop-ready only when the robot is in a clear area and a person has the
partial gate exit: REFUSING: pass --allow-real-nav-cmd and --onsite-estop-ready only when the robot is in a clear area and a person has the
velocity gate exit: REFUSING: requested test velocity is above the conservative limit.
MuxStopRecorder init OK
```

三个安全门都生效：
- 必须同时 `--allow-real-nav-cmd` 和 `--onsite-estop-ready` 才能放行
- 单一标志不允许
- velocity > 0.05 m/s 或 |angular_z| > 0.1 拒绝

### 文件哈希对比

```text
local formal: 1df9def3e72bc2cedc8d01dca1ec98357d7de77683e1315f59d86bdca7e663ae
local v03:    1df9def3e72bc2cedc8d01dca1ec98357d7de77683e1315f59d86bdca7e663ae
remote:       1df9def3e72bc2cedc8d01dca1ec98357d7de77683e1315f59d86bdca7e663ae
HASH_MATCH x3
```

## 2026-06-09 现场实测结果

现场确认后执行近零 key override 版本：

```bash
python3 v03_dynamic_mux_stop_test.py \
  --allow-real-nav-cmd --onsite-estop-ready \
  --linear-x 0.03 --angular-z 0.0 \
  --key-linear-x 0.0005 \
  --duration 2.0 --rate 20.0 --zero-tail 2.0
```

结果：

```json
{
  "active_samples": [{"data": "Keyboard teleop"}],
  "base_cmd_nonzero_count": 0,
  "key_cmd": {"linear_x": 0.0005, "angular_z": 0.0},
  "nav_cmd": {"linear_x": 0.03, "angular_z": 0.0},
  "ok": true,
  "saw_keyboard_active": true,
  "sample_count": {"active": 1, "base_cmd": 81}
}
```

复测后状态：

```text
/cmd_vel_mux/active: idle
/odom_twist: zero
```

通过标准已满足：`saw_keyboard_active=true`、`base_cmd_nonzero_count=0`、`ok=true`。

## 现场实测前置条件（历史记录）

脚本已就绪，**必须**现场执行才能获得有效结果。执行前所有条件必须满足：

```text
现场：人在车旁、急停在手、前后左右至少 2m 空旷
底盘：当前在 isolated 开源栈（/my_amcl + /my_move_base 在跑）
/key_cmd_vel 已有有效 publisher（来自 SBUS 或键盘节点）
/nav_cmd_vel 当前无 publisher
/cmd_vel_mux 状态正常
```

现场命令：

```bash
ssh [OEM]-robot
source /opt/ros/noetic/setup.bash
source ~/my_ws/devel/setup.bash 2>/dev/null || true
export ROS_MASTER_URI=http://[INTERNAL_IP]:11311
export ROS_IP=[INTERNAL_IP]

cd ~/my_ws/src/my_robot/scripts
python3 v03_dynamic_mux_stop_test.py \
  --allow-real-nav-cmd --onsite-estop-ready \
  --linear-x 0.03 --angular-z 0.0 \
  --duration 2.0 --rate 20.0 --zero-tail 2.0
```

通过标准：

```text
saw_keyboard_active: true
base_cmd_nonzero_count: 0
ok: true
```

不通过则按 `下一步执行方案_V0.4-补完与V0.5路线图.md` 第 3.4 节风险登记表处理：提高 rate 到 30Hz，或给 `/key_cmd_vel` 加微非零（如 `0.0001`）让 mux 认为用户主动。

## 通过标准（本次仅代码修复）

- [x] `--rate` 默认 20.0
- [x] 近零 key override 安全门存在（abs <= 1e-3）
- [x] Publisher queue_size=200
- [x] Subscriber queue_size=200
- [x] key 先发、nav 后发顺序在 warmup/test_window/tail 三段都明确
- [x] active 判定从 warmup 开始，避免漏掉 Keyboard active
- [x] 三个安全门都生效
- [x] 本地与远端脚本哈希一致
- [x] 现场实测通过（Keyboard teleop, base_cmd_nonzero_count=0, ok=true）
