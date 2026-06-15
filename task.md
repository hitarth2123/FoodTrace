# FoodTrace Farm-to-Fork — Next Steps Roadmap
**Status:** Flask API (core backend) ✅ Done | Cloud Infrastructure, DevOps, Dashboards ⏳ Remaining

---

## What You Have Already Built

| Area | Done |
|---|---|
| Flask REST API with JWT auth | ✅ |
| RBAC (4 roles) | ✅ |
| CRUD for Farms, Batches, Shipments | ✅ |
| Analytics endpoint | ✅ |
| Docker Compose (app + PostgreSQL) | ✅ |
| pytest + Hypothesis property tests | ✅ |
| Flask-Migrate schema versioning | ✅ |

---

## Phase 1 — Cloud VM Deployment (Do This First)

**Why first:** The problem statement requires deploying on cloud VMs with Apache/Nginx, SSH, systemctl, SCP, and Git. Your Docker Compose currently only runs locally. This phase makes the app live on a real cloud instance.

### Steps

**1.1 Provision a Cloud VM (AWS EC2 / Azure VM / GCP Compute)**
- Choose Ubuntu 22.04 LTS
- Instance type: `t3.micro` (free tier) or `t3.small` for prod
- Reason: Problem statement explicitly requires cloud VM deployment, not just local Docker

**1.2 Linux Administration Setup**
```bash
# On the VM — do all of these
sudo apt update && sudo apt upgrade -y
sudo useradd -m -s /bin/bash foodtrace
sudo groupadd foodtrace-ops
sudo usermod -aG foodtrace-ops foodtrace
sudo mkdir -p /opt/foodtrace && sudo chown foodtrace:foodtrace-ops /opt/foodtrace
```
- Reason: Problem statement requires user/group config, file permissions, and package management

**1.3 Deploy App via SCP + Git**
```bash
# From your local machine
scp -r ./foodtrace/ ubuntu@<VM_IP>:/opt/foodtrace/

# OR clone from GitHub on the VM
git clone https://github.com/<your-repo>/foodtrace.git /opt/foodtrace
```

**1.4 Configure Nginx as Reverse Proxy**
```nginx
# /etc/nginx/sites-available/foodtrace
server {
    listen 80;
    server_name <your-domain-or-ip>;

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```
```bash
sudo systemctl enable nginx
sudo systemctl start nginx
```
- Reason: Problem statement requires Apache/Nginx web service on cloud VM with systemctl

**1.5 Run Flask App as a systemd Service**
```ini
# /etc/systemd/system/foodtrace.service
[Unit]
Description=FoodTrace Gunicorn App
After=network.target

[Service]
User=foodtrace
WorkingDirectory=/opt/foodtrace
ExecStart=/opt/foodtrace/venv/bin/gunicorn run:app -b 127.0.0.1:5000
Restart=always

[Install]
WantedBy=multi-user.target
```
```bash
sudo systemctl enable foodtrace
sudo systemctl start foodtrace
```

---

## Phase 2 — Cloud Networking & Security Groups

**Why:** Problem statement requires VPC, subnets, firewall rules, and secure admin access.

### Steps

**2.1 VPC Setup**
- Create a custom VPC with CIDR `10.0.0.0/16`
- Public subnet `10.0.1.0/24` — for web server (Nginx)
- Private subnet `10.0.2.0/24` — for database (PostgreSQL)
- Reason: Database must NEVER be publicly accessible

**2.2 Security Group Rules**

| Rule | Port | Source | Reason |
|---|---|---|---|
| SSH | 22 | Your IP only | Secure admin access |
| HTTP | 80 | 0.0.0.0/0 | Public web access |
| HTTPS | 443 | 0.0.0.0/0 | SSL traffic |
| PostgreSQL | 5432 | App server IP only | Private DB access |

**2.3 SSH Hardening**
```bash
# /etc/ssh/sshd_config
PermitRootLogin no
PasswordAuthentication no
AllowUsers foodtrace
```
- Reason: Problem statement requires secure SSH administrative access

---

## Phase 3 — Cloud Database (MySQL/MariaDB or PostgreSQL on RDS)

**Why:** Problem statement specifically calls out MySQL/MariaDB with backup and recovery. Your current setup uses PostgreSQL which is fine — add backup procedures.

### Steps

**3.1 Option A — Use AWS RDS (Recommended)**
- Launch RDS PostgreSQL 15 in private subnet
- Enable automated backups (7-day retention)
- Enable Multi-AZ for high availability
- Update your `DATABASE_URL` in `.env`

