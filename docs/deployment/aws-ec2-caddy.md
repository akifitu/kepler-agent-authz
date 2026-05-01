# AWS EC2 + Caddy Deployment

Target domain: `notkepler.app`.

## EC2

Recommended starting point:

| Setting | Value |
| - | - |
| AMI | Ubuntu Server 24.04 LTS |
| Instance type | `t3.micro` for first deploy, `t3.small` if memory is tight |
| Region | `eu-north-1` is fine |
| Root volume | 8 GiB works for the demo; 16-32 GiB is safer |
| Public IP | Prefer Elastic IP before DNS |

Security group inbound rules:

| Port | Source | Purpose |
| - | - | - |
| `22/tcp` | Your IP only | SSH |
| `80/tcp` | `0.0.0.0/0` | ACME HTTP challenge / redirect |
| `443/tcp` | `0.0.0.0/0` | HTTPS |

Do not open `8000`, `8001`, `8002`, `8005`, or `9000` publicly.

## DNS

After assigning an Elastic IP, create these `A` records in Name.com:

| Host | Value |
| - | - |
| `@` | EC2 Elastic IP |
| `auth` | EC2 Elastic IP |
| `gateway` | EC2 Elastic IP |
| `kepler` | EC2 Elastic IP |

## First SSH

```bash
chmod 400 /path/to/your-key.pem
ssh -i /path/to/your-key.pem ubuntu@<ec2-public-dns-or-ip>
```

## Sync From Local Machine

Run from the project root on your local machine:

```bash
ssh -i /path/to/your-key.pem ubuntu@<ec2-public-dns-or-ip> 'mkdir -p ~/notkepler'
RSYNC_RSH='ssh -i /path/to/your-key.pem' \
  bash scripts/rsync-to-server.sh ubuntu@<ec2-public-dns-or-ip>:/home/ubuntu/notkepler/
```

## Bootstrap Server

Run on the EC2 instance:

```bash
cd ~/notkepler
bash scripts/server-bootstrap-ubuntu.sh
```

If Docker group membership was just added, log out and SSH back in.

## Production Env

Run on the EC2 instance:

```bash
cd ~/notkepler
bash scripts/generate-prod-env.sh notkepler.app your-email@example.com
bash scripts/check-prod-env.sh
```

## Start Stack

```bash
cd ~/notkepler
docker compose --env-file .env.prod -f docker-compose.prod.yml up -d --build
docker compose --env-file .env.prod -f docker-compose.prod.yml ps
```

## Smoke

```bash
bash scripts/prod-smoke.sh notkepler.app
```

Public URLs:

| URL | Purpose |
| - | - |
| `https://auth.notkepler.app/healthz` | Auth Server health |
| `https://gateway.notkepler.app/healthz` | Gateway health |
| `https://kepler.notkepler.app` | Kepler UI |

## APK

From local machine:

```bash
cd mobile-app
flutter build apk --release --dart-define=AUTH_SERVER_URL=https://auth.notkepler.app
```

APK path:

```text
mobile-app/build/app/outputs/flutter-apk/app-release.apk
```

If copied to `downloads/app-release.apk` on the server, it is available at:

```text
https://kepler.notkepler.app/downloads/app-release.apk
```
