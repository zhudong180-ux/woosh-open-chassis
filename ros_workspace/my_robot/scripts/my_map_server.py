#!/usr/bin/env python3
import os
import yaml
import rospy
import numpy as np
from nav_msgs.msg import OccupancyGrid
from nav_msgs.srv import GetMap, GetMapResponse


def read_pgm(path):
    with open(path, 'rb') as handle:
        magic = handle.readline().strip()
        if magic != b'P5':
            raise RuntimeError('Only binary PGM P5 maps are supported: %s' % path)
        line = handle.readline().strip()
        while line.startswith(b'#'):
            line = handle.readline().strip()
        width, height = [int(v) for v in line.split()]
        max_value = int(handle.readline().strip())
        if max_value != 255:
            raise RuntimeError('Unsupported PGM max value: %s' % max_value)
        data = np.frombuffer(handle.read(), dtype=np.uint8)
        if data.size != width * height:
            raise RuntimeError('PGM data size mismatch')
        return data.reshape((height, width)), width, height


def load_map(yaml_path, frame_id):
    with open(yaml_path, 'r') as handle:
        config = yaml.safe_load(handle)
    image_path = config['image']
    if not os.path.isabs(image_path):
        image_path = os.path.join(os.path.dirname(yaml_path), image_path)
    pgm, width, height = read_pgm(image_path)
    ros_image = np.flipud(pgm)
    occupancy = np.full(width * height, -1, dtype=np.int8)
    flat = ros_image.reshape(-1)
    free_threshold = float(config.get('free_thresh', 0.196))
    occupied_threshold = float(config.get('occupied_thresh', 0.65))
    normalized = flat.astype(np.float32) / 255.0
    occupancy[normalized >= 1.0 - free_threshold] = 0
    occupancy[normalized <= 1.0 - occupied_threshold] = 100

    message = OccupancyGrid()
    message.header.frame_id = frame_id
    message.info.resolution = float(config['resolution'])
    message.info.width = int(width)
    message.info.height = int(height)
    message.info.origin.position.x = float(config['origin'][0])
    message.info.origin.position.y = float(config['origin'][1])
    message.info.origin.position.z = 0.0
    message.info.origin.orientation.w = 1.0
    message.data = occupancy.tolist()
    return message


rospy.init_node('my_map_server')
yaml_path = rospy.get_param('~yaml_path', os.path.expanduser('~/my_maps/first_map.yaml'))
frame_id = rospy.get_param('~frame_id', 'my_map')
map_message = load_map(yaml_path, frame_id)
map_message.header.stamp = rospy.Time.now()

publisher = rospy.Publisher('/my_static_map', OccupancyGrid, queue_size=1, latch=True)
publisher.publish(map_message)


def handle_get_map(_request):
    map_message.header.stamp = rospy.Time.now()
    return GetMapResponse(map=map_message)


service = rospy.Service('/my_static_map_service', GetMap, handle_get_map)
rospy.loginfo('Loaded %s as %s: %dx%d @ %.3f m/pix', yaml_path, frame_id, map_message.info.width, map_message.info.height, map_message.info.resolution)
rospy.spin()
