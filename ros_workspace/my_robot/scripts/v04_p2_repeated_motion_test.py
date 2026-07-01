#!/usr/bin/env python3
import argparse
import json
import math
import os
import time

import rosgraph
import rospy
import tf.transformations as tft
from actionlib_msgs.msg import GoalID, GoalStatusArray
from geometry_msgs.msg import PoseStamped, PoseWithCovarianceStamped, Twist
from nav_msgs.msg import Odometry
from std_msgs.msg import String, UInt64
from std_srvs.srv import Empty, SetBool


ALLOWED_STATUS_CODES = {
    '110201000000',
    '112101000022',
    '110401000000',
    '112601000000',
    '110302000000',
}


def twist_near_zero(msg, tolerance=1e-3):
    values = [
        msg.linear.x,
        msg.linear.y,
        msg.linear.z,
        msg.angular.x,
        msg.angular.y,
        msg.angular.z,
    ]
    return all(abs(value) <= tolerance for value in values)


def yaw_from_pose(pose):
    quat = pose.orientation
    return tft.euler_from_quaternion([quat.x, quat.y, quat.z, quat.w])[2]


def quaternion_from_yaw(yaw):
    x_value, y_value, z_value, w_value = tft.quaternion_from_euler(0.0, 0.0, yaw)
    return x_value, y_value, z_value, w_value


def make_goal_from_pose(pose_msg, distance_m):
    pose = pose_msg.pose.pose
    yaw = yaw_from_pose(pose)
    goal = PoseStamped()
    goal.header.frame_id = 'my_map'
    goal.header.stamp = rospy.Time.now()
    goal.pose.position.x = pose.position.x + distance_m * math.cos(yaw)
    goal.pose.position.y = pose.position.y + distance_m * math.sin(yaw)
    qx, qy, qz, qw = quaternion_from_yaw(yaw)
    goal.pose.orientation.x = qx
    goal.pose.orientation.y = qy
    goal.pose.orientation.z = qz
    goal.pose.orientation.w = qw
    return goal, yaw


def latest_status(status_array):
    if not status_array.status_list:
        return None
    return max(status_array.status_list, key=lambda status: status.goal_id.stamp.to_sec())


def get_topic_publishers(topic):
    master = rosgraph.Master('/v04_p2_repeated_motion_test')
    publishers, _subscribers, _services = master.getSystemState()
    for topic_name, nodes in publishers:
        if topic_name == topic:
            return sorted(nodes)
    return []


def get_nodes():
    master = rosgraph.Master('/v04_p2_repeated_motion_test')
    publishers, subscribers, services = master.getSystemState()
    nodes = set()
    for _name, topic_nodes in publishers + subscribers + services:
        nodes.update(topic_nodes)
    return nodes


def wait_for_connection(publisher, timeout_s):
    deadline = time.time() + timeout_s
    while time.time() < deadline and not rospy.is_shutdown():
        if publisher.get_num_connections() > 0:
            return True
        rospy.sleep(0.05)
    return False


def call_bridge(enable):
    rospy.wait_for_service('/v04_safety_bridge/set_enabled', timeout=5.0)
    set_enabled = rospy.ServiceProxy('/v04_safety_bridge/set_enabled', SetBool)
    response = set_enabled(bool(enable))
    return {'success': bool(response.success), 'message': response.message}


def call_clear_costmaps():
    service_names = ['/my_move_base/clear_costmaps', '/move_base/clear_costmaps']
    for name in service_names:
        try:
            rospy.wait_for_service(name, timeout=2.0)
            proxy = rospy.ServiceProxy(name, Empty)
            proxy()
            return name
        except Exception:
            continue
    return None


