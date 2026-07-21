#!/usr/bin/env python3
"""
monitor.py - Health-check the infra-server Nginx host and containerized syslog-ng.

Runs on: admin-tools (Kali).

Each cycle performs three checks:
    1. PING   - ICMP reachability of 192.168.56.10 (Nginx host).
    2. HTTP   - GET http://192.168.56.10:8080 returns 200.
    3. SYSLOG - send a tagged message to the syslog-ng container (UDP 514) and
                confirm it appears in `docker logs logger`.

Each cycle appends one timestamped status line to healthcheck.log, e.g.:
    [2026-07-20 11:00:01] PING web 192.168.56.10 OK | HTTP 200 OK | SYSLOG RECEIVED

Bonus: on any failure, an email alert is sent via SMTP (see EMAIL_* config below).

Usage:
    python3 monitor.py                 # run once
    python3 monitor.py --interval 30   # loop every 30s
"""

import argparse
import smtplib
import subprocess
import sys
import time
import uuid
from datetime import datetime
from email.message import EmailMessage

import requests

# ---- Targets ----
NGINX_HOST = "192.168.56.10"
NGINX_URL = "http://192.168.56.10:8080"
SYSLOG_CONTAINER = "logger"
SYSLOG_TARGET = "127.0.0.1"       # published UDP 514 port on the Kali host
SYSLOG_PORT = 514
LOG_FILE = "healthcheck.log"

# ---- Email alert config (bonus) ----
# Fill these in to enable alerts. For Gmail, SMTP_PASS must be an App Password
# (Google Account -> Security -> 2-Step Verification -> App passwords), NOT your
# normal login password. Left as placeholders, the script skips email cleanly.
EMAIL_ENABLED = True
SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 465                   # SSL
SMTP_USER = "xyz@gmail.com"
SMTP_PASS = "abcd............"
EMAIL_TO = "abc@isb.nu.edu.pk"


def ts():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def check_ping(host):
    # One echo, 2s timeout. returncode 0 means reachable.
    r = subprocess.run(["ping", "-c", "1", "-W", "2", host],
                       capture_output=True, text=True)
    return r.returncode == 0


def check_http(url):
    # Returns (ok, status_code); ok is True only on HTTP 200.
    try:
        r = requests.get(url, timeout=5)
        return r.status_code == 200, r.status_code
    except requests.RequestException:
        return False, None


def check_syslog():
    # Send a uniquely-tagged message over UDP 514, then confirm it lands in the
    # container logs. We use `logger -n .. -P ..` (network mode) because the
    # syslog-ng instance runs inside a container and is reachable only over the
    # published UDP port, not the local /dev/log socket.
    token = f"HEALTHCHECK-{uuid.uuid4().hex[:8]}"
    message = f"{token} Health test {ts()}"

    subprocess.run(
        ["logger", "-n", SYSLOG_TARGET, "-P", str(SYSLOG_PORT), "-d", message],
        capture_output=True, text=True,
    )

    time.sleep(1)  # give syslog-ng a moment to flush to stdout

    logs = subprocess.run(
        ["docker", "logs", "--tail", "50", SYSLOG_CONTAINER],
        capture_output=True, text=True,
    )
    return token in (logs.stdout + logs.stderr)


def send_alert(subject, body):
    if not EMAIL_ENABLED:
        return
    if "your-app-password" in SMTP_PASS or "youraddress" in SMTP_USER:
        print("[email] SMTP not configured - skipping alert.")
        return
    try:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = SMTP_USER
        msg["To"] = EMAIL_TO
        msg.set_content(body)
        with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=10) as s:
            s.login(SMTP_USER, SMTP_PASS)
            s.send_message(msg)
        print("[email] Alert sent.")
    except Exception as e:
        print(f"[email] Failed to send alert: {e}")


def run_cycle():
    ping_ok = check_ping(NGINX_HOST)
    http_ok, code = check_http(NGINX_URL)
    syslog_ok = check_syslog()

    ping_str = f"PING web {NGINX_HOST} {'OK' if ping_ok else 'FAIL'}"
    http_str = f"HTTP {code} OK" if http_ok else f"HTTP {code or 'ERR'} FAIL"
    syslog_str = "SYSLOG RECEIVED" if syslog_ok else "SYSLOG MISSING"

    line = f"[{ts()}] {ping_str} | {http_str} | {syslog_str}"
    print(line)
    with open(LOG_FILE, "a") as f:
        f.write(line + "\n")

    if not (ping_ok and http_ok and syslog_ok):
        send_alert("[monitor.py] Health check FAILED",
                   f"A health check failed on {ts()}:\n\n{line}\n")

    return ping_ok and http_ok and syslog_ok


def main():
    p = argparse.ArgumentParser(description="Health-check Nginx + syslog-ng.")
    p.add_argument("--interval", type=int, default=0,
                   help="Seconds between checks. 0 = run once and exit.")
    args = p.parse_args()

    if args.interval <= 0:
        sys.exit(0 if run_cycle() else 1)

    print(f"Monitoring every {args.interval}s. Ctrl+C to stop.")
    try:
        while True:
            run_cycle()
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
