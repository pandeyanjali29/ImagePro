# ImagePro — Deployment Guide

## Project Structure

```
ImageWebsite/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI entry point
│   │   ├── config.py            # Environment-based configuration
│   │   ├── dependencies.py      # Streaming upload & validation
│   │   ├── routers/
│   │   │   ├── health.py        # GET /health
│   │   │   └── images.py        # POST /api/compress, /api/resize, /api/convert
│   │   ├── services/
│   │   │   └── image_processor.py
│   │   ├── middleware/
│   │   │   ├── rate_limiter.py
│   │   │   └── error_handler.py
│   │   └── utils/
│   │       ├── validation.py
│   │       └── cleanup.py
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── .env.local               # Local dev config
│   ├── .env.production          # Production config
│   └── .env.example
├── frontend/
│   ├── src/
│   ├── public/
│   ├── Dockerfile
│   ├── nginx.conf
│   ├── .env.local               # Local dev config
│   ├── .env.production          # Production config (used by CRA build)
│   └── .env.example
├── docker-compose.yml           # Production
├── docker-compose.local.yml     # Local Docker development
└── DEPLOY.md
```

---

## Environment Configuration

The app uses **separate config files** per environment:

| Environment | Backend Config | Frontend Config | How it's selected |
|---|---|---|---|
| **Local dev** (no Docker) | `.env.local` | `.env.local` | `ENV=local` (default) |
| **Local Docker** | `.env.local` | Built with `REACT_APP_API_URL=/api` | `docker-compose.local.yml` |
| **Production Docker** | `.env.production` | Built with `REACT_APP_API_URL=/api` | `docker-compose.yml` |

The backend reads the `ENV` environment variable (default: `local`) and loads `.env.{ENV}` automatically.

CRA (Create React App) automatically loads `.env.local` during `npm start` and `.env.production` during `npm run build`.

---

## 1. Local Development (without Docker)

### Backend (Terminal 1)

```bash
cd backend

# First time only
python3 -m venv venv
pip install -r requirements.txt

# Every time
source venv/bin/activate
uvicorn app.main:app --reload --port 8000
```

This loads `backend/.env.local` by default (`ENV=local`).

- API: http://localhost:8000
- Swagger docs: http://localhost:8000/docs (DEBUG=true in .env.local)
- Health check: http://localhost:8000/health

### Frontend (Terminal 2)

```bash
cd frontend

# First time only
npm install

# Every time
npm start
```

CRA auto-loads `frontend/.env.local` → API points to `http://localhost:8000/api`.

- App: http://localhost:3000

---

## 2. Local Docker Development

Uses `docker-compose.local.yml` — backend runs with `uvicorn --reload` and mounts source code for hot-reload.

```bash
# Build and start
docker compose -f docker-compose.local.yml up --build

# Stop
docker compose -f docker-compose.local.yml down

# View logs
docker compose -f docker-compose.local.yml logs -f
```

- App: http://localhost:3000
- API: http://localhost:8000 (also available via http://localhost:3000/api through Nginx)
- Health: http://localhost:3000/health

---

## 3. Production Docker

Uses `docker-compose.yml` — backend runs with **gunicorn** (multi-worker), frontend served by **Nginx**.

### Before first run

Edit `backend/.env.production`:
```bash
# Set your actual domain
ALLOWED_ORIGINS=["https://yourdomain.com"]
```

Update `frontend/public/index.html`:
- Replace `https://yourdomain.com` in canonical URL, OG tags, Schema.org markup
- Update `frontend/public/sitemap.xml` with your domain
- Update `frontend/public/robots.txt` sitemap URL

### Run

```bash
# Build and start in background
docker compose up --build -d

# Check status
docker compose ps

# View logs
docker compose logs -f

# Stop
docker compose down
```

- App: http://localhost:3000 (or your domain)
- Health: http://localhost:3000/health
- Backend uses gunicorn with 4 workers (configurable via `WORKERS` in `.env.production`)

---

## 4. Deploying to a VPS

Step-by-step for any VPS (DigitalOcean, Linode, AWS EC2, etc.):

### a) Server setup

```bash
# SSH into your server
ssh user@your-server-ip

# Install Docker
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER
# Log out and back in for group change to take effect

# Install Docker Compose plugin (if not included)
sudo apt-get install docker-compose-plugin
```

### b) Deploy the app

```bash
# Clone your repo
git clone https://github.com/your-username/ImageWebsite.git
cd ImageWebsite

# Edit production config
nano backend/.env.production
# → Set ALLOWED_ORIGINS to your domain

# Build and start
docker compose up --build -d

# Verify
docker compose ps
curl http://localhost:3000/health
```

### c) Set up a domain with HTTPS

Point your domain's DNS A record to your server IP, then:

```bash
# Install Certbot and Nginx on the host
sudo apt-get install nginx certbot python3-certbot-nginx

# Get SSL certificate
sudo certbot certonly --standalone -d yourdomain.com

# Certificate files will be at:
# /etc/letsencrypt/live/yourdomain.com/fullchain.pem
# /etc/letsencrypt/live/yourdomain.com/privkey.pem
```

Create an Nginx reverse proxy on the host (outside Docker) at `/etc/nginx/sites-available/imagepro`:

```nginx
server {
    listen 80;
    server_name yourdomain.com;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl http2;
    server_name yourdomain.com;

    ssl_certificate /etc/letsencrypt/live/yourdomain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/yourdomain.com/privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        client_max_body_size 25m;
    }
}
```

```bash
# Enable the site
sudo ln -s /etc/nginx/sites-available/imagepro /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx

# Auto-renew SSL (add to crontab)
sudo crontab -e
# Add this line:
# 0 3 * * * certbot renew --quiet --post-hook "systemctl reload nginx"
```

---

## 5. Environment Variables Reference

### Backend

| Variable | Default | Local | Production | Description |
|---|---|---|---|---|
| `ENV` | `local` | `local` | `production` | Environment name |
| `DEBUG` | `false` | `true` | `false` | Debug logging & Swagger docs |
| `ALLOWED_ORIGINS` | `["http://localhost:3000"]` | `["http://localhost:3000"]` | `["https://yourdomain.com"]` | CORS origins |
| `MAX_FILE_SIZE_MB` | `20` | `20` | `20` | Max upload size |
| `RATE_LIMIT_REQUESTS` | `30` | `100` | `20` | Max requests per IP per window |
| `RATE_LIMIT_WINDOW_SECONDS` | `60` | `60` | `60` | Rate limit window |
| `CLEANUP_INTERVAL_SECONDS` | `300` | `300` | `120` | Temp file cleanup frequency |
| `FILE_TTL_SECONDS` | `600` | `600` | `300` | Temp file max age |
| `WORKERS` | `4` | — | `4` | Gunicorn workers (production) |

### Frontend

| Variable | Default | Local | Production | Description |
|---|---|---|---|---|
| `REACT_APP_API_URL` | `http://localhost:8000/api` | `http://localhost:8000/api` | `/api` | Backend API URL |

---

## 6. Production Checklist

- [ ] Set `ALLOWED_ORIGINS` to your actual domain in `.env.production`
- [ ] Update canonical URL, OG tags, Schema.org in `index.html`
- [ ] Update `sitemap.xml` and `robots.txt` with your domain
- [ ] Replace AdSense placeholder IDs in `AdSlot.js`
- [ ] Configure SSL/TLS (section 4c)
- [ ] Set up log monitoring (`docker compose logs -f` or log aggregator)
- [ ] Set up uptime monitoring on `/health` endpoint
- [ ] Configure firewall: allow only ports 80, 443, and SSH
