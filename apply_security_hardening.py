import os

import paramiko

VPS_HOST = "139.190.107.151"
VPS_USER = "ubuntu"
VPS_PASS = os.environ.get("VPS_PASS", "")

def main():
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(VPS_HOST, port=22, username=VPS_USER, key_filename=os.environ.get("SSH_KEY_PATH", os.path.expanduser("~/.ssh/pegawai-ai.pem")), timeout=10)

    print("1. Configuring UFW Firewall...")
    ufw_cmds = [
        "sudo ufw default deny incoming",
        "sudo ufw default allow outgoing",
        "sudo ufw allow 22/tcp comment 'SSH Access'",
        "sudo ufw allow 80/tcp comment 'HTTP Redirect'",
        "sudo ufw allow 443/tcp comment 'HTTPS Production'",
        "echo y | sudo ufw enable",
        "sudo ufw status verbose"
    ]
    for cmd in ufw_cmds:
        stdin, stdout, stderr = ssh.exec_command(cmd)
        out = stdout.read().decode('utf-8')
        print(f"[{cmd}] -> {out.strip()}")

    print("\n2. Updating Nginx with Security Headers & Rate Limiting...")
    # First inspect nginx.conf to see if limit_req_zone is already there
    stdin, stdout, stderr = ssh.exec_command("cat /etc/nginx/nginx.conf")
    nginx_conf = stdout.read().decode('utf-8')

    if "limit_req_zone" not in nginx_conf:
        # Add rate limit zone inside http block
        replacement = 'http {\n\tlimit_req_zone $binary_remote_addr zone=api_limit:10m rate=30r/s;\n'
        nginx_conf_updated = nginx_conf.replace('http {\n', replacement, 1)
        
        # Write to tmp and sudo cp
        sftp = ssh.open_sftp()
        with sftp.open('/tmp/nginx.conf', 'w') as f:
            f.write(nginx_conf_updated)
        sftp.close()
        
        stdin, stdout, stderr = ssh.exec_command("sudo cp /tmp/nginx.conf /etc/nginx/nginx.conf")
        print("Updated /etc/nginx/nginx.conf with api_limit zone.")

    # Nginx vhost has one source of truth: vps/nginx-pegawai-ai.conf (also used by deploy_sprint5_day1.py).
    # It carries gzip/gzip_static, the year-long immutable cache for hashed /assets/, no-cache HTML, the
    # font/woff2 MIME type and the unbuffered /bff + /api proxies.
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "vps", "nginx-pegawai-ai.conf"), encoding="utf-8") as f:
        nginx_site = f.read()
    sftp = ssh.open_sftp()
    with sftp.open('/tmp/nginx_default', 'w') as f:
        f.write(nginx_site)
    sftp.close()

    # sites-enabled/default on this server is a regular file, not a symlink: write both so the active one changes.
    stdin, stdout, stderr = ssh.exec_command("sudo cp /tmp/nginx_default /etc/nginx/sites-available/default && sudo cp /tmp/nginx_default /etc/nginx/sites-enabled/default && sudo nginx -t")
    t_out = stdout.read().decode('utf-8')
    t_err = stderr.read().decode('utf-8')
    print("Nginx syntax test:", t_out, t_err)

    if "syntax is ok" in t_err or "syntax is ok" in t_out:
        stdin, stdout, stderr = ssh.exec_command("sudo systemctl reload nginx")
        print("Nginx reloaded successfully!")
    else:
        print("ERROR in Nginx config, not reloading!")

    ssh.close()
    print("\n✅ Security hardening applied!")

if __name__ == "__main__":
    main()
