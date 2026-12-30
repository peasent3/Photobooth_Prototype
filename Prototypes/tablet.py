"""Pair one trusted LAN browser with the booth for this server run."""
import base64
import secrets
import socket
import time
from ipaddress import ip_address
from io import BytesIO
from threading import Lock

import qrcode
from flask import abort, jsonify, redirect, render_template, request


def pairing_qr(url, code):
    # The fragment stays out of HTTP request logs and link preview requests.
    image = qrcode.make(f"{url}pair#code={code}", box_size=8, border=4)
    png = BytesIO()
    image.save(png, format="PNG")
    return base64.b64encode(png.getvalue()).decode("ascii")


def lan_urls():
    addresses = set(socket.gethostbyname_ex(socket.gethostname())[2])
    return [f"http://{addr}:5000/" for addr in sorted(addresses)
            if ip_address(addr).is_private and not ip_address(addr).is_loopback
            and not ip_address(addr).is_link_local]


class Tablet:
    def __init__(self, app):
        self.lock = Lock()
        self.token = None
        self.code = None
        self.expires = self.attempts = 0
        app.before_request(self.guard)
        app.add_url_rule("/tablet", "tablet", self.manage, methods=["GET", "POST"])
        app.add_url_rule("/tablet/status", "tablet_status", self.status)
        app.add_url_rule("/pair", "pair", self.pair, methods=["GET", "POST"])

    @staticmethod
    def local():
        return request.remote_addr in ("127.0.0.1", "::1")

    def viewer(self):
        return None if self.local() else request.cookies.get("booth_tablet", "")

    def authorized(self, viewer):
        return viewer is None or (self.token is not None and secrets.compare_digest(
            viewer.encode(), self.token.encode()))

    def guard(self):
        origin = request.headers.get("Origin")
        if origin and origin != request.host_url.rstrip("/"):
            abort(403)
        if request.headers.get("Sec-Fetch-Site") == "cross-site" and request.method != "GET":
            abort(403)
        if self.local():
            if request.host.split(":")[0] not in ("localhost", "127.0.0.1"):
                abort(403)
            return
        if request.endpoint in ("tablet", "tablet_status"):
            abort(403)
        if request.endpoint == "pair" or self.authorized(self.viewer()):
            return
        if request.path == "/" and request.method == "GET":
            return redirect("/pair")
        return jsonify(success=False, message="Pair this tablet again from the booth home page."), 403

    def pending(self):
        return bool(self.code and self.attempts and time.monotonic() < self.expires)

    def status(self):
        with self.lock:
            return jsonify(pending=self.pending(), expires=self.expires), 200, {"Cache-Control": "no-store"}

    def manage(self):
        with self.lock:
            if request.method == "POST":
                if request.form.get("action") == "disconnect":
                    self.token = self.code = None
                    return redirect("/tablet?checked=1", 303)
                else:
                    self.code = f"{secrets.randbelow(100_000_000):08d}"
                    self.expires = time.monotonic() + 180
                    self.attempts = 5
                return redirect("/tablet", 303)
            code = self.code if self.pending() else None
            paired = bool(self.token)
            expires = self.expires
        urls = lan_urls()
        images = [(url, pairing_qr(url, code)) for url in urls] if code else []
        return render_template("tablet.html", operator=True, urls=urls, images=images,
                               paired=paired, code=code, expires=expires), 200, {"Cache-Control":"no-store"}

    def pair(self):
        error = None
        if request.method == "POST":
            with self.lock:
                if self.pending():
                    self.attempts -= 1
                    if secrets.compare_digest(request.form.get("code", "").encode(), self.code.encode()):
                        self.code = None
                        self.token = secrets.token_urlsafe(32)
                        response = redirect("/", 303)
                        response.set_cookie("booth_tablet", self.token, httponly=True, samesite="Strict")
                        return response
                error = "Check the code or generate a new one on the booth PC."
        return render_template("tablet.html", error=error), 200, {"Cache-Control":"no-store"}
