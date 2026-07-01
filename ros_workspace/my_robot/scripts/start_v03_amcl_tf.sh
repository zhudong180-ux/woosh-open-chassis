#!/usr/bin/env bash
set -euo pipefail

ACTION="${1:-start}"
if [[ "$ACTION" == "start" ]]; then
  shift
elif [[ "$ACTION" =~ ^(rollback|restore|status|help)$ ]]; then
  shift
else
  ACTION="start"
fi

INITIAL_X="${1:-9.539}"
INITIAL_Y="${2:-2.648}"
INITIAL_YAW="${3:--1.309}"
MAP_YAML="${4:-$HOME/my_maps/first_map.yaml}"

LOG_DIR="${V03_LOG_DIR:-$HOME/my_maps/v03_shadow}"
FACTORY_NAV_LAUNCH="${FACTORY_NAV_LAUNCH:-/opt/ros/noetic/share/mr_bringup/launch/navigation.launch}"
FACTORY_FULL_LAUNCH="${FACTORY_FULL_LAUNCH:-/opt/ros/noetic/share/mr_bringup/launch/maxmal.launch}"
FACTORY_MINIMAL_LAUNCH="${FACTORY_MINIMAL_LAUNCH:-/opt/ros/noetic/share/mr_bringup/launch/minimal.launch}"
FACTORY_LASER_LAUNCH="${FACTORY_LASER_LAUNCH:-/opt/ros/noetic/share/mr_bringup/launch/laser_sensor.launch}"
V03_ROS_MASTER_URI="${ROS_MASTER_URI:-http://169.254.128.2:11311}"
V03_ROS_IP="${ROS_IP:-169.254.128.2}"
export ROS_MASTER_URI="$V03_ROS_MASTER_URI" ROS_IP="$V03_ROS_IP"

MOBILE_BASE="${MOBILE_BASE:-wooshmodel_osh100_df}"
URDF_XACRO_FILE="${URDF_XACRO_FILE:-$HOME/.wooshconfig/robot_param/mobile_base_param/urdf/index.urdf.xacro}"
SENSOR_2D_1="${SENSOR_2D_1:-ms500}"
SENSOR_2D_2="${SENSOR_2D_2:-ms500}"
MULTI_LASER="${MULTI_LASER:-true}"
LASER_1_IP="${LASER_1_IP:-169.254.128.3}"
LASER_1_PORT="${LASER_1_PORT:-6050}"
LASER_2_IP="${LASER_2_IP:-169.254.128.4}"
LASER_2_PORT="${LASER_2_PORT:-6051}"
USE_IMU="${USE_IMU:-true}"
DRIVER_MODE="${DRIVER_MODE:-1}"
export MOBILE_BASE URDF_XACRO_FILE SENSOR_2D_1 SENSOR_2D_2 MULTI_LASER LASER_1_IP LASER_1_PORT LASER_2_IP LASER_2_PORT USE_IMU DRIVER_MODE

source_ros() {
  set +u
  if [[ -f "$HOME/.bashrc" ]]; then
    source "$HOME/.bashrc"
  fi
  if [[ -f "$HOME/wooshrc" ]]; then
    source "$HOME/wooshrc"
  fi
  if [[ -f "$HOME/.wooshrc" ]]; then
    source "$HOME/.wooshrc"
  fi
  source /opt/ros/noetic/setup.bash
  if [[ -f "$HOME/my_ws/devel/setup.bash" ]]; then
    source "$HOME/my_ws/devel/setup.bash"
  fi
  export ROS_MASTER_URI="$V03_ROS_MASTER_URI" ROS_IP="$V03_ROS_IP"
  export MOBILE_BASE URDF_XACRO_FILE SENSOR_2D_1 SENSOR_2D_2 MULTI_LASER LASER_1_IP LASER_1_PORT LASER_2_IP LASER_2_PORT USE_IMU DRIVER_MODE
  set -u
}

load_factory_environment() {
  local pid
  pid="$(pgrep -f "roslaunch mr_bringup maxm" | head -1 || true)"
  if [[ -z "$pid" || ! -r "/proc/$pid/environ" ]]; then
    return 0
  fi

  while IFS= read -r -d '' entry; do
    case "$entry" in
      MOBILE_BASE=*|URDF_XACRO_FILE=*|SENSOR_2D_*=*|MULTI_LASER=*|LASER_*=*|USE_IMU=*|DRIVER_MODE=*|ROS_IP=*|ROS_MASTER_URI=*)
        export "$entry"
        ;;
    esac
  done < "/proc/$pid/environ"
}

kill_nodes() {
  for node in "$@"; do
    rosnode kill "$node" >/dev/null 2>&1 || true
  done
}

cleanup_ros_graph() {
  yes | rosnode cleanup >/dev/null 2>&1 || true
}

