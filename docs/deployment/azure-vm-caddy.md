# Azure VM + Caddy Deployment

Target domain: `notkepler.app`.

## DNS

Create these `A` records in Name.com after the Azure VM has a static public IP:

| Host | Value |
| - | - |
| `@` | Azure VM public IP |
| `auth` | Azure VM public IP |
| `gateway` | Azure VM public IP |
| `kepler` | Azure VM public IP |

The `.app` TLD requires HTTPS in modern browsers, so Caddy must be reachable on ports `80` and `443` before the first browser test.

## Azure VM

Recommended VM:

| Setting | Value |
| - | - |
| OS | Ubuntu 24.04 LTS |
| Size | Standard B2s |
| Disk | 64 GB Standard SSD |
| Public IP | Static |
| Region | West Europe or North Europe |

Network Security Group inbound rules:

| Port | Source | Purpose |
| - | - | - |
| `22/tcp` | Your IP only | SSH |
| `80/tcp` | Internet | ACME HTTP challenge / redirect |
| `443/tcp` | Internet | HTTPS |

Do not open `8000`, `8001`, `8002`, `8005`, or `9000` to the internet.

## Server Bootstrap

SSH into the VM, then run:

```bash
git clone <your-repo-url> notkepler
cd notkepler
bash scripts/server-bootstrap-ubuntu.sh
```

If the project is not in Git yet, create the target directory on the VM and sync
from the local machine instead:

```bash
ssh azureuser@<vm-ip> 'mkdir -p ~/notkepler'
bash scripts/rsync-to-server.sh azureuser@<vm-ip>:/home/azureuser/notkepler/
ssh azureuser@<vm-ip>
cd ~/notkepler
bash scripts/server-bootstrap-ubuntu.sh
```

If Docker group membership was just added, log out and SSH back in.

## Production Env

Generate secrets on the server:

```bash
cd ~/notkepler
bash scripts/generate-prod-env.sh notkepler.app your-email@example.com
bash scripts/check-prod-env.sh
```

The generated `.env.prod` is secret material. Do not commit it.

## Start Stack

```bash
docker compose --env-file .env.prod -f docker-compose.prod.yml up -d --build
docker compose --env-file .env.prod -f docker-compose.prod.yml ps
```

Tail logs if Caddy is still obtaining certificates:

```bash
docker compose --env-file .env.prod -f docker-compose.prod.yml logs -f caddy auth gateway kepler-twin
```

## Public URLs

| URL | Purpose |
| - | - |
| `https://auth.notkepler.app/healthz` | Auth Server health |
| `https://gateway.notkepler.app/healthz` | Gateway health |
| `https://kepler.notkepler.app` | Kepler UI |
| `https://notkepler.app` | Redirects to Kepler UI |

## APK Build

From the local machine:

```bash
cd mobile-app
flutter build apk --release --dart-define=AUTH_SERVER_URL=https://auth.notkepler.app
```

The APK will be at:

```text
mobile-app/build/app/outputs/flutter-apk/app-release.apk
```

Install directly on the Android device. Store publishing is not required.

## Post-Deploy Smoke

Run these after DNS is active and the stack is healthy:

```bash
curl -fsS https://auth.notkepler.app/healthz
curl -fsS https://gateway.notkepler.app/healthz
curl -fsS https://kepler.notkepler.app/healthz
bash scripts/prod-smoke.sh notkepler.app
```

Manual checks:

- Kepler login with the current demo credentials.
- Mobile APK login with the current demo credentials.
- Create a `schedule.read` approval and approve it on the phone.
- Run a high-risk `course.add` or `course.drop` with DPoP.
- Revoke a grant from the mobile app and verify the old token is blocked.

Simulator-based server smoke, if you want to test without the APK first:

```bash
AS=https://auth.notkepler.app \
GW=https://gateway.notkepler.app \
MOB=http://127.0.0.1:8005 \
bash scripts/demo-low-risk.sh
```

Run that command on the VM, because the mobile simulator is intentionally not
published through Caddy.

## Backup

On the server:

```bash
bash scripts/backup-prod.sh
```

The archive includes `.env.prod`, SQLite data, JWT/mobile keys, and audit logs. Treat it as sensitive.

## Update Deployment

```bash
git pull
docker compose --env-file .env.prod -f docker-compose.prod.yml up -d --build
docker compose --env-file .env.prod -f docker-compose.prod.yml ps
```

## Stop Deployment

```bash
docker compose --env-file .env.prod -f docker-compose.prod.yml down
```

Do not delete `runtime/` or Docker Caddy volumes unless you intentionally want to wipe data/certificates.
