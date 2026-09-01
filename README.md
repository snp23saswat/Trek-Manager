# Trek Manager

A Flask web app for managing trekking/hiking trips — with separate flows for admins, staff, and regular users to manage treks, bookings, and staff assignments.

## Features

- **User accounts** with roles (user / staff / admin), approval and blacklist flags
- **Trek management:** add and manage treks (with location and difficulty level)
- **Bookings:** users can browse and book treks, and view "My Bookings"
- **Staff assignment:** admins can assign staff to specific treks
- **Dashboards** for each role (User Dashboard, Staff Dashboard, Admin Dashboard)
- **Profile editing** and authentication (register/login)

## Tech Stack

- **Backend:** Python, Flask
- **Database:** SQLite via Flask-SQLAlchemy
- **Frontend:** Jinja2 HTML templates

## Getting Started

### Prerequisites
- Python 3.10+
- pip

### Installation

```bash
git clone https://github.com/snp23saswat/Trek-Manager.git
cd Trek-Manager
pip install flask flask_sqlalchemy
python app.py
```

The app will create `instance/trekking.db` automatically on first run and be available at `http://localhost:5000`.

## Project Structure

```
Trek-Manager/
├── app.py              # Routes and app entry point
├── models.py            # User, Trek, Booking models
├── templates/            # HTML pages (login, dashboards, trek management, bookings, etc.)
└── instance/
    └── trekking.db       # SQLite database (auto-created)
```

## ⚠️ Before this goes anywhere public

A couple of things worth fixing before deploying or sharing this:
- **Passwords are stored and compared in plain text** (`user.password == password`). Use `werkzeug.security`'s `generate_password_hash` / `check_password_hash` instead.
- `app.secret_key` is hardcoded as `'your_secret_key'` — move it to an environment variable.
- Consider adding a `requirements.txt` so `pip install -r requirements.txt` works for anyone cloning this.

## Notes

> Add a project description, and consider a `requirements.txt` and a couple of screenshots of the dashboards.
