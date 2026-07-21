# DevSecOps Lab: Virtualization, Containerization, and Python Automation

## Project Overview
This repository contains the deliverables for the Week 2 Network Automation & Infrastructure Lab. The objective of this project is to build a small isolated network using two virtual machines, deploying containerized services (Nginx and Syslog-NG), and using Python scripting to automate network configuration and health monitoring.

## Network Topology
* **infra-server (Ubuntu Server 22.04)**
  * Host-only IP: `192.168.56.10/24`
  * Container: Nginx (pinned to `172.20.0.10`, exposed on host port `8080`)
* **admin-tools (Kali Linux / Ubuntu Desktop)**
  * Host-only IP: `192.168.56.20/24`
  * Container: Syslog-NG (pinned to `172.21.0.20`, listening on UDP `514`)

## Repository Structure
```text
Week2_Submission/
├── Week2_Lab_Report.pdf      # Detailed lab report with findings
├── Diagrams/                 # Network topology diagrams
├── Screenshots/              # Proof of execution and web interfaces
├── Python_Scripts/           # Automation scripts (set_ip.py, monitor.py)
├── Docker_Configs/           # Docker Compose files for Nginx and Syslog-NG
├── Output_Logs/              # healthcheck.log and ip-config.log
└── README.md                 # Project documentation
```

## Prerequisites
* **Hypervisor:** VirtualBox or VMware
* **OS:** Ubuntu Server 22.04 (infra-server) and Kali Linux (admin-tools)
* **Tools:** Docker, Docker Compose, Python 3.x, `tcpdump` / Wireshark

## Setup Instructions

### 1. Virtual Machine Networking
Both VMs are configured with two network adapters:
* **Adapter 1:** NAT (for internet access)
* **Adapter 2:** Host-Only (for private communication on `192.168.56.0/24`)

### 2. Running the Containers
Navigate to the `Docker_Configs/` directory on the respective VMs.

**On `infra-server`:**
```bash
docker compose -f infra-server-compose.yml up -d
```

**On `admin-tools`:**
```bash
docker compose -f admin-tools-compose.yml up -d
```

### 3. Python Automation Scripts
Navigate to the `Python_Scripts/` directory.

**Applying Static IP (`set_ip.py`)**
This script writes a Netplan configuration to assign a static IP. Run on `infra-server`:
```bash
sudo python3 set_ip.py --iface ens34 --ip 192.168.56.10/24 --gw 192.168.56.1
```

**Running the Health Monitor (`monitor.py`)**
This script checks Nginx HTTP status, pings the server, and verifies Syslog delivery. Run on `admin-tools`:
```bash
export SMTP_USER="your-email@gmail.com"
export SMTP_PASS="your-app-password"
python3 monitor.py
```
Logs will be appended to `Output_Logs/healthcheck.log`.

## Packet Analysis
Packet captures (PCAPs) analyzing plain-text HTTP, ICMP TTL, and Syslog UDP 514 traffic are documented in the main PDF report. They highlight the necessity of TLS/HTTPS in untrusted networks.
