# V0.2 Localization Validation Protocol

Goal: prove the isolated AMCL path is stable enough before any V0.3 navigation/control takeover.

## What To Prove

1. `/my_amcl_pose` always uses `frame_id: my_map`.
2. `/my_particlecloud` exists and stays in `my_map`.
3. The pose does not jump between the old factory `map` result and the isolated `my_map` result.
4. Static pose jitter is small after no-motion updates.
5. The pose tracks slow robot motion continuously.
6. A physical closed-loop push returns near the starting pose.
7. The marked pose repeatedly falls inside free map space, not outside the map or on obstacles.

## Before Testing

On the robot:

```bash
source /opt/ros/noetic/setup.bash
source ~/my_ws/devel/setup.bash
~/my_ws/src/my_robot/scripts/start_v02_amcl_isolated.sh
```

In another robot shell, confirm isolation:

```bash
rostopic echo -n 1 /my_amcl_pose/header
rostopic echo -n 1 /my_particlecloud/header
rosnode info /my_amcl | grep -A20 "Publications"
```

Required result:

```txt
frame_id: "my_map"
publications include /my_amcl_pose and /my_particlecloud
```

## Test 1: Static Convergence

Do not move the robot. Run:

```bash
~/my_ws/src/my_robot/scripts/validate_v02_localization.py \
  --label static_01 \
  --duration 120 \
  --nomotion-update \
  --update-interval 2
```

What to check in `summary.json`:

```txt
status should be OK or CHECK with no bad_frames
bad_frames should be []
bad_cloud_frames should be []
jump_count should be 0
final_cloud_std_x_m and final_cloud_std_y_m should be lower than the first trial result
odom_net_delta_m should be near 0 if the robot was truly static
odom_path_length_m should be near 0 if the robot was truly static
```

Good target before V0.3 experiments:

```txt
final_cloud_std_x_m < 0.25 m
final_cloud_std_y_m < 0.25 m
pose jitter during static test < 0.10-0.15 m
odom_net_delta_m < 0.05 m during a static test
```

If AMCL jumps but odom stays near zero, the localization estimate is unstable. If odom also moves, the static test was not actually static or the odometry is drifting.

The old V0.2 proof was:

```txt
std_x=0.405 m
std_y=0.241 m
```

That was enough to prove AMCL was alive and isolated, but not enough to trust autonomous navigation.

## Test 2: Slow Straight Push

Put tape on the floor for the start point. Push the robot slowly 1-2 meters in a straight line.

```bash
~/my_ws/src/my_robot/scripts/validate_v02_localization.py \
  --label straight_push_01 \
  --duration 60
```

Check:

```txt
bad_frames == []
jump_count == 0
path_length_m roughly matches the physical push distance
max_step_m does not show sudden teleport-like jumps
```

## Test 3: Closed Loop Return

Mark the start pose on the floor. Push a small rectangle or loop and return the robot to the same physical start mark and orientation.

```bash
~/my_ws/src/my_robot/scripts/validate_v02_localization.py \
  --label loop_return_01 \
  --duration 180
```

Good target before V0.3 experiments:

```txt
net_delta_m < 0.30 m
abs(net_delta_yaw_deg) < 10 deg
jump_count == 0
bad_frames == []
bad_cloud_frames == []
```

Repeat this in at least three places on the map.

## Test 4: Restart Repeatability

Restart V0.2 AMCL three times at the same physical start mark:

```bash
~/my_ws/src/my_robot/scripts/start_v02_amcl_isolated.sh
~/my_ws/src/my_robot/scripts/validate_v02_localization.py --label restart_01 --duration 60 --nomotion-update
~/my_ws/src/my_robot/scripts/start_v02_amcl_isolated.sh
~/my_ws/src/my_robot/scripts/validate_v02_localization.py --label restart_02 --duration 60 --nomotion-update
~/my_ws/src/my_robot/scripts/start_v02_amcl_isolated.sh
~/my_ws/src/my_robot/scripts/validate_v02_localization.py --label restart_03 --duration 60 --nomotion-update
```

Good target:

```txt
the three final poses should be within about 0.20-0.30 m of each other
all frames must remain my_map
```

## Test 5: Visual Spot Checks

After each static or loop test, create another marked map image and confirm:

```txt
in_bounds=True
pixel value is white/free space
red point matches the robot's physical room area
```

## Decision Rule

Do not start V0.3 control takeover until these are true:

```txt
No frame mixing: bad_frames == [] in every run
No particle-cloud frame mixing: bad_cloud_frames == [] in every run
No jumps: jump_count == 0 in every run
Closed-loop return error: net_delta_m < 0.30 m in repeated tests
Yaw return error: abs(net_delta_yaw_deg) < 10 deg in repeated tests
Particle cloud: final std generally < 0.25 m on x/y after motion or updates
Visual checks: marked pose stays in free map space
```

This validation still keeps `_tf_broadcast:=false`. It does not stop `[OEM localization]`, does not publish `/cmd_vel`, and does not let open-source navigation control the robot.