**3.2 Option B — Self-Managed on VM**
```bash
sudo apt install postgresql postgresql-contrib -y
sudo -u postgres createdb foodtrace_prod
sudo -u postgres createuser foodtrace_app --pwprompt
```

**3.3 Backup Script (Required by Problem Statement)**
```bash
#!/bin/bash
# /opt/foodtrace/scripts/db_backup.sh
DATE=$(date +%Y%m%d_%H%M%S)
BACKUP_DIR=/opt/foodtrace/backups
mkdir -p $BACKUP_DIR
pg_dump -U foodtrace_app foodtrace_prod | gzip > $BACKUP_DIR/foodtrace_$DATE.sql.gz
# Retain last 7 days only
find $BACKUP_DIR -name "*.sql.gz" -mtime +7 -delete
echo "Backup completed: foodtrace_$DATE.sql.gz"
```

**3.4 Schedule via Cron**
```bash
crontab -e
# Add:
0 2 * * * /opt/foodtrace/scripts/db_backup.sh >> /var/log/foodtrace_backup.log 2>&1
```
- Reason: Problem statement explicitly requires cron job automation

---

## Phase 4 — Docker on Cloud VM (Containerization)

**Why:** Problem statement requires Docker container lifecycle management on cloud, not just local.

### Steps

**4.1 Install Docker on Cloud VM**
```bash
sudo apt install docker.io docker-compose -y
sudo usermod -aG docker foodtrace
sudo systemctl enable docker
```

**4.2 Push Image to Docker Hub**
```bash
docker build -t <your-dockerhub-username>/foodtrace:latest .
docker push <your-dockerhub-username>/foodtrace:latest
```

**4.3 Pull and Run on VM**
```bash
docker pull <your-dockerhub-username>/foodtrace:latest
docker-compose -f docker-compose.prod.yml up -d
```

**4.4 Create docker-compose.prod.yml**
```yaml
version: "3.9"
services:
  db:
    image: postgres:15
    restart: always
    environment:
      POSTGRES_DB: foodtrace_prod
      POSTGRES_USER: foodtrace_app
      POSTGRES_PASSWORD: ${DB_PASSWORD}
    volumes:
      - pgdata:/var/lib/postgresql/data
    networks:
      - internal

  web:
    image: <dockerhub-user>/foodtrace:latest
    restart: always
    env_file: .env
    ports:
      - "5000:5000"
    depends_on:
      - db
    networks:
      - internal
      - external

networks:
  internal:
  external:

volumes:
  pgdata:
```

---

## Phase 5 — Monitoring & Resource Management

**Why:** Problem statement requires CPU, memory, storage, and application log monitoring.

### Steps

**5.1 System Monitoring with htop + iostat**
```bash
sudo apt install htop sysstat -y
# Check CPU/memory
htop
# Check disk I/O
iostat -x 5
```

**5.2 Log Monitoring Setup**
```bash
# Application logs
sudo journalctl -u foodtrace -f

# Nginx access logs
sudo tail -f /var/log/nginx/access.log

# Set up logrotate for app logs
sudo nano /etc/logrotate.d/foodtrace
```

**5.3 Resource Monitoring Script (Cron — Every 5 Minutes)**
```bash
#!/bin/bash
# /opt/foodtrace/scripts/monitor.sh
LOG=/var/log/foodtrace_monitor.log
echo "=== $(date) ===" >> $LOG
echo "CPU: $(top -bn1 | grep 'Cpu(s)' | awk '{print $2}')%" >> $LOG
echo "MEM: $(free -m | awk 'NR==2{printf "%.1f%%", $3*100/$2}')" >> $LOG
echo "DISK: $(df -h / | awk 'NR==2{print $5}')" >> $LOG
```
```bash
# Add to crontab
*/5 * * * * /opt/foodtrace/scripts/monitor.sh
```

**5.4 (Optional but High-Impact) — CloudWatch / Prometheus + Grafana**
- AWS CloudWatch: Enable detailed monitoring on EC2, set alarms for CPU > 80%
- Prometheus + Grafana stack via Docker: Gives you the "monitoring dashboard" the problem statement asks for
- Reason: Problem statement requires monitoring and alerting dashboards

---

## Phase 6 — Operational Dashboards & Frontend (Product Building)

**Why:** Problem statement requires centralized dashboards, executive reporting portals, and workflow management UI — none of which exist yet.

### Steps

**6.1 Build a Web Dashboard (React or plain HTML/JS)**

Your Flask app already has `/analytics/dashboard` — build a frontend that consumes it.

Minimum pages needed:

