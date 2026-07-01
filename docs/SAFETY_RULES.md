# Safety Rules

这些规则是本项目的硬约束。

## 禁止项

```text
禁止直接向 /base_cmd_vel 发布非零速度
禁止在 /nav_cmd_vel 已有 publisher 时 enable bridge
禁止在 bridge enabled 时调试 move_base 参数
禁止在未确认急停可用、手动遥控可用时做真实运动
禁止在前方/后方有障碍时做闭环目标测试
禁止从未验证状态直接跳到米级闭环运动
```

## 真实运动前检查

```text
人站车旁
急停在手
遥控器可接管
前后左右空旷
速度上限 <= 0.05 m/s
bridge 初始 disabled
/nav_cmd_vel Publishers: None
/odom_twist: zero
/status_code: allowed
```

## Bridge 必须保持的能力

```text
disabled 默认不输出 /nav_cmd_vel
enable 前检查 status_code
速度限幅
deadman timeout
disable 后 zero burst
安全错误码出现时自动 disable
disable 后注销 /nav_cmd_vel publisher
```

## 已验证的急停行为

真实 2 m 测试末尾，用户按下急停后出现：

```text
110201000013
```

bridge 随即执行：

```text
enable_change old_enabled=true enabled=false source=status_code
zero_burst_start count=10
publish_zero x10
zero_burst_done
output_publisher_unregistered
```

因此急停链路已经在真实运动中验证通过。

## 下一次闭环导航限制

第一次 move_base 真实闭环只能做 0.3-0.5 m 级短目标，不直接做 1-2 m。只有在 shadow 输出、AMCL 位姿、避障 costmap、手动遥控兜底全部确认后，才允许 enable bridge。