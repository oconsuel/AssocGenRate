#!/usr/bin/env python3
"""Minimal static + JSON file API for AssocGenRate evaluation."""

from __future__ import annotations

import json
import re
import threading
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
USERS_FILE = DATA / "users.json"
PROGRESS_DIR = DATA / "progress"
RESULTS_DIR = DATA / "results"

LOGIN_RE = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")
VALID_ANSWERS = {"yes", "translate", "no"}
lock = threading.Lock()


def read_json(path: Path, default):
    if not path.exists():
        return default
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    tmp.replace(path)


def load_users() -> list[dict]:
    return read_json(USERS_FILE, [])


def progress_path(login: str) -> Path:
    return PROGRESS_DIR / f"{login}.json"


def results_path(login: str) -> Path:
    return RESULTS_DIR / f"{login}.json"


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def _send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_body_json(self) -> dict | None:
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length) if length else b"{}"
        try:
            data = json.loads(raw.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            return None
        if not isinstance(data, dict):
            return None
        return data

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/progress":
            qs = parse_qs(parsed.query)
            login = (qs.get("login") or [""])[0].strip()
            if not LOGIN_RE.match(login):
                return self._send_json(400, {"ok": False, "error": "Некорректный логин"})
            with lock:
                progress = read_json(
                    progress_path(login),
                    {
                        "login": login,
                        "evaluated_ids": [],
                        "updated_at": None,
                    },
                )
            return self._send_json(200, {"ok": True, "progress": progress})

        return super().do_GET()

    def do_POST(self):
        parsed = urlparse(self.path)

        if parsed.path == "/api/login":
            data = self._read_body_json()
            if data is None:
                return self._send_json(400, {"ok": False, "error": "Некорректный запрос"})
            login = str(data.get("login", "")).strip()
            password = str(data.get("password", ""))
            if not LOGIN_RE.match(login):
                return self._send_json(400, {"ok": False, "error": "Некорректный логин"})

            with lock:
                users = load_users()
                match = next(
                    (
                        u
                        for u in users
                        if str(u.get("login", "")) == login
                        and str(u.get("password", "")) == password
                    ),
                    None,
                )
                if not match:
                    return self._send_json(
                        401, {"ok": False, "error": "Неверный логин или пароль"}
                    )

                path = progress_path(login)
                if not path.exists():
                    write_json(
                        path,
                        {
                            "login": login,
                            "evaluated_ids": [],
                            "updated_at": now_iso(),
                        },
                    )
                if not results_path(login).exists():
                    write_json(results_path(login), [])

            return self._send_json(200, {"ok": True, "login": login})

        if parsed.path == "/api/answer":
            data = self._read_body_json()
            if data is None:
                return self._send_json(400, {"ok": False, "error": "Некорректный запрос"})

            login = str(data.get("login", "")).strip()
            answer = str(data.get("answer", "")).strip()
            try:
                item_id = int(data.get("id"))
            except (TypeError, ValueError):
                return self._send_json(400, {"ok": False, "error": "Некорректный id"})

            if not LOGIN_RE.match(login):
                return self._send_json(400, {"ok": False, "error": "Некорректный логин"})
            if answer not in VALID_ANSWERS:
                return self._send_json(400, {"ok": False, "error": "Некорректный ответ"})

            users = load_users()
            if not any(str(u.get("login", "")) == login for u in users):
                return self._send_json(401, {"ok": False, "error": "Пользователь не найден"})

            record = {
                "id": item_id,
                "login": login,
                "datetime": now_iso(),
                "answer": answer,
            }

            with lock:
                progress = read_json(
                    progress_path(login),
                    {"login": login, "evaluated_ids": [], "updated_at": None},
                )
                evaluated = [int(x) for x in progress.get("evaluated_ids", [])]
                if item_id in evaluated:
                    return self._send_json(
                        409,
                        {
                            "ok": False,
                            "error": "Этот материал уже оценён",
                            "progress": progress,
                        },
                    )

                results = read_json(results_path(login), [])
                results.append(record)
                write_json(results_path(login), results)

                evaluated.append(item_id)
                progress = {
                    "login": login,
                    "evaluated_ids": evaluated,
                    "updated_at": record["datetime"],
                }
                write_json(progress_path(login), progress)

            return self._send_json(200, {"ok": True, "record": record, "progress": progress})

        self.send_error(404, "Not Found")

    def log_message(self, fmt: str, *args) -> None:
        print(f"[{self.log_date_time_string()}] {fmt % args}")


def local_ips() -> list[str]:
    import socket

    ips: list[str] = []
    try:
        hostname = socket.gethostname()
        for info in socket.getaddrinfo(hostname, None, socket.AF_INET):
            ip = info[4][0]
            if ip and not ip.startswith("127.") and ip not in ips:
                ips.append(ip)
    except OSError:
        pass
    if not ips:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.connect(("8.8.8.8", 80))
            ips.append(sock.getsockname()[0])
            sock.close()
        except OSError:
            pass
    return ips


def main() -> None:
    PROGRESS_DIR.mkdir(parents=True, exist_ok=True)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    if not USERS_FILE.exists():
        example = DATA / "users.example.json"
        print(
            "Не найден data/users.json.\n"
            f"Скопируйте шаблон и задайте пароли:\n"
            f"  cp {example} {USERS_FILE}",
            flush=True,
        )
        raise SystemExit(1)

    host = __import__("os").environ.get("HOST", "0.0.0.0")
    port = int(__import__("os").environ.get("PORT", "8765"))
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"AssocGenRate: http://127.0.0.1:{port}", flush=True)
    if host in ("0.0.0.0", "::"):
        for ip in local_ips():
            print(f"Телефон (та же Wi‑Fi сеть): http://{ip}:{port}", flush=True)
    print("Остановка: Ctrl+C", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nОстановлено.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
