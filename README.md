# CampusSync — One Campus. Every Opportunity.

**Tagline:** *Discover. Participate. Achieve. Grow.*

CampusSync is a full-stack campus engagement and student community management platform built with **Flask**, **SQLAlchemy**, **Bootstrap 5**, **Chart.js**, **qrcode**, and **ReportLab**.

## Key Features
- **Role-Based Dashboards:** Dedicated workspaces for **Students**, **Organizations (Clubs/Societies)**, and **Administrators**.
- **Event Management:** Full CRUD, banner uploads, registration deadlines, capacity limits, approval workflows, and search/category filtering.
- **QR & Manual Attendance:** Unique QR code generation per event, organizer-controlled live check-in toggle, duplicate prevention, and automatic point awards.
- **Contributions & Gamification:** Verified contribution tracking (volunteer, organization, technical, competition, winning), achievement tiers, badges, and campus leaderboard.
- **Digital PDF Certificates:** ReportLab-generated landscape A4 PDF certificates with unique verification IDs and a public verification portal.
- **Communities & Shareable Portfolios:** Student communities, member directories, and public extracurricular portfolio links.
- **Modern SaaS UI:** Light/dark mode persistence, toast notifications, responsive sidebar navigation, and Chart.js analytics.

## Quick Setup (Windows / macOS / Linux)

1. **Create & activate a virtual environment**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

2. **Install dependencies**
   ```powershell
   pip install -r requirements.txt
   ```

3. **Configure environment (optional)**
   Copy `.env.example` to `.env` and customize `SECRET_KEY`, `ADMIN_EMAIL`, and `ADMIN_PASSWORD`.

4. **Run the application**
   ```powershell
   python run.py
   ```
   Open `http://127.0.0.1:5000` in your browser. On first run, SQLite tables are initialized in `instance/campussync.db` with realistic demo data.

## Demo Accounts
| Role | Email | Password |
| :--- | :--- | :--- |
| **Student** | `aarav.sharma@campussync.edu` | `Student@123` |
| **Organization** | `acm@campussync.edu` | `Org@12345` |
| **Admin** | `admin@campussync.edu` | `Admin@CampusSync2026` |

## Running Tests
```powershell
pytest -v
```
