# AWS EC2 deployment runbook

## 1. Launch the instance (AWS Console → EC2 → Launch instance)

| Setting | Value |
|---|---|
| Name | `airline-satisfaction-prod` |
| AMI | Ubuntu Server 24.04 LTS (HVM), SSD, 64-bit x86 |
| Instance type | `t3.small` (2 vCPU / 2 GiB). `t3.medium` builds faster |
| Key pair | create `airline-key` (RSA, `.pem`) and keep it outside the repo |
| Storage | 20 GiB gp3 |
| Security group | `airline-sg` (rules below) |

## 2. Security Group `airline-sg` – inbound rules (least privilege)

| Type | Protocol | Port | Source | Description |
|---|---|---|---|---|
| SSH | TCP | 22 | My IP (x.x.x.x/32) | admin only |
| HTTP | TCP | 80 | 0.0.0.0/0 | Angular UI |
| HTTPS | TCP | 443 | 0.0.0.0/0 | TLS (reserved) |
| Custom TCP | TCP | 8080 | 0.0.0.0/0 | PHP REST API |

Outbound: default (all). The ML service port 5000 is intentionally **not** exposed.

AWS CLI equivalent:

```bash
SG=$(aws ec2 create-security-group --group-name airline-sg --description "Airline app" --query GroupId --output text)
aws ec2 authorize-security-group-ingress --group-id $SG --protocol tcp --port 22   --cidr $(curl -s https://checkip.amazonaws.com)/32
aws ec2 authorize-security-group-ingress --group-id $SG --protocol tcp --port 80   --cidr 0.0.0.0/0
aws ec2 authorize-security-group-ingress --group-id $SG --protocol tcp --port 443  --cidr 0.0.0.0/0
aws ec2 authorize-security-group-ingress --group-id $SG --protocol tcp --port 8080 --cidr 0.0.0.0/0
```

## 3. Connect and install

```bash
chmod 400 airline-key.pem
ssh -i airline-key.pem ubuntu@<EC2_PUBLIC_IP>
git clone https://github.com/saraamer969/airline-ml-collaboration.git
cd airline-ml-collaboration
bash deploy/ec2-setup.sh          # Docker, Compose plugin, Ansible, .env, docker compose up -d --build
```

## 4. Verify public access (from your own computer)

```bash
curl http://<EC2_PUBLIC_IP>:8080/api/health          # {"status":"ok",...,"ml_service":"ok"}
FRONTEND_URL=http://<EC2_PUBLIC_IP> BACKEND_URL=http://<EC2_PUBLIC_IP>:8080 \
  E2E_ORIGIN=http://<EC2_PUBLIC_IP> tests/e2e/run_e2e.sh
```

Then open `http://<EC2_PUBLIC_IP>/` in a browser, register, and run an analysis.

## 5. Ansible on the instance

```bash
cd ~/airline-ml-collaboration/ansible
sudo ansible-playbook -i inventory.ini install_monitoring.yml | tee output/ec2-ansible-run.txt
```

## 6. Evidence to capture into `docs/screenshots/`

* `ec2-instance.png` – instance details (type, AMI, public IPv4, state running)
* `security-group.png` – inbound rules table
* `live-app.png` – browser on `http://<EC2_PUBLIC_IP>/` showing a prediction with SHAP + what-if
* `ansible-run.png` – playbook recap (`failed=0`), plus the second run with `changed=0`
* `docker-compose-ps.png` – `docker compose ps` on the instance

## 7. Continuous deployment (optional)

Add repository secrets `EC2_HOST`, `EC2_USER` (`ubuntu`) and `EC2_SSH_KEY` (private key).
The `deploy` job in `integration-e2e.yml` then runs on every push to `main`, **only after
the E2E job passes**.

## 8. Cost control

Stop the instance when not demonstrating; terminate it after grading.
