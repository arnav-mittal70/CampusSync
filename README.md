
# CampusSync

### *One Campus. Every Opportunity.*

> **Discover. Participate. Achieve. Grow.**

**CampusSync** is a centralized, production-ready campus engagement and student community management platform. Built with **Python Flask**, **SQLAlchemy**, **Neon PostgreSQL**, and **Bootstrap 5**, it connects college students, clubs, societies, and administrators through one unified SaaS workspace.

**Live Production Deployment:** [CampusSync](https://campus-sync-olive-kappa.vercel.app/)

---

## Screenshots

### Landing Page
![CampusSync Landing Page](docs/screenshots/homepage.png)

### Explore Campus Events
![CampusSync Events Directory](docs/screenshots/events.png)

### Student Communities
![CampusSync Communities](docs/screenshots/communities.png)

### Authentication
![CampusSync Sign In](docs/screenshots/login.png)

---

## Key Features

- **Role-Based Workspaces:** Dedicated dashboards and permissions for **Students**, **Organizations (Clubs/Societies)**, and **Administrators**.
- **Event Management:** Full event CRUD, banner uploads, registration deadlines, capacity enforcement, approval workflows, and search/category filtering.
- **QR & Manual Attendance:** Dynamic in-memory QR code generation (`/events/<id>/qr.png`), live browser camera QR scanning (`html5-qrcode`) with manual token fallback, organizer-controlled check-in toggle, and CSRF-protected `POST` confirmation preventing duplicate attendance.
- **Contributions & Gamification:** Verified point tracking (participation, volunteer, organization, technical, competition, winning), achievement tiers, badges, and a campus-wide leaderboard.
- **ReportLab PDF Certificates:** Automated landscape A4 PDF certificate generation with unique verification IDs (`CS-YYYY-...`) and a public verification portal (`/verify-certificate`).
- **Communities & Public Portfolios:** Student communities with member directories, community-linked events, and shareable extracurricular student portfolios (`/portfolio/<slug>`).
- **Admin Control Center:** User activation/deactivation, organization verification, event/community moderation, category CRUD with safe dependency checks, and Chart.js analytics.
- **Modern SaaS UI:** Linear/Stripe-inspired light & dark themes, Inter & Plus Jakarta Sans typography, responsive sidebar navigation, toast notifications, and password visibility toggles.

---

## Technology Stack

| Layer | Technology |
| :--- | :--- |
| **Backend** | Python, Flask 3.1, Flask-Login, Flask-WTF (CSRF), Werkzeug Security |
| **ORM & Database** | SQLAlchemy 2.0, Flask-SQLAlchemy, Neon PostgreSQL (`psycopg` v3) in production, SQLite in local dev/testing |
| **Frontend** | HTML5, CSS3, JavaScript, Bootstrap 5.3, Bootstrap Icons, Chart.js 4 |
| **Documents & QR** | ReportLab (PDF Certificates), `qrcode` + Pillow |
| **Hosting** | Vercel Serverless (`vercel.json` + `api/index.py`) |
| **Testing** | Pytest |

---

## Project Architecture

```text
CampusSync/
├── api/
│   └── index.py                 # Vercel WSGI entrypoint + StripApiPrefix middleware
├── app/
│   ├── __init__.py              # Flask app factory, ProxyFix, blueprints, error handlers
│   ├── extensions.py            # SQLAlchemy, LoginManager, CSRFProtect
│   ├── models/                  # Normalized SQLAlchemy models (12 tables)
│   ├── routes/                  # public, auth, student, organization, admin blueprints
│   ├── services/                # QR, ReportLab PDF, points/badges, analytics
│   ├── static/                  # css/style.css, js/main.js, uploads/
│   ├── templates/               # Jinja2 templates by role + layouts + errors
│   └── utils/                   # Role decorators, Pillow upload validation, dev seeder
├── docs/screenshots/            # Application screenshots for documentation
├── tests/                       # Automated pytest workflow & security suite
├── config.py                    # Development, Production (Neon), and Testing configs
├── requirements.txt             # Python dependencies
├── run.py                       # Local development server
└── vercel.json                  # Vercel rewrite & serverless bundle config
```

---

## Local Development Setup

### Windows (PowerShell)

1. **Clone the repository**

   ```powershell
   git clone https://github.com/arnav-mittal70/CampusSync.git
   cd CampusSync
   ```

2. **Create and activate a virtual environment**

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

3. **Install dependencies**

   ```powershell
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```

4. **Configure environment variables**

   Copy `.env.example` to `.env` and customize values as needed. In `development` mode, SQLite (`instance/campussync.db`) and demo seed data initialize automatically on first run.

5. **Run the development server**

   ```powershell
   python run.py
   ```

   Open `http://127.0.0.1:5000` in your browser.

### Ubuntu / WSL

1. **Clone the repository**

   ```bash
   git clone https://github.com/arnav-mittal70/CampusSync.git
   cd CampusSync
   ```

2. **Create a virtual environment**

   ```bash
   python3 -m venv .venv
   ```

3. **Activate the virtual environment**

   ```bash
   source .venv/bin/activate
   ```

4. **Upgrade pip and install dependencies**

   ```bash
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```

5. **Configure environment variables**

   Copy `.env.example` to `.env` and customize the required values.

   In `development` mode, SQLite (`instance/campussync.db`) and demo seed data initialize automatically on first run.

6. **Run the development server**

   ```bash
   python run.py
   ```

   Open `http://127.0.0.1:5000` in your browser.

---

## Troubleshooting (Ubuntu / WSL)

### 1. Virtual environment creation fails

If Python reports that the `venv` module is unavailable, install the required Ubuntu package:

```bash
sudo apt update
sudo apt install python3-venv
```

Then retry:

```bash
python3 -m venv .venv
```

### 2. Virtual environment activation fails

Make sure the `.venv` directory exists:

```bash
ls -la .venv
```

Activate it using:

```bash
source .venv/bin/activate
```

### 3. Dependency installation fails

Upgrade pip and retry the dependency installation:

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If an installation still fails, check the error message and verify that the required Python version and system dependencies are available.

### 4. Flask development server does not start

Verify that the virtual environment is activated and the required environment variables are configured.

Run:

```bash
python run.py
```

Check the terminal output for the specific error if the server fails to start.

### 5. Local application is not accessible

Confirm that the Flask development server is running and open:

```text
http://127.0.0.1:5000
```

---

## Production Deployment (Vercel + Neon PostgreSQL)

1. Set the following **Environment Variables** in Vercel:

   - `SECRET_KEY` — Strong random string (at least 16 characters).
   - `DATABASE_URL` — Neon PostgreSQL connection string (`postgresql://...?sslmode=require`).
   - `SESSION_COOKIE_SECURE` — `true`.

2. Deploy via Git push to `main` (configured via `vercel.json` and `api/index.py`).

---

## Running Tests

Run the test suite using:

```bash
pytest -v
```

The test suite verifies registration/login, capacity limits, CSRF-protected QR check-in, duplicate attendance/point prevention, ReportLab PDF generation and verification, role-based authorization, organization verification gating, admin category management, Neon URL normalization, and Vercel path restoration.
