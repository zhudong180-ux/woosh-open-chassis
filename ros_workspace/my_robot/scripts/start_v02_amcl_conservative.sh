#!/usr/bin/env bash
set -e

source /opt/ros/noetic/setup.bash
source "$HOME/my_ws/devel/setup.bash"

INITIAL_X="${1:-9.539}"
INITIAL_Y="${2:-2.648}"
INITIAL_YAW="${3:--1.309}"
MAP_YAML="${4:-$HOME/my_maps/first_map.yaml}"

rosnode kill /my_amcl >/dev/null 2>&1 || true
rosnode kill /my_map_server >/dev/null 2>&1 || true
pkill -f "my_map_server.py" >/dev/null 2>&1 || true
pkill -f "$HOME/my_ws/devel/lib/amcl/amcl" >/dev/null 2>&1 || true
yes | rosnode cleanup >/dev/null 2>&1 || true

"$HOME/my_ws/src/my_robot/scripts/my_map_server.py" _yaml_path:="$MAP_YAML" _frame_id:=my_map &
MAP_SERVER_PID=$!

echo "Started my_map_server pid=$MAP_SERVER_PID frame=my_map map=$MAP_YAML"
echo "Starting conservative isolated AMCL at x=$INITIAL_X y=$INITIAL_Y yaw=$INITIAL_YAW"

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
  _tf_broadcast:=false \
  _initial_pose_x:="$INITIAL_X" \
  _initial_pose_y:="$INITIAL_Y" \
  _initial_pose_a:="$INITIAL_YAW" \
  _initial_cov_xx:=0.15 \
  _initial_cov_yy:=0.15 \
  _initial_cov_aa:=0.08 \
  __name:=my_amcl \
  /map:=/my_static_map