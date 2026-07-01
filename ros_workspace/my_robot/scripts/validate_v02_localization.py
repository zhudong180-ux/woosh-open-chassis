#!/usr/bin/env python3
import argparse
import csv
import datetime
import json
import math
import os
import sys
import time

import rospy
from geometry_msgs.msg import PoseArray, PoseWithCovarianceStamped
from nav_msgs.msg import Odometry
from std_srvs.srv import Empty


def yaw_from_quaternion(quaternion):
    return math.atan2(
        2.0 * (quaternion.w * quaternion.z + quaternion.x * quaternion.y),
        1.0 - 2.0 * (quaternion.y * quaternion.y + quaternion.z * quaternion.z),
    )


def angle_diff(left, right):
    value = left - right
    while value > math.pi:
        value -= 2.0 * math.pi
    while value < -math.pi:
        value += 2.0 * math.pi
    return value


def mean(values):
    return sum(values) / float(len(values)) if values else 0.0


def stddev(values):
    if not values:
        return 0.0
    center = mean(values)
    return math.sqrt(sum((value - center) ** 2 for value in values) / float(len(values)))


def circular_stddev(angles):
    if not angles:
        return 0.0
    sin_mean = mean([math.sin(angle) for angle in angles])
    cos_mean = mean([math.cos(angle) for angle in angles])
    resultant = min(1.0, max(0.0, math.hypot(sin_mean, cos_mean)))
    if resultant <= 1e-12:
        return math.pi
    return math.sqrt(-2.0 * math.log(resultant))


def ensure_dir(path):
    if not os.path.isdir(path):
        os.makedirs(path)


