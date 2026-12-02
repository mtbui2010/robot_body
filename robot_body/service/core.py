"""ServiceCore: one loop step shared by every sim: command in, clip, step, state out."""
from .camera import DEFAULT_CAMERA_HZ, CameraPublisher
from .contract import ordered, servo_targets


class ServiceCore:
    """Drives one SimBackend and one RosPort from one RobotProfile."""

    def __init__(self, backend, ros_port, profile, motion=None, cameras=None,
                 camera_hz=DEFAULT_CAMERA_HZ):
        self._backend = backend  # the simulator (any SimBackend)
        self._ros = ros_port  # the ROS 2 side (a fake in tests)
        self._profile = profile  # joint order, limits and topics come only from here
        self._motion = motion  # optional MotionManager: the timed goals of the action servers
        # optional camera feeds, published at camera_hz of sim time
        self._cameras = CameraPublisher(backend, ros_port, cameras, camera_hz) if cameras else None
        if motion is not None:  # goals start from the real state, so give it one before any goal
            motion.observe(backend.joint_state())

    def tick(self, dt, publish=True):
        """Apply the newest command, advance the sim, publish the state (unless told not to);
        returns seconds moved."""
        self.apply_command()
        advanced = self._backend.step(dt)  # a fixed-step engine may advance less than dt
        if self._motion is not None:  # goals follow their curve with the time really advanced
            self._advance_goals(advanced)
        if publish:  # the loop publishes at the state rate, not at every physics step
            self.publish_state()
        if self._cameras is not None:  # frames follow their own, slower, sim-time grid
            self._cameras.publish_due(self._backend.sim_time())
        return advanced

    @property
    def camera_errors(self):
        """How many camera feeds were dropped because the backend could not serve them."""
        return 0 if self._cameras is None else self._cameras.errors

    def apply_command(self):
        """Apply the newest servo command (clipped) without stepping; True when one was waiting.

        A host that owns its physics thread calls this when a command arrives."""
        command = self._ros.poll_servo()
        if command is None:  # nothing new: the targets of the last command stay
            return False
        targets = servo_targets(self._profile, *command)
        if targets:  # a command of unknown joints only changes nothing
            if self._motion is not None:
                self._motion.on_servo(targets)  # the policy owns these joints now: goals abort
            self._backend.set_joint_targets(targets)
        return True

    def _advance_goals(self, advanced):
        """Move every goal along its curve and command the joints for the next step."""
        targets = self._motion.update(advanced, self._backend.joint_state())
        if targets:  # nothing running: leave the targets alone
            self._backend.set_joint_targets(targets)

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
