"""Tests for send-briefing.py — email composition and recipient loading."""
import importlib.util
import sys
import tempfile
from email import message_from_bytes
from pathlib import Path
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parent.parent


def _load():
    spec = importlib.util.spec_from_file_location(
        "send_briefing", ROOT / "send-briefing.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["send_briefing"] = mod
    spec.loader.exec_module(mod)
    return mod


# ── read_recipients ────────────────────────────────────────────────────────────

def test_read_recipients_returns_addresses(tmp_path):
    f = tmp_path / "r.txt"
    f.write_text("a@example.com\nb@example.com\n")
    sb = _load()
    assert sb.read_recipients(f) == ["a@example.com", "b@example.com"]


def test_read_recipients_skips_blank_lines(tmp_path):
    f = tmp_path / "r.txt"
    f.write_text("a@example.com\n\nb@example.com\n")
    sb = _load()
    assert sb.read_recipients(f) == ["a@example.com", "b@example.com"]


def test_read_recipients_skips_comments(tmp_path):
    f = tmp_path / "r.txt"
    f.write_text("# team\na@example.com\n# note\nb@example.com\n")
    sb = _load()
    assert sb.read_recipients(f) == ["a@example.com", "b@example.com"]


def test_read_recipients_raises_if_empty(tmp_path):
    f = tmp_path / "r.txt"
    f.write_text("# just a comment\n\n")
    sb = _load()
    try:
        sb.read_recipients(f)
        assert False, "Expected SystemExit"
    except SystemExit as e:
        assert e.code != 0


def test_read_recipients_raises_if_missing(tmp_path):
    sb = _load()
    try:
        sb.read_recipients(tmp_path / "nonexistent.txt")
        assert False, "Expected SystemExit"
    except SystemExit as e:
        assert e.code != 0


# ── build_message ──────────────────────────────────────────────────────────────

def test_build_message_subject(tmp_path):
    pdf = tmp_path / "briefing.pdf"
    pdf.write_bytes(b"%PDF-1.4 fake")
    sb = _load()
    msg = sb.build_message(
        date="2026-04-16",
        from_addr="bot@gmail.com",
        recipients=["a@example.com"],
        pdf_path=pdf,
    )
    assert msg["Subject"] == "Morning Intelligence Briefing — April 16, 2026"


def test_build_message_from_header(tmp_path):
    pdf = tmp_path / "briefing.pdf"
    pdf.write_bytes(b"%PDF-1.4 fake")
    sb = _load()
    msg = sb.build_message(
        date="2026-04-16",
        from_addr="bot@gmail.com",
        recipients=["a@example.com"],
        pdf_path=pdf,
    )
    assert "ODVI-bot" in msg["From"]
    assert "bot@gmail.com" in msg["From"]


def test_build_message_attachment_filename(tmp_path):
    pdf = tmp_path / "briefing.pdf"
    pdf.write_bytes(b"%PDF-1.4 fake")
    sb = _load()
    msg = sb.build_message(
        date="2026-04-16",
        from_addr="bot@gmail.com",
        recipients=["a@example.com"],
        pdf_path=pdf,
    )
    # Walk MIME parts to find attachment
    attachment = None
    for part in msg.walk():
        if part.get_content_type() == "application/pdf":
            attachment = part
            break
    assert attachment is not None
    assert attachment.get_filename() == "2026-04-16.pdf"


def test_build_message_body_contains_date(tmp_path):
    pdf = tmp_path / "briefing.pdf"
    pdf.write_bytes(b"%PDF-1.4 fake")
    sb = _load()
    msg = sb.build_message(
        date="2026-04-16",
        from_addr="bot@gmail.com",
        recipients=["a@example.com"],
        pdf_path=pdf,
    )
    body = None
    for part in msg.walk():
        if part.get_content_type() == "text/plain":
            body = part.get_payload(decode=True).decode()
            break
    assert "April 16, 2026" in body
    assert "ODVI-bot" in body


# ── send_briefing (mocked SMTP) ────────────────────────────────────────────────

def test_send_briefing_calls_smtp(tmp_path):
    pdf = tmp_path / "briefing.pdf"
    pdf.write_bytes(b"%PDF-1.4 fake")
    recipients_file = tmp_path / "r.txt"
    recipients_file.write_text("a@example.com\n")
    sb = _load()

    mock_smtp_instance = MagicMock()
    mock_smtp_class = MagicMock(return_value=mock_smtp_instance)
    mock_smtp_instance.__enter__ = MagicMock(return_value=mock_smtp_instance)
    mock_smtp_instance.__exit__ = MagicMock(return_value=False)

    with patch("smtplib.SMTP", mock_smtp_class):
        sb.send_briefing(
            date="2026-04-16",
            pdf_path=pdf,
            from_addr="bot@gmail.com",
            app_password="testpassword",
            recipients=["a@example.com"],
        )

    mock_smtp_class.assert_called_once_with("smtp.gmail.com", 587)
    mock_smtp_instance.starttls.assert_called_once()
    mock_smtp_instance.login.assert_called_once_with("bot@gmail.com", "testpassword")
    mock_smtp_instance.send_message.assert_called_once()