class V02LocalizationRecorder:
    def __init__(self, args):
        self.args = args
        self.pose_samples = []
        self.cloud_samples = []
        self.odom_samples = []
        self.last_update_time = 0.0
        self.nomotion_proxy = None

        if args.nomotion_update:
            try:
                rospy.wait_for_service('/request_nomotion_update', timeout=3.0)
                self.nomotion_proxy = rospy.ServiceProxy('/request_nomotion_update', Empty)
            except Exception as exc:
                rospy.logwarn('Could not connect to /request_nomotion_update: %s', exc)

        self.pose_sub = rospy.Subscriber('/my_amcl_pose', PoseWithCovarianceStamped, self.pose_callback, queue_size=100)
        self.cloud_sub = rospy.Subscriber('/my_particlecloud', PoseArray, self.cloud_callback, queue_size=20)
        self.odom_sub = rospy.Subscriber('/odom', Odometry, self.odom_callback, queue_size=100)

    def pose_callback(self, msg):
        covariance = list(msg.pose.covariance)
        quaternion = msg.pose.pose.orientation
        self.pose_samples.append(
            {
                'wall_time': time.time(),
                'stamp': msg.header.stamp.to_sec(),
                'frame_id': msg.header.frame_id,
                'x': msg.pose.pose.position.x,
                'y': msg.pose.pose.position.y,
                'yaw': yaw_from_quaternion(quaternion),
                'cov_xx': covariance[0],
                'cov_yy': covariance[7],
                'cov_aa': covariance[35],
            }
        )

    def cloud_callback(self, msg):
        if not msg.poses:
            return
        xs = [pose.position.x for pose in msg.poses]
        ys = [pose.position.y for pose in msg.poses]
        self.cloud_samples.append(
            {
                'wall_time': time.time(),
                'stamp': msg.header.stamp.to_sec(),
                'frame_id': msg.header.frame_id,
                'count': len(msg.poses),
                'mean_x': mean(xs),
                'mean_y': mean(ys),
                'std_x': stddev(xs),
                'std_y': stddev(ys),
            }
        )

    def odom_callback(self, msg):
        quaternion = msg.pose.pose.orientation
        self.odom_samples.append(
            {
                'wall_time': time.time(),
                'stamp': msg.header.stamp.to_sec(),
                'frame_id': msg.header.frame_id,
                'child_frame_id': msg.child_frame_id,
                'x': msg.pose.pose.position.x,
                'y': msg.pose.pose.position.y,
                'yaw': yaw_from_quaternion(quaternion),
            }
        )

    def maybe_request_nomotion_update(self):
        if self.nomotion_proxy is None:
            return
        now = time.time()
        if now - self.last_update_time < self.args.update_interval:
            return
        self.last_update_time = now
        try:
            self.nomotion_proxy()
        except Exception as exc:
            rospy.logwarn('request_nomotion_update failed: %s', exc)

    def run(self):
        deadline = time.time() + self.args.duration
        rospy.loginfo('Recording V0.2 localization for %.1f seconds, label=%s', self.args.duration, self.args.label)
        while time.time() < deadline and not rospy.is_shutdown():
            self.maybe_request_nomotion_update()
            rospy.sleep(0.05)

    def summarize(self):
        poses = self.pose_samples
        clouds = self.cloud_samples
        odom_samples = self.odom_samples
        summary = {
            'label': self.args.label,
            'duration_requested_s': self.args.duration,
            'pose_count': len(poses),
            'cloud_count': len(clouds),
            'odom_count': len(odom_samples),
            'expected_frame': self.args.expected_frame,
            'jump_threshold_m': self.args.jump_threshold,
        }
        if not poses:
            summary['status'] = 'FAIL_NO_MY_AMCL_POSE'
            return summary

        xs = [sample['x'] for sample in poses]
        ys = [sample['y'] for sample in poses]
        yaws = [sample['yaw'] for sample in poses]
        start = poses[0]
        end = poses[-1]
        path_length = 0.0
        max_step = 0.0
        jumps = []
        for index in range(1, len(poses)):
            previous = poses[index - 1]
            current = poses[index]
            step = math.hypot(current['x'] - previous['x'], current['y'] - previous['y'])
            path_length += step
            max_step = max(max_step, step)
            if step > self.args.jump_threshold:
                jumps.append(
                    {
                        'index': index,
                        'step_m': step,
                        'from_x': previous['x'],
                        'from_y': previous['y'],
                        'to_x': current['x'],
                        'to_y': current['y'],
                    }
                )

        frame_counts = {}
        for sample in poses:
            frame_counts[sample['frame_id']] = frame_counts.get(sample['frame_id'], 0) + 1
        bad_frames = [frame for frame in frame_counts if frame != self.args.expected_frame]
        cloud_frame_counts = {}
        for sample in clouds:
            cloud_frame_counts[sample['frame_id']] = cloud_frame_counts.get(sample['frame_id'], 0) + 1
        bad_cloud_frames = [frame for frame in cloud_frame_counts if frame != self.args.expected_frame]

        summary.update(
            {
                'status': 'OK' if not bad_frames and not bad_cloud_frames and not jumps else 'CHECK',
                'first_x': start['x'],
                'first_y': start['y'],
                'first_yaw_deg': math.degrees(start['yaw']),
                'last_x': end['x'],
                'last_y': end['y'],
                'last_yaw_deg': math.degrees(end['yaw']),
                'net_delta_m': math.hypot(end['x'] - start['x'], end['y'] - start['y']),
                'net_delta_yaw_deg': math.degrees(angle_diff(end['yaw'], start['yaw'])),
                'path_length_m': path_length,
                'max_step_m': max_step,
                'jump_count': len(jumps),
                'jumps': jumps[:20],
                'pose_std_x_m': stddev(xs),
                'pose_std_y_m': stddev(ys),
                'pose_std_yaw_deg': math.degrees(circular_stddev(yaws)),
                'frame_counts': frame_counts,
                'bad_frames': bad_frames,
                'cloud_frame_counts': cloud_frame_counts,
                'bad_cloud_frames': bad_cloud_frames,
                'final_cov_xx': end['cov_xx'],
                'final_cov_yy': end['cov_yy'],
                'final_cov_aa': end['cov_aa'],
            }
        )
        if clouds:
            final_cloud = clouds[-1]
            summary.update(
                {
                    'final_cloud_count': final_cloud['count'],
                    'final_cloud_frame': final_cloud['frame_id'],
                    'final_cloud_mean_x': final_cloud['mean_x'],
                    'final_cloud_mean_y': final_cloud['mean_y'],
                    'final_cloud_std_x_m': final_cloud['std_x'],
                    'final_cloud_std_y_m': final_cloud['std_y'],
                }
            )
        if odom_samples:
            odom_start = odom_samples[0]
            odom_end = odom_samples[-1]
            odom_path_length = 0.0
            odom_max_step = 0.0
            for index in range(1, len(odom_samples)):
                previous = odom_samples[index - 1]
                current = odom_samples[index]
                step = math.hypot(current['x'] - previous['x'], current['y'] - previous['y'])
                odom_path_length += step
                odom_max_step = max(odom_max_step, step)
            summary.update(
                {
                    'odom_first_x': odom_start['x'],
                    'odom_first_y': odom_start['y'],
                    'odom_first_yaw_deg': math.degrees(odom_start['yaw']),
                    'odom_last_x': odom_end['x'],
                    'odom_last_y': odom_end['y'],
                    'odom_last_yaw_deg': math.degrees(odom_end['yaw']),
                    'odom_net_delta_m': math.hypot(odom_end['x'] - odom_start['x'], odom_end['y'] - odom_start['y']),
                    'odom_net_delta_yaw_deg': math.degrees(angle_diff(odom_end['yaw'], odom_start['yaw'])),
                    'odom_path_length_m': odom_path_length,
                    'odom_max_step_m': odom_max_step,
                }
            )
            if odom_path_length < self.args.min_odom_path:
                summary['status'] = 'CHECK'
                summary['motion_check'] = 'INSUFFICIENT_ODOM_PATH'
                summary['min_odom_path_m'] = self.args.min_odom_path
            else:
                summary['motion_check'] = 'OK'
                summary['min_odom_path_m'] = self.args.min_odom_path
        if self.args.max_return_error > 0.0:
            if summary.get('net_delta_m', 0.0) > self.args.max_return_error:
                summary['status'] = 'CHECK'
                summary['return_position_check'] = 'FAIL'
            else:
                summary['return_position_check'] = 'OK'
            summary['max_return_error_m'] = self.args.max_return_error
        if self.args.max_return_yaw_deg > 0.0:
            if abs(summary.get('net_delta_yaw_deg', 0.0)) > self.args.max_return_yaw_deg:
                summary['status'] = 'CHECK'
                summary['return_yaw_check'] = 'FAIL'
            else:
                summary['return_yaw_check'] = 'OK'
            summary['max_return_yaw_deg'] = self.args.max_return_yaw_deg
        return summary

    def write_outputs(self, summary):
        timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
        output_dir = os.path.expanduser(self.args.output_dir)
        run_dir = os.path.join(output_dir, '%s_%s' % (timestamp, self.args.label))
        ensure_dir(run_dir)

        pose_path = os.path.join(run_dir, 'my_amcl_pose.csv')
        with open(pose_path, 'w') as handle:
            fieldnames = ['wall_time', 'stamp', 'frame_id', 'x', 'y', 'yaw', 'cov_xx', 'cov_yy', 'cov_aa']
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            for sample in self.pose_samples:
                writer.writerow(sample)

        cloud_path = os.path.join(run_dir, 'my_particlecloud.csv')
        with open(cloud_path, 'w') as handle:
            fieldnames = ['wall_time', 'stamp', 'frame_id', 'count', 'mean_x', 'mean_y', 'std_x', 'std_y']
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            for sample in self.cloud_samples:
                writer.writerow(sample)

        odom_path = os.path.join(run_dir, 'odom.csv')
        with open(odom_path, 'w') as handle:
            fieldnames = ['wall_time', 'stamp', 'frame_id', 'child_frame_id', 'x', 'y', 'yaw']
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            for sample in self.odom_samples:
                writer.writerow(sample)

        summary_path = os.path.join(run_dir, 'summary.json')
        summary['output_dir'] = run_dir
        with open(summary_path, 'w') as handle:
            json.dump(summary, handle, indent=2, sort_keys=True)
            handle.write('\n')
        return run_dir


