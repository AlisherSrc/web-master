# 🔭 Celestial Classifier — Fullstack Web Application with JWT Authentication

[![React](https://img.shields.io/badge/React-19_%2B_Vite-61DAFB?logo=react)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?logo=fastapi)](https://fastapi.tiangolo.com/)
[![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0-red?logo=sqlalchemy)](https://www.sqlalchemy.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16--alpine-336791?logo=postgresql)](https://www.postgresql.org/)
[![JWT](https://img.shields.io/badge/Auth-JWT_Bearer-F59E0B?logo=jsonwebtokens)](https://jwt.io/)
[![Docker Compose](https://img.shields.io/badge/Docker_Compose-3_Services-2496ED?logo=docker)](https://docs.docker.com/compose/)

A fullstack deep-space observatory and celestial object classification web application built with **React (Vite)**, **FastAPI**, **SQLAlchemy 2.0**, **PostgreSQL 16**, and **JWT Authentication**, running as **three separate Docker Compose services** (`frontend`, `backend`, `db`).

---

## 🏗️ Architecture & Docker Compose Services

```
┌─────────────────────────────────┐
│ Host Browser / Postman Client   │
└───────┬─────────────────┬───────┘
        │ :3000           │ :8000 (Direct API / Swagger)
        ▼                 ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│ Docker Network: celestial-net (bridge)                                       │
│                                                                              │
│  ┌──────────────────────┐   /api/* proxy   ┌──────────────────────┐  SQL     │
│  │ frontend             │ ───────────────▶ │ backend              │ ───────▶ │
│  │ React + Vite + Nginx │                  │ FastAPI + JWT Auth   │          │
│  │ (celestial-frontend) │                  │ (celestial-backend)  │          │
│  └──────────────────────┘                  └──────────────────────┘          │
│                                                                     ▼        │
│                                                           ┌────────────────┐ │
│                                                           │ db             │ │
│                                                           │ PostgreSQL 16  │ │
│                                                           │ (celestial-db) │ │
│                                                           └───────┬────────┘ │
└───────────────────────────────────────────────────────────────────┼──────────┘
                                                                    ▼
                                                    Named Volume: celestial_pgdata
```

| Service | Image / Build | Port | Purpose |
| :--- | :--- | :--- | :--- |
| **`frontend`** | `./frontend/Dockerfile` (`node:22-alpine` → `nginx:1.27-alpine`) | `3000:80` | React + Vite SPA with protected routes & `/api/*` reverse proxy |
| **`backend`** | `./backend/Dockerfile` (`python:3.12-slim`) | `8000:8000` | FastAPI REST API, JWT authentication, bcrypt hashing, SQLAlchemy ORM |
| **`db`** | `postgres:16-alpine` | Internal `5432` | Persistent PostgreSQL 16 database pre-seeded with `db/init.sql` |

---

## 🗄️ Relational Schema & Relationships (≥ 10 Seeded Rows per Table)

Every database table is automatically prepopulated with **at least 10 meaningful records** (via both `db/init.sql` on first start and idempotent seeding in `backend/app/db.py`):

| Table | Seeded Rows | Relationship Type | Description |
| :--- | :---: | :--- | :--- |
| `users` | **10** | **1:1** with `astronomer_profiles`<br>**1:N** with `classifications` & `observation_notes` | Authenticated astronomer accounts (`username`, `email`, bcrypt `password_hash`) |
| `astronomer_profiles` | **10** | **1:1** (`user_id` `UNIQUE` FK → `users.id`)<br>**N:1** (`home_observatory_id` → `observatories.id`) | Extended astronomer profile (`full_name`, `affiliation`, `specialization`, `bio`, `orcid`) |
| `categories` | **14** | **1:N** with `classifications` | Astronomical object classes (`galaxy`, `nebula`, `black_hole`, `quasar`, etc.) |
| `observatories` | **10** | **1:N** with `classifications` & `astronomer_profiles` | Telescopes & arrays (`JWST`, `HST`, `VLT`, `EHT`, `KECK`, `ALMA`, `CHANDRA`, `SUBARU`, etc.) |
| `classifications` | **12** | **N:1** to `categories`, `observatories`, `users`<br>**1:N** to `observation_notes`<br>**M:N** with `tags` | Deep-sky image observations, AI/manual verdicts, visual features (`JSONB`), and image binary (`BYTEA`) |
| `tags` | **10** | **M:N** with `classifications` | Reusable scientific labels (`deep-field`, `infrared`, `radio-vlbi`, `gravitational-lens`, etc.) |
| `classification_tags` | **29** | **M:N** join table (`classification_id`, `tag_id`) | Links observations to multiple tags and vice versa (`ON DELETE CASCADE`) |
| `observation_notes` | **12** | **N:1** to `classifications` (`ON DELETE CASCADE`) & `users` | Peer-review, verification, correction, and spectroscopy notes |

---

## ⚡ Quick Start (Docker Compose — Recommended)

### 1. Create Environment File
```bash
cp .env.example .env            # PowerShell: Copy-Item .env.example .env
```
*(Optional)* Set `GEMINI_API_KEY` if you want live Gemini vision classification; otherwise the backend automatically runs in deterministic offline mock mode.

### 2. Start All 3 Services
```bash
docker compose up --build
```
> **Note:** If you previously ran an earlier version of this repository and want a completely fresh database initialized from `db/init.sql`, run `docker compose down -v && docker compose up --build`. (Existing volumes are also upgraded automatically on backend startup.)

### 3. Open the Application
* **React Frontend:** [http://localhost:3000](http://localhost:3000)
* **FastAPI Swagger Docs:** [http://localhost:8000/docs](http://localhost:8000/docs)
* **ReDoc API Docs:** [http://localhost:8000/redoc](http://localhost:8000/redoc)

### Demo Credentials
You can sign up a brand-new account on `/signup`, or sign in immediately with any seeded astronomer account (e.g.):
* **Username:** `astronomer`
* **Password:** `StarGazer2026!`

---

## 💻 Local Development Setup (Without Docker)

### Backend (FastAPI)
```bash
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# Linux / macOS:      source .venv/bin/activate
pip install -r backend/requirements.txt
uvicorn app.main:app --app-dir backend --reload --port 8000
```

### Frontend (React + Vite)
```bash
cd frontend
npm install
npm run dev
# Opens on http://localhost:5173 (proxies /api/* -> http://localhost:8000)
```

---

## 🖥️ Frontend Routes & Features

| Route | Access | Features |
| :--- | :--- | :--- |
| `/` | **Public** | Observatory stats, filterable deep-space archive by Category (1:N), Observatory (1:N), and Tag (M:N), and observation detail modal with peer-review notes. |
| `/login` | **Public** | Sign in with username or email, demo credential autofill, loading states, API error display, and redirect back to requested protected route. |
| `/signup` | **Public** | Register a new User + 1:1 `AstronomerProfile` with validation, receive JWT tokens, and auto-login. |
| `/profile` | **Protected (JWT)** | Displays current user account & 1:1 Astronomer Profile, **Update Username** (`PATCH /api/auth/me/username`), **Edit 1:1 Profile** (`PATCH /api/auth/me`), **Change Password** (`POST /api/auth/change-password`), and live JWT token inspector + manual token refresh. |
| `/workbench` | **Protected (JWT)** | Full authenticated REST API feature: upload & classify astronomical images (`POST /api/classify`), create manual observations (`POST /api/classifications`), edit/delete records (`PATCH`/`DELETE`), toggle M:N tags live (`POST`/`DELETE /api/classifications/{id}/tags/{tag_id}`), and manage 1:N peer-review notes. |
| `/observatories` | **Protected (JWT)** | Full CRUD management for **Observatories** (1:N) and **Scientific Tags** (M:N). |

JWT tokens (`access_token` + `refresh_token`) are attached automatically via `Authorization: Bearer <token>`, transparently refreshed on `401` expiry via `POST /api/auth/refresh`, and cleared on logout.

---

## 📡 REST API Reference

**Auth Policy:** Public `GET` endpoints require no token. `POST /api/auth/signup`, `POST /api/auth/login`, and `POST /api/auth/refresh` are public. **Every entity `POST`, `PUT`, `PATCH`, and `DELETE` endpoint (plus `GET /api/auth/me`) requires a valid JWT Bearer token (`401 Unauthorized` otherwise).**

| Group | Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :---: | :--- |
| **Auth** | `POST` | `/api/auth/signup` | Public | Register user + 1:1 `AstronomerProfile`, return JWT pair |
| **Auth** | `POST` | `/api/auth/login` | Public | Authenticate by username or email, return JWT pair |
| **Auth** | `POST` | `/api/auth/refresh` | Public | Rotate JWT access & refresh tokens |
| **Auth** | `GET` | `/api/auth/me` | **JWT** | Get current user, 1:1 profile, and contribution counts |
| **Auth** | `PATCH` | `/api/auth/me` | **JWT** | Update username, email, and/or 1:1 astronomer profile |
| **Auth** | `PATCH` | `/api/auth/me/username` | **JWT** | Dedicated endpoint to update username |
| **Auth** | `POST` | `/api/auth/change-password` | **JWT** | Verify current password and set a new password |
| **System** | `GET` | `/api/health`, `/api/stats` | Public | Health check & real-time database aggregations |
| **Categories** | `GET` | `/api/categories`, `/api/categories/{slug}`, `/api/categories/{slug}/classifications` | Public | Browse categories & 1:N classifications |
| **Observatories** | `GET` | `/api/observatories`, `/api/observatories/{id}`, `/api/observatories/{id}/classifications` | Public | Read observatories & linked observations |
| **Observatories** | `POST` / `PUT` / `PATCH` / `DELETE` | `/api/observatories`, `/api/observatories/{id}`, `/api/observatories/{id}/classifications` | **JWT** | Full authenticated CRUD for observatories |
| **Tags (M:N)** | `GET` | `/api/tags`, `/api/tags/{tag_id}`, `/api/tags/{tag_id}/classifications` | Public | Browse tags & M:N linked observations |
| **Tags (M:N)** | `POST` / `PUT` / `PATCH` / `DELETE` | `/api/tags`, `/api/tags/{tag_id}` | **JWT** | Full authenticated CRUD for scientific tags |
| **Classifications** | `GET` | `/api/classifications`, `/api/classifications/{id}`, `/api/classifications/{id}/image`, `/api/classifications/{id}/tags` | Public | Read observations, images, and attached tags |
| **Classifications** | `POST` / `PUT` / `PATCH` / `DELETE` | `/api/classify`, `/api/classifications`, `/api/classifications/{id}`, `/api/classifications/{id}/tags/{tag_id}` | **JWT** | Full authenticated CRUD & M:N tag attachment/detachment |
| **Notes (1:N)** | `GET` | `/api/notes`, `/api/notes/{note_id}`, `/api/classifications/{id}/notes` | Public | Read peer-review notes |
| **Notes (1:N)** | `POST` / `PUT` / `PATCH` / `DELETE` | `/api/classifications/{id}/notes`, `/api/notes/{note_id}` | **JWT** | Full authenticated CRUD for observation notes |

---

## 📮 Postman Collection

Both files are included in the repository root:
* **Collection:** [`celestial_classifier.postman_collection.json`](celestial_classifier.postman_collection.json) — 42 requests across 7 folders covering public reads, 401 auth guard verification, signup/login/refresh/profile/username/password flows, and full CRUD across all entities & relationships.
* **Environment:** [`celestial_classifier.postman_environment.json`](celestial_classifier.postman_environment.json)

### Running in Postman
1. Import both JSON files into Postman.
2. Select **"Celestial Classifier HW4 - Local Environment"**.
3. Run the collection sequentially with **Collection Runner** — JWT tokens (`access_token`, `refresh_token`) and resource IDs (`observatory_id`, `tag_id`, `classification_id`, `note_id`) are chained automatically with test assertions.

---

## 🧪 Automated Backend Tests

Tests run against an isolated in-memory SQLite database with SQLAlchemy 2.0 and FastAPI `TestClient`, verifying every seeded table count (`>= 10`), JWT auth, `401` guards on all write methods, 1:1 / 1:N / M:N relationships, and full CRUD:

```bash
pip install -r backend/requirements.txt pytest httpx
pytest -v
```
