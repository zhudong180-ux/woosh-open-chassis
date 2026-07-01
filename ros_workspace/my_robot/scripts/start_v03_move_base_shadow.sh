#!/usr/bin/env bash
set -euo pipefail

PARAM_FILE="${1:-$HOME/my_ws/src/my_robot/config/v03_move_base_shadow.yaml}"
LOG_DIR="${V03_LOG_DIR:-$HOME/my_maps/v03_shadow}"

source_ros() {
  set +u
  source /opt/ros/noetic/setup.bash
  if [[ -f "$HOME/my_ws/devel/setup.bash" ]]; then
    source "$HOME/my_ws/devel/setup.bash"
  fi
  set -u
  export ROS_MASTER_URI="${ROS_MASTER_URI:-http://169.254.128.2:11311}"
  export ROS_IP="${ROS_IP:-169.254.128.2}"
}

source_ros
mkdir -p "$LOG_DIR"

rosnode kill /my_move_base >/dev/null 2>&1 || true
pkill -f "[m]ove_base/move_base.*__name:=my_move_base" >/dev/null 2>&1 || true
yes | rosnode cleanup >/dev/null 2>&1 || true

if [[ ! -f "$PARAM_FILE" ]]; then
  echo "ERROR: missing parameter file: $PARAM_FILE" >&2
  exit 1
fi

if rosnode list | grep -Eq '^/(woosh_localization|move_base)$'; then
  echo "ERROR: factory /woosh_localization or /move_base is alive; refusing to start shadow move_base." >&2
  exit 1
fi

timeout 10 rostopic echo -n 1 /my_static_map/header >/dev/null
timeout 10 rostopic echo -n 1 /my_amcl_pose/header >/dev/null

rosparam delete /my_move_base >/dev/null 2>&1 || true
rosparam load "$PARAM_FILE" /my_move_base

echo "Starting my_move_base shadow with params=$PARAM_FILE"
echo "cmd_vel remapped to /my_nav_cmd_vel_test"

rosrun move_base move_base \
  __name:=my_move_base \
  cmd_vel:=/my_nav_cmd_vel_test