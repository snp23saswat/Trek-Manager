# Trekking Management Application

A full-stack Flask web application for managing trekking expeditions, staff assignments, trekker bookings, reviews, analytics, and live cost/departure research.

## Key Features

### Security & Authentication
- **Password Hashing:** All passwords are hashed using Werkzeug (`generate_password_hash` / `check_password_hash`).
- **Role-Locked Registration:** Public registration only permits `user` and `staff` roles. Admin accounts are provisioned via `Admin_setup.py`.
- **Blacklist Enforcement:** Blacklisted users are blocked at login and prevented from booking treks.
- **CSRF-Safe State Changes:** All mutating actions (approve, blacklist, book, cancel booking, delete trek, submit review) use `POST` forms rather than `GET` links.
- **Session & Environment Config:** `SECRET_KEY` and `FLASK_DEBUG` are loaded from environment variables; `/logout` clears the session.

### Trekker (User) Features
- **Search & Filters:** Filter open treks by keyword, difficulty (`Easy`, `Moderate`, `Hard`), and location.
- **Start Dates & Booking:** View trek start dates, book available slots, and cancel bookings (automatically restoring the slot).
- **Reviews & Ratings:** Rate (1–5 stars) and review treks once marked `Completed` by staff.
- **TinyFish Cost Research:** On-demand budget estimate (per-person range, daily average, inclusions) and group departure windows powered by the TinyFish Web Agent API (with heuristic fallback when `TINYFISH_API_KEY` is unset).

### Admin & Staff Features
- **Admin Analytics Dashboard:** Interactive Chart.js visualizations for **Bookings per Trek** and **Treks by Difficulty**.
- **Trek CRUD & Staff Assignment:** Add, edit, and delete treks (including `start_date`), and assign approved staff members.
- **Staff Management:** Approve/revoke staff accounts and blacklist/unblacklist users.
- **Staff Portal:** View assigned treks, update trek status (`Open`, `Closed`, `Started`, `Completed`) and slots, and inspect registered trekkers.

### REST API
- `GET /api/treks` — Returns JSON list of treks (supports `?q=`, `?difficulty=`, `?location=`, `?status=`).
- `GET /api/treks/<id>` — Returns JSON details and reviews for a single trek.
- `POST /api/treks/<id>/cost-research` — Returns budget estimate & group departures JSON (authenticated).

---

## Local Setup

1. **Clone & activate virtual environment:**
   ```bash
   python -m venv source
   # Windows:
   source\Scripts\activate
   # macOS/Linux:
   source source/bin/activate
   ```
2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```
3. **Configure environment variables (optional for SQLite, required for MySQL/production):**
   Copy `.env.example` to `.env` and update values:
   ```env
   SECRET_KEY=your-secret-key
   FLASK_DEBUG=True
   DATABASE_URL=mysql+pymysql://user:password@localhost:3306/trekking_db
   TINYFISH_API_KEY=your-tinyfish-key
   ```
4. **Create the Admin user:**
   ```bash
   python Admin_setup.py
   ```
5. **Run the app:**
   ```bash
   python app.py
   ```

---

## Switching to MySQL

This app uses SQLAlchemy with `PyMySQL`. Set `DATABASE_URL` in your environment:
```bash
DATABASE_URL=mysql+pymysql://<username>:<password>@<host>:3306/<database_name>
```
If `DATABASE_URL` is not set, it falls back to local SQLite (`sqlite:///trekking.db`).

---

## Deploying on Render

1. Push this repository to GitHub.
2. In Render, click **New + -> Web Service** and connect your repo (or use the included `render.yaml` Blueprint).
3. Set:
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `gunicorn app:app`
4. Add environment variables in Render:
   - `SECRET_KEY` (auto-generated or strong random string)
   - `FLASK_DEBUG=False`
   - `DATABASE_URL` (your managed MySQL connection string `mysql+pymysql://...`)
   - `TINYFISH_API_KEY` (optional, for live TinyFish cost research)
5. After the first deploy, open Render Shell and run `python Admin_setup.py` to seed the initial admin account.

---

## Screenshots

> Add screenshots of your deployed Render app to a `screenshots/` folder and link them below:
> - `screenshots/admin_dashboard.png` — Admin Dashboard with Chart.js analytics
> - `screenshots/user_dashboard.png` — User Dashboard with filters & TinyFish Cost Research modal
> - `screenshots/my_bookings.png` — Bookings table with Cancel & Review actions