def assert_preconditions(args):
    nodes = get_nodes()
    forbidden = sorted(nodes.intersection({'/move_base', '/woosh_localization'}))
    if forbidden:
        raise RuntimeError('Factory navigation nodes are alive: %s' % ','.join(forbidden))
    required_nodes = {'/my_amcl', '/my_map_server', '/my_move_base', '/v04_safety_bridge'}
    missing = sorted(required_nodes.difference(nodes))
    if missing:
        raise RuntimeError('Required shadow/bridge nodes missing: %s' % ','.join(missing))

    nav_publishers = get_topic_publishers('/nav_cmd_vel')
    unexpected_nav_publishers = [node for node in nav_publishers if node != '/v04_safety_bridge']
    if unexpected_nav_publishers:
        raise RuntimeError('Unexpected /nav_cmd_vel publishers: %s' % ','.join(unexpected_nav_publishers))

    test_publishers = get_topic_publishers('/my_nav_cmd_vel_test')
    if '/my_move_base' not in test_publishers:
        raise RuntimeError('/my_nav_cmd_vel_test is not published by /my_move_base: %s' % ','.join(test_publishers))

    status_msg = rospy.wait_for_message('/status_code', UInt64, timeout=5.0)
    status_code = str(status_msg.data)
    if status_code not in ALLOWED_STATUS_CODES:
        raise RuntimeError('status_code=%s is not allowed' % status_code)

    odom_twist = rospy.wait_for_message('/odom_twist', Twist, timeout=5.0)
    if not twist_near_zero(odom_twist):
        raise RuntimeError('/odom_twist is not zero before test')

    active_msg = rospy.wait_for_message('/cmd_vel_mux/active', String, timeout=5.0)
    if active_msg.data != 'idle':
        raise RuntimeError('/cmd_vel_mux/active must be idle before real motion; got %r' % active_msg.data)

    key_publishers = get_topic_publishers('/key_cmd_vel')
    if not key_publishers:
        raise RuntimeError('/key_cmd_vel has no publisher; restore SBUS or keyboard override before real motion')
    key_samples = []
    key_sub = rospy.Subscriber('/key_cmd_vel', Twist, lambda msg: key_samples.append(msg), queue_size=20)
    try:
        rospy.sleep(args.key_timeout)
    finally:
        key_sub.unregister()
    nonzero_key_samples = [msg for msg in key_samples if not twist_near_zero(msg)]
    if nonzero_key_samples:
        raise RuntimeError('/key_cmd_vel published nonzero command while preflight expected idle keyboard override')

    disable_result = call_bridge(False)
    if not disable_result['success']:
        raise RuntimeError('Failed to disable bridge before test: %s' % disable_result['message'])

    return {
        'nodes': sorted(nodes),
        'nav_cmd_vel_publishers': nav_publishers,
        'my_nav_cmd_vel_test_publishers': test_publishers,
        'key_cmd_vel_publishers': key_publishers,
        'cmd_vel_mux_active': active_msg.data,
        'key_cmd_vel_sample_count': len(key_samples),
        'status_code': status_code,
        'bridge_disable_precheck': disable_result,
    }


def reset_dwa_state(cancel_pub):
    service_name = call_clear_costmaps()
    costmap_reset = service_name is not None
    cancel_pub.publish(GoalID())
    rospy.sleep(0.3)
    return {'costmap_reset_ok': costmap_reset, 'service_name': service_name}


class Recorder:
    def __init__(self):
        self.cmd_samples = []
        self.odom_samples = []
        self.odom_pose_samples = []
        self.status_samples = []

    def cmd_callback(self, msg):
        self.cmd_samples.append({
            'wall_time': time.time(),
            'linear_x': msg.linear.x,
            'angular_z': msg.angular.z,
        })

    def odom_callback(self, msg):
        self.odom_samples.append({
            'wall_time': time.time(),
            'linear_x': msg.linear.x,
            'angular_z': msg.angular.z,
        })

    def odom_pose_callback(self, msg):
        position = msg.pose.pose.position
        self.odom_pose_samples.append({
            'wall_time': time.time(),
            'x': position.x,
            'y': position.y,
        })

    def status_callback(self, msg):
        status = latest_status(msg)
        if status is None:
            return
        self.status_samples.append({
            'wall_time': time.time(),
            'stamp': status.goal_id.stamp.to_sec(),
            'status': status.status,
            'text': status.text,
        })


def summarize_shadow(samples, start_wall_time):
    window = [sample for sample in samples if sample['wall_time'] >= start_wall_time]
    linear_nonzero = [sample for sample in window if abs(sample['linear_x']) > 1e-4]
    angular_only = [
        sample for sample in window
        if abs(sample['linear_x']) <= 1e-4 and abs(sample['angular_z']) > 1e-4
    ]
    return {
        'sample_count': len(window),
        'linear_nonzero_count': len(linear_nonzero),
        'angular_only_count': len(angular_only),
        'max_linear_x': max([sample['linear_x'] for sample in window], default=None),
        'max_abs_angular_z': max([abs(sample['angular_z']) for sample in window], default=None),
        'first_samples': window[:5],
        'last_samples': window[-5:],
        'ok': len(linear_nonzero) > 0 and len(angular_only) < len(window),
    }


def monitor_until_done(recorder, start_wall_time, timeout_s):
    deadline = time.time() + timeout_s
    terminal_statuses = {2, 3, 4, 5, 8}
    while time.time() < deadline and not rospy.is_shutdown():
        statuses = [sample for sample in recorder.status_samples if sample['wall_time'] >= start_wall_time]
        if statuses and statuses[-1]['status'] in terminal_statuses:
            return statuses[-1]
        rospy.sleep(0.1)
    return None


def distance_between(start_pose, end_pose):
    dx_value = end_pose.pose.pose.position.x - start_pose.pose.pose.position.x
    dy_value = end_pose.pose.pose.position.y - start_pose.pose.pose.position.y
    return math.hypot(dx_value, dy_value)


