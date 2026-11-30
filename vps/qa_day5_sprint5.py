"""Sprint 5 Day 5: Comprehensive QA & Security Isolation Verification Script.
Executes end-to-end tests across VPS Demo, JWT Auth, KB, FastMCP, Master Templates,
Telegram Webhook, 5-Layer Memory Blueprint, and 5 Negative Threat Scenarios.

Reads credentials from environment variables (never hardcoded in the repository):
- QA_EMAIL / QA_PASSWORD: Login credentials for JWT authentication
- SSH_KEY_PATH: Path to SSH private key (defaults to ~/.ssh/pegawai-ai.pem)
"""
import getpass
import json
import os
import ssl
import urllib.error
import urllib.request
from pathlib import Path

import paramiko

VPS_IP = os.environ.get("VPS_IP", "139.190.107.151")
KEY_FILE = os.environ.get("SSH_KEY_PATH") or str(Path.home() / ".ssh" / "pegawai-ai.pem")
BASE_URL = os.environ.get("PUBLIC_BASE_URL", "https://139.190.107.151.sslip.io").rstrip("/")

results = {
    "vps_hardening": {},
    "vps_resources": {},
    "remote_pytest": {},
    "live_demo_http": {},
    "live_auth_flow": {},
    "live_telegram_webhook": {},
    "live_memory_blueprint": {},
    "threat_scenarios_validation": {},
}


def make_https_request(url: str, method: str = "GET", headers: dict | None = None, data: dict | None = None):
    ctx = ssl.create_default_context()
    encoded_data = json.dumps(data).encode("utf-8") if data is not None else None
    req = urllib.request.Request(url, data=encoded_data, headers=headers or {}, method=method)

    try:
        with urllib.request.urlopen(req, context=ctx, timeout=15) as resp:
            code = resp.getcode()
            body = resp.read().decode("utf-8")
            try:
                return code, json.loads(body)
            except json.JSONDecodeError:
                return code, body
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8")
        try:
            return e.code, json.loads(body)
        except json.JSONDecodeError:
            return e.code, body
    except Exception as ex:
        return 0, str(ex)


