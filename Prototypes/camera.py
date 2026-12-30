from pathlib import Path
from datetime import datetime
import threading
import time

from pysonycam import SonyCamera
from pysonycam.exceptions import TimeoutError as CameraTimeout


PHOTO_FOLDER = Path(r"C:\Photobooth\Photos")


class A7CII:
    IDLE_FPS = 10
    SESSION_FPS = 24
    STALL_SECONDS = 4

    def __init__(self, save_folder=PHOTO_FOLDER):
        self.save_folder = Path(save_folder)
        self.save_folder.mkdir(parents=True, exist_ok=True)

        self.connection_lock = threading.RLock()
        self.camera = None

        # Live View
        self.liveview_running = False
        self.liveview_thread = None
        self.latest_frame = None
        self.frame_ready = threading.Condition()
        self.frame_number = 0
        self.usb_lock = threading.Lock()
        self.capturing = False
        self.active_until = 0
        self.request_until = 0
        self.fresh_at = 0

    def connect(self):
        with self.connection_lock:
            if self.camera is not None and self.camera.is_connected:
                return
            for attempt in range(2):
                candidate = SonyCamera()
                try:
                    candidate.connect()
                    candidate.authenticate()
                    candidate.set_mode("still")
                except CameraTimeout:
                    candidate.disconnect()
                    if attempt:
                        raise
                    time.sleep(1)
                except Exception:
                    candidate.disconnect()
                    raise
                else:
                    self.camera = candidate
                    return

    def take_picture(self):
        if self.camera is None:
            raise RuntimeError("Camera is not connected.")

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"photo_{timestamp}.jpg"
        filepath = self.save_folder / filename

        print("Taking picture...")

        with self.connection_lock:
            if self.camera is None:
                raise RuntimeError("Camera is not connected.")
            with self.frame_ready:
                self.capturing = True
            try:
                with self.usb_lock:
                    self.camera.capture(str(filepath))
            finally:
                with self.frame_ready:
                    self.capturing = False
                    self.fresh_at = time.monotonic()
                    self.frame_ready.notify_all()

        print(f"Photo saved: {filepath}")

        return filepath

    # ---------------------------------------------------------
    # LIVE VIEW
    # ---------------------------------------------------------

    def start_liveview(self):
        with self.connection_lock:
            if self.camera is None:
                raise RuntimeError("Camera is not connected.")

            if self.liveview_running:
                return

            print("Starting Live View...")

            self.liveview_running = True

            self.liveview_thread = threading.Thread(
                target=self._liveview_loop,
                daemon=True
            )

            self.liveview_thread.start()

    def _liveview_loop(self):
        last_error = None
        try:
            while self.liveview_running:
                with self.frame_ready:
                    if time.monotonic() >= self.request_until:
                        self.latest_frame = None
                    self.frame_ready.wait_for(lambda: not self.liveview_running or (
                        not self.capturing and time.monotonic() < self.request_until
                    ))
                    if not self.liveview_running:
                        break
                started = time.monotonic()
                try:
                    with self.usb_lock:
                        if self.capturing or not self.liveview_running:
                            continue
                        frame = self.camera.get_liveview_frame()
                except Exception as error:
                    if str(error) != last_error:
                        print(f"Live View retry: {error}")
                        last_error = str(error)
                    frame = None
                with self.frame_ready:
                    if frame and frame != self.latest_frame and self.liveview_running:
                        last_error = None
                        self.fresh_at = time.monotonic()
                        self.latest_frame = frame
                        self.frame_number += 1
                        self.frame_ready.notify_all()
                    fps = self.SESSION_FPS if started < self.active_until else self.IDLE_FPS
                    interval = 1 / fps if frame and not self._frozen() else 0.25
                    self.frame_ready.wait_for(
                        lambda: not self.liveview_running,
                        timeout=max(0, started + interval - time.monotonic())
                    )

        finally:
            with self.frame_ready:
                self.liveview_running = False
                self.latest_frame = None
                self.frame_ready.notify_all()

    def get_liveview_frame(self):
        with self.frame_ready:
            return self.latest_frame

    def _frozen(self):
        now = time.monotonic()
        return (self.liveview_running and not self.capturing
                and now < self.request_until and now - self.fresh_at >= self.STALL_SECONDS)

    def preview_status(self):
        with self.frame_ready:
            return dict(running=self.liveview_running, capturing=self.capturing,
                        frozen=self._frozen(), sequence=self.frame_number)

    def wait_for_frame(self, previous_number, active=False):
        with self.frame_ready:
            if not self.liveview_running:
                return None
            now = time.monotonic()
            # Short leases let abandoned MJPEG connections stop driving the camera.
            if now >= self.request_until:
                self.fresh_at = now
                self.latest_frame = None
            self.request_until = now + 1.5
            if active:
                self.active_until = self.request_until
            self.frame_ready.notify_all()
            ready = self.frame_ready.wait_for(
                lambda: not self.liveview_running or (
                    self.latest_frame is not None and self.frame_number != previous_number
                ), timeout=1
            )
            if not self.liveview_running or not ready:
                return None
            return self.frame_number, self.latest_frame

    def stop_liveview(self):
        with self.connection_lock:
            if not self.liveview_running:
                return

            print("Stopping Live View...")

            with self.frame_ready:
                self.liveview_running = False
                self.request_until = self.active_until = 0
                self.frame_ready.notify_all()

            if self.liveview_thread is not None:
                self.liveview_thread.join()

            self.liveview_thread = None

            with self.frame_ready:
                self.latest_frame = None

    # ---------------------------------------------------------
    # DISCONNECT
    # ---------------------------------------------------------

    def disconnect(self):
        with self.connection_lock:
            print("Disconnecting camera...")

            # Stop Live View first
            self.stop_liveview()

            if self.camera is not None:
                try:
                    self.camera.disconnect()
                except Exception:
                    pass

                self.camera = None

            print("Camera disconnected.")
