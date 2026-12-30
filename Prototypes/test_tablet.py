import unittest
from unittest.mock import patch

from app import app, camera, tablet


class TabletTests(unittest.TestCase):
    def setUp(self):
        self.pc = app.test_client()
        self.tab = app.test_client()
        self.tab.environ_base["REMOTE_ADDR"] = "192.168.2.91"
        self.pc.post("/tablet")
        self.code = tablet.code
        self.addCleanup(self.pc.post, "/tablet", data={"action": "disconnect"})

    def test_unpaired_and_expired(self):
        self.assertEqual(self.tab.get("/").location, "/pair")
        for path in ("/tablet", "/design", "/liveview", "/collage-image", "/gallery-status"):
            self.assertEqual(self.tab.get(path).status_code, 403)
        with patch("app.print_file") as send:
            self.assertEqual(self.tab.post("/print-collage").status_code, 403)
            send.assert_not_called()
        tablet.expires = 0
        self.tab.post("/pair", data={"code": self.code})
        self.assertEqual(self.tab.get("/liveview/status").status_code, 403)

    def test_attempt_limit(self):
        for _ in range(5):
            self.tab.post("/pair", data={"code": "wrong"})
        self.tab.post("/pair", data={"code": self.code})
        self.assertEqual(self.tab.get("/").location, "/pair")

    def test_qr_is_local_and_single_use(self):
        with patch("tablet.lan_urls", return_value=["http://192.168.2.49:5000/"]):
            self.assertIn(b"data:image/png;base64,", self.pc.get("/tablet").data)
        self.assertTrue(self.pc.get("/tablet/status").json["pending"])
        self.assertEqual(self.tab.get("/tablet/status").status_code, 403)
        self.assertIn(b"requestSubmit()", self.tab.get("/pair").data)
        self.assertEqual(self.tab.post("/pair", data={"code": self.code}).status_code, 303)
        self.assertFalse(self.pc.get("/tablet/status").json["pending"])
        self.assertNotIn(b"data:image/png", self.pc.get("/tablet").data)
        self.assertIn(b"Check the code", self.tab.post("/pair", data={"code": self.code}).data)

    def test_access_and_revocation(self):
        self.assertIn(b"Pair tablet", self.pc.get("/").data)
        self.assertIn(b"tablet-dialog.js", self.pc.get("/").data)
        self.assertEqual(self.tab.post("/pair", data={"code": self.code}).status_code, 303)
        self.assertIsNone(tablet.code)
        self.assertIn(b"tabletScreen", self.tab.get("/").data)
        self.assertNotIn(b"tablet-dialog.js", self.tab.get("/").data)
        self.assertEqual(self.tab.get("/tablet").status_code, 403)
        self.assertEqual(self.tab.get("/liveview/status").status_code, 200)
        self.assertEqual(self.tab.post("/connect", headers={"Origin":"http://example.org"}).status_code, 403)
        with patch.object(camera, "wait_for_frame", return_value=(1, b"jpeg")):
            stream = self.tab.get("/liveview", buffered=False)
            self.assertIn(b"jpeg", next(stream.response))
            self.pc.post("/tablet", data={"action": "disconnect"})
            self.assertRaises(StopIteration, next, stream.response)
            stream.close()
        self.assertEqual(self.tab.get("/liveview/status").status_code, 403)