start_ros_master() {
  mkdir -p "$LOG_DIR"
  if timeout 3 bash -c 'rostopic list >/dev/null 2>&1'; then
    echo "V03_ROSMASTER_ALREADY_RUNNING"
    return 0
  fi

  if pgrep -f "[r]osmaster" >/dev/null 2>&1 || pgrep -f "[r]oscore" >/dev/null 2>&1; then
    echo "V03_ROSMASTER_STALE_RESTART"
    stop_ros_master
  fi

  nohup roscore > "$LOG_DIR/roscore.log" 2>&1 &
  echo "V03_ROSCORE_PID=$! log=$LOG_DIR/roscore.log"
}

stop_ros_master() {
  pkill -TERM -f "[r]osmaster" >/dev/null 2>&1 || true
  pkill -TERM -f "[r]oscore" >/dev/null 2>&1 || true
  if ! timeout 10 bash -c 'while pgrep -f "[r]osmaster" >/dev/null || pgrep -f "[r]oscore" >/dev/null; do :; done'; then
    pkill -KILL -f "[r]osmaster" >/dev/null 2>&1 || true
    pkill -KILL -f "[r]oscore" >/dev/null 2>&1 || true
    timeout 5 bash -c 'while pgrep -f "[r]osmaster" >/dev/null || pgrep -f "[r]oscore" >/dev/null; do :; done' || true
  fi
}

assert_ros_master_ready() {
  timeout 15 bash -c 'until rostopic list >/dev/null 2>&1; do :; done'
}

publish_zero_velocity() {
  timeout 3 rostopic pub -1 /nav_cmd_vel geometry_msgs/Twist "{}" >/dev/null 2>&1 || true
  timeout 3 rostopic pub -1 /base_cmd_vel geometry_msgs/Twist "{}" >/dev/null 2>&1 || true
}

stop_my_shadow_nodes() {
  kill_nodes /my_amcl /my_move_base /my_map_server
  pkill -f "my_map_server.py" >/dev/null 2>&1 || true
  pkill -f "$HOME/my_ws/devel/lib/amcl/amcl" >/dev/null 2>&1 || true
  cleanup_ros_graph
}

stop_factory_navigation_nodes() {
  kill_nodes /woosh_localization /move_base
  pkill -f "/opt/ros/noetic/lib/woosh_localization/woosh_localization_node" >/dev/null 2>&1 || true
  pkill -f "/opt/ros/noetic/lib/woosh_move_base/woosh_move_base" >/dev/null 2>&1 || true
  cleanup_ros_graph
}

stop_factory_full_stack() {
  publish_zero_velocity
  pkill -TERM -f "roslaunch mr_bringup maxm" >/dev/null 2>&1 || true
  pkill -TERM -f "/opt/ros/noetic/bin/roslaunch .*maxm" >/dev/null 2>&1 || true
  stop_factory_navigation_nodes
}

stop_v03_base_stack() {
  pkill -TERM -f "roslaunch .*minimal.launch" >/dev/null 2>&1 || true
  pkill -TERM -f "roslaunch .*laser_sensor.launch" >/dev/null 2>&1 || true
  cleanup_ros_graph
}

start_v03_base_stack() {
  mkdir -p "$LOG_DIR"
  start_ros_master
  assert_ros_master_ready
  nohup roslaunch "$FACTORY_MINIMAL_LAUNCH" > "$LOG_DIR/v03_minimal.log" 2>&1 &
  echo "V03_MINIMAL_PID=$! launch=$FACTORY_MINIMAL_LAUNCH log=$LOG_DIR/v03_minimal.log"
  nohup roslaunch "$FACTORY_LASER_LAUNCH" > "$LOG_DIR/v03_laser_sensor.log" 2>&1 &
  echo "V03_LASER_PID=$! launch=$FACTORY_LASER_LAUNCH log=$LOG_DIR/v03_laser_sensor.log"
}

assert_base_stack_ready() {
  timeout 60 bash -c 'until rostopic echo -n 1 /odom/header >/dev/null 2>&1; do :; done'
  timeout 60 bash -c 'until rostopic echo -n 1 /scan/header >/dev/null 2>&1; do :; done'
  timeout 15 bash -c 'set +o pipefail; until rosrun tf tf_echo odom base_footprint 2>/dev/null | head -n 1 | grep -q .; do :; done' || \
    echo "WARNING: odom->base_footprint tf readiness check timed out; continuing to final AMCL TF validation."
}

assert_factory_navigation_stopped() {
  if rosnode list | grep -Eq '^/(woosh_localization|move_base)$'; then
    echo "ERROR: factory /woosh_localization or /move_base is still alive; refusing to start my_amcl with TF enabled." >&2
    echo "Run '$0 rollback' or stop the factory navigation nodes manually, then retry." >&2
    exit 1
  fi
}

