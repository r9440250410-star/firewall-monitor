import json
import requests
import urllib3
urllib3.disable_warnings()

with open('firewalls.json') as f:
    fws = json.load(f)

for fw in fws:
    host = fw.get("host")
    port = fw.get("port", 443)
    token = fw.get("api_token")
    name = fw.get("name")
    print(f"\n=======================================================")
    print(f"Testing {name} on {host}:{port}")
    print(f"=======================================================")
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
    base_url = f"https://{host}:{port}/api/v2"

    endpoints = [
        "/monitor/system/status",
        "/monitor/system/resource/usage",
        "/monitor/system/interface",
        "/monitor/license/status",
        "/monitor/vpn/ipsec",
        "/monitor/log/device/traffic"
    ]

    for ep in endpoints:
        try:
            r = requests.get(f"{base_url}{ep}", headers=headers, verify=False, timeout=6.0)
            print(f"{ep} -> HTTP {r.status_code}")
            if r.status_code == 200:
                try:
                    data = r.json()
                    res = data.get("results")
                    if isinstance(res, dict):
                        print(f"   dict keys: {list(res.keys())[:10]}")
                        if "cpu" in res:
                            print(f"   cpu: {res.get('cpu')}, memory: {res.get('mem') or res.get('memory')}")
                        if "hostname" in res:
                            print(f"   hostname: {res.get('hostname')}, serial: {res.get('serial')}, version: {res.get('version')}")
                    elif isinstance(res, list):
                        print(f"   list count: {len(res)}")
                except Exception as ex:
                    print(f"   JSON parse error: {ex}")
            else:
                print(f"   Error body: {r.text[:120]}")
        except Exception as e:
            print(f"{ep} -> Conn error: {e}")
