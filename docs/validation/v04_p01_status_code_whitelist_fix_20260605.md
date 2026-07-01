# P0-1 桥状态码白名单修复 - 2026-06-05

## 背景

审查发现 `v04_safety_bridge.py` 启动时使用过包含 `120101000000` 的 allow list。该码在 `docs/validation/v03_physical_estop_protocol_20260527.md` 第 163 行明确记录为"初始按下急停"对应的状态码。

误将"按下急停"码放入 allow list 等于在 enable bridge 时放弃安全门：按下急停后 status_code 跳到 `120101000000`，bridge 不再 disable，会让后续任何输入继续送到底盘。

## 修复

把 4 码白名单升级为 5 码白名单：

| 状态码 | 含义 | 是否允许 | 备注 |
|--------|------|----------|------|
| `110201000000` | driver module normal（释放） | ✅ 允许 | 已被 1m/2m 测试验证 |
| `112101000022` | 1m/2m 测试前实际通过码 | ✅ 允许 | 相机通信 WARN |
| `110401000000` | 释放后回归码 | ✅ 允许 | 电源管理模块 normal |
| `112601000000` | 释放后回归码 | ✅ 允许 | IMU 模块 normal |
| `110302000000` | 释放后回归码 | ✅ 允许 | driver module 02 释放后 normal（2m 测试末尾观测） |
| `120101000000` | **初始按下急停** | ❌ 拒绝 | 移除 |
| `110201000013` | **按下急停** | ❌ 拒绝 | bridge 自动 disable |

## 改动文件

```text
ros_workspace/my_robot/scripts/v04_safety_bridge.py
  默认 allow list 从 1 码 ['110201000000'] 升级为 5 码列表
  并增加注释说明每个码的含义

docs/workflows/v04_first_closed_loop_motion_checklist_20260602.md
  现场 rosparam set 命令从 4 码升级为 5 码

DEPLOYMENT.md
  部署文档的 allow list 从 4 码升级为 5 码
```

## 验证

### 本地 Python 静态验证

```bash
$ PYTHONDONTWRITEBYTECODE=1 python3 -m py_compile \
    ros_workspace/my_robot/scripts/v04_safety_bridge.py
$ echo $?
0
```

### normalize_status_codes 单元测试

```text
parsed: ['110201000000', '112101000022', '110401000000', '112601000000', '110302000000']
count: 5
all 12 digits: True
no 120101000000: True
has 110201000000: True
has 110302000000: True
has 112101000022: True
has 110401000000: True
has 112601000000: True
```

### 文件哈希对比

```text
local:  01a510c878416a8ac4069acdd3e01cb4c5615752af27096af2d6f798c63a0a0a
remote: 01a510c878416a8ac4069acdd3e01cb4c5615752af27096af2d6f798c63a0a0a
HASH_MATCH
```

远端 `~/my_ws/src/my_robot/scripts/v04_safety_bridge.py` 与本地一致，远端 `python3 -m py_compile` 通过。

### 静态残留检查

```text
DEPLOYMENT.md:        修复后引用 5 码列表
v04_first_closed_loop_motion_checklist_20260602.md: 修复后引用 5 码列表
v04_safety_bridge.py: 默认列表 5 码（注释保留 120101000000 仅作为历史警示）
v03_physical_estop_protocol_20260527.md: 120101000000 仍作为历史记录
```

未在 allow list 配置中再发现 `120101000000`。

## 现场远端状态确认

```text
bridge 节点：未运行（当前 chassis 在 factory stack 模式）
/status_code: 110201000000
```

bridge 不在跑，所以本次修复不需要重启任何运行态。下次启用 bridge 时，会通过 `rosparam set` 写入新的 5 码白名单，或依赖脚本默认参数。

## 通过标准

- [x] `120101000000` 不再出现在任何 allow list 配置中
- [x] `110302000000` 已加入 allow list
- [x] 本地与远端脚本哈希一致
- [x] 默认 allow list 与显式 allow list 都已更新
- [x] normalize_status_codes 单测通过

## 仍待完成

- 现场动态 mux 急停复测（P0-2）：`/key_cmd_vel` 零速度覆盖 `/nav_cmd_vel` 非零速度，结果需 `base_cmd_nonzero_count == 0`
- 任何一次真实运动前必须重新核验当前 `/status_code` 是否在白名单内
