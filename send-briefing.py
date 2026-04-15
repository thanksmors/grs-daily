#!/usr/bin/env python3
"""Send the daily briefing PDF via Gmail SMTP.

Usage:
    python send-briefing.py --date YYYY-MM-DD --pdf PATH/TO/briefing.pdf
"""
import argparse
import smtplib
import sys
from datetime import date as _date
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RECIPIENTS_FILE = ROOT / "recipients.txt"
SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 587


def read_recipients(path: Path) -> list[str]:
    """Read email addresses from a file; skip blanks and # comments."""
    if not path.exists():
        raise FileNotFoundError(f"recipients file not found: {path}")
    addrs = [
        line.strip()
        for line in path.read_text().splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    if not addrs:
        raise ValueError(f"no recipients found in {path}")
    return addrs


def _format_long_date(iso: str) -> str:
    """'2026-04-16' → 'April 16, 2026'"""
    d = _date.fromisoformat(iso)
    return d.strftime("%B %-d, %Y")


def build_message(
    date: str,
    from_addr: str,
    recipients: list[str],
    pdf_path: Path,
) -> MIMEMultipart:
    """Build the MIME multipart email with PDF attachment."""
    long_date = _format_long_date(date)

    msg = MIMEMultipart()
    msg["From"] = f"ODVI-bot <{from_addr}>"
    msg["To"] = ", ".join(recipients)
    msg["Subject"] = f"Morning Intelligence Briefing — {long_date}"

    body = (
        f"Good morning,\n\n"
        f"Attached is your Morning Intelligence Briefing for {long_date}.\n\n"
        f"— ODVI-bot"
    )
    msg.attach(MIMEText(body, "plain"))

    pdf_bytes = pdf_path.read_bytes()
    attachment = MIMEApplication(pdf_bytes, _subtype="pdf")
    attachment.add_header(
        "Content-Disposition", "attachment", filename=f"{date}.pdf"
    )
    msg.attach(attachment)

    return msg


def send_briefing(
    date: str,
    pdf_path: Path,
    from_addr: str,
    app_password: str,
    recipients: list[str],
) -> None:
    """Send the briefing email via Gmail SMTP (STARTTLS)."""
    msg = build_message(date, from_addr, recipients, pdf_path)
    with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=30) as smtp:
        smtp.starttls()
        smtp.login(from_addr, app_password)
        smtp.send_message(msg)
    print(f"[send-briefing] sent to {len(recipients)} recipient(s)")


def main() -> int:
    from dotenv import load_dotenv
    import os

    load_dotenv(ROOT / ".env")

    p = argparse.ArgumentParser(description="Send briefing PDF via Gmail")
    p.add_argument("--date", required=True, help="YYYY-MM-DD")
    p.add_argument("--pdf", required=True, type=Path, help="Path to briefing.pdf")
    p.add_argument(
        "--recipients",
        type=Path,
        default=RECIPIENTS_FILE,
        help="Path to recipients file (default: recipients.txt)",
    )
    args = p.parse_args()

    try:
        _date.fromisoformat(args.date)
    except ValueError:
        print(f"ERROR: --date must be YYYY-MM-DD, got: {args.date!r}", file=sys.stderr)
        return 1

    from_addr = os.environ.get("GMAIL_ADDRESS", "").strip()
    app_password = os.environ.get("GMAIL_APP_PASSWORD", "").strip()

    if not from_addr:
        print("ERROR: GMAIL_ADDRESS not set in .env", file=sys.stderr)
        return 1
    if not app_password:
        print("ERROR: GMAIL_APP_PASSWORD not set in .env", file=sys.stderr)
        return 1
    if not args.pdf.exists():
        print(f"ERROR: PDF not found: {args.pdf}", file=sys.stderr)
        return 1

    try:
        recipients = read_recipients(args.recipients)
    except (FileNotFoundError, ValueError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1

    send_briefing(
        date=args.date,
        pdf_path=args.pdf,
        from_addr=from_addr,
        app_password=app_password,
        recipients=recipients,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
