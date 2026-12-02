# VPS Inspection — read-only commands

Run these on the Hetzner VPS as the normal login user. They only read state; none changes configuration, restarts services or touches the Museum Puzzles project. Use `sudo` only where shown; review output and **redact hostnames/tokens you do not want to share** before pasting results. Do not run `docker inspect` (it prints environment variables).

```sh
# 1. System
uname -a; cat /etc/os-release; uptime; timedatectl | head -n 6
nproc; free -h; swapon --show; df -hT /; df -i /

# 2. Docker
docker version --format '{{.Server.Version}}'; docker compose version
docker ps --format 'table {{.Names}}\t{{.Image}}\t{{.Ports}}\t{{.Status}}'
docker compose ls
docker network ls; docker volume ls
docker stats --no-stream --format 'table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}'
systemctl is-enabled docker; cat /etc/docker/daemon.json 2>/dev/null

# 3. Who owns ports 80/443 and what listens
sudo ss -ltnp | grep -E ':(80|443|22)\b'
systemctl is-active nginx 2>/dev/null; ls -l /etc/nginx/sites-enabled /etc/nginx/conf.d 2>/dev/null

# 4. Proxy config (read-only dump; redact before sharing)
sudo nginx -T 2>/dev/null | head -n 250

# 5. Certificates
sudo certbot certificates 2>/dev/null
ls /etc/letsencrypt/live 2>/dev/null

# 6. Firewall
sudo ufw status verbose 2>/dev/null

# 7. DNS (replace the names with the real ones)
dig +short A <candidate-hostname>; dig +short AAAA <candidate-hostname>; dig CAA <domain> +short

# 8. Scheduled jobs and updates
crontab -l 2>/dev/null; systemctl list-timers --no-pager | head -n 15
apt list --upgradable 2>/dev/null | head -n 10
```

Report back: OS/Docker versions, free RAM/disk, what holds ports 80/443, certificate method, whether a hostname can point to this server, and which user will deploy.
