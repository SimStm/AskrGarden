"""Help > Leave your feedback (treegen/feedback.py, POST /api/feedback), the desktop program's presence tracking and
its entry points (treegen/desktop.py).

The feedback API is replaced by a local fake server (ASKRGARDEN_FEEDBACK_URL): nothing leaves this computer."""

import contextlib
import http.client
import http.server
import json
import threading
import uuid

import pytest

from treegen import __version__, cli, desktop, feedback, server

ALLOWED_KEYS = {"origin", "type", "rating", "liked", "disliked", "comment", "email", "name", "client"}


@contextlib.contextmanager
def fake_api(status=201, body=None, headers=None):
    """A stand-in for the feedback API: records each request, answers with ``status``."""
    seen = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802 - http.server's name
            raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            seen.append({"headers": dict(self.headers), "body": json.loads(raw)})
            data = json.dumps(body if body is not None else {"_id": "abc123"}).encode()
            self.send_response(status)
            for name, value in (headers or {}).items():
                self.send_header(name, value)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{httpd.server_address[1]}/feedbacks", seen
    finally:
        httpd.shutdown()
        httpd.server_close()


@contextlib.contextmanager
def editor(tmp_path):
    """A running editor server on a free port, with its own library and settings folder."""
    srv = server.make_server("127.0.0.1", 0, str(tmp_path), library=str(tmp_path / "lib"),
                             config_dir=str(tmp_path / "cfg"))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        yield srv.server_address[1], srv
    finally:
        srv.shutdown()
        srv.server_close()


