#!/usr/bin/env python3
"""
set_ip.py - Apply a static IPv4 configuration to a network interface via Netplan.

Runs on: infra-server (Ubuntu Server 22.04, systemd-networkd + Netplan).

Example:
    sudo python3 set_ip.py --iface ens34 --ip 192.168.56.10/24 --gw 192.168.56.1

What it does:
    1. Validates the requested IP / gateway.
    2. Writes a dedicated Netplan YAML file for that interface.
    3. Applies it with `netplan apply`.
    4. Logs the outcome (timestamped) to /var/log/ip-config.log.

Safety:
    Use --dry-run to preview the generated config and log line without writing
    to /etc/netplan or applying anything.
"""

import argparse
import ipaddress
import logging
import os
import shutil
import subprocess
import sys
from datetime import datetime

LOG_FILE = "/var/log/ip-config.log"
NETPLAN_DIR = "/etc/netplan"


def setup_logging():
    # Log to the file (persistent record) and stdout (live feedback) at once.
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[logging.FileHandler(LOG_FILE), logging.StreamHandler(sys.stdout)],
    )


def parse_args():
    p = argparse.ArgumentParser(description="Apply a static IP via Netplan.")
    p.add_argument("--iface", required=True, help="Interface name, e.g. ens34")
    p.add_argument("--ip", required=True,
                   help="IPv4 address with prefix, e.g. 192.168.56.10/24")
    p.add_argument("--gw", required=True, help="Default gateway, e.g. 192.168.56.1")
    p.add_argument("--dry-run", action="store_true",
                   help="Preview config + log line; do not write or apply.")
    return p.parse_args()


def validate(ip_cidr, gw):
    # IP must carry a prefix; both values must parse as valid addresses.
    if "/" not in ip_cidr:
        raise ValueError("IP must include a prefix, e.g. 192.168.56.10/24")
    ipaddress.ip_interface(ip_cidr)   # raises ValueError if malformed
    ipaddress.ip_address(gw)          # raises ValueError if malformed


def build_config(iface, ip_cidr, gw):
    # Modern Netplan 'routes:' syntax (gateway4 is deprecated on 22.04).
    return f"""network:
  version: 2
  renderer: networkd
  ethernets:
    {iface}:
      dhcp4: false
      addresses:
        - {ip_cidr}
      routes:
        - to: default
          via: {gw}
"""


def main():
    args = parse_args()

    if os.geteuid() != 0:
        sys.exit("This script must be run as root (use sudo).")

    setup_logging()

    try:
        validate(args.ip, args.gw)
    except ValueError as e:
        logging.error("Validation failed: %s", e)
        sys.exit(1)

    config = build_config(args.iface, args.ip, args.gw)
    target = os.path.join(NETPLAN_DIR, f"99-set-ip-{args.iface}.yaml")

    if args.dry_run:
        logging.info("DRY RUN - would write %s with:\n%s", target, config)
        return

    # Back up an existing file of the same name so the run is reversible.
    if os.path.exists(target):
        backup = f"{target}.bak-{datetime.now():%Y%m%d-%H%M%S}"
        shutil.copy2(target, backup)
        logging.info("Backed up existing %s -> %s", target, backup)

    # Netplan warns on world-readable files, so write with strict perms.
    with open(target, "w") as f:
        f.write(config)
    os.chmod(target, 0o600)
    logging.info("Wrote Netplan config to %s", target)

    try:
        subprocess.run(["netplan", "apply"], check=True,
                       capture_output=True, text=True)
        logging.info("netplan apply OK: %s -> %s via %s",
                     args.iface, args.ip, args.gw)
    except subprocess.CalledProcessError as e:
        logging.error("netplan apply failed: %s", e.stderr.strip())
        sys.exit(1)


if __name__ == "__main__":
    main()