def run_trial(args, trial_index, goal_pub, cancel_pub, recorder, log_handle):
    start_pose = rospy.wait_for_message('/my_amcl_pose', PoseWithCovarianceStamped, timeout=5.0)
    goal, yaw = make_goal_from_pose(start_pose, args.distance)
    call_bridge(False)
    reset_info = reset_dwa_state(cancel_pub)

    for _ in range(3):
        goal.header.stamp = rospy.Time.now()
        goal_pub.publish(goal)
        rospy.sleep(0.2)

    shadow_start = time.time()
    while time.time() - shadow_start < args.shadow_seconds and not rospy.is_shutdown():
        rospy.sleep(0.05)
    shadow_summary = summarize_shadow(recorder.cmd_samples, shadow_start)
    if not shadow_summary['ok']:
        cancel_pub.publish(GoalID())
        raise RuntimeError('Shadow command check failed: %s' % json.dumps(shadow_summary, sort_keys=True))

    if args.shadow_only:
        cancel_pub.publish(GoalID())
        result = {
            'trial': trial_index,
            'mode': 'shadow_only',
            'goal': {'frame_id': 'my_map', 'x': goal.pose.position.x, 'y': goal.pose.position.y, 'yaw': yaw},
            'shadow_summary': shadow_summary,
            'ok': True,
        }
        log_handle.write(json.dumps(result, sort_keys=True) + '\n')
        log_handle.flush()
        return result

    enable_result = call_bridge(True)
    if not enable_result['success']:
        cancel_pub.publish(GoalID())
        raise RuntimeError('Bridge enable failed: %s' % enable_result['message'])

    real_start = time.time()

    real_start = time.time()
    terminal_status = None
    try:
        terminal_status = monitor_until_done(recorder, real_start, args.timeout)
    finally:
        disable_result = call_bridge(False)
        cancel_pub.publish(GoalID())
        rospy.sleep(args.zero_tail)

    end_pose = rospy.wait_for_message('/my_amcl_pose', PoseWithCovarianceStamped, timeout=5.0)
    end_odom_twist = rospy.wait_for_message('/odom_twist', Twist, timeout=5.0)
    odom_window = [sample for sample in recorder.odom_samples if sample['wall_time'] >= real_start]
    odom_pose_window = [sample for sample in recorder.odom_pose_samples if sample['wall_time'] >= real_start]
    odom_distance_m = 0.0
    if odom_pose_window:
        x_start = odom_pose_window[0]['x']
        y_start = odom_pose_window[0]['y']
        x_end = odom_pose_window[-1]['x']
        y_end = odom_pose_window[-1]['y']
        odom_distance_m = math.hypot(x_end - x_start, y_end - y_start)
    amcl_distance_m = distance_between(start_pose, end_pose)
    amcl_minus_odom_m = amcl_distance_m - odom_distance_m
    amcl_jump_suspected = (
        odom_distance_m >= args.min_odom_distance
        and amcl_minus_odom_m >= args.amcl_jump_threshold_m
    )
    result = {
        'trial': trial_index,
        'mode': 'real_motion',
        'goal': {'frame_id': 'my_map', 'x': goal.pose.position.x, 'y': goal.pose.position.y, 'yaw': yaw},
        'dwa_reset': reset_info,
        'start_pose': {
            'x': start_pose.pose.pose.position.x,
            'y': start_pose.pose.pose.position.y,
            'yaw': yaw_from_pose(start_pose.pose.pose),
        },
        'end_pose': {
            'x': end_pose.pose.pose.position.x,
            'y': end_pose.pose.pose.position.y,
            'yaw': yaw_from_pose(end_pose.pose.pose),
        },
        'distance_commanded_m': args.distance,
        'amcl_distance_m': amcl_distance_m,
        'odom_distance_m': odom_distance_m,
        'amcl_minus_odom_m': amcl_minus_odom_m,
        'amcl_jump_suspected': amcl_jump_suspected,
        'shadow_summary': shadow_summary,
        'bridge_enable': enable_result,
        'bridge_disable': disable_result,
        'terminal_status': terminal_status,
        'max_odom_linear_x': max([abs(sample['linear_x']) for sample in odom_window], default=0.0),
        'max_odom_angular_z': max([abs(sample['angular_z']) for sample in odom_window], default=0.0),
        'end_odom_twist_zero': twist_near_zero(end_odom_twist),
    }
    result['ok'] = (
        terminal_status is not None
        and terminal_status['status'] == 3
        and result['end_odom_twist_zero']
        and odom_distance_m >= args.min_odom_distance
        and result['amcl_distance_m'] >= args.min_amcl_distance
        and not amcl_jump_suspected
    )
    if amcl_jump_suspected:
        result['ok_reason'] = (
            'amcl_minus_odom_m=%.3f >= threshold %.3f and odom moved %.3fm; '
            'AMCL likely jumped (odom is ground truth for distance traveled)'
            % (amcl_minus_odom_m, args.amcl_jump_threshold_m, odom_distance_m)
        )
    log_handle.write(json.dumps(result, sort_keys=True) + '\n')
    log_handle.flush()
    return result