start_factory_navigation() {
  mkdir -p "$LOG_DIR"
  if [[ -f "$FACTORY_FULL_LAUNCH" ]]; then
    nohup roslaunch "$FACTORY_FULL_LAUNCH" > "$LOG_DIR/factory_maxmal_rollback.log" 2>&1 &
    echo "ROLLBACK_FACTORY_FULL_PID=$! launch=$FACTORY_FULL_LAUNCH log=$LOG_DIR/factory_maxmal_rollback.log"
    return 0
  fi

  nohup roslaunch mr_bringup maxmal.launch > "$LOG_DIR/factory_maxmal_rollback.log" 2>&1 &
  echo "ROLLBACK_FACTORY_FULL_PID=$! launch=mr_bringup/maxmal.launch log=$LOG_DIR/factory_maxmal_rollback.log"
}

rollback() {
  source_ros
  load_factory_environment
  publish_zero_velocity
  stop_my_shadow_nodes
  stop_v03_base_stack
  stop_factory_full_stack
  start_factory_navigation
  echo "Rollback requested. Check /woosh_localization and /move_base after a few seconds."
}

status() {
  source_ros
  echo "=== V0.3 shadow nodes ==="
  rosnode list | grep -E "^/(my_amcl|my_move_base|my_map_server)$|^/(woosh_localization|move_base)$" || true
  echo "=== my_map -> odom ==="
  timeout 3 rosrun tf tf_echo my_map odom 2>/dev/null | head -20 || true
  echo "=== my_map -> base_footprint ==="
  timeout 3 rosrun tf tf_echo my_map base_footprint 2>/dev/null | head -20 || true
}

usage() {
  cat <<'EOF'
Usage:
  start_v03_amcl_tf.sh start [initial_x initial_y initial_yaw map_yaml]
  start_v03_amcl_tf.sh [initial_x initial_y initial_yaw map_yaml]
  start_v03_amcl_tf.sh status
  start_v03_amcl_tf.sh rollback

V0.3-1 starts TF-enabled AMCL for a clean TF chain:
  my_map -> odom -> base_footprint

Rollback kills my_* shadow nodes and starts factory maxmal.launch again.
Set FACTORY_FULL_LAUNCH=/path/to/maxmal.launch if the factory path differs.
EOF
}

start_shadow_amcl_tf() {
  source_ros
  load_factory_environment
  mkdir -p "$LOG_DIR"

  stop_my_shadow_nodes
  stop_factory_full_stack
  stop_v03_base_stack
  stop_ros_master
  start_v03_base_stack
  assert_base_stack_ready
  echo "Base stack ready: /odom /scan available"
  assert_factory_navigation_stopped

  "$HOME/my_ws/src/my_robot/scripts/my_map_server.py" _yaml_path:="$MAP_YAML" _frame_id:=my_map > "$LOG_DIR/my_map_server.log" 2>&1 &
  MAP_SERVER_PID=$!

  echo "Started my_map_server pid=$MAP_SERVER_PID frame=my_map map=$MAP_YAML log=$LOG_DIR/my_map_server.log"
  echo "Starting V0.3 TF-enabled AMCL at x=$INITIAL_X y=$INITIAL_Y yaw=$INITIAL_YAW"
  echo "Rollback command: $0 rollback"

  rosrun amcl amcl \
    scan:=/scan \
    amcl_pose:=/my_amcl_pose \
    particlecloud:=/my_particlecloud \
    initialpose:=/my_initialpose \
    _use_map_topic:=true \
    _odom_frame_id:=odom \
    _base_frame_id:=base_footprint \
    _global_frame_id:=my_map \
    _odom_model_type:=omni \
    _odom_alpha1:=0.05 \
    _odom_alpha2:=0.05 \
    _odom_alpha3:=0.05 \
    _odom_alpha4:=0.05 \
    _odom_alpha5:=0.03 \
    _min_particles:=5000 \
    _max_particles:=18000 \
    _kld_err:=0.02 \
    _kld_z:=0.99 \
    _laser_model_type:=likelihood_field \
    _laser_max_beams:=120 \
    _laser_z_hit:=0.9 \
    _laser_z_rand:=0.1 \
    _laser_sigma_hit:=0.12 \
    _laser_likelihood_max_dist:=1.0 \
    _update_min_d:=0.03 \
    _update_min_a:=0.03 \
    _resample_interval:=2 \
    _recovery_alpha_slow:=0.0 \
    _recovery_alpha_fast:=0.0 \
    _transform_tolerance:=0.5 \
    _gui_publish_rate:=2.0 \
    _tf_broadcast:=true \
    _initial_pose_x:="$INITIAL_X" \
    _initial_pose_y:="$INITIAL_Y" \
    _initial_pose_a:="$INITIAL_YAW" \
    _initial_cov_xx:=0.15 \
    _initial_cov_yy:=0.15 \
    _initial_cov_aa:=0.08 \
    __name:=my_amcl \
    /map:=/my_static_map
}

case "$ACTION" in
  start)
    start_shadow_amcl_tf
    ;;
  rollback|restore)
    rollback
    ;;
  status)
    status
    ;;
  help)
    usage
    ;;
esac