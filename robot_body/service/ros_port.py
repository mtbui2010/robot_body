"""RosPort: the one seam between the service core and ROS 2. The ROS implementation lives outside."""
from abc import ABC, abstractmethod


class RosPort(ABC):
    """The ROS side of the contract. Implementations import rclpy lazily; the core never does."""

    @abstractmethod
    def publish_joint_state(self, names, positions, stamp):
        """Publish one joint state message: names, positions (rad or m) and the sim stamp (s)."""

    @abstractmethod
    def poll_servo(self):
        """The latest (names, positions) command received, or None when nothing new arrived."""

    def close(self):
        """Release the ROS side (default: nothing)."""
