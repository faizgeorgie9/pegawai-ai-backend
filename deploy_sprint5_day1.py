import os
import tarfile
import paramiko
import time

VPS_HOST = "139.190.107.151"
VPS_USER = "ubuntu"
VPS_PASS = os.environ.get("VPS_PASS", "")

def main():
    print("=== DEPLOYING SPRINT 5 DAY 1 TO VPS ===")
    
    # 1. Archive BFF updates
    print("1. Creating tarball of updated BFF files...")
    tar_path = "bff_update.tar.gz"
    with tarfile.open(tar_path, "w:gz") as tar:
        tar.add("bff/bff/auth.py", arcname="bff/auth.py")
        tar.add("bff/bff/main.py", arcname="bff/main.py")
        tar.add("bff/migrations/020_auth_users.sql", arcname="migrations/020_auth_users.sql")
        tar.add("bff/tests/test_auth.py", arcname="tests/test_auth.py")

    # 2. Archive frontend dist
    print("2. Creating tarball of frontend dist...")
    dist_tar = "dist.tar.gz"
    with tarfile.open(dist_tar, "w:gz") as tar:
        for root, dirs, files in os.walk("frontend/dist"):
            for f in files:
                full_p = os.path.join(root, f)
                rel_p = os.path.relpath(full_p, "frontend/dist")
                tar.add(full_p, arcname=rel_p)

    # 3. Upload to VPS via SFTP
    print("3. Uploading archives to VPS /tmp...")
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(VPS_HOST, port=22, username=VPS_USER, key_filename=os.environ.get("SSH_KEY_PATH", os.path.expanduser("~/.ssh/pegawai-ai.pem")), timeout=15)
    sftp = ssh.open_sftp()
    sftp.put(tar_path, "/tmp/bff_update.tar.gz")
    sftp.put(dist_tar, "/tmp/dist.tar.gz")
    sftp.close()

    # 4. Extract BFF updates on VPS
    print("4. Extracting BFF updates into /home/ubuntu/pegawai-ai/bff...")
    ssh.exec_command("tar -xzf /tmp/bff_update.tar.gz -C /home/ubuntu/pegawai-ai/bff")

    # 5. Extract Frontend to /var/www/pegawai-ai
    print("5. Deploying Frontend to /var/www/pegawai-ai...")
    deploy_cmds = [
        "sudo rm -rf /var/www/pegawai-ai/assets",
        "sudo tar -xzf /tmp/dist.tar.gz -C /var/www/pegawai-ai",
        "sudo chown -R www-data:www-data /var/www/pegawai-ai"
    ]
    for cmd in deploy_cmds:
        stdin, stdout, stderr = ssh.exec_command(cmd)
        stdout.channel.recv_exit_status()

    # 6. Update Nginx configuration with /demo support and Authorization header forwarding
    print("6. Updating Nginx configuration...")
    # One source of truth for the vhost (gzip/gzip_static, cache headers, font MIME, SSE proxy):
    # vps/nginx-pegawai-ai.conf. Edit it there, never here.
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "vps", "nginx-pegawai-ai.conf"), encoding="utf-8") as f:
        nginx_conf = f.read()

    sftp = ssh.open_sftp()
    with sftp.open('/tmp/nginx_default_s5', 'w') as f:
        f.write(nginx_conf)
    sftp.close()

    # sites-enabled/default on this server is a regular file, not a symlink: write both so the active one changes.
    ssh.exec_command("sudo cp /tmp/nginx_default_s5 /etc/nginx/sites-available/default && sudo cp /tmp/nginx_default_s5 /etc/nginx/sites-enabled/default && sudo nginx -t")
    ssh.exec_command("sudo systemctl reload nginx")

    # 7. Restart BFF daemon on VPS
    print("7. Restarting pegawai-ai-bff service on VPS...")
    ssh.exec_command("sudo systemctl restart pegawai-ai-bff")
    time.sleep(5)

    # 8. Check service status
    stdin, stdout, stderr = ssh.exec_command("systemctl is-active pegawai-ai-bff nginx hermes-gateway")
    statuses = stdout.read().decode('utf-8').splitlines()
    print("Services active:", statuses)

    ssh.close()
    print("✅ Deployment completed successfully!")

if __name__ == "__main__":
    main()
