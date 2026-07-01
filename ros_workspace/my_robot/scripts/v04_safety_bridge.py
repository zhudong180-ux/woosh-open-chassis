#!/usr/bin/env python3
import argparse
import json
import math
import os
import threading
import time

import rospy
from geometry_msgs.msg import Twist
from std_msgs.msg import Bool, UInt64
from std_srvs.srv import SetBool, SetBoolResponse


def clamp(value, lower, upper):
    if not math.isfinite(value):
        return 0.0
    return min(max(value, lower), upper)


def make_zero_twist():
    return Twist()


def normalize_status_codes(value):
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return [str(item) for item in value]
    text = str(value).strip()
    if not text:
        return []
    return [item.strip() for item in text.split(',') if item.strip()]


class SafetyBridge:
    def __init__(self):
        self.input_topic = rospy.get_param('~input_topic', '/my_nav_cmd_vel_test')
        self.output_topic = rospy.get_param('~output_topic', '/nav_cmd_vel')
        self.enable_topic = rospy.get_param('~enable_topic', '/v04_safety_bridge/enable')
        self.enabled = bool(rospy.get_param('~enabled', False))
        self.max_linear_x = float(rospy.get_param('~max_linear_x', 0.05))
        self.max_linear_y = float(rospy.get_param('~max_linear_y', 0.0))
        self.max_angular_z = float(rospy.get_param('~max_angular_z', 0.10))
        self.deadman_timeout_s = float(rospy.get_param('~deadman_timeout_s', 0.5))
        self.zero_burst_rate_hz = float(rospy.get_param('~zero_burst_rate_hz', 10.0))
        self.zero_burst_count = int(rospy.get_param('~zero_burst_count', 10))
        self.status_code_topic = rospy.get_param('~status_code_topic', '/status_code')
        # P0-1 (2026-06-05): 默认白名单移除了 120101000000（旧急停记录里它出现在"初始按下急停"场景），
        # 并加入 110302000000（2m 测试末尾回归码，按 StatusCode.h 解析为 driver module submodule 02 normal）。
        # 显式保留的 5 个 normal/释放状态码：
        #   110201000000  driver module normal（释放）
        #   112101000022  相机通信 WARN（已被 1m/2m 测试验证）
        #   110401000000  电源管理模块 normal
        #   112601000000  IMU 模块 normal
        #   110302000000  driver module 释放后回归码
        # 显式拒绝的状态码：
        #   120101000000  初始按下急停（曾误放进白名单）
        #   110201000013  按下急停
        self.allowed_status_codes = normalize_status_codes(rospy.get_param(
            '~allowed_status_codes',
            [
                '110201000000',
                '112101000022',
                '110401000000',
                '112601000000',
                '110302000000',
            ],
        ))
        self.log_file = os.path.expanduser(rospy.get_param('~log_file', '~/my_maps/v04_safety_bridge/events.jsonl'))

        self.lock = threading.Lock()
        self.output_pub = None
        self.current_status_code = None
        self.last_input_wall_time = None
        self.last_relay_wall_time = None
        self.deadman_active = False
        self.zero_burst_remaining = 0
        self.zero_burst_reason = None
        self.last_disabled_log_time = 0.0

        os.makedirs(os.path.dirname(self.log_file), exist_ok=True)
        self.record_event('start', enabled=self.enabled, input_topic=self.input_topic, output_topic=self.output_topic)

        self.input_sub = rospy.Subscriber(self.input_topic, Twist, self.cmd_callback, queue_size=20)
        self.status_sub = rospy.Subscriber(self.status_code_topic, UInt64, self.status_callback, queue_size=5)
        self.enable_sub = rospy.Subscriber(self.enable_topic, Bool, self.enable_callback, queue_size=5)
        self.enable_srv = rospy.Service('~set_enabled', SetBool, self.set_enabled_service)
        self.timer = rospy.Timer(rospy.Duration(1.0 / self.zero_burst_rate_hz), self.timer_callback)

        rospy.loginfo(
            'v04_safety_bridge started enabled=%s input=%s output=%s max_linear_x=%.3f max_angular_z=%.3f deadman=%.3fs allowed_status_codes=%s',
            self.enabled,
            self.input_topic,
            self.output_topic,
            self.max_linear_x,
            self.max_angular_z,
            self.deadman_timeout_s,
            ','.join(self.allowed_status_codes) or 'any',
        )

    def record_event(self, event, **fields):
        payload = {'wall_time': time.time(), 'event': event}
        payload.update(fields)
        with open(self.log_file, 'a') as handle:
            handle.write(json.dumps(payload, sort_keys=True) + '\n')

    def ensure_output_publisher(self):
        if self.output_pub is None:
            self.output_pub = rospy.Publisher(self.output_topic, Twist, queue_size=1)
            self.record_event('output_publisher_created')
            rospy.sleep(0.05)

    def unregister_output_publisher(self):
        if self.output_pub is not None:
            self.output_pub.unregister()
            self.output_pub = None
            self.record_event('output_publisher_unregistered')

    def publish_zero(self, reason):
        self.ensure_output_publisher()
        self.output_pub.publish(make_zero_twist())
        self.record_event('publish_zero', reason=reason)

    def start_zero_burst(self, reason):
        self.zero_burst_remaining = max(0, self.zero_burst_count)
        self.zero_burst_reason = reason
        self.record_event('zero_burst_start', reason=reason, count=self.zero_burst_remaining)

    def sanitize_cmd(self, msg):
        output = Twist()
        output.linear.x = clamp(msg.linear.x, -self.max_linear_x, self.max_linear_x)
        output.linear.y = clamp(msg.linear.y, -self.max_linear_y, self.max_linear_y)
        output.linear.z = 0.0
        output.angular.x = 0.0
        output.angular.y = 0.0
        output.angular.z = clamp(msg.angular.z, -self.max_angular_z, self.max_angular_z)
        clipped = (
            output.linear.x != msg.linear.x
            or output.linear.y != msg.linear.y
            or output.angular.z != msg.angular.z
            or msg.linear.z != 0.0
            or msg.angular.x != 0.0
            or msg.angular.y != 0.0
            or not all(math.isfinite(value) for value in [msg.linear.x, msg.linear.y, msg.angular.z])
        )
        return output, clipped

    def status_allowed_locked(self):
        if not self.allowed_status_codes:
            return True
        return self.current_status_code in self.allowed_status_codes

    def status_gate_message_locked(self):
        if self.status_allowed_locked():
            return 'status_code=%s allowed' % self.current_status_code
        if self.current_status_code is None:
            return 'status_code unavailable; allowed=%s' % ','.join(self.allowed_status_codes)
        return 'status_code=%s rejected; allowed=%s' % (
            self.current_status_code,
            ','.join(self.allowed_status_codes),
        )

    def disable_locked(self, source, reason):
        old_enabled = self.enabled
        self.enabled = False
        self.deadman_active = False
        self.record_event('enable_change', source=source, old_enabled=old_enabled, enabled=False, reason=reason)
        if old_enabled and self.output_pub is not None:
            self.start_zero_burst(reason)
        elif self.output_pub is not None and self.zero_burst_remaining <= 0:
            self.unregister_output_publisher()

    def status_callback(self, msg):
        status_code = str(msg.data)
        with self.lock:
            old_status_code = self.current_status_code
            self.current_status_code = status_code
            if old_status_code != status_code:
                self.record_event('status_code', status_code=status_code)
            if self.enabled and not self.status_allowed_locked():
                reason = self.status_gate_message_locked()
                rospy.logerr('v04_safety_bridge disabling: %s', reason)
                self.disable_locked('status_code', reason)

    def set_enabled(self, enabled, source):
        with self.lock:
            old_enabled = self.enabled
            if enabled and not self.status_allowed_locked():
                message = self.status_gate_message_locked()
                self.enabled = False
                self.record_event('enable_rejected', source=source, reason=message)
                rospy.logerr('v04_safety_bridge enable rejected: %s', message)
                return False, message
            if enabled:
                self.enabled = True
                self.record_event('enable_change', source=source, old_enabled=old_enabled, enabled=True)
                self.deadman_active = False
                self.zero_burst_remaining = 0
                rospy.logwarn('v04_safety_bridge ENABLED')
            else:
                self.disable_locked(source, 'disabled')
                rospy.logwarn('v04_safety_bridge disabled')
            return True, 'enabled=%s; %s' % (self.enabled, self.status_gate_message_locked())

    def set_enabled_service(self, request):
        success, message = self.set_enabled(bool(request.data), 'service')
        return SetBoolResponse(success=success, message=message)

    def enable_callback(self, msg):
        self.set_enabled(bool(msg.data), 'topic')

    def cmd_callback(self, msg):
        now = time.time()
        with self.lock:
            self.last_input_wall_time = now
            if not self.enabled:
                if now - self.last_disabled_log_time > 2.0:
                    self.last_disabled_log_time = now
                    self.record_event('drop_disabled')
                    rospy.loginfo('v04_safety_bridge disabled; dropping input command')
                return

            output, clipped = self.sanitize_cmd(msg)
            self.deadman_active = False
            self.zero_burst_remaining = 0
            self.ensure_output_publisher()
            self.output_pub.publish(output)
            self.last_relay_wall_time = now
            self.record_event(
                'relay',
                input_linear_x=msg.linear.x,
                input_angular_z=msg.angular.z,
                output_linear_x=output.linear.x,
                output_angular_z=output.angular.z,
                clipped=clipped,
            )
            if clipped:
                rospy.logwarn_throttle(1.0, 'v04_safety_bridge clipped input command')

    def timer_callback(self, _event):
        now = time.time()
        with self.lock:
            if self.zero_burst_remaining > 0:
                self.publish_zero(self.zero_burst_reason or 'zero_burst')
                self.zero_burst_remaining -= 1
                if self.zero_burst_remaining == 0:
                    self.record_event('zero_burst_done', reason=self.zero_burst_reason)
                    if not self.enabled:
                        self.unregister_output_publisher()
                return

            if not self.enabled:
                return
            if self.last_relay_wall_time is None:
                return
            if not self.deadman_active and now - self.last_relay_wall_time > self.deadman_timeout_s:
                self.deadman_active = True
                self.record_event('deadman_timeout', age_s=now - self.last_relay_wall_time)
                rospy.logwarn('v04_safety_bridge deadman timeout; publishing zero burst')
                self.start_zero_burst('deadman_timeout')


def parse_args():
    parser = argparse.ArgumentParser(description='V0.4 guarded velocity bridge from shadow move_base to nav_cmd_vel.')
    parser.add_argument('--check-only', action='store_true', help='Parse imports and exit without starting ROS node.')
    return parser.parse_args(rospy.myargv()[1:])


def main():
    args = parse_args()
    if args.check_only:
        print('V04_SAFETY_BRIDGE_CHECK_OK')
        return 0
    rospy.init_node('v04_safety_bridge')
    SafetyBridge()
    rospy.spin()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())