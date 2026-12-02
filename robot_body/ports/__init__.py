"""Ports registry (slot formula, clash check); terminate-by-port decision lives in ports.owner."""
from robot_body.ports.slots import Ports, check_clash, ports_for  # re-export the formula

# the public names of the ports package
__all__ =["Ports", "check_clash", "ports_for"]
