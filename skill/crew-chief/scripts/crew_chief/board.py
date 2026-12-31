"""``ACC board``: the graded jobs as one HTML page, written next to the ledger. No network and no model involved."""

from __future__ import annotations

import json
import math
import os
import re
import sys
import tempfile
import webbrowser
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from socketserver import TCPServer

from . import ledger

TEMPLATE = Path(__file__).resolve().parents[2] / "templates" / "board.html"
#: Where the data goes in the template.
SLOT = "__BOARD_DATA__"
PORT = 8765
#: Kinds that grade the crew, not a delivery.
NOT_JOBS = ("review", "coordinate")
LOCAL_HOST = re.compile(r"(127\.0\.0\.1|localhost)(:\d+)?", re.I)


def page_path(demo: bool = False) -> Path:
    return ledger.ledger_path().parent.absolute() / ("board-demo.html" if demo else "board.html")


def _number(value):
    """``value`` when it is a finite number, else None (a bool is not a number)."""
    try:
        return value if type(value) in (int, float) and math.isfinite(value) else None
    except OverflowError:  # an integer no float can hold
        return None


def _text(value) -> str:
    return value if isinstance(value, str) and value else "?"


def _when(value) -> datetime | None:
    try:
        when = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return (when if when.tzinfo else when.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)
    except (AttributeError, ValueError, OverflowError):
        return None


def _model(entry: dict) -> str:
    """``opencode:provider/x/Model-A`` is ``model-a``, with its effort."""
    name = ledger.clean_model(entry.get("agent"), entry.get("model"))
    name = _text(name.split("/")[-1].lower() if isinstance(name, str) else None)
    effort = entry.get("effort")
    return f"{name} ({effort})" if isinstance(effort, str) and effort else name


def jobs(entries: list[dict]) -> list[dict]:
    """The graded jobs as the page gets them, oldest first. Never a title, a note, a lane, a machine or an agent."""
    rows = []
    for entry in entries:
        when, score = _when(entry.get("at")), _number(entry.get("score"))
        if when is None or score is None or entry.get("kind") in NOT_JOBS:
            continue
        returns, minutes, causes = _number(entry.get("returns")), _number(entry.get("minutes")), entry.get("causes")
        rows.append((when, {
            "at": when.isoformat(timespec="seconds"),
            "project": _text(entry.get("project")),
            "kind": _text(entry.get("kind")),
            "model": _model(entry),
            "cost": entry.get("cost") if entry.get("cost") in ledger.COSTS else "?",
            "ok": entry.get("outcome") == "pass",
            "returns": returns if isinstance(returns, int) and returns >= 0 else None,
            "causes": causes if isinstance(causes, list) and all(isinstance(c, str) for c in causes) else [],
            "minutes": minutes if minutes is not None and minutes >= 0 else None,
            "score": score,
        }))
    return [row for _, row in sorted(rows, key=lambda pair: pair[0])]


def summary(rows: list[dict]) -> str:
    """One line with the page's four numbers. Halves go up, with integers, as in the page (boardPercent, boardPerJob)."""
    if not rows:
        return "no graded jobs yet: grade one with ACC record"
    done = [row for row in rows if row["ok"]]
    counts = [row["returns"] for row in done if row["returns"] is not None]
    known, first, free = len(counts), counts.count(0), sum(row["cost"] == "free" for row in done)
    if not known:
        return f"{len(done)} delivered, returns not recorded yet (ACC record --returns), {free} by a free model"
    percent = (200 * first + known) // (2 * known)
    tenths = (20 * sum(counts) + known) // (2 * known)
    return (f"{len(done)} delivered, {percent}% ready the first time ({first} of {known}), "
            f"{tenths // 10}.{tenths % 10} returns per job, {free} by a free model")


