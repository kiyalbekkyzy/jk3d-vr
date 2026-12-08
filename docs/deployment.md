# Deployment and reproducibility

Version 1.0, 8 December 2026. Follows Appendix 1, section 9 of the FEI Diploma Guideline: an evaluator must be
able to clone, configure, run, test and verify the release.

## 1. What runs where

| Part | Where | How it is delivered |
| --- | --- | --- |
| AI Gateway + PostgreSQL | Server (VPS) with Docker, HTTPS through Nginx | `docker-compose.yml` + `deploy/docker-compose.prod.yml` |
| JK3DVR plugin | Designer's laptop, 3ds Max 2024/2026 | Copy `plugins/3dsmax/JK3DVR` to the 3ds Max scripts folder (see plugin README) |
| JK3DPrepareVR | Designer's laptop, Unreal Engine 5.8 | Copy `plugins/unreal/JK3DPrepareVR` to the project `Plugins` folder |
| VR application | Designer's laptop + PICO 4 Ultra | Built by "Export to VR"; run `Запустить VR.bat` |
| Ask service (AI Guide add-on) | Designer's laptop, 127.0.0.1:8765 | `services/ask`, started by the VR app |

## 2. Run locally (evaluator)

```bash
git clone https://github.com/kiyalbekkyzy/jk3d-vr && cd jk3d-vr
cp .env.example .env            # set POSTGRES_PASSWORD and API_KEY
docker compose up -d --build
curl http://127.0.0.1:8000/health        # {"status":"ok"}
cd backend && pip install -r requirements-dev.txt && pytest -q     # 28 passed
```

API documentation: <http://127.0.0.1:8000/docs>. The database schema is created on first start; databases
from version 0.1 get the new `owner_id` column automatically.

## 3. Server deployment

Requirements: Ubuntu 24.04 VPS (1 vCPU, 2 GB RAM, 20 GB disk is enough), Docker Engine with Compose v2.24+,
a domain (for example `api.jk3dstudio.kg`) whose DNS A-record points to the server, ports 80 and 443 open.

```bash
git clone https://github.com/kiyalbekkyzy/jk3d-vr /opt/jk3d-vr && cd /opt/jk3d-vr
cp .env.example .env            # strong POSTGRES_PASSWORD and API_KEY, DOMAIN=api.example.com
docker compose -f docker-compose.yml -f deploy/docker-compose.prod.yml up -d --build db api
DOMAIN=api.example.com EMAIL=you@mail.com ./deploy/first-cert.sh
docker compose -f docker-compose.yml -f deploy/docker-compose.prod.yml up -d
curl https://api.example.com/health
```

What the production overlay adds:

| Concern | Solution |
| --- | --- |
| TLS | Nginx with Let's Encrypt certificate, HTTP → HTTPS redirect, HSTS, TLS 1.2/1.3 only; `certbot` container renews every 12 h |
| Exposure | API port is not published; only Nginx (80/443) is reachable; PostgreSQL stays inside the Docker network |
| Abuse | Nginx request limit 10 requests/s per IP (burst 20); body size limit 5 MB |
| Health checks | `GET /health` checks the database; Docker healthchecks for `db` and `api`; Nginx starts only when the API is healthy |
| Logging | Container logs rotated (5 × 10 MB); client questions are not logged |
| Secrets | Only in `.env` on the server (not in Git); admin key = `API_KEY`; designers get personal keys via `POST /v1/admin/designers` |
| Backup | `deploy/backup.sh` daily by cron: database dump + audio, kept 14 days |
| Rollback | `deploy/restore.sh <db.dump> [audio.tgz]`; code rollback with `git checkout <tag>` and `up -d --build` |

## 4. Continuous integration

`.github/workflows/ci.yml` runs on every push: tests on SQLite and on PostgreSQL 16, dependency audit
(`pip-audit`, report only), secret scan, Docker image build.

## 5. Release

The final release is a Git tag (`v1.0.0`, planned for April 2027) with the packaged plugins attached to the
GitHub release. Until then, pre-defense states are tagged `predefense-1` and `predefense-2`.

## 6. Status (8 December 2026)

| Item | Status |
| --- | --- |
| Local run with Docker | Done |
| Production overlay, HTTPS, backup and restore scripts | Done (prepared, not yet run on a server) |
| CI workflow | Done |
| Rented server and domain | Planned: needs the author's decision on hosting and payment |
| Release tag | Planned |