def post(port, path, body=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    data = json.dumps(body).encode() if body is not None else b""
    c.request("POST", path, body=data, headers={"Host": f"127.0.0.1:{port}", "Content-Type": "application/json"})
    r = c.getresponse()
    return r.status, json.loads(r.read())


def form(**changes):
    base = {"key": str(uuid.uuid4()), "type": "bug", "rating": 4, "name": " Ana ", "email": " Ana@Example.COM ",
            "comment": "The crown is too dense.", "liked": "", "disliked": "", "locale": "pt-BR"}
    base.update(changes)
    return base


def test_body_has_only_the_api_keys():
    body = feedback.build_body(form(liked="the impostor", disliked=""))
    assert set(body) <= ALLOWED_KEYS
    assert body["origin"] == "askrgarden"
    assert body["email"] == "ana@example.com" and body["name"] == "Ana"
    assert body["liked"] == "the impostor" and body["disliked"] is None
    assert set(body["client"]) == {"platform", "appVersion", "locale"}
    assert body["client"]["appVersion"] == __version__ and body["client"]["locale"] == "pt-BR"


@pytest.mark.parametrize("changes, code", [
    ({"type": "praise"}, "type"),
    ({"rating": 0}, "rating"),
    ({"rating": 6}, "rating"),
    ({"rating": "5"}, "rating"),
    ({"rating": True}, "rating"),
    ({"email": "nope"}, "email"),
    ({"email": None}, "email"),
    ({"name": "x" * 121}, "tooLong"),
    ({"comment": "x" * 2001}, "tooLong"),
    ({"liked": "x" * 1001}, "tooLong"),
    ({"comment": "  ", "liked": "", "disliked": ""}, "comment"),
])
def test_local_validation(changes, code):
    with pytest.raises(feedback.FeedbackError) as info:
        feedback.build_body(form(**changes))
    assert info.value.code == code


def test_comment_may_be_replaced_by_liked():
    assert feedback.build_body(form(comment="", liked="the species library"))["comment"] is None


def test_send_headers_and_body():
    with fake_api() as (url, seen):
        sent = form()
        assert feedback.send(sent, url) == {"status": 201, "id": "abc123"}
    request = seen[0]
    assert request["headers"]["Idempotency-Key"] == sent["key"]
    assert request["headers"]["Content-Type"] == "application/json"
    assert request["headers"]["User-Agent"].startswith("AskrGarden/")
    assert set(request["body"]) <= ALLOWED_KEYS and "key" not in request["body"]


def test_send_rejects_a_bad_key_without_a_request():
    with fake_api() as (url, seen):
        with pytest.raises(feedback.FeedbackError) as info:
            feedback.send(form(key="not-a-uuid"), url)
    assert info.value.code == "key" and not seen


@pytest.mark.parametrize("status, headers, code, local_status", [
    (429, {"Retry-After": "42"}, "rateLimited", 429),
    (400, {}, "rejected", 400),
    (413, {}, "rejected", 400),
    (500, {}, "server", 502),
    (503, {}, "server", 502),
])
def test_send_maps_api_errors(status, headers, code, local_status):
    with fake_api(status, {"message": "nope"}, headers) as (url, _):
        with pytest.raises(feedback.FeedbackError) as info:
            feedback.send(form(), url)
    assert (info.value.code, info.value.status) == (code, local_status)
    assert info.value.retry_after == headers.get("Retry-After")


def test_send_offline():
    with pytest.raises(feedback.FeedbackError) as info:
        feedback.send(form(), "http://127.0.0.1:9/feedbacks")
    assert info.value.code == "offline"


def test_route_relays_and_reports(monkeypatch, tmp_path):
    with fake_api(200) as (url, seen):
        monkeypatch.setenv(feedback.ENV_URL, url)
        with editor(tmp_path) as (port, _):
            status, data = post(port, "/api/feedback", form())
            assert status == 201 and data["status"] == 200  # 200 from the API = already sent: still a success
            status, data = post(port, "/api/feedback", form(rating=9))
            assert status == 400 and data["error"] == "rating"
            status, data = post(port, "/api/feedback", ["not", "an", "object"])
            assert status == 400
    assert len(seen) == 1


def test_route_passes_retry_after(monkeypatch, tmp_path):
    with fake_api(429, {"message": "slow down"}, {"Retry-After": "300"}) as (url, _):
        monkeypatch.setenv(feedback.ENV_URL, url)
        with editor(tmp_path) as (port, _):
            status, data = post(port, "/api/feedback", form())
    assert status == 429 and data["error"] == "rateLimited" and data["retry_after"] == "300"


# ---- presence (the desktop program stops when its window is gone) ------------------------------------------------


def test_presence_rules():
    presence = server.Presence()
    t0 = presence.started
    assert not presence.gone(t0 + 100)
    assert presence.gone(t0 + 181)  # no page ever connected
    presence.beat()
    beat = presence.last_beat
    assert not presence.gone(beat + 149)
    assert presence.gone(beat + 151)  # no heartbeat any more
    presence.bye()
    assert not presence.gone(presence.bye_at + 5)  # a reload sends a heartbeat at once
    assert presence.gone(presence.bye_at + 11)
    presence.beat()
    assert not presence.gone(presence.last_beat + 11)  # the heartbeat after the goodbye cancels it


def test_heartbeat_routes_and_running_instance(tmp_path):
    with editor(tmp_path) as (port, srv):
        assert post(port, "/api/heartbeat") == (200, {"ok": True})
        assert srv.state.presence.last_beat is not None
        assert post(port, "/api/bye") == (200, {"ok": True})
        assert srv.state.presence.bye_at is not None
        assert server.running_instance(port) == f"http://127.0.0.1:{port}/"
    assert server.running_instance(port) is None  # stopped: nothing answers


def test_watch_presence_stops_the_server(tmp_path):
    with editor(tmp_path) as (port, srv):
        srv.state.presence.bye()
        thread = server.watch_presence(srv, period_s=0.05, bye_grace_s=0.1)
        thread.join(5)
        assert not thread.is_alive()


# ---- the two programs ---------------------------------------------------------------------------------------------


def test_cli_program_name_and_version(capsys):
    with pytest.raises(SystemExit):
        desktop.cli_main(["--version"])
    assert capsys.readouterr().out.strip() == f"AskrGarden {__version__}"
    with pytest.raises(SystemExit):
        desktop.cli_main(["--help"])
    assert capsys.readouterr().out.startswith(f"usage: {desktop.CLI_NAME}")


def test_gui_opens_a_window_on_a_running_editor(monkeypatch):
    opened = []
    monkeypatch.setattr(server, "running_instance", lambda port: f"http://127.0.0.1:{port}/")
    monkeypatch.setattr(server, "open_editor", lambda url, app=False: opened.append((url, app)))
    monkeypatch.setattr(server, "serve", lambda **kw: pytest.fail("a second server was started"))
    assert desktop.gui_main(["--port", "8771"]) == 0
    assert opened == [("http://127.0.0.1:8771/", True)]


def test_gui_serves_the_app_folder_and_exits_with_the_window(monkeypatch):
    got = []
    monkeypatch.setattr(server, "running_instance", lambda port: None)

    def fake_serve(**kw):
        got.append(kw)
        if kw["port"] != 0:
            raise OSError("port taken")

    monkeypatch.setattr(server, "serve", fake_serve)
    assert desktop.gui_main(["--library", "D:/Trees"]) == 0
    assert [kw["port"] for kw in got] == [desktop.DEFAULT_PORT, 0]  # the port is taken: any free port will do
    assert all(kw["exit_when_closed"] and kw["app"] and kw["library"] == "D:/Trees" for kw in got)
    assert (desktop.app_root() / "samples").is_dir() and got[0]["root"] == str(desktop.app_root())


def test_serve_flag_reaches_the_server(monkeypatch):
    got = {}
    monkeypatch.setattr(server, "serve", lambda *a, **kw: got.update(args=a, kw=kw))
    assert cli.main(["serve", "--exit-when-closed", "--port", "0"]) == 0
    assert got["kw"]["exit_when_closed"] is True
    assert got["args"][2] == str(desktop.app_root())  # no --root: the folder AskrGarden runs from