def main():
    print("=================================================================")
    print("   SPRINT 5 DAY 5: FINAL QA & ARCHITECTURE AUDIT SUITE (JWT)     ")
    print("=================================================================\n")

    qa_email = os.environ.get("QA_EMAIL") or input("QA login email: ").strip()
    qa_password = os.environ.get("QA_PASSWORD") or getpass.getpass("QA login password: ")

    if Path(KEY_FILE).exists():
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        print(f"[*] Connecting to VPS via SSH ({VPS_IP})...")
        ssh.connect(VPS_IP, username="ubuntu", key_filename=KEY_FILE)

        print("\n--- 1. AUDITING VPS HARDENING & PORTS ---")
        _, out_ufw, _ = ssh.exec_command("sudo ufw status verbose")
        ufw_text = out_ufw.read().decode().strip()
        print("[UFW Status]:\n" + ufw_text)
        results["vps_hardening"]["ufw"] = ufw_text

        _, out_ports, _ = ssh.exec_command("sudo ss -tulpn | grep LISTEN")
        ports_text = out_ports.read().decode().strip()
        print("\n[Listening Sockets]:\n" + ports_text)
        results["vps_hardening"]["ports"] = ports_text

        print("\n--- 2. AUDITING VPS RESOURCES ---")
        _, out_uptime, _ = ssh.exec_command("uptime")
        results["vps_resources"]["uptime"] = out_uptime.read().decode().strip()

        _, out_cpu, _ = ssh.exec_command('lscpu | grep "Model name\\|CPU(s):"')
        results["vps_resources"]["cpu"] = out_cpu.read().decode().strip()

        _, out_ram, _ = ssh.exec_command("free -h")
        results["vps_resources"]["ram"] = out_ram.read().decode().strip()

        _, out_disk, _ = ssh.exec_command("df -h /")
        results["vps_resources"]["disk"] = out_disk.read().decode().strip()

        print("\n--- 3. RUNNING REMOTE PYTEST SUITE ON VPS ---")
        pytest_cmd = "cd /home/ubuntu/pegawai-ai/bff && uv run --frozen pytest tests/test_day5_sprint5.py tests/test_day4_sprint5.py -v"
        _, stdout, _ = ssh.exec_command(pytest_cmd)
        exit_code = stdout.channel.recv_exit_status()
        pytest_out = stdout.read().decode()
        print(pytest_out)
        results["remote_pytest"] = {"exit_code": exit_code, "output": pytest_out}
        ssh.close()
    else:
        print(f"[!] SSH key not found at {KEY_FILE}; skipping SSH host checks.")

    print("\n--- 4. LIVE HTTPS DEMO & FRONTEND VERIFICATION ---")
    demo_url = f"{BASE_URL}/demo"
    code_demo, body_demo = make_https_request(demo_url)
    has_html = isinstance(body_demo, str) and ("<!doctype html>" in body_demo.lower() or "<html" in body_demo.lower())
    has_root = isinstance(body_demo, str) and 'id="root"' in body_demo
    print(f"GET {demo_url} -> HTTP {code_demo} (HTML={has_html}, root={has_root})")
    results["live_demo_http"] = {"url": demo_url, "status_code": code_demo, "html_valid": has_html, "react_root_present": has_root}

    print("\n--- 5. LIVE JWT AUTH FLOW VERIFICATION ---")
    login_url = f"{BASE_URL}/bff/api/auth/login"
    code_bad, res_bad = make_https_request(
        login_url, method="POST", headers={"Content-Type": "application/json"},
        data={"email": qa_email, "password": "InvalidWrongPassword!"}
    )
    print(f"POST {login_url} (Wrong Password) -> HTTP {code_bad}")

    code_login, res_login = make_https_request(
        login_url, method="POST", headers={"Content-Type": "application/json"},
        data={"email": qa_email, "password": qa_password}
    )
    jwt_token = res_login.get("token") if isinstance(res_login, dict) else None
    if code_login != 200 or not jwt_token:
        raise SystemExit(f"Login gagal (HTTP {code_login}): {res_login}")
    print(f"POST {login_url} (Valid Login) -> HTTP 200")

    auth_headers = {"Authorization": f"Bearer {jwt_token}"}
    me_url = f"{BASE_URL}/bff/api/auth/me"
    code_me_unauth, _ = make_https_request(me_url)
    code_me_auth, res_me_auth = make_https_request(me_url, headers=auth_headers)
    print(f"GET {me_url} -> unauth HTTP {code_me_unauth}, with JWT HTTP {code_me_auth}")

    results["live_auth_flow"] = {
        "bad_password_status": code_bad,
        "valid_login_status": code_login,
        "unauth_me_status": code_me_unauth,
        "auth_me_status": code_me_auth,
    }

    print("\n--- 6. LIVE TELEGRAM STATUS (JWT PROTECTED) ---")
    tg_status_url = f"{BASE_URL}/bff/api/telegram/status"
    code_tg, res_tg = make_https_request(tg_status_url, headers=auth_headers)
    print(f"GET {tg_status_url} -> HTTP {code_tg}: {res_tg}")
    results["live_telegram_webhook"] = {"status_code": code_tg, "bff_status": res_tg}

    print("\n--- 7. LIVE MEMORY BLUEPRINT & BENCHMARK (JWT PROTECTED) ---")
    bp_url = f"{BASE_URL}/bff/api/memory/blueprint"
    code_bp, res_bp = make_https_request(bp_url, headers=auth_headers)
    print(f"GET {bp_url} -> HTTP {code_bp}")
    results["live_memory_blueprint"] = {
        "status_code": code_bp,
        "blueprint_version": res_bp.get("blueprint_version") if isinstance(res_bp, dict) else None,
        "layers_count": len(res_bp.get("layers", [])) if isinstance(res_bp, dict) else 0,
    }

    print("\n--- 8. LIVE 5 THREAT SCENARIOS TENANT ISOLATION (JWT PROTECTED) ---")
    threat_url = f"{BASE_URL}/bff/api/memory/tenant/validate-isolation"
    code_threat, res_threat = make_https_request(
        threat_url,
        method="POST",
        headers={**auth_headers, "Content-Type": "application/json"},
        data={"tenant_a": "tenant_alpha_corp", "tenant_b": "tenant_beta_ltd"},
    )
    print(f"POST {threat_url} -> HTTP {code_threat}, verified={res_threat.get('isolation_verified') if isinstance(res_threat, dict) else None}")
    results["threat_scenarios_validation"] = res_threat

    with open("vps/qa_day5_audit_results.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print("\n[OK] Full QA audit results saved cleanly (without secrets) to vps/qa_day5_audit_results.json")


if __name__ == "__main__":
    main()
