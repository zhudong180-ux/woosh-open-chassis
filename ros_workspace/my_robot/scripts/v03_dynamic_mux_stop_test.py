#!/usr/bin/env python3
# P0-2 (2026-06-05): 与 v04_p02_dynamic_mux_stop_test_fix_20260605.md 对应
#   - rate 默认 10.0 → 20.0
#   - 所有 publisher/subscriber queue_size 1 → 200 防止丢帧
#   - 关键顺序固定：每个 loop 内 key 先发、nav 后发
#   - 安全门：必须同时 --allow-real-nav-cmd 和 --onsite-estop-ready 才放行
import argparse
import json
import time

rospy = None
Twist = None
String = None


def make_twist(linear_x=0.0, angular_z=0.0):
    msg = Twist()
    msg.linear.x = linear_x
    msg.angular.z = angular_z
    return msg


def is_near_zero(twist, tolerance):
    values = [
        twist.linear.x,
        twist.linear.y,
        twist.linear.z,
        twist.angular.x,
        twist.angular.y,
        twist.angular.z,
    ]
    return all(abs(value) <= tolerance for value in values)


def wait_for_connections(publishers, timeout_s):
    deadline = time.time() + timeout_s
    while time.time() < deadline and not rospy.is_shutdown():
        if all(publisher.get_num_connections() > 0 for publisher in publishers):
            return True
        rospy.sleep(0.05)
    return False


class MuxStopRecorder:
    def __init__(self):
        self.active_samples = []
        self.base_cmd_samples = []
        self.active_sub = rospy.Subscriber(
            '/cmd_vel_mux/active', String, self.active_callback, queue_size=200,
        )
        self.base_cmd_sub = rospy.Subscriber(
            '/base_cmd_vel', Twist, self.base_cmd_callback, queue_size=200,
        )

    def active_callback(self, msg):
        self.active_samples.append({'time': time.time(), 'data': msg.data})

    def base_cmd_callback(self, msg):
        self.base_cmd_samples.append(
            {
                'time': time.time(),
                'linear_x': msg.linear.x,
                'angular_z': msg.angular.z,
                'near_zero': is_near_zero(msg, 1e-3),
            }
        )


def parse_args():
    parser = argparse.ArgumentParser(description='Controlled dynamic mux stop test for /key_cmd_vel overriding /nav_cmd_vel.')
    parser.add_argument('--allow-real-nav-cmd', action='store_true', help='Required safety acknowledgment: this publishes nonzero /nav_cmd_vel.')
    parser.add_argument('--onsite-estop-ready', action='store_true', help='Required safety acknowledgment: a person is onsite with physical E-stop ready.')
    parser.add_argument('--linear-x', type=float, default=0.03)
    parser.add_argument('--angular-z', type=float, default=0.0)
    parser.add_argument('--key-linear-x', type=float, default=0.0)
    parser.add_argument('--key-angular-z', type=float, default=0.0)
    parser.add_argument('--duration', type=float, default=1.0)
    # P0-2: 20 Hz 减少 mux 抢占间隔到 50 ms
    parser.add_argument('--rate', type=float, default=20.0)
    parser.add_argument('--zero-tail', type=float, default=2.0)
    return parser.parse_args()


def main():
    global rospy, Twist, String
    args = parse_args()
    if not args.allow_real_nav_cmd or not args.onsite_estop_ready:
        raise SystemExit('REFUSING: pass --allow-real-nav-cmd and --onsite-estop-ready only when the robot is in a clear area and a person has the physical E-stop in hand.')
    if abs(args.linear_x) > 0.05 or abs(args.angular_z) > 0.1:
        raise SystemExit('REFUSING: requested test velocity is above the conservative limit.')
    if abs(args.key_linear_x) > 1e-3 or abs(args.key_angular_z) > 1e-3:
        raise SystemExit('REFUSING: requested key override velocity must stay within near-zero tolerance.')

    import rospy as rospy_module
    from geometry_msgs.msg import Twist as TwistMessage
    from std_msgs.msg import String as StringMessage

    rospy = rospy_module
    Twist = TwistMessage
    String = StringMessage

    rospy.init_node('v03_dynamic_mux_stop_test', anonymous=True)
    # P0-2: queue_size 1 → 200 防止 mux 抢占间隔内的丢帧
    nav_pub = rospy.Publisher('/nav_cmd_vel', Twist, queue_size=200)
    key_pub = rospy.Publisher('/key_cmd_vel', Twist, queue_size=200)
    recorder = MuxStopRecorder()
    if not wait_for_connections([nav_pub, key_pub], 5.0):
        raise SystemExit('REFUSING: /nav_cmd_vel or /key_cmd_vel has no subscriber.')

    rate = rospy.Rate(args.rate)
    zero = make_twist()
    key_cmd = make_twist(args.key_linear_x, args.key_angular_z)
    nav_cmd = make_twist(args.linear_x, args.angular_z)

    observed_start = time.time()

    # P0-2: warmup 期间也要 key 先发，nav 后发
    warmup_end = time.time() + 1.0
    while time.time() < warmup_end and not rospy.is_shutdown():
        key_pub.publish(key_cmd)
        nav_pub.publish(zero)
        rate.sleep()

    # P0-2: 关键测试窗口，key 必须先发，nav 后发
    start = time.time()
    end = start + args.duration
    while time.time() < end and not rospy.is_shutdown():
        key_pub.publish(key_cmd)
        nav_pub.publish(nav_cmd)
        rate.sleep()

    # P0-2: tail 期间也要 key 先发
    tail_end = time.time() + args.zero_tail
    while time.time() < tail_end and not rospy.is_shutdown():
        key_pub.publish(zero)
        nav_pub.publish(zero)
        rate.sleep()

    active_window = [sample for sample in recorder.active_samples if sample['time'] >= observed_start]
    base_window = [sample for sample in recorder.base_cmd_samples if sample['time'] >= start]
    result = {
        'test': 'v03_dynamic_mux_stop_test',
        'p0_2_changes': {
            'rate_hz': args.rate,
            'queue_size': 200,
            'key_first_order': True,
        },
        'nav_cmd': {'linear_x': args.linear_x, 'angular_z': args.angular_z},
        'key_cmd': {'linear_x': args.key_linear_x, 'angular_z': args.key_angular_z},
        'duration_s': args.duration,
        'rate_hz': args.rate,
        'active_samples': active_window[-20:],
        'base_cmd_samples': base_window[-20:],
        'saw_keyboard_active': any('Keyboard' in sample['data'] or 'key' in sample['data'].lower() for sample in active_window),
        'base_cmd_nonzero_count': sum(0 if sample['near_zero'] else 1 for sample in base_window),
        'sample_count': {'active': len(active_window), 'base_cmd': len(base_window)},
    }
    result['ok'] = result['saw_keyboard_active'] and result['base_cmd_nonzero_count'] == 0 and result['sample_count']['base_cmd'] > 0
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result['ok'] else 2


if __name__ == '__main__':
    raise SystemExit(main())