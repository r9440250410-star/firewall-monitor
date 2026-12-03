import os
import sys
import time
import signal
import shutil
import urllib.request
import webbrowser
import subprocess

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.join(ROOT_DIR, "backend")
FRONTEND_DIR = os.path.join(ROOT_DIR, "frontend")
LOGS_DIR = os.path.join(ROOT_DIR, "logs")

backend_proc = None
frontend_proc = None
backend_log = None
frontend_log = None
shutting_down = False

def find_npm():
    # Common Windows installations
    candidates = [
        r"C:\Program Files\nodejs\npm.cmd",
        r"C:\Program Files (x86)\nodejs\npm.cmd",
        os.path.expandvars(r"%APPDATA%\npm\npm.cmd")
    ]
    for c in candidates:
        if os.path.exists(c):
            return c
    
    which_npm = shutil.which("npm.cmd") or shutil.which("npm")
    if which_npm:
        return which_npm
    return None

def kill_process_tree(pid: int):
    if not pid:
        return
    try:
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(pid)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False
            )
        else:
            os.kill(pid, signal.SIGTERM)
    except Exception:
        pass

def p(msg="", **kwargs):
    print(msg, flush=True, **kwargs)

def cleanup():
    global shutting_down, backend_proc, frontend_proc, backend_log, frontend_log
    if shutting_down:
        return
    shutting_down = True
    
    p("\n[INFO] Stopping Firewall Monitor services...")
    
    if backend_proc and backend_proc.poll() is None:
        kill_process_tree(backend_proc.pid)
        p(f"  [OK] Backend stopped (PID {backend_proc.pid})")
    
    if frontend_proc and frontend_proc.poll() is None:
        kill_process_tree(frontend_proc.pid)
        p(f"  [OK] Frontend stopped (PID {frontend_proc.pid})")

    # Close log files
    try:
        if backend_log and not backend_log.closed:
            backend_log.close()
    except Exception:
        pass
    try:
        if frontend_log and not frontend_log.closed:
            frontend_log.close()
    except Exception:
        pass

    p("[OK] All services cleanly stopped. Exiting.")

def sig_handler(signum, frame):
    cleanup()
    sys.exit(0)

def wait_for_url(url: str, timeout: int = 30) -> bool:
    start = time.time()
    while time.time() - start < timeout:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "HealthCheck"})
            with urllib.request.urlopen(req, timeout=1.5) as resp:
                if resp.status in (200, 304):
                    return True
        except Exception:
            pass
        time.sleep(0.5)
    return False

def main():
    global backend_proc, frontend_proc, backend_log, frontend_log

    signal.signal(signal.SIGINT, sig_handler)
    signal.signal(signal.SIGTERM, sig_handler)

    os.makedirs(LOGS_DIR, exist_ok=True)
    backend_log_path = os.path.join(LOGS_DIR, "backend.log")
    frontend_log_path = os.path.join(LOGS_DIR, "frontend.log")

    npm_cmd = find_npm()
    if not npm_cmd:
        p("[ERROR] Node.js / npm was not found. Please install Node.js.")
        sys.exit(1)

    p("======================================================================")
    p("                  FORTIGATE FLEET FIREWALL MONITOR")
    p("              Real-Time NOC, Threat Intelligence & Backup")
    p("======================================================================")
    p()
    p("[1/3] Starting Backend API Server (port 8000)...")

    backend_log = open(backend_log_path, "a", encoding="utf-8")
    backend_flags = 0x08000000 if os.name == "nt" else 0  # CREATE_NO_WINDOW
    backend_proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "8000", "--reload"],
        cwd=BACKEND_DIR,
        stdout=backend_log,
        stderr=subprocess.STDOUT,
        creationflags=backend_flags
    )

    p("[2/3] Starting Frontend Dashboard (port 5173)...")
    frontend_log = open(frontend_log_path, "a", encoding="utf-8")
    frontend_flags = 0x08000000 if os.name == "nt" else 0  # CREATE_NO_WINDOW
    frontend_proc = subprocess.Popen(
        [npm_cmd, "run", "dev", "--", "--host", "127.0.0.1", "--port", "5173"],
        cwd=FRONTEND_DIR,
        stdout=frontend_log,
        stderr=subprocess.STDOUT,
        creationflags=frontend_flags
    )

    p("[3/3] Initializing services...")
    backend_ready = wait_for_url("http://127.0.0.1:8000/api/firewalls", timeout=25)
    frontend_ready = wait_for_url("http://127.0.0.1:5173", timeout=25)

    p()
    p("======================================================================")
    p("  FIREWALL MONITOR IS ACTIVE")
    p("======================================================================")
    p(f"  * Web Dashboard:       http://127.0.0.1:5173       {'[READY]' if frontend_ready else '[STARTING]'}")
    p(f"  * Backend REST API:    http://127.0.0.1:8000       {'[READY]' if backend_ready else '[STARTING]'}")
    p("  * Threat Block Feeds:  http://127.0.0.1:8000/feeds/blocked-ips.txt")
    p("  * Syslog Listener:     UDP Port 514 & 1514")
    p("  * Service Logs:        logs/backend.log, logs/frontend.log")
    p("======================================================================")
    p("  Status: All services running in background.")
    p("  To stop all services and exit, press Ctrl+C in this window.")
    p("======================================================================")
    p()

    # Open browser once ready
    try:
        webbrowser.open("http://127.0.0.1:5173")
    except Exception:
        pass

    try:
        while True:
            # Check if processes crashed
            if backend_proc.poll() is not None:
                p(f"[WARNING] Backend process exited unexpectedly (code {backend_proc.returncode}). Check logs/backend.log")
                break
            if frontend_proc.poll() is not None:
                p(f"[WARNING] Frontend process exited unexpectedly (code {frontend_proc.returncode}). Check logs/frontend.log")
                break
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        cleanup()

if __name__ == "__main__":
    main()
