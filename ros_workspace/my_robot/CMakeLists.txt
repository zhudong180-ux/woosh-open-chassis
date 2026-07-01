cmake_minimum_required(VERSION 3.0.2)
project(my_robot)

find_package(catkin REQUIRED)

catkin_package()

install(PROGRAMS
  scripts/estimate_initial_pose.py
  scripts/my_map_server.py
  scripts/restore_factory.sh
  scripts/start_v02_amcl_conservative.sh
  scripts/start_v02_amcl_isolated.sh
  scripts/start_v03_amcl_tf.sh
  scripts/start_v03_move_base_shadow.sh
  scripts/v03_dynamic_mux_stop_test.py
  scripts/v04_safety_bridge.py
  scripts/validate_v02_localization.py
  scripts/validate_v03_shadow_goals.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION}
)

install(DIRECTORY config/
  DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION}/config
)