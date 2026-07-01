#!/usr/bin/env bash
set -euo pipefail

LOG_DIR="${V03_LOG_DIR:-$HOME/my_maps/v03_shadow}"
FACTORY_FULL_LAUNCH="${FACTORY_FULL_LAUNCH:-/opt/ros/noetic/share/mr_bringup/launch/maxmal.launch}"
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

publish_zero_velocity() {
  rostopic pub -1 /nav_cmd_vel geometry_msgs/Twist "{}" >/dev/null 2>&1 || true
  rostopic pub -1 /key_cmd_vel geometry_msgs/Twist "{}" >/dev/null 2>&1 || true
}

kill_node_if_alive() {
  local node="$1"
  rosnode kill "$node" >/dev/null 2>&1 || true
}

cleanup_ros_graph() {
  yes | rosnode cleanup >/dev/null 2>&1 || true
}

stop_shadow_stack() {
  kill_node_if_alive /my_move_base
  kill_node_if_alive /my_amcl
  kill_node_if_alive /my_map_server
  pkill -TERM -f "[m]y_map_server.py" >/dev/null 2>&1 || true
  pkill -TERM -f "[a]mcl/amcl.*__name:=my_amcl" >/dev/null 2>&1 || true
  pkill -TERM -f "[m]ove_base/move_base.*__name:=my_move_base" >/dev/null 2>&1 || true
}

stop_v03_base_launches() {
  pkill -TERM -f "[r]oslaunch .*minimal.launch" >/dev/null 2>&1 || true
  pkill -TERM -f "[r]oslaunch .*laser_sensor.launch" >/dev/null 2>&1 || true
}

stop_stale_master_if_unreachable() {
  if timeout 3 bash -c 'rostopic list >/dev/null 2>&1'; then
    return 0
  fi
  pkill -TERM -f "[r]osmaster" >/dev/null 2>&1 || true
  pkill -TERM -f "[r]oscore" >/dev/null 2>&1 || true
  if ! timeout 10 bash -c 'while pgrep -f "[r]osmaster" >/dev/null || pgrep -f "[r]oscore" >/dev/null; do :; done'; then
    pkill -KILL -f "[r]osmaster" >/dev/null 2>&1 || true
    pkill -KILL -f "[r]oscore" >/dev/null 2>&1 || true
  fi
}

start_factory_full_stack() {
  mkdir -p "$LOG_DIR"
  if [[ -f "$FACTORY_FULL_LAUNCH" ]]; then
    nohup roslaunch "$FACTORY_FULL_LAUNCH" > "$LOG_DIR/factory_restore_maxmal.log" 2>&1 &
    echo "FACTORY_RESTORE_PID=$! launch=$FACTORY_FULL_LAUNCH log=$LOG_DIR/factory_restore_maxmal.log"
    return 0
  fi
  nohup roslaunch mr_bringup maxmal.launch > "$LOG_DIR/factory_restore_maxmal.log" 2>&1 &
  echo "FACTORY_RESTORE_PID=$! launch=mr_bringup/maxmal.launch log=$LOG_DIR/factory_restore_maxmal.log"
}

wait_factory_ready() {
  timeout 45 bash -c 'until rostopic list >/dev/null 2>&1; do :; done'
  timeout 90 bash -c 'until rosnode list 2>/dev/null | grep -qx /mobile_base_nodelet_manager; do :; done'
  timeout 90 bash -c 'until rostopic echo -n 1 /odom/header >/dev/null 2>&1; do :; done'
  timeout 90 bash -c 'until rostopic echo -n 1 /scan/header >/dev/null 2>&1; do :; done'
}

status() {
  source_ros
  echo "=== FACTORY/SHADOW NODES ==="
  rosnode list 2>/dev/null | grep -E '^/(move_base|woosh_localization|mobile_base_nodelet_manager|woosh_robot_pose_ekf|laser|laser_1|laser_2|my_amcl|my_move_base|my_map_server)$' | sort || true
  echo "=== CMD TOPICS ==="
  for topic in /nav_cmd_vel /key_cmd_vel /base_cmd_vel /cmd_vel_mux/active; do
    echo "---$topic---"
    rostopic info "$topic" 2>/dev/null | sed -n '1,50p' || true
  done
}

restore() {
  source_ros
  mkdir -p "$LOG_DIR"
  publish_zero_velocity
  stop_shadow_stack
  stop_v03_base_launches
  cleanup_ros_graph
  stop_stale_master_if_unreachable
  start_factory_full_stack
  wait_factory_ready
  publish_zero_velocity
  cleanup_ros_graph
  status
}

case "${1:-restore}" in
  restore|start)
    restore
    ;;
  status)
    status
    ;;
  *)
    echo "Usage: restore_factory.sh [restore|status]" >&2
    exit 2
    ;;
esac