def parse_args():
    parser = argparse.ArgumentParser(description='Guarded P2 V0.4 repeated real-motion validation runner.')
    parser.add_argument('--allow-real-motion', action='store_true')
    parser.add_argument('--onsite-estop-ready', action='store_true')
    parser.add_argument('--clear-path-confirmed', action='store_true')
    parser.add_argument('--shadow-only', action='store_true', help='Run goal and shadow command checks without enabling bridge.')
    parser.add_argument('--distance', type=float, default=0.5)
    parser.add_argument('--trials', type=int, default=1)
    parser.add_argument('--timeout', type=float, default=35.0)
    parser.add_argument('--shadow-seconds', type=float, default=2.0)
    parser.add_argument('--settle-seconds', type=float, default=3.0)
    parser.add_argument('--zero-tail', type=float, default=2.0)
    parser.add_argument('--key-timeout', type=float, default=1.0)
    parser.add_argument('--min-odom-distance', type=float, default=0.25,
                        help='PRIMARY success measure: odom net displacement must reach this.')
    parser.add_argument('--min-amcl-distance', type=float, default=0.20,
                        help='SECONDARY check: AMCL must move at least this (sanity for localization).')
    parser.add_argument('--amcl-jump-threshold-m', type=float, default=0.15,
                        help='If amcl_distance - odom_distance > this, suspect AMCL jump.')
    parser.add_argument('--log-file', default='~/my_maps/v04_safety_bridge/p2_trials_20260609.jsonl')
    return parser.parse_args(rospy.myargv()[1:])


def main():
    args = parse_args()
    if args.trials < 1 or args.trials > 5:
        raise SystemExit('REFUSING: --trials must be between 1 and 5.')
    if args.distance < 0.5 or args.distance > 1.0:
        raise SystemExit('REFUSING: --distance must be within P2 range [0.5, 1.0] m.')
    if not args.shadow_only:
        if not args.allow_real_motion:
            raise SystemExit('REFUSING: --allow-real-motion is required for bridge enable.')
        if not args.onsite_estop_ready:
            raise SystemExit('REFUSING: --onsite-estop-ready is required for bridge enable.')
        if not args.clear_path_confirmed:
            raise SystemExit('REFUSING: --clear-path-confirmed is required for bridge enable.')

    rospy.init_node('v04_p2_repeated_motion_test', anonymous=True)
    preconditions = assert_preconditions(args)
    goal_pub = rospy.Publisher('/move_base_simple/goal', PoseStamped, queue_size=1, latch=True)
    cancel_pub = rospy.Publisher('/move_base/cancel', GoalID, queue_size=1, latch=True)
    if not wait_for_connection(goal_pub, 5.0):
        raise RuntimeError('No subscriber connected to /move_base_simple/goal')
    if not wait_for_connection(cancel_pub, 5.0):
        raise RuntimeError('No subscriber connected to /move_base/cancel')

    recorder = Recorder()
    rospy.Subscriber('/my_nav_cmd_vel_test', Twist, recorder.cmd_callback, queue_size=200)
    rospy.Subscriber('/odom_twist', Twist, recorder.odom_callback, queue_size=200)
    rospy.Subscriber('/odom', Odometry, recorder.odom_pose_callback, queue_size=200)
    rospy.Subscriber('/move_base/status', GoalStatusArray, recorder.status_callback, queue_size=100)

    log_path = os.path.expanduser(args.log_file)
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    all_results = []
    with open(log_path, 'a') as log_handle:
        log_handle.write(json.dumps({'event': 'preconditions', 'data': preconditions}, sort_keys=True) + '\n')
        for trial_index in range(1, args.trials + 1):
            result = run_trial(args, trial_index, goal_pub, cancel_pub, recorder, log_handle)
            all_results.append(result)
            print(json.dumps(result, sort_keys=True))
            if not result.get('ok'):
                break
            if trial_index < args.trials:
                rospy.sleep(args.settle_seconds)

    success_count = sum(1 for result in all_results if result.get('ok'))
    summary = {
        'log_file': log_path,
        'trials_requested': args.trials,
        'trials_completed': len(all_results),
        'success_count': success_count,
        'success_rate': float(success_count) / float(args.trials),
        'ok': success_count == args.trials,
    }
    print(json.dumps(summary, sort_keys=True))
    return 0 if summary['ok'] else 2


if __name__ == '__main__':
    raise SystemExit(main())