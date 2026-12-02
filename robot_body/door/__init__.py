"""Doors other than ROS: the HTTP door for scene and camera routes."""
from .http_door import HttpDoor, pil_encode

# the names a robot repo imports
__all__ = ["HttpDoor", "pil_encode"]
