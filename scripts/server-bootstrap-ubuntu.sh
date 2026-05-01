#!/usr/bin/env bash
set -euo pipefail

if [ "$(id -u)" -eq 0 ]; then
  SUDO=""
  LOGIN_USER="${SUDO_USER:-root}"
else
  SUDO="sudo"
  LOGIN_USER="$USER"
fi

$SUDO apt-get update
$SUDO apt-get install -y ca-certificates curl gnupg git openssl ufw

$SUDO install -m 0755 -d /etc/apt/keyrings
if [ ! -f /etc/apt/keyrings/docker.gpg ]; then
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg | $SUDO gpg --dearmor -o /etc/apt/keyrings/docker.gpg
  $SUDO chmod a+r /etc/apt/keyrings/docker.gpg
fi

. /etc/os-release
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu ${VERSION_CODENAME} stable" | \
  $SUDO tee /etc/apt/sources.list.d/docker.list >/dev/null

$SUDO apt-get update
$SUDO apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

if [ "$LOGIN_USER" != "root" ]; then
  $SUDO usermod -aG docker "$LOGIN_USER"
fi

$SUDO ufw allow OpenSSH
$SUDO ufw allow 80/tcp
$SUDO ufw allow 443/tcp
$SUDO ufw --force enable

docker --version || true
docker compose version || true

echo "bootstrap complete"
echo "log out and back in if docker requires sudo for user: $LOGIN_USER"
