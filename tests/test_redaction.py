import pytest

from builderlens.redaction import redact_session, redact_text
from builderlens.schema import Event, Session

SECRETS = [
    "sk-ant-api03-abcdefghijklmnopqrstuv", "sk-proj-abcdefghijklmnopqrstuvwxyz", "ghp_abcdefghijklmnopqrstuvwxyz0123",
    "AKIAIOSFODNN7EXAMPLE", "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.c2lnbmF0dXJl", "-----BEGIN RSA PRIVATE KEY-----\nMIIabc\n-----END RSA PRIVATE KEY-----",
]


@pytest.mark.parametrize("secret", SECRETS)
def test_known_secret_shapes(secret):
    assert secret not in redact_text(f"here is {secret} ok")


@pytest.mark.parametrize("text,leak", [
    ("DATABASE_PASSWORD=hunter2hunter2", "hunter2"), ('"api_key": "abc123def456"', "abc123def456"),
    ("postgres://admin:s3cretpw@db:5432/x", "s3cretpw"), ("Authorization: Bearer abcdefghijklmnop1234", "abcdefghijklmnop1234"),
    ("mail jane.doe@example.com", "jane.doe@"), ("open /Users/janedoe/code/x.py", "janedoe"),
])
def test_contextual_secrets(text, leak):
    assert leak not in redact_text(text)


def test_env_commands_are_withheld_and_original_is_untouched():
    s = Session(agent="codex", session_id="1", repo="/home/jo/app", source_path="x", events=[
        Event(kind="command", text="cat .env.production"), Event(kind="command", text="cat .env.example"),
        Event(kind="file_edit", path="/home/jo/app/src/a.py")])
    out, counts = redact_session(s)
    assert "withheld" in out.events[0].text and out.events[1].text == "cat .env.example"
    assert out.events[2].path == "src/a.py" and out.repo == "~/app" and counts["env_file"] == 1
    assert s.repo == "/home/jo/app"
