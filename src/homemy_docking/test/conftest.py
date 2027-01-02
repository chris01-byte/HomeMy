import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
# A ROS domain of its own, and UDP as on the robot (homemy_l2/test/conftest.py)
os.environ.pop("ROS_AUTOMATIC_DISCOVERY_RANGE", None)
os.environ.update(FASTDDS_BUILTIN_TRANSPORTS="UDPv4?sockets_size=4MB", ROS_DOMAIN_ID=str(10 + os.getpid() % 65))
