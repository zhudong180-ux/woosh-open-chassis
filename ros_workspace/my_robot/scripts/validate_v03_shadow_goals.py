#!/usr/bin/env python3
import argparse
import json
import math
import time

import rospy
from actionlib_msgs.msg import GoalID, GoalStatusArray
from geometry_msgs.msg import PoseStamped, Twist
from nav_msgs.msg import Path


DEFAULT_GOALS = [
    ('A', 10.20, 2.65, -1.309),
    ('B', 9.55, 3.10, -1.309),
    ('C', 9.15, 2.65, -1.309),
]


def quaternion_from_yaw(yaw):
    return 0.0, 0.0, math.sin(yaw / 2.0), math.cos(yaw / 2.0)


def wait_for_publisher_connection(publisher, timeout_s):
    deadline = time.time() + timeout_s
    while time.time() < deadline and not rospy.is_shutdown():
        if publisher.get_num_connections() > 0:
            return True
        rospy.sleep(0.05)
    return False


def wait_for_new_message(topic, msg_type, start_time, timeout_s, predicate=None):
    deadline = time.time() + timeout_s
    while time.time() < deadline and not rospy.is_shutdown():
        try:
            msg = rospy.wait_for_message(topic, msg_type, timeout=0.5)
        except Exception:
            continue
        stamp = getattr(getattr(msg, 'header', None), 'stamp', rospy.Time(0))
        if stamp and stamp < start_time:
            continue
        if predicate is not None and not predicate(msg):
            continue
        return msg
    return None


def latest_status(status_array):
    if not status_array.status_list:
        return None
    return max(status_array.status_list, key=lambda status: status.goal_id.stamp.to_sec())


def wait_for_latest_status(start_time, timeout_s, accepted_statuses=None):
    deadline = time.time() + timeout_s
    while time.time() < deadline and not rospy.is_shutdown():
        try:
            msg = rospy.wait_for_message('/move_base/status', GoalStatusArray, timeout=0.5)
        except Exception:
            continue
        status = latest_status(msg)
        if status is None or status.goal_id.stamp < start_time:
            continue
        if accepted_statuses is not None and status.status not in accepted_statuses:
            continue
        return status
    return None


def make_goal(frame_id, x, y, yaw):
    msg = PoseStamped()
    msg.header.frame_id = frame_id
    msg.header.stamp = rospy.Time.now()
    msg.pose.position.x = x
    msg.pose.position.y = y
    qx, qy, qz, qw = quaternion_from_yaw(yaw)
    msg.pose.orientation.x = qx
    msg.pose.orientation.y = qy
    msg.pose.orientation.z = qz
    msg.pose.orientation.w = qw
    return msg


def run_goal(goal_pub, cancel_pub, frame_id, label, x, y, yaw, timeout_s):
    start_time = rospy.Time.now()
    goal_msg = make_goal(frame_id, x, y, yaw)
    for _ in range(3):
        goal_pub.publish(goal_msg)
        rospy.sleep(0.2)

    status = wait_for_latest_status(start_time, timeout_s, accepted_statuses={1, 3, 4})
    global_plan = wait_for_new_message(
        '/my_move_base/NavfnROS/plan',
        Path,
        start_time,
        timeout_s,
        predicate=lambda msg: msg.header.frame_id == frame_id and len(msg.poses) > 0,
    )
    local_plan = wait_for_new_message(
        '/my_move_base/DWAPlannerROS/local_plan',
        Path,
        start_time,
        timeout_s,
        predicate=lambda msg: msg.header.frame_id == 'odom' and len(msg.poses) > 0,
    )
    cmd = wait_for_new_message('/my_nav_cmd_vel_test', Twist, rospy.Time(0), min(timeout_s, 5.0))

    cancel_pub.publish(GoalID())
    cancel_status = wait_for_latest_status(start_time, timeout_s, accepted_statuses={2, 3, 4})

    result = {
        'label': label,
        'goal': {'frame_id': frame_id, 'x': x, 'y': y, 'yaw': yaw},
        'status_before_cancel': None if status is None else status.status,
        'status_text_before_cancel': None if status is None else status.text,
        'global_plan_frame': None if global_plan is None else global_plan.header.frame_id,
        'global_plan_poses': 0 if global_plan is None else len(global_plan.poses),
        'local_plan_frame': None if local_plan is None else local_plan.header.frame_id,
        'local_plan_poses': 0 if local_plan is None else len(local_plan.poses),
        'test_cmd': None if cmd is None else {
            'linear_x': cmd.linear.x,
            'linear_y': cmd.linear.y,
            'angular_z': cmd.angular.z,
        },
        'status_after_cancel': None if cancel_status is None else cancel_status.status,
        'status_text_after_cancel': None if cancel_status is None else cancel_status.text,
    }
    result['ok'] = (
        result['status_before_cancel'] in (1, 3)
        and result['global_plan_poses'] > 0
        and result['local_plan_poses'] > 0
        and result['test_cmd'] is not None
        and result['status_after_cancel'] in (2, 3, 4)
    )
    print(json.dumps(result, sort_keys=True))
    return result['ok']


def parse_args():
    parser = argparse.ArgumentParser(description='Validate V0.3 shadow move_base goals without publishing real chassis velocity.')
    parser.add_argument('--frame-id', default='my_map')
    parser.add_argument('--timeout', type=float, default=8.0)
    return parser.parse_args()


def main():
    args = parse_args()
    rospy.init_node('validate_v03_shadow_goals', anonymous=True)
    goal_pub = rospy.Publisher('/move_base_simple/goal', PoseStamped, queue_size=1, latch=True)
    cancel_pub = rospy.Publisher('/move_base/cancel', GoalID, queue_size=1, latch=True)
    if not wait_for_publisher_connection(goal_pub, 5.0):
        raise RuntimeError('No subscriber connected to /move_base_simple/goal')
    if not wait_for_publisher_connection(cancel_pub, 5.0):
        raise RuntimeError('No subscriber connected to /move_base/cancel')

    ok = True
    for label, x, y, yaw in DEFAULT_GOALS:
        ok = run_goal(goal_pub, cancel_pub, args.frame_id, label, x, y, yaw, args.timeout) and ok
    return 0 if ok else 2


if __name__ == '__main__':
    raise SystemExit(main())