#!/usr/bin/env bash
# Bootstrap an Ubuntu 22.04/24.04 EC2 instance: Docker Engine + Compose plugin,
# Ansible control node, clone the repo and start the stack.
# Usage (on the instance):  curl -fsSL <raw-url>/deploy/ec2-setup.sh | bash
#                      or:  bash deploy/ec2-setup.sh
set -euo pipefail

REPO_URL="${REPO_URL:-https://github.com/saraamer969/airline-ml-collaboration.git}"
APP_DIR="${APP_DIR:-$HOME/airline-ml-collaboration}"

echo "== 1. Docker Engine + Compose plugin (official apt repository)"
sudo apt-get update -y
sudo apt-get install -y ca-certificates curl gnupg git
sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor --yes -o /etc/apt/keyrings/docker.gpg
sudo chmod a+r /etc/apt/keyrings/docker.gpg
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
  | sudo tee /etc/apt/sources.list.d/docker.list >/dev/null
sudo apt-get update -y
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo usermod -aG docker "$USER"
sudo systemctl enable --now docker

echo "== 2. Ansible control node + community.docker collection"
sudo apt-get install -y ansible
ansible-galaxy collection install community.docker community.general

echo "== 3. Swap (helps 2 GiB instances while the ML image trains the model)"
if ! sudo swapon --show | grep -q /swapfile; then
  sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile && sudo swapon /swapfile
  echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab >/dev/null
fi

echo "== 4. Clone and configure"
[ -d "$APP_DIR/.git" ] || git clone "$REPO_URL" "$APP_DIR"
cd "$APP_DIR"
PUBLIC_IP="$(curl -s -H "X-aws-ec2-metadata-token: $(curl -s -X PUT http://169.254.169.254/latest/api/token -H 'X-aws-ec2-metadata-token-ttl-seconds: 60')" http://169.254.169.254/latest/meta-data/public-ipv4 || true)"
if [ ! -f .env ]; then
  cp .env.example .env
  sed -i "s/^FRONTEND_PORT=.*/FRONTEND_PORT=80/" .env
  sed -i "s#^CORS_ALLOWED_ORIGINS=.*#CORS_ALLOWED_ORIGINS=http://${PUBLIC_IP},http://${PUBLIC_IP}:80,http://localhost:4200#" .env
fi

echo "== 5. Start the stack"
sudo docker compose up -d --build
sudo docker compose ps
echo
echo "UI:      http://${PUBLIC_IP}/"
echo "PHP API: http://${PUBLIC_IP}:8080/api/health"
