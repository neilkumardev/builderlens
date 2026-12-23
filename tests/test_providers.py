"""Runs the real Anthropic SDK against a local fake API to check the request and reply handling."""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from builderlens.analysis import model_analyzer
from builderlens.analysis.providers import ProviderError, make_provider
from builderlens.schema import Event, Session

pytest.importorskip("anthropic")


@pytest.fixture
def fake_api(monkeypatch):
    seen, state = [], {"stop_reason": "end_turn"}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["content-length"])))
            seen.append((self.headers, body))
            text = json.dumps({"observations": [{"signal": "scoped_spec", "refs": [0], "strength": 2, "note": "n"}]})
            reply = json.dumps({"id": "msg_1", "type": "message", "role": "assistant", "model": body["model"],
                                "content": [{"type": "text", "text": text}], "stop_reason": state["stop_reason"],
                                "stop_sequence": None, "usage": {"input_tokens": 10, "output_tokens": 5}}).encode()
            self.send_response(200)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(reply)))
            self.end_headers()
            self.wfile.write(reply)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("ANTHROPIC_BASE_URL", f"http://127.0.0.1:{server.server_port}")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-only")
    yield seen, state
    server.shutdown()


def session():
    return Session(agent="codex", session_id="s", repo="/r", source_path="x", events=[Event(kind="prompt", text="do it")]).finalize()


def test_request_shape_and_parsing(fake_api, tmp_path):
    seen, _ = fake_api
    obs, stats = model_analyzer.analyze([session()], make_provider("anthropic"), tmp_path)
    assert stats["failed"] == 0 and [o.method for o in obs] == ["model:claude-opus-5-6"]
    headers, body = seen[0]
    assert body["model"] == "claude-opus-5-6" and body["fallbacks"] == "default"
    assert body["output_config"]["effort"] == "medium" and body["output_config"]["format"]["type"] == "json_schema"
    assert "server-side-fallback-2026-07-01" in headers["anthropic-beta"]
    assert "temperature" not in body and "thinking" not in body


def test_refusal_is_a_failure_and_is_not_cached(fake_api, tmp_path):
    fake_api[1]["stop_reason"] = "refusal"
    obs, stats = model_analyzer.analyze([session()], make_provider("anthropic"), tmp_path)
    assert obs == [] and stats["failed"] == 1 and not list(tmp_path.glob("*.json"))
    with pytest.raises(ProviderError):
        make_provider("anthropic").complete("s", "u", model_analyzer._Result)
