"""ServiceCore: one loop step shared by every sim: command in, clip, step, state out."""
from .contract import ordered, servo_targets


class ServiceCore:
    """Drives one SimBackend and one RosPort from one RobotProfile."""

    def __init__(self, backend, ros_port, profile):
        self._backend = backend  # the simulator (any SimBackend)
        self._ros = ros_port  # the ROS 2 side (a fake in tests)
        self._profile = profile  # joint order, limits and topics come only from here

    def tick(self, dt, publish=True):
        """Apply the newest command, advance the sim, publish the state (unless told not to);
        returns seconds moved."""
        self.apply_command()
        advanced = self._backend.step(dt)  # a fixed-step engine may advance less than dt
        if publish:  # the loop publishes at the state rate, not at every physics step
            self.publish_state()
        return advanced

    def apply_command(self):
        """Apply the newest servo command (clipped) without stepping; True when one was waiting.

        A host that owns its physics thread calls this when a command arrives."""
        command = self._ros.poll_servo()
        if command is None:  # nothing new: the targets of the last command stay
            return False
        targets = servo_targets(self._profile, *command)
        if targets:  # a command of unknown joints only changes nothing
            self._backend.set_joint_targets(targets)
        return True

    def publish_state(self):
        """Send the joint state in profile order, stamped with the sim clock."""
        state = self._backend.joint_state()
        names = self._profile.names()
        self._ros.publish_joint_state(names, ordered(list(state), list(state.values()), names),
                                      self._backend.sim_time())

    def close(self):
        """Release both sides."""
        self._ros.close()  # the ROS side first: nothing is published into a closed sim
        self._backend.close()
