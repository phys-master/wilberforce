#!/usr/bin/env python3
"""Wilberforce Scope • macOS, Python 3.9+, standard library."""
import collections
import fcntl
import glob
import json
import math
import os
from pathlib import Path
import secrets
import termios
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer

PAGE = Path(__file__).with_name("scope.html").read_bytes()
TOKEN = "/" + secrets.token_hex(16)


def ports():
    return sorted(p for p in glob.glob("/dev/cu.*")
                  if not p.startswith(("/dev/cu.Bluetooth", "/dev/cu.debug-console")))


def number(s):
    try:
        x = float(s)
        return x if math.isfinite(x) else None
    except ValueError:
        return None


class Monitor:
    def __init__(self):
        self.fd = None
        self.port = ""
        self.status = "Нет связи"
        self.reset()

    def reset(self):
        self.points = collections.deque(maxlen=5000)
        self.last = self.ms = None
        self.elapsed = self.bad = self.gaps = self.resets = 0
        self.buf = b""
        self.skip = False
        self.broken = False

    def close(self, reason="Отключено"):
        if self.fd is not None:
            try:
                os.close(self.fd)
            except OSError:
                pass
        self.fd = None
        self.status = reason

    def connect(self, port):
        if port not in ports():
            self.status = "Порт не найден"
            return
        self.close()
        self.reset()
        self.port = port
        try:
            self.fd = os.open(port, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
            fcntl.ioctl(self.fd, termios.TIOCEXCL)
            a = termios.tcgetattr(self.fd)
            a[:6] = [0, 0, termios.CS8 | termios.CREAD | termios.CLOCAL,
                     0, termios.B115200, termios.B115200]
            a[6][termios.VMIN] = 1
            a[6][termios.VTIME] = 0
            termios.tcsetattr(self.fd, termios.TCSANOW, a)
            termios.tcflush(self.fd, termios.TCIFLUSH)
            self.status = "Порт открыт"
        except (OSError, termios.error) as e:
            self.close("Ошибка порта • " + str(e))

    def poll(self):
        if self.fd is None:
            return
        try:
            if not os.path.exists(self.port):
                self.close("USB отключён")
                return
            for _ in range(8):
                data = os.read(self.fd, 4096)
                if not data:
                    self.close("Связь потеряна")
                    return
                self.feed(data)
        except BlockingIOError:
            pass
        except OSError as e:
            self.close("Обрыв связи • " + str(e))

    def feed(self, data):
        *lines, self.buf = (self.buf + data).split(b'\n')
        for line in lines:
            if self.skip:
                self.skip = False
                continue
            if not line.strip() or line.strip().startswith(b'ms,'):
                continue
            try:
                if len(line) > 200:
                    raise ValueError
                stamp, raw, ir, gyro = line.decode("ascii").strip().split(',')
                ms = int(stamp)
                if not 0 <= ms < 2**32:
                    raise ValueError
            except ValueError:
                self.bad += 1
                self.broken = True
                continue
            adc, cm, z = map(number, (raw, ir, gyro))
            if adc is not None and (not adc.is_integer() or not 0 <= adc <= 1023):
                adc = None
            if self.ms is not None:
                dt = (ms - self.ms) % 2**32
                if not dt:
                    self.bad += 1
                    continue
                if ms < self.ms and dt > 60000:
                    self.resets += 1
                    self.points.clear()
                    self.elapsed = 0
                else:
                    self.elapsed += dt
                    if dt > 85:
                        self.gaps += 1
            self.ms = ms
            self.last = time.monotonic()
            self.points.append([self.elapsed / 1000, adc, cm, z, self.broken])
            self.broken = False
            while self.points[0][0] < self.elapsed / 1000 - 61:
                self.points.popleft()
        if len(self.buf) > 200:
            self.buf = b""
            self.skip = self.broken = True
            self.bad += 1

    def state(self):
        age = None if self.last is None else time.monotonic() - self.last
        active = self.fd is not None
        live = active and age is not None and age < 1.5
        status = self.status
        if active:
            status = "Приём CSV" if live else ("Ожидание CSV" if age is None else "Нет свежих данных")
        return dict(points=list(self.points), status=status, live=live, active=active,
                    port=self.port, ports=ports(), bad=self.bad, gaps=self.gaps,
                    resets=self.resets, age=age)


monitor = Monitor()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, data, mime="application/json"):
        self.send_response(200)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        try:
            self.wfile.write(data)
        except OSError:
            pass

    def do_GET(self):
        if self.path == TOKEN + "/":
            self.reply(PAGE, "text/html")
        elif self.path == TOKEN + "/state":
            monitor.poll()
            self.reply(json.dumps(monitor.state(), allow_nan=False).encode())
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path != TOKEN + "/port" or self.headers.get('Origin') != origin:
            self.send_error(403)
            return
        n = int(self.headers.get("Content-Length", "0"))
        if not 0 <= n <= 512:
            self.send_error(400)
            return
        port = self.rfile.read(n).decode("utf8", "replace")
        if port and monitor.fd is None:
            monitor.connect(port)
        elif not port:
            monitor.close()
        self.reply(b"{}")


class Server(HTTPServer):
    def get_request(self):
        sock, addr = super().get_request()
        sock.settimeout(0.4)
        return sock, addr

    def service_actions(self):
        monitor.poll()


if __name__ == "__main__":
    with Server(("127.0.0.1", 0), Handler) as server:
        origin = "http://127.0.0.1:" + str(server.server_port)
        url = origin + TOKEN + "/"
        print("Откройте", url, "\nДля выхода нажмите Ctrl+C", flush=True)
        try:
            webbrowser.open(url)
            server.serve_forever(0.025)
        except KeyboardInterrupt:
            pass
        finally:
            monitor.close()
