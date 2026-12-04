from pathlib import Path
from datetime import datetime
import threading
import time

from pysonycam import SonyCamera
from pysonycam.exceptions import SonyCameraError, TimeoutError as CameraTimeout


PHOTO_FOLDER = Path(r"C:\Photobooth\Photos")


class A7CII:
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

        self.camera.capture(str(filepath))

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
        try:
            while self.liveview_running:
                started = time.monotonic()
                try:
                    frame = self.camera.get_liveview_frame()
                except SonyCameraError:
                    frame = None
                if frame and self.liveview_running:
                    with self.frame_ready:
                        self.latest_frame = frame
                        self.frame_number += 1
                        self.frame_ready.notify_all()
                interval = 1 / 24 if frame else 0.05
                time.sleep(max(0, interval - (time.monotonic() - started)))

        except Exception as error:
            print(f"Live View error: {error}")

        finally:
            with self.frame_ready:
                self.liveview_running = False
                self.latest_frame = None
                self.frame_ready.notify_all()

    def get_liveview_frame(self):
        with self.frame_ready:
            return self.latest_frame

    def wait_for_frame(self, previous_number):
        with self.frame_ready:
            self.frame_ready.wait_for(
                lambda: self.latest_frame is not None and self.frame_number != previous_number
            )
            return self.frame_number, self.latest_frame

    def stop_liveview(self):
        with self.connection_lock:
            if not self.liveview_running:
                return

            print("Stopping Live View...")

            self.liveview_running = False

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