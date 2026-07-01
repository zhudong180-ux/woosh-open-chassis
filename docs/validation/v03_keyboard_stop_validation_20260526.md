# V0.3 键盘急停与速度仲裁验证记录

## 对反馈的判断

这份反馈的总体判断是正确的：V0.3-1 和 V0.3-2 的最终技术方向是对的，TF 链干净，`move_base` 影子输出没有接入真实底盘，`/nav_cmd_vel` 没有 publisher，安全边界守住了。

反馈里指出的风险也成立：方案 A 不是简单停止一个定位节点，而是停止工厂 `maxmal.launch` 后重建 ROS runtime，再拉起 `minimal.launch + laser_sensor.launch`。这意味着后续每次从工厂栈切到开源栈，都要把 ROS master、工厂环境变量、base-only launch、激光驱动、TF readiness、工厂导航残留节点作为一个完整启动链处理。

## 已做的启动脚本加固

`v02_scripts/start_v03_amcl_tf.sh` 已加固环境加载顺序：

1. 保留脚本内固定默认环境变量。
2. source `~/.bashrc`。
3. 如存在，source `~/[OEM rc]`。
4. 如存在，source `~/.[OEM rc]`。
5. source `/opt/ros/noetic/setup.bash`。
6. source `~/my_ws/devel/setup.bash`。
7. 保留从工厂 `maxmal.launch` 进程 `/proc/<pid>/environ` 读取变量的兜底逻辑。

这样 `/proc/<pid>/environ` 不再是唯一依赖，只是工厂进程仍存在时的额外继承手段。

## 实际速度入口结构

`/cmd_vel_mux/active` 是 `mobile_base_nodelet_manager` 发布的状态。多个速度入口都由 `mobile_base_nodelet_manager` 订阅，包括：

```text
/default_cmd_vel
/nav_cmd_vel
/dock_cmd_vel
/pair_cmd_vel
/joy_cmd_vel
/joystick_cmd_vel
/key_cmd_vel
/cmd_vel_mux/input/teleop
```

`mux.yaml` 配置确认：

```text
Navigation stack: /nav_cmd_vel, priority 3, timeout 0.5
Keyboard teleop:  /key_cmd_vel, priority 10, timeout 0.1
```

所以如果后续把开源导航接入真实底盘，正确的目标不是绕过 mux 直接打 `/base_cmd_vel`，而是接入 `/nav_cmd_vel`，并保留 `/key_cmd_vel` 的更高优先级覆盖。

## 已完成的零速度测试

### 测试 1：只向 `/key_cmd_vel` 发布零速度

命令逻辑：

```bash
timeout 4 rostopic pub -r 20 /key_cmd_vel geometry_msgs/Twist "{}"
```

观察结果：

```text
/cmd_vel_mux/active:
idle
Keyboard teleop
idle
```

结论：`/key_cmd_vel` 零速度能触发 mux active 切到 `Keyboard teleop`，停止发布后回到 `idle`。

### 测试 2：同时向 `/nav_cmd_vel` 和 `/key_cmd_vel` 发布零速度

命令逻辑：

```bash
timeout 6 rostopic pub -r 10 /nav_cmd_vel geometry_msgs/Twist "{}"
timeout 4 rostopic pub -r 20 /key_cmd_vel geometry_msgs/Twist "{}"
```

观察结果：

```text
/cmd_vel_mux/active:
idle
Keyboard teleop
idle
Navigation stack
idle
```

结论：当键盘零速度和导航零速度同时存在时，`Keyboard teleop` 会优先于 `Navigation stack`；键盘输入超时后，仍在发布的导航零速度接管；导航零速度停止后回到 `idle`。

## 没有完成的部分

本轮没有发布任何非零速度到 `/nav_cmd_vel`、`/key_cmd_vel` 或 `/base_cmd_vel`。

因此，当前已经证明的是：

1. `/key_cmd_vel` 的 mux 优先级高于 `/nav_cmd_vel`。
2. 纯零速度输入不会引入 `/nav_cmd_vel` 持续 publisher。
3. 影子 `move_base` 仍只发布 `/my_nav_cmd_vel_test`。

但还没有证明：

```text
非零 /nav_cmd_vel 正在驱动时，/key_cmd_vel 零速度一定能把 /base_cmd_vel 或真实底盘速度压到零。
```

这个测试会触碰真实速度入口，必须在车旁有人、物理急停可用、轮边安全、低速限幅已启用时进行。

## 下一步安全门槛

进入 V0.3-3 之前，先完成物理急停真实行为确认，详见 `v03_physical_estop_protocol_20260527.md`。进入 V0.4 真实速度桥接前，必须再完成受控动态急停测试：

1. 先不启动任何 bridge。
2. 不直接桥接 `/my_nav_cmd_vel_test -> /base_cmd_vel`。
3. 只允许通过 `/nav_cmd_vel` 接入 mux。
4. 现场用 `rostopic pub -r 10 /nav_cmd_vel geometry_msgs/Twist "{linear: {x: 0.02}}"` 手动发布固定极低速度。
5. 另一个终端持续发布 `/key_cmd_vel` 零速度。
6. 观察 `/cmd_vel_mux/active` 必须切到 `Keyboard teleop`。
7. 观察底盘必须停止或保持不动。
8. 取消 `/key_cmd_vel` 后，确认导航输入能按预期恢复；测试结束必须主动发布 `/nav_cmd_vel` 零速度至少 1 秒。
9. 动态 mux 急停通过后，才允许写 V0.4 bridge。

V0.4 bridge 的超时归零不能只是停止发布。超过 500 ms 没收到 `/my_nav_cmd_vel_test` 后，必须按原发布频率持续发布零速度至少 1 秒，例如 10 Hz 发布 10 帧，然后再停止或保持 disabled。

只有这个动态急停测试通过，才可以讨论 V0.4 的真实速度桥接。