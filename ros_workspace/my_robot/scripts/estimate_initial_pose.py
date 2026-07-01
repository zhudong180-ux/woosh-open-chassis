#!/usr/bin/env python3
import math
import os
import yaml
import rospy
import tf
import numpy as np
from sensor_msgs.msg import LaserScan


def read_pgm(path):
    with open(path, 'rb') as handle:
        magic = handle.readline().strip()
        if magic != b'P5':
            raise RuntimeError('Only binary PGM P5 maps are supported')
        line = handle.readline().strip()
        while line.startswith(b'#'):
            line = handle.readline().strip()
        width, height = [int(v) for v in line.split()]
        max_value = int(handle.readline().strip())
        if max_value != 255:
            raise RuntimeError('Unsupported max value')
        data = np.frombuffer(handle.read(), dtype=np.uint8).reshape((height, width))
        return data, width, height


def world_to_pixel(x, y, origin_x, origin_y, resolution, height):
    px = int((x - origin_x) / resolution)
    py = height - 1 - int((y - origin_y) / resolution)
    return px, py


def main():
    rospy.init_node('my_initial_pose_estimator', anonymous=True)
    yaml_path = rospy.get_param('~yaml_path', os.path.expanduser('~/my_maps/first_map.yaml'))
    scan_topic = rospy.get_param('~scan_topic', '/scan')
    base_frame = rospy.get_param('~base_frame', 'base_footprint')
    stride_px = int(rospy.get_param('~stride_px', 12))
    yaw_step_deg = float(rospy.get_param('~yaw_step_deg', 10.0))
    max_candidates = int(rospy.get_param('~max_candidates', 8))

    with open(yaml_path, 'r') as handle:
        config = yaml.safe_load(handle)
    image_path = config['image']
    if not os.path.isabs(image_path):
        image_path = os.path.join(os.path.dirname(yaml_path), image_path)
    pgm, width, height = read_pgm(image_path)
    resolution = float(config['resolution'])
    origin_x = float(config['origin'][0])
    origin_y = float(config['origin'][1])

    scan = rospy.wait_for_message(scan_topic, LaserScan, timeout=8.0)
    listener = tf.TransformListener()
    try:
        listener.waitForTransform(base_frame, scan.header.frame_id, rospy.Time(0), rospy.Duration(3.0))
        (laser_trans, laser_rot) = listener.lookupTransform(base_frame, scan.header.frame_id, rospy.Time(0))
        laser_yaw = tf.transformations.euler_from_quaternion(laser_rot)[2]
    except Exception as exc:
        rospy.logwarn('Could not get laser->base transform (%s); using zero offset', exc)
        laser_trans = (0.0, 0.0, 0.0)
        laser_yaw = 0.0

    ranges = np.asarray(scan.ranges, dtype=np.float32)
    angles = scan.angle_min + np.arange(ranges.size, dtype=np.float32) * scan.angle_increment
    valid = np.isfinite(ranges) & (ranges > max(scan.range_min, 0.25)) & (ranges < min(scan.range_max, 12.0))
    beam_indices = np.where(valid)[0][::max(1, int(valid.sum() / 96))]
    if beam_indices.size < 20:
        raise RuntimeError('Not enough valid laser beams for pose estimation')
    ranges = ranges[beam_indices]
    angles = angles[beam_indices] + laser_yaw
    laser_x = float(laser_trans[0])
    laser_y = float(laser_trans[1])
    local_x = laser_x + ranges * np.cos(angles)
    local_y = laser_y + ranges * np.sin(angles)

    free = pgm > 245
    occupied = pgm < 80
    inflated = occupied.copy()
    for dy in range(-3, 4):
        for dx in range(-3, 4):
            if dx == 0 and dy == 0:
                continue
            shifted = np.zeros_like(occupied)
            y_src_start = max(0, -dy)
            y_src_end = min(height, height - dy)
            x_src_start = max(0, -dx)
            x_src_end = min(width, width - dx)
            y_dst_start = max(0, dy)
            y_dst_end = min(height, height + dy)
            x_dst_start = max(0, dx)
            x_dst_end = min(width, width + dx)
            shifted[y_dst_start:y_dst_end, x_dst_start:x_dst_end] = occupied[y_src_start:y_src_end, x_src_start:x_src_end]
            inflated |= shifted

    candidate_pixels = np.argwhere(free[::stride_px, ::stride_px])
    candidates = []
    yaws = np.deg2rad(np.arange(-180.0, 180.0, yaw_step_deg))
    for grid_y, grid_x in candidate_pixels:
        py = int(grid_y * stride_px)
        px = int(grid_x * stride_px)
        base_x = origin_x + px * resolution
        base_y = origin_y + (height - 1 - py) * resolution
        for yaw in yaws:
            cos_yaw = math.cos(yaw)
            sin_yaw = math.sin(yaw)
            end_x = base_x + cos_yaw * local_x - sin_yaw * local_y
            end_y = base_y + sin_yaw * local_x + cos_yaw * local_y
            pix_x = ((end_x - origin_x) / resolution).astype(np.int32)
            pix_y = (height - 1 - ((end_y - origin_y) / resolution)).astype(np.int32)
            inside = (pix_x >= 0) & (pix_x < width) & (pix_y >= 0) & (pix_y < height)
            if inside.sum() < 20:
                continue
            hits = inflated[pix_y[inside], pix_x[inside]].sum()
            free_hits = free[pix_y[inside], pix_x[inside]].sum()
            score = float(hits) - 0.15 * float(free_hits) - 0.25 * float((~inside).sum())
            candidates.append((score, base_x, base_y, yaw, int(hits), int(inside.sum())))

    candidates.sort(reverse=True, key=lambda item: item[0])
    print('POSE_CANDIDATES frame=my_map map=%s scan=%s beams=%d' % (yaml_path, scan_topic, beam_indices.size))
    for rank, (score, x, y, yaw, hits, inside_count) in enumerate(candidates[:max_candidates], start=1):
        print('rank=%d score=%.2f x=%.3f y=%.3f yaw=%.3f yaw_deg=%.1f hits=%d inside=%d' % (rank, score, x, y, yaw, math.degrees(yaw), hits, inside_count))


if __name__ == '__main__':
    main()
