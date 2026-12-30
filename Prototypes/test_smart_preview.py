import tempfile
import threading
import time
import unittest
from unittest.mock import Mock

from camera import A7CII


class SmartPreviewTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.booth = A7CII(folder.name)
        self.booth.camera = Mock()
        self.read = self.booth.camera.get_liveview_frame
        self.read.side_effect = lambda: str(self.read.call_count).encode()
        self.booth.start_liveview()
        self.addCleanup(self.booth.stop_liveview)

    def test_demand_and_pacing(self):
        time.sleep(.15)
        self.read.assert_not_called()
        number, _ = self.booth.wait_for_frame(0)
        for active, minimum in [(False, .45), (True, .22)]:
            start = time.monotonic()
            for _ in range(6):
                number, _ = self.booth.wait_for_frame(number, active)
            elapsed = time.monotonic() - start
            self.assertGreater(elapsed, minimum)
            if active:
                self.assertLess(elapsed, .55)
        time.sleep(1.7)
        count = self.read.call_count
        time.sleep(.2)
        self.assertEqual(count, self.read.call_count)

    def test_duplicate_frames_and_read_error_recover(self):
        self.booth.STALL_SECONDS = .2
        self.read.side_effect = None
        self.read.return_value = b"same"
        number, _ = self.booth.wait_for_frame(0)
        time.sleep(.35)
        self.assertTrue(self.booth.preview_status()["frozen"])
        self.assertEqual(number, self.booth.frame_number)
        self.read.side_effect = [OSError("simulated timeout"), b"new"]
        self.assertEqual(self.booth.wait_for_frame(number), (number + 1, b"new"))
        self.assertFalse(self.booth.preview_status()["frozen"])

    def test_capture_suspends_reads_and_watchdog(self):
        self.booth.STALL_SECONDS = .1
        self.booth.wait_for_frame(0)

        def capture(path):
            count = self.read.call_count
            time.sleep(.25)
            self.assertEqual(count, self.read.call_count)
            self.assertFalse(self.booth.preview_status()["frozen"])

        self.booth.camera.capture.side_effect = capture
        self.booth.take_picture()
        self.assertFalse(self.booth.preview_status()["capturing"])
        self.assertIsNotNone(self.booth.wait_for_frame(self.booth.frame_number))

    def test_stop_wakes_waiters(self):
        self.read.side_effect = None
        self.read.return_value = None
        results = []
        waiter = threading.Thread(target=lambda: results.append(self.booth.wait_for_frame(0)))
        waiter.start()
        time.sleep(.1)
        self.booth.stop_liveview()
        waiter.join(.3)
        self.assertEqual(results, [None])
