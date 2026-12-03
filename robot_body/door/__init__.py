"""Doors other than ROS: the HTTP door for scene, camera and (optional) motion routes."""
from .http_door import HttpDoor, pil_encode

# the names a robot repo imports
__all__ = ["HttpDoor", "pil_encode"]
