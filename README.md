# Daraayi

**Understand your money. Build your wealth.**

Daraayi is a personal finance and wealth management platform built for Pakistan. It helps individuals track income and expenses, manage budgets, work toward savings goals, and understand where their money is going — with PKR-native accounting and South Asian number formatting throughout.

The backend is production-grade: fully typed Python, a strict service-layer architecture, deterministic integer-paisa arithmetic, and a comprehensive test suite. The frontend and several advanced features are planned for upcoming phases.

**Repository:** https://github.com/muhammadali609/Daraayi

---

## Table of Contents

1. [Project Overview](#project-overview)
2. [Features](#features)
3. [Technology Stack](#technology-stack)
4. [Architecture](#architecture)
5. [Project Structure](#project-structure)
6. [Getting Started](#getting-started)
7. [API Overview](#api-overview)
8. [Testing](#testing)
9. [Financial Data Integrity and Security](#financial-data-integrity-and-security)
10. [Roadmap](#roadmap)
11. [Project Status](#project-status)

---

## Project Overview

**Problem:** Most personal finance apps are built around USD, Western banking patterns, and account structures that do not reflect how people in Pakistan save, spend, and think about money.

**Daraayi's approach:**
- PKR-native from the ground up — amounts stored as integer paisa (1 PKR = 100 paisa), no floating-point rounding
- South Asian number formatting (1,00,000 for one lakh)
- Designed around Pakistani financial habits: cash accounts, mobile wallets, conventional bank accounts
- Free tier with meaningful limits; Pro tier for power users

**Target users:** Individuals and households in Pakistan who want a structured, private, and reliable record of their finances.

---

## Features

### Implemented

| Feature | Description |
|---|---|
| Authentication | Registration, email verification, login, logout, JWT access tokens, opaque refresh tokens with rotation |
| Session management | Up to 5 concurrent sessions per user; refresh token rotation and revocation |
| Rate limiting | Account lockout after 5 failed login attempts (15-minute lockout) |
| Profile management | Update display name, currency preference (Rs / PKR), IANA timezone |
| Password management | In-session change password; forgot-password / reset-password via single-use token (1-hour expiry) |
| Financial accounts | Create and manage bank accounts, cash accounts, mobile wallets with opening balances |
| Transactions | Record income and expense transactions; filter by account, category, date range, type |
| Transfers | Transfer funds between accounts; paired transaction records maintain balance integrity |
| Category management | System-seeded expense and income categories; "Savings Contribution" category managed automatically |
| Budget management | Monthly budgets per category; real-time spending progress; budget alerts at 80% and 100% thresholds |
| Budget notifications | List and dismiss budget alert notifications |
| Dashboard | Current-month income, expenses, net, top-5 spending categories, account balances |
| Monthly summary | Month-by-month income, expenses, and category breakdown |
| Spending trends | Multi-month spending trends across categories |
| Savings goals | Create goals with target amounts and optional target dates |
| Goal contributions | Link contributions to accounts and auto-created Savings Contribution transactions |
| Data export | Download all user data as a structured JSON file — no date restrictions, includes every section |
| Account self-deletion | Permanent account deletion with password confirmation; all data removed atomically |

### Planned

| Feature | Status |
|---|---|
| Email delivery | Stubs in place; real provider integration (SRS INT-001) required before go-live |
| Subscription billing | Free / Pro tier limits enforced; payment gateway and activation flow pending |
| React / TypeScript frontend | Planned; not started |
| AI-powered financial insights | Planned for Phase 1.1+ |
| Investment research and market data | Planned for Phase 1.2+ |
| Offline sync with idempotency | Idempotency key model in place; sync queue and conflict resolution planned |
| Production deployment and hardening | CI/CD, infrastructure, monitoring planned |

---

## Technology Stack

| Component | Technology |
|---|---|
| Language | Python 3.11+ |
| Web framework | FastAPI 0.115 |
| ORM | SQLAlchemy 2.0 (sync, `Mapped`/`mapped_column` style) |
| Data validation | Pydantic v2 (2.9) with `pydantic-settings` |
| Database migrations | Alembic 1.13 |
| Production database | PostgreSQL (via `psycopg2-binary`) |
| Test database | SQLite in-memory (`StaticPool`) |
| Authentication | PyJWT 2.8 — HS256 access tokens (15 min) + opaque refresh tokens (7 days) |
| Password hashing | Argon2 (`argon2-cffi` 23.1) |
| ASGI server | Uvicorn 0.30 |
| Testing | Pytest 8.3 + HTTPX 0.27 |

---

## Architecture

Daraayi follows a **modular monolith** pattern with strict layer separation:

```
Request → FastAPI endpoint → Service layer → SQLAlchemy models → PostgreSQL
                                  ↑
                           Pydantic schemas (validation + serialisation)
```

**Layers:**

- **API layer** (`app/api/v1/endpoints/`) — thin route handlers; no business logic. Each handler resolves dependencies (current user, database session, service instance) and delegates entirely to a service.
- **Service layer** (`app/services/`) — all business logic lives here. Services accept model objects, perform validation, enforce business rules, execute queries, and commit transactions.
- **Model layer** (`app/models/`) — SQLAlchemy 2.0 declarative models. All foreign keys to `users.id` carry `ondelete="CASCADE"` so a single user-row deletion atomically removes all owned data.
- **Schema layer** (`app/schemas/`) — Pydantic v2 models for request validation and response serialisation. `model_fields_set` is used for PATCH semantics.
- **Core** (`app/core/`) — security utilities (token creation, Argon2 hashing, opaque token generation), centralised exception types mapped to HTTP status codes.
- **Migrations** (`alembic/versions/`) — incremental Alembic migrations; six revisions from initial schema to the current state.

---

## Project Structure

```
Daraayi/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── deps.py                  # FastAPI dependency providers
│   │   │   └── v1/
│   │   │       ├── router.py            # Top-level API router
│   │   │       └── endpoints/
│   │   │           ├── auth.py          # Auth, profile, export, deletion
│   │   │           ├── accounts.py      # Financial accounts
│   │   │           ├── transactions.py  # Transactions, categories, transfers
│   │   │           ├── budgets.py       # Budgets and notifications
│   │   │           ├── dashboard.py     # Dashboard and reports
│   │   │           └── goals.py         # Savings goals and contributions
│   │   ├── core/
│   │   │   ├── exceptions.py            # HTTP exception types
│   │   │   └── security.py              # JWT, Argon2, token utilities
│   │   ├── models/                      # SQLAlchemy models
│   │   │   ├── user.py
│   │   │   ├── account.py
│   │   │   ├── transaction.py
│   │   │   ├── category.py
│   │   │   ├── budget.py
│   │   │   ├── budget_alert.py
│   │   │   ├── savings_goal.py
│   │   │   ├── goal_contribution.py
│   │   │   ├── refresh_token.py
│   │   │   ├── login_attempt.py
│   │   │   └── password_reset_token.py
│   │   ├── schemas/                     # Pydantic v2 request/response schemas
│   │   │   ├── auth.py
│   │   │   ├── account.py
│   │   │   ├── transaction.py
│   │   │   ├── budget.py
│   │   │   ├── dashboard.py
│   │   │   └── goal.py
│   │   ├── services/                    # Business logic
│   │   │   ├── auth.py
│   │   │   ├── account.py
│   │   │   ├── transaction.py
│   │   │   ├── budget.py
│   │   │   ├── dashboard.py
│   │   │   ├── goal.py
│   │   │   └── export.py
│   │   ├── config.py                    # Settings (pydantic-settings, .env)
│   │   ├── database.py                  # SQLAlchemy engine and session factory
│   │   └── main.py                      # FastAPI app factory
│   ├── alembic/
│   │   └── versions/                    # Six incremental migrations
│   ├── tests/
│   │   ├── conftest.py                  # Fixtures: in-memory DB, TestClient
│   │   ├── test_auth.py
│   │   ├── test_accounts.py
│   │   ├── test_transactions.py
│   │   ├── test_budgets.py
│   │   ├── test_dashboard.py
│   │   ├── test_goals.py
│   │   ├── test_profile.py
│   │   ├── test_password_reset.py
│   │   ├── test_export.py
│   │   └── test_account_deletion.py
│   ├── .env.example
│   ├── alembic.ini
│   ├── pyproject.toml
│   └── requirements.txt
└── docs/
    └── SRS.md                           # Software Requirements Specification v1.4
```

---

## Getting Started

### Prerequisites

- Python 3.11 or later
- PostgreSQL 14 or later (running locally or via Docker)
- Git

### Setup (Windows PowerShell)

**1. Clone the repository**

```powershell
git clone https://github.com/muhammadali609/Daraayi.git
cd Daraayi\backend
```

**2. Create and activate a virtual environment**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**3. Install dependencies**

```powershell
pip install -e ".[dev]"
```

**4. Configure environment variables**

```powershell
copy .env.example .env
```

Open `.env` and set your values:

```env
DATABASE_URL=postgresql://user:password@localhost:5432/daraayi
JWT_SECRET_KEY=<at-least-32-character-random-secret>
COOKIE_SECURE=false          # false for local HTTP development
EMAIL_ENABLED=false          # tokens are logged to console instead of sent
DEBUG=true                   # enables /docs and /redoc
ALLOWED_ORIGINS=["http://localhost:3000"]
FRONTEND_URL=http://localhost:3000
```

**5. Create the database and run migrations**

```powershell
# Create the database in PostgreSQL first, then:
alembic upgrade head
```

**6. Start the development server**

```powershell
uvicorn app.main:app --reload --port 8765
```

**7. Access the API documentation**

Swagger UI: http://localhost:8765/docs  
ReDoc: http://localhost:8765/redoc  
Health check: http://localhost:8765/health

> Swagger and ReDoc are only available when `DEBUG=true`.

---

## API Overview

All endpoints are prefixed with `/api/v1`.

### Authentication — `/api/v1/auth`

| Method | Path | Description |
|---|---|---|
| POST | `/register` | Register a new account |
| POST | `/verify-email` | Verify email address with token |
| POST | `/login` | Authenticate and receive access + refresh tokens |
| POST | `/refresh` | Rotate refresh token and issue new access token |
| POST | `/logout` | Revoke current refresh token |
| GET | `/me` | Get authenticated user's profile |
| PATCH | `/me` | Update display name, timezone, or currency preference |
| POST | `/me/change-password` | Change password (requires current password) |
| POST | `/forgot-password` | Request a password reset link |
| POST | `/reset-password` | Reset password using a one-time token |
| GET | `/me/export` | Download all user data as JSON |
| DELETE | `/me` | Permanently delete account (requires password) |

### Accounts — `/api/v1/accounts`

| Method | Path | Description |
|---|---|---|
| POST | `/` | Create a financial account |
| GET | `/` | List all accounts |
| GET | `/{account_id}` | Get a single account |
| PATCH | `/{account_id}` | Update account name or colour |
| DELETE | `/{account_id}` | Delete an account |

### Transactions — `/api/v1/transactions`

| Method | Path | Description |
|---|---|---|
| POST | `/` | Record an income or expense transaction |
| GET | `/` | List transactions (filterable by account, category, date, type) |
| GET | `/categories` | List available transaction categories |
| POST | `/transfers` | Transfer funds between two accounts |
| GET | `/{transaction_id}` | Get a single transaction |
| PATCH | `/{transaction_id}` | Update a transaction |
| DELETE | `/{transaction_id}` | Delete a transaction |

### Budgets — `/api/v1/budgets`

| Method | Path | Description |
|---|---|---|
| POST | `/` | Create a monthly budget for a category |
| GET | `/` | List budgets (filterable by month) |
| GET | `/{budget_id}` | Get a single budget with current spending |
| PATCH | `/{budget_id}` | Update budget limit |
| DELETE | `/{budget_id}` | Delete a budget |

### Notifications — `/api/v1/notifications`

| Method | Path | Description |
|---|---|---|
| GET | `/` | List unread budget alert notifications |
| PATCH | `/{notification_id}` | Mark a notification as read |

### Dashboard and Reports

| Method | Path | Description |
|---|---|---|
| GET | `/api/v1/dashboard` | Current-month summary: income, expenses, net, top-5 categories, balances |
| GET | `/api/v1/reports/monthly-summary` | Income and expense totals by month |
| GET | `/api/v1/reports/spending-trends` | Category spending trends across multiple months |

### Savings Goals — `/api/v1/goals`

| Method | Path | Description |
|---|---|---|
| POST | `/` | Create a savings goal |
| GET | `/` | List all goals |
| GET | `/{goal_id}` | Get a single goal with progress |
| PATCH | `/{goal_id}` | Update goal name, target, or date |
| DELETE | `/{goal_id}` | Delete a goal |
| POST | `/{goal_id}/complete` | Mark a goal as completed |
| POST | `/{goal_id}/contributions` | Add a contribution toward a goal |
| GET | `/{goal_id}/contributions` | List contributions for a goal |
| DELETE | `/{goal_id}/contributions/{contrib_id}` | Remove a contribution |

---

## Testing

The test suite uses pytest with an in-memory SQLite database (via `StaticPool`) — no external services required. Each test function gets a fresh schema.

**Run all tests:**

```powershell
cd backend
python -m pytest tests/ -q
```

**Run a specific test file:**

```powershell
python -m pytest tests/test_auth.py -v
```

The suite currently contains **401 passing tests** across 10 test files, covering authentication, accounts, transactions, budgets, dashboard, savings goals, profile management, password reset, data export, and account deletion.

No coverage percentage is reported here; run `pytest --cov=app tests/` with `pytest-cov` installed to measure it locally.

---

## Financial Data Integrity and Security

### Integer paisa arithmetic

All monetary values are stored as `BigInteger` paisa (1 PKR = 100 paisa). There is no floating-point arithmetic in any financial calculation. Division by 100 is only performed at the presentation layer.

### Password security

Passwords are hashed with Argon2 (`argon2-cffi`). Plain-text passwords are never stored or logged. A dummy-verify path runs on login for unrecognised emails to prevent user enumeration via timing.

### JWT authentication

Access tokens (HS256, 15-minute expiry) are issued on login. Refresh tokens are opaque 32-byte random values stored as SHA-256 hashes; the raw token is transmitted once and never persisted. Refresh tokens rotate on every use. Up to 5 concurrent sessions per user; oldest is evicted when the cap is reached.

### User-level data isolation

Every query in every service is scoped to the authenticated user's ID. Requests for resources belonging to another user return HTTP 404 (not 403) to prevent existence confirmation. The test suite includes cross-tenant probe tests per resource type.

### Database integrity

Foreign keys from all user-owned tables to `users.id` carry `ON DELETE CASCADE`, making account deletion atomic. Category foreign keys use `ON DELETE RESTRICT` to protect system categories. The `GoalContribution` table uses `ON DELETE SET NULL` for its optional `account_id` and `transaction_id` links.

### Free-tier transaction-history limit

Free tier users cannot view transactions older than 6 months via the transaction list or monthly summary (HTTP 403 with `free_tier_history_limit`). This restriction is explicitly **not applied** to the data export endpoint, which always returns the user's complete transaction history regardless of tier.

---

## Roadmap

| Item | Description |
|---|---|
| Email provider integration | Wire `forgot_password`, `verify_email`, and account deletion confirmation to a real transactional email provider (SRS INT-001). Stubs and logging are in place. |
| Subscription management | Payment gateway integration, Pro tier activation, and billing lifecycle (SRS FR-080–FR-086). |
| React / TypeScript frontend | Full client application; not started. |
| AI-powered financial insights | Spending pattern analysis and recommendations (Phase 1.1+). |
| Investment research | Market data integration and portfolio tracking (Phase 1.2+). |
| Offline sync | Client-side write queue with idempotency keys and FIFO flush (SRS NFR-013–016). |
| Production hardening | CI/CD pipeline, containerisation, monitoring, backup RTO/RPO. |

---

## Project Status

**Current phase:** Backend v1.0 feature-complete (FR-001 through FR-088 implemented).  
**Frontend:** Not started.  
**License:** Not yet specified.  
**Contributions:** This is a solo development project; contributions are not open at this stage.
