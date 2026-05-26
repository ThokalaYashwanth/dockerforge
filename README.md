# DockerForge

DockerForge is a DevOps-based project designed to simplify containerized application deployment using Docker technologies.

## Features

- Docker containerization
- Easy application deployment
- Scalable architecture
- DevOps workflow integration
- Lightweight and efficient setup

## Tech Stack

- Docker
- Linux
- Shell Scripting
- DevOps Tools
- Git & GitHub

## Project Structure

```bash
dockerforge/
├── Dockerfile
├── docker-compose.yml
├── app/
├── scripts/
├── README.md
```

## Installation

Clone the repository:

```bash
git clone https://github.com/ThokalaYashwanth/dockerforge.git
```

Navigate to project directory:

```bash
cd dockerforge
```

Build Docker container:

```bash
docker build -t dockerforge .
```

Run container:

```bash
docker run -p 3000:3000 dockerforge
```

## Usage

This project helps developers:
- Learn Docker fundamentals
- Understand container deployment
- Practice DevOps workflows
- Build scalable environments

## Future Improvements

- Kubernetes integration
- CI/CD pipeline setup
- Cloud deployment support
- Monitoring and logging

## Author

**Yashwanth**

GitHub:
https://github.com/ThokalaYashwanth# 🐳 DockerForge — AI-Powered Dockerfile Generator

> Paste a GitHub URL. Get a working Dockerfile. DockerForge clones the repo,
> analyses the stack, asks **Gemini 1.5 Flash** to write a Dockerfile, builds it,
> and retries automatically on failure — all for free.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         USER BROWSER                            │
│                                                                 │
│   ┌──────────────────────────────────────────────────────────┐  │
│   │   React Frontend  (Vite + Nginx, port 3000)              │  │
│   │   - URL input + Step progress bar                        │  │
│   │   - Real-time terminal log (Server-Sent Events)          │  │
│   │   - Dockerfile viewer with copy button                   │  │
│   └──────────────────────┬───────────────────────────────────┘  │
└──────────────────────────┼──────────────────────────────────────┘
                           │ HTTP / SSE
┌──────────────────────────▼──────────────────────────────────────┐
│              FastAPI Backend  (port 8000)                        │
│                                                                 │
│   POST /api/generate  →  spawn DockerForgeAgent (async task)    │
│   GET  /api/stream/{id} →  Server-Sent Events stream            │
│                                                                 │
│   ┌─────────────────────────────────────────────────────────┐   │
│   │                  DockerForgeAgent                        │   │
│   │                                                         │   │
│   │  1. git clone                                           │   │
│   │  2. Scan file tree (detect stack, key files)            │   │
│   │  3. Gemini API → generate Dockerfile                    │   │
│   │  4. docker build  ◄──────────────────────────────────┐  │   │
│   │  5. On failure → Gemini API (fix) → retry (×3)  ─────┘  │   │
│   │  6. docker run  → verify container starts               │   │
│   │  7. Emit "done" event + final Dockerfile                │   │
│   └─────────────────────────────────────────────────────────┘   │
│                         │                                       │
│              /var/run/docker.sock (bind-mount)                  │
└─────────────────────────┼───────────────────────────────────────┘
                          │
              ┌───────────▼──────────┐
              │   HOST DOCKER DAEMON  │
              └───────────────────────┘
                          │
              ┌───────────▼──────────────────────┐
              │  Google Gemini API (FREE)         │
              │  gemini-1.5-flash                 │
              │  1,500 req/day · no credit card   │
              └───────────────────────────────────┘
```

### Data Flow

```
GitHub URL
    │
    ▼
git clone --depth=1
    │
    ▼
Scan file tree → detect stack from signal files
(package.json, requirements.txt, go.mod, Cargo.toml …)
    │
    ▼
Gemini API call #1 — system: DevOps expert
                    — user: file tree + key file contents
    │
    ▼
Write Dockerfile → docker build
    │
  Pass? ──No──► Gemini API call #2 — "fix this error"
    │                   (max 3 attempts total)
    │
  Pass ──► docker run -d → inspect status → docker logs
    │
    ▼
Emit "done" → frontend shows final Dockerfile
Cleanup: rm temp dir, docker rmi image
```

---

## Setup & Quick Start

### Prerequisites

| Tool | Version |
|------|---------|
| Docker Desktop | 24+ |
| Docker Compose | v2+ |
| Google Gemini API key | Free |

### Step 1 — Get a free API key

1. Go to **https://aistudio.google.com**
2. Sign in with any Google account
3. Click **"Get API Key"** → **"Create API key"**
4. Copy the key (looks like `AIzaSy...`)

Free tier: **1,500 requests/day, 15 req/min — no credit card needed.**

### Step 2 — Clone this repo

```bash
git clone https://github.com/YOUR_USERNAME/dockerforge.git
cd dockerforge
```

### Step 3 — Add your API key

```bash
cp .env.example .env
# Open .env and set: GOOGLE_API_KEY=AIzaSy-YOUR-KEY-HERE
```

### Step 4 — Build & run

```bash
docker compose up --build
```

Open **http://localhost:3000**

### Step 5 — Try it

```
https://github.com/pallets/flask
https://github.com/tiangolo/fastapi
https://github.com/expressjs/express
```

---

## LLM Provider — Google Gemini 1.5 Flash

**Why Gemini 1.5 Flash?**

1. **Completely free** — 1,500 requests/day with no credit card. Perfect for this project.
2. **1M token context window** — entire build logs and file trees fit easily.
3. **Fast** — Flash variant is optimised for low latency, so retries feel snappy.
4. **Instruction following** — reliably outputs raw Dockerfile content without markdown fences when prompted correctly.
5. **Multi-turn support** — the API supports conversation history, which the retry loop uses to send the full error back and get a contextual fix.

---

## Known Limitations & Edge Cases

| Scenario | Behaviour |
|---|---|
| Private GitHub repositories | Not supported — git clone requires auth |
| Monorepos | Agent scans root only; nested services may be missed |
| Very large repos (>500 files) | File list capped at 300; key files still read |
| Docker-in-Docker | Requires Docker socket bind-mount; rootless Docker not supported |
| Apps needing env vars at runtime | Container may start but fail without required vars |
| Long build times (e.g. Rust) | 120 s timeout — large compiled projects may exceed this |
| Gemini rate limit (15 req/min) | Back-to-back runs may hit limit; wait 60 s and retry |
| Repos with no identifiable stack | Gemini makes a best-guess (usually ubuntu + echo) |
| Max retries exceeded | Reports failure and shows the last Dockerfile attempt |

---

## Project Structure

```
dockerforge/
├── backend/
│   ├── main.py           FastAPI server + SSE endpoints
│   ├── agent.py          DockerForgeAgent (Gemini-powered)
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── App.jsx       React UI (dark terminal theme)
│   │   └── main.jsx
│   ├── index.html
│   ├── package.json
│   ├── vite.config.js
│   ├── nginx.conf
│   └── Dockerfile
├── docker-compose.yml
├── .env.example
└── README.md
```

---

## Development (without Docker)

```bash
# Backend
cd backend
pip install -r requirements.txt
GOOGLE_API_KEY=AIzaSy-... uvicorn main:app --reload --port 8000

# Frontend (separate terminal)
cd frontend
npm install
npm run dev          # http://localhost:5173
```
