# FortiGate Multi-Firewall Fleet Monitor

A lightweight, enterprise multi-firewall monitoring dashboard for **FortiGate Next-Generation Firewalls**. Built with **Python 3.12+ (FastAPI + Async UDP 514 Syslog + WebSockets)** and **Svelte 5 + Vite + Tailwind CSS v4**.

---

## 🌟 Top Executive KPI Summary Boxes

At the top of the dashboard, 4 live status cards summarize your entire firewall estate:
1. **Total Firewalls**: Total registered firewall appliances across all datacenters and branch offices.
2. **Healthy Firewalls**: Count of operational firewalls with CPU < 80%, RAM < 82%, interfaces UP, and HA in-sync.
3. **Down Firewalls**: Count of firewalls that are unreachable, offline, or experiencing link loss.
4. **Critical Firewalls**: Count of firewalls experiencing active incidents (Conserve Mode >= 82%, CPU >= 90%, WAN down, or HA split).

---

## 📋 Multi-Firewall Data Table (Expandable & Collapsed by Default)

Every firewall row shows live operational metrics across 10 core columns:

| Column | Description |
| :--- | :--- |
| **Firewall Name** | Configured name of the firewall appliance |
| **Location** | Physical or logical deployment site (e.g. *Dallas DC, HQ, Branch, Cloud Transit*) |
| **Public IP** | Primary active WAN IP address and subnet |
| **CPU** | Real-time CPU utilization % (color-coded by load) |
| **Memory** | Real-time RAM utilization % (with Conserve Mode alert tracking) |
| **Sessions** | Active firewall sessions vs. session table capacity |
| **Uptime** | Live ticking uptime (`Xd Xh Xm`) |
| **Status** | Overall operational state (`Healthy`, `Down`, `Critical`, `Warning`) |
| **Device status** | HA clustering state (*Standalone*, *HA Active-Passive In-Sync*, *HA Slave*) & FortiOS firmware version |
| **Quarantined Hits** | Total count of quarantined security drops and blocked attacks |

### Expandable Diagnostics
- **Always Collapsed by Default**: Keeps the entire fleet view clean, compact, and scannable.
- **Click to Expand**: Clicking any firewall row unfolds:
  - Full physical & WAN interfaces list (`wan1`, `wan2`, `port1`) with live throughput (Mbps) and link state.
  - High Availability (HA) cluster details and heartbeat synchronization integrity.
  - Active Quarantined IP list with 1-click **Unblock** or **+ Add IP Block**.
  - Administrative actions: **Reboot Firewall**, **Edit Settings**, and **Delete**.

---

## 🚀 Quick Start Guide

```powershell
# 1. Start FastAPI Backend (Port 8000 + UDP 514 Syslog)
cd "d:\firewall monitor\backend"
python -m uvicorn main:app --host 127.0.0.1 --port 8000

# 2. Start Svelte 5 Frontend
cd "d:\firewall monitor\frontend"
npm.cmd run dev -- --host 127.0.0.1 --port 5173
```

Open your browser at: **`http://127.0.0.1:5173/`**
- Click **"+ Add Firewall"** to register your FortiGate management IP and REST API Admin Token.
