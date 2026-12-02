"""Camera frames out of a backend onto the RosPort, on a grid of sim time. Pure python."""
import logging
from dataclasses import dataclass

LOG = logging.getLogger("robot_body.service.camera")  # a feed that fails is logged here once
DEFAULT_CAMERA_HZ = 5.0  # the first sim renders its cameras at about this rate (cameras are slow)


@dataclass(frozen=True)
class CameraFeed:
    """One camera to publish: the backend's camera name, the topic and the message frame id."""

    name: str  # as the backend knows the camera
    topic: str  # image topic (from the profile camera)
    frame_id: str  # header frame of the image message


class CameraPublisher:
    """Asks the backend for each feed at camera_hz of sim time and hands the frame to the port."""

    def __init__(self, backend, ros_port, feeds, hz=DEFAULT_CAMERA_HZ):
        if not hz > 0:  # a zero or negative rate would never publish (or divide by zero)
            raise ValueError(f"camera_hz must be > 0, got {hz!r}")
        self._backend, self._ros, self._period = backend, ros_port, 1.0 / hz
        self._feeds = list(feeds)  # feeds that still work; a failing one is dropped
        self._next = 0.0  # sim time of the next frame
        self.errors = 0  # feeds dropped because the backend could not serve them

    def publish_due(self, sim_time):
        """Publish one frame per feed when the grid time has come."""
        if sim_time < self._next or not self._feeds:  # not yet, or nothing left to publish
            return
        self._next = max(self._next + self._period, sim_time)  # keep the grid, never in the past
        publish = getattr(self._ros, "publish_image", None)  # old ports have no image method
        if publish is None:
            return
        for feed in list(self._feeds):
            self._publish_one(publish, feed, sim_time)

    def _publish_one(self, publish, feed, sim_time):
        """One frame of one feed; a failure drops the feed (logged once, the loop goes on)."""
        try:
            frame = self._backend.camera_frame(feed.name)
        except Exception as error:  # noqa: BLE001  (any camera fault must not stop the sim)
            self.errors += 1
            self._feeds.remove(feed)  # no retry storm every tick
            LOG.error("camera %s dropped: %s: %s", feed.name, type(error).__name__, error)
            return
        publish(feed.topic, feed.frame_id, frame.width, frame.height,
                getattr(frame, "encoding", "rgb8"), bytes(frame), sim_time)