| Page | Data Source | Role Access |
|---|---|---|
| Login | `/auth/login` | All |
| Overview Dashboard | `/analytics/dashboard` | admin, auditor |
| Farms Management | `/operations/farms` | admin, farm_manager |
| Batches Tracker | `/operations/batches` | admin, farm_manager |
| Shipments Tracker | `/operations/shipments` | admin, logistics |
| Executive Summary | Aggregated analytics | admin |

**6.2 Add Real-Time Metrics to Dashboard**
- Show: Total farms, active batches, shipments in-transit, delivered today
- Temperature alerts: Flag shipments with anomalous temperature logs
- Use Chart.js or Recharts for visualizations

**6.3 Serve Dashboard from Flask**
```python
# In app/__init__.py — add static file serving
@app.route("/")
def index():
    return render_template("index.html")
```
Or serve the React build from Nginx directly.

---

## Phase 7 — Automation Shell Scripts

**Why:** Problem statement explicitly requires shell scripts for deployments, backups, and maintenance.

### Scripts to Create

```
/opt/foodtrace/scripts/
├── deploy.sh          # Pull latest image, restart containers
├── db_backup.sh       # Database backup (already covered in Phase 3)
├── monitor.sh         # Resource monitoring (covered in Phase 5)
├── nginx_setup.sh     # Automate Nginx config + SSL
├── health_check.sh    # Ping /analytics/dashboard, alert if down
└── user_setup.sh      # Create Linux users/groups for new team members
```

**Example deploy.sh**
```bash
#!/bin/bash
set -e
echo "[$(date)] Starting FoodTrace deployment..."
cd /opt/foodtrace
git pull origin main
docker-compose -f docker-compose.prod.yml pull
docker-compose -f docker-compose.prod.yml up -d --force-recreate
echo "[$(date)] Deployment complete."
```

---

## Phase 8 — Pricing Strategy Section

**Why:** Problem statement requires infrastructure pricing estimates with compute, storage, networking, backup costs, and multi-region options.

### Create a Pricing Document / Dashboard Page

| Service | Config | Est. Monthly Cost (USD) |
|---|---|---|
| EC2 t3.small (web) | 1 instance, 2 vCPU, 2 GB RAM | ~$16 |
| RDS db.t3.micro PostgreSQL | Multi-AZ disabled | ~$25 |
| S3 backup storage | 50 GB | ~$1.15 |
| Elastic IP | 1 static IP | ~$3.65 |
| CloudWatch monitoring | Basic metrics | ~$5 |
| Bandwidth (outbound) | 100 GB/month | ~$9 |
| **Single Region Total** | | **~$60/month** |
| Multi-region (2x) | With read replica | **~$110/month** |

Include this as a `/pricing` page in the dashboard or as a PDF report.

---

## Phase 9 — High Availability & Disaster Recovery

**Why:** Problem statement requires HA, multi-region deployment, and DR readiness (RPO/RTO).

### Steps

**9.1 Define RPO/RTO Targets**
- RPO (Recovery Point Objective): 1 hour (hourly DB backups to S3)
- RTO (Recovery Time Objective): 15 minutes (automated re-deploy via deploy.sh)

**9.2 Multi-AZ Database**
- Enable Multi-AZ on RDS for automatic failover

**9.3 Load Balancer (AWS ALB)**
- Place ALB in front of 2 EC2 instances (active-active)
- Health check: `GET /analytics/dashboard` with valid token

**9.4 S3 Cross-Region Replication**
- Replicate DB backups from primary region to secondary region automatically

---

## Summary — Execution Order

| # | Phase | Priority | Time Estimate |
|---|---|---|---|
| 1 | Cloud VM Deployment (Nginx + systemctl) | 🔴 Critical | 1–2 days |
| 2 | Cloud Networking & Security Groups | 🔴 Critical | 1 day |
| 3 | Cloud Database + Backup + Cron | 🔴 Critical | 1 day |
| 4 | Docker on Cloud VM + Docker Hub | 🟠 High | 1 day |
| 5 | Monitoring & Resource Scripts | 🟠 High | 1 day |
| 6 | Operational Dashboard (Frontend) | 🟠 High | 3–4 days |
| 7 | Automation Shell Scripts | 🟡 Medium | 1 day |
| 8 | Pricing Strategy Page/Document | 🟡 Medium | 0.5 days |
| 9 | HA & Disaster Recovery | 🟢 Nice-to-have | 2 days |

---

> **Bottom line:** Your Flask API backend is solid. The entire remaining gap is infrastructure (cloud VM, networking, database on cloud, Docker Hub), operations automation (shell scripts, cron jobs), monitoring dashboards, and a frontend UI. Start with Phase 1 — get the app live on a real cloud VM — then build outward.