def sample(now: datetime) -> list[dict]:
    """Made-up jobs for ``--demo``: the same numbers every time, on the 29 days before today. The briefs get better
    halfway through, so that the page has something to compare."""
    # jobs per day, oldest first
    per_day = (2, 3, 1, 0, 2, 4, 3, 3, 5, 1, 0, 3, 4, 2, 5, 4, 0, 1, 4, 5, 3, 6, 4, 1, 0, 5, 4, 6, 3)
    projects = ("storefront", "billing-api", "storefront", "mobile-app", "storefront", "billing-api", "mobile-app")
    kinds = ("code", "design", "code", "tests", "code", "docs", "data", "code", "design", "refactor", "research")
    models = (("amber-2", "free"), ("cobalt-pro (high)", "included"), ("amber-2", "free"), ("birch-mini", "cheap"),
              ("cobalt-pro (high)", "included"), ("amber-2", "free"), ("delta-max", "paid"),
              ("cobalt-pro (high)", "included"), ("elm-1", "free"))
    causes = (["brief"], ["missed"], ["screen", "polish"], ["brief", "missed"], ["real-data"], ["screen"],
              ["brief"], ["regression"], ["missed", "bloat"], ["rule"])
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    rows, back = [], 0
    for day, count in enumerate(per_day):
        for turn in range(count):
            n = len(rows)
            better = day >= 15
            ok = n % 12 != 7
            returns = 0 if n * 7 % 10 < (7 if better else 3) else 2 if n * 7 % 10 == 9 else 1
            why = causes[back % len(causes)] if returns else []
            back += bool(returns)
            if not ok:
                returns, why = 0, [("provider", "stopped")[n % 2]]
            if day < 2:  # grades from before --returns existed
                returns, why = None, []
            model, cost = models[n * 5 % len(models)]
            rows.append({
                "at": (today - timedelta(days=len(per_day) - day) + timedelta(hours=12, minutes=75 * turn)).isoformat(),
                "project": projects[n * 3 % len(projects)], "kind": kinds[n * 4 % len(kinds)], "model": model,
                "cost": cost, "ok": ok, "returns": returns, "causes": list(why), "minutes": 6 + n * 13 % 37,
                "score": 95 - n % 6 - 11 * (returns or 0) if ok else 20,
            })
    return rows


def _write(path: Path, rows: list[dict], demo: bool = False) -> None:
    """Put the page in place of the old one in a single step: a failure leaves the old one whole."""
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    data = json.dumps({"v": 1, "demo": demo, "generated": now, "jobs": rows}, allow_nan=False, separators=(",", ":"))
    # inside a <script> only `<` can end the block or open a comment
    page = TEMPLATE.read_text(encoding="utf-8").replace(SLOT, data.replace("<", "\\u003c"), 1)
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=path.parent, prefix=".board.")
    try:
        with os.fdopen(handle, "wb") as file:
            file.write(page.encode("utf-8"))
        os.replace(temporary, path)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise


def _write_real(warn: bool = True) -> list[dict]:
    """Read the ledger and write its page under one lock, so the last page written has every grade."""
    with ledger.locked():
        rows = jobs(ledger.read(warn))
        _write(page_path(), rows)
    return rows


def refresh() -> None:
    """Rewrite ``board.html`` if there is one. The grade is already saved: a failure is one line, never an error."""
    try:
        if page_path().is_file():
            _write_real(warn=False)
    except Exception as exc:
        print(f"warning: board.html was not updated: {_one_line(exc)}", file=sys.stderr)


def _one_line(exc: Exception) -> str:
    return " ".join(str(exc).split()) or type(exc).__name__


class _Server(ThreadingHTTPServer):
    # Windows lets a second program share the port with this option, and either one would answer
    allow_reuse_address = sys.platform != "win32"
    allow_reuse_port = False

    def server_bind(self) -> None:
        TCPServer.server_bind(self)  # HTTPServer also looks up this machine's name, which takes seconds on some Macs
        self.server_name, self.server_port = self.server_address[:2]


def _handler(path: Path) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        timeout = 30

        def do_GET(self) -> None:
            if not LOCAL_HOST.fullmatch(self.headers.get("Host", "")):  # another site's name pointed at this address
                return self.send_error(403)
            if self.path not in ("/", "/board.html"):  # the folder has grades and job titles
                return self.send_error(404)
            try:
                body = path.read_bytes()
            except OSError:
                return self.send_error(503)
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args) -> None:
            pass

    return Handler


def _open(url: str) -> None:
    try:
        webbrowser.open(url)
    except (webbrowser.Error, OSError):
        pass  # no browser here: the path or the address is already on the screen


def _serve(path: Path, port: int, show: bool) -> int:
    try:
        server = _Server(("127.0.0.1", port), _handler(path))
    except OSError as exc:
        print(f"cannot serve on port {port}: {_one_line(exc)}", file=sys.stderr)
        return 2
    try:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"serving {url}", flush=True)
        if show:
            _open(url)
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


def main(demo: bool, show: bool, port: int | None) -> int:
    path = page_path(demo)
    try:
        if demo:
            rows = sample(datetime.now(timezone.utc))
            _write(path, rows, demo=True)
        else:
            rows = _write_real()
    except OSError as exc:
        print(f"cannot write {path}: {_one_line(exc)}", file=sys.stderr)
        return 2
    print(f"page: {path}")
    print(("sample data: " if demo else "") + summary(rows), flush=True)
    if port is not None:
        return _serve(path, port, show)
    if show:
        _open(path.as_uri())
    return 0
