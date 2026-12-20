#!/usr/bin/env bash
# Run the monitoring playbook against all running containers.
# Uses a native Ansible install if present, otherwise a throw-away control-node container.
set -euo pipefail
cd "$(dirname "$0")"

if command -v ansible-playbook >/dev/null 2>&1; then
  ansible-galaxy collection install -r requirements.yml >/dev/null
  ansible-playbook -i inventory.ini install_monitoring.yml "$@"
else
  docker build -q -t airline/ansible-control:1.0.0 -f Dockerfile.control . >/dev/null
  docker run --rm \
    -v /var/run/docker.sock:/var/run/docker.sock \
    -v "$(pwd)":/ansible \
    -e ANSIBLE_CONFIG=/ansible/ansible.cfg \
    airline/ansible-control:1.0.0 -i inventory.ini install_monitoring.yml "$@"
fi