def parse_args():
    parser = argparse.ArgumentParser(description='Record and summarize isolated V0.2 AMCL localization quality.')
    parser.add_argument('--label', default='v02_check')
    parser.add_argument('--duration', type=float, default=60.0)
    parser.add_argument('--output-dir', default='~/my_maps/v02_validation')
    parser.add_argument('--expected-frame', default='my_map')
    parser.add_argument('--jump-threshold', type=float, default=0.45)
    parser.add_argument('--min-odom-path', type=float, default=0.0)
    parser.add_argument('--max-return-error', type=float, default=0.0)
    parser.add_argument('--max-return-yaw-deg', type=float, default=0.0)
    parser.add_argument('--nomotion-update', action='store_true')
    parser.add_argument('--update-interval', type=float, default=2.0)
    return parser.parse_args(rospy.myargv(argv=sys.argv)[1:])


def main():
    args = parse_args()
    rospy.init_node('validate_v02_localization', anonymous=True)
    recorder = V02LocalizationRecorder(args)
    recorder.run()
    summary = recorder.summarize()
    run_dir = recorder.write_outputs(summary)
    print('V02_VALIDATION_OUTPUT %s' % run_dir)
    print(json.dumps(summary, indent=2, sort_keys=True))
    if summary.get('status') == 'FAIL_NO_MY_AMCL_POSE':
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())