# Freelancer Finance Copilot (FinCopilot)

A full-stack financial management and cash-flow intelligence web app for Indian freelancers and small agencies. Built with **Django REST Framework**, **React (Vite + Tailwind CSS + Recharts)**, **PostgreSQL**, **Celery + Redis**, and **scikit-learn**.

> *"Existing tools record your money; mine predicts what's next."*

## Key Features

- **Clients & Invoices Management**: Full CRUD for clients and itemized invoices, automatic payment syncing when invoices are marked paid (or reverted), and client payment history tracking (`avg_delay_days`, `late_ratio`, `invoices_paid_count`).
- **Async Receipt OCR & Expense Categorization**: Upload receipt images/PDFs (`POST /api/receipts/upload/`) processed via Celery + OpenCV/Tesseract (`backend/expenses/ocr.py`), with a human-in-the-loop review-and-confirm step and ML/keyword expense categorization (`backend/ml/categorizer.py`).
- **Late-Payment Risk Prediction**: `scikit-learn` model (`LogisticRegression` / `GradientBoosting` saved to `backend/ml/artifacts/risk_model.joblib`) that scores invoices (`low` / `medium` / `high` risk + probability) and predicts payment dates once a client reaches the cold-start threshold (`3` paid invoices).
- **30/60/90-Day Cash-Flow Forecast & Shortfall Alerts**: Projects daily cash balance from `opening_balance + collected_to_date - expenses_before_today`, combining unpaid invoice inflows (on `predicted_pay_date` or `due_date`) with a 90-day trailing daily spend baseline and scheduled current/upcoming expenses (`backend/ml/forecast.py`). Automatically flags shortfalls and generates alerts.
- **Dashboard & Analytics**: Real-time KPI cards (Total Billed, Total Collected, Outstanding, Total Expenses), Monthly Cash Flow (Collected vs. Expenses) bar chart, category breakdown donut chart, CSV expense export, and pending invoice risk table.

## System Architecture

```text
+-------------------+     HTTPS / JSON      +------------------------------+
|  React SPA        | --------------------> |  Django REST API             |
|  (Vite, Axios,    | <-------------------- |  (JWT auth, validation)      |
|   Recharts)       |                       +------+------+-------+--------+
+-------------------+                              |      |       |
                                    +--------------+      |       +---------------+
                                    v                     v                       v
                             +-------------+       +-------------+       +----------------+
                             | PostgreSQL  |       |    Redis    |       | File Storage   |
                             | (all data)  |       | (broker)    |       | (receipts)     |
                             +-------------+       +------+------+       +----------------+
                                                          |
                                                          v
                                                   +-----------------------------+
                                                   | Celery Workers & Beat       |
                                                   | - Receipt OCR extraction    |
                                                   | - Late-payment risk scoring |
                                                   | - Nightly forecasts/alerts  |
                                                   +-----------------------------+
```

## Project Structure

```text
freelancer-finance-copilot/
├── docker-compose.yml          # PostgreSQL, Redis, backend, Celery worker & beat
├── backend/
│   ├── config/                 # Django settings, URLs, Celery config
│   ├── users/                  # Custom User model, JWT auth, profile, management commands
│   ├── clients/                # Client CRUD & payment behavior stats
│   ├── invoices/               # Invoices, line items, status/payment sync, risk tasks
│   ├── payments/               # Payment records
│   ├── expenses/               # Expenses, OCR utilities, CSV export
│   ├── receipts/               # Async receipt upload & Celery OCR tasks
│   ├── insights/               # Dashboard summaries, forecasts, alerts
│   └── ml/                     # Risk model, categorizer, cash-flow forecast, artifacts
└── frontend/
    └── src/
        ├── api/                # Axios client (JWT refresh) & endpoint wrappers
        ├── components/         # Layout, badges, toast notifications
        ├── hooks/              # Auth context & polling hook
        ├── pages/              # Dashboard, Clients, Invoices, Expenses, Receipts, Forecast, Settings
        └── utils/              # Currency & date formatters
```

## Getting Started

### 1. Backend Setup

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate        # Windows (or `source .venv/bin/activate` on macOS/Linux)
pip install django djangorestframework djangorestframework-simplejwt django-cors-headers psycopg[binary] celery redis scikit-learn joblib numpy opencv-python pytesseract pillow
```

Configure PostgreSQL (default in `backend/config/settings.py`: database `freelance_finance`, user `postgres`, host `localhost`, port `5432`, overridable via `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`).

Run migrations, train the risk model, and start the server:

```bash
python manage.py migrate
python ml/train_risk.py
python manage.py runserver
```

### 2. Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

The React app runs at `http://localhost:5173` and connects to `http://localhost:8000/api` (configurable via `VITE_API_URL`).

### 3. Docker Compose (Optional)

```bash
docker-compose up --build
```

Starts `db` (PostgreSQL 16), `redis` (Redis 7), `backend`, `celery_worker`, and `celery_beat`.

## Late-Payment Risk Model Evaluation

Trained via `backend/ml/train_risk.py` on synthetic client/invoice history (`200` clients, `15` invoices/client, `80/20` train-test split):

| Model | ROC-AUC | Precision | Recall | F1 |
| :--- | :---: | :---: | :---: | :---: |
| **Logistic Regression** (selected) | **0.9698** | 0.8409 | 0.7475 | 0.7914 |
| Gradient Boosting | 0.9674 | 0.7800 | 0.7879 | 0.7839 |

## Main API Endpoints

| Area | Endpoints |
| :--- | :--- |
| **Auth** | `POST /api/token/`, `POST /api/token/refresh/`, `POST /api/auth/register/`, `GET/PATCH /api/auth/me/` |
| **Clients** | `GET/POST /api/clients/`, `GET/PATCH/DELETE /api/clients/{id}/` |
| **Invoices** | `GET/POST /api/invoices/`, `GET/PATCH/DELETE /api/invoices/{id}/`, `POST /api/invoices/{id}/mark-paid/` |
| **Payments** | `GET/POST /api/payments/`, `GET/PATCH/DELETE /api/payments/{id}/` |
| **Expenses** | `GET/POST /api/expenses/`, `GET/PATCH/DELETE /api/expenses/{id}/`, `GET /api/expenses/export/csv/` |
| **Receipts** | `GET /api/receipts/`, `POST /api/receipts/upload/`, `GET /api/receipts/{id}/` |
| **Dashboard & Forecast** | `GET /api/dashboard/summary/`, `GET /api/dashboard/monthly/`, `GET /api/dashboard/by-category/`, `GET /api/forecast/`, `POST /api/forecast/refresh/` |
| **Alerts** | `GET /api/alerts/`, `POST /api/alerts/{id}/read/` |
