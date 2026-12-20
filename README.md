# StockSense – AI-Powered Smart Inventory Management System

> **Smarter Stock. Less Waste. Better Decisions.**

- **Live Frontend:** https://stocksense-three.vercel.app *(configure `VITE_API_BASE_URL` to connect a deployed FastAPI backend)*

StockSense is a production-oriented, AI-powered Smart Inventory Management and Retail Operations platform engineered from scratch. It unifies high-performance inventory tracking, FEFO (First Expiry, First Out) batch allocation, procurement workflows, retail POS checkout, automated stock alerts, statistical time-series demand forecasting, inventory optimization, and a database-grounded AI copilot.

---

## 🚀 Key Modules & Capabilities

1. **Authentication & Multi-Tenant Store Isolation**
   - JWT authentication with access/refresh token rotation strategy.
   - Argon2 & bcrypt cryptographic password hashing.
   - Strict Store-level boundary isolation via `X-Store-Id` context and `store_memberships`.
   - Granular Role-Based Access Control (RBAC): **Admin**, **Manager**, **Staff**.

2. **Executive Real-Time Dashboard**
   - Live KPI metrics: Total Products, Total Stock, Asset Valuation, Today's Sales Revenue, Gross Profit, and Alert counters.
   - Interactive Recharts: 14-day revenue & profit velocity area charts, department category distribution, and top-selling products.

3. **Products & Category Catalog**
   - SKU duplicate prevention scoped to the store.
   - Barcode scanning & lookup support.
   - Pricing, tax percentage, reorder points, and minimum stock safety levels.

4. **FEFO (First Expiry, First Out) & Batch Tracking**
   - Batch-level tracking: batch numbers, manufacturing dates, expiry dates, purchase costs.
   - Automatic checkout allocation prioritizing earliest-expiring active batches to eliminate spoilage.
   - Real-time countdowns for batches expiring within 30 days and expired quarantine flags.

5. **Immutable Stock Ledger History**
   - Every inventory change (Purchase, Sale, Damage, Spoilage, Customer Return, Audit Adjustment) logs an immutable `StockMovement` entry with previous balance, delta, new balance, and performer.
   - Concurrency-safe updates (`with_for_update`) guaranteeing zero negative inventory.

6. **Procurement & Goods Receipt Workflow**
   - Purchase order lifecycle: Draft → Pending → Approved → Partially Received → Received.
   - Inbound Goods Receipt modal: creates new batches with expiry dates and automatically increments inventory balances without duplicate counting.

7. **Retail POS Register & Customer Returns**
   - High-performance barcode search and cart management.
   - Real-time tax and subtotal computation.
   - Atomic checkout execution with instant FEFO batch allocations.
   - Customer sales returns and automated restocking.

8. **AI Demand Forecasting Engine**
   - Autoregressive time-series model with calendar seasonality (day-of-week cyclical encoding, rolling averages, time trends).
   - Dynamic 7-day and 30-day forecast horizons with upper/lower prediction confidence bounds.
   - Time-based holdout validation computing MAE, RMSE, and WAPE metrics against an adaptive moving average baseline.

9. **Smart Reorder Optimization**
   - Formula-grounded inventory optimization:
     $$\text{Safety Stock} = Z \times \sqrt{\text{Lead Time}} \times \sigma_{\text{Demand}} \quad (Z = 1.65 \text{ for 95\% Service Level})$$
     $$\text{Reorder Point (ROP)} = \text{Lead-Time Demand} + \text{Safety Stock}$$
   - Urgency prioritization: **Critical**, **High**, **Normal**, **Overstocked**.
   - One-click conversion into supplier purchase orders.

10. **Inventory Velocity Intelligence Matrix**
    - Classifies catalog items into: **Fast-Moving**, **Slow-Moving**, **Non-Moving**, **Dead Stock**, and **Overstocked** based on 30-day/60-day turnover velocity and days-of-supply.

11. **Grounded AI Inventory Assistant**
    - Natural language copilot that parses queries and executes real-time authorized database lookups.
    - Zero hallucinations: answers are grounded strictly in live stock balances, reorder calculations, and batch dates.
    - Delivers actionable direct navigation links.

12. **Executive Reports & CSV Exports**
    - One-click CSV downloads for Inventory Asset Valuation, Sales Invoices, and Batch Expiry audits.

---

## 🛠 Technology Stack

- **Frontend:** React 19, Vite, Tailwind CSS, React Router DOM, Axios, Recharts, Lucide React, React Hook Form, Zod.
- **Backend:** Python 3.11+, FastAPI, SQLAlchemy 2.0, Alembic, Pydantic v2, Jose JWT, Argon2/Passlib, Psycopg 3.
- **AI & Analytics:** Pure NumPy, Pandas, Linear Algebra closed-form Ridge Regressor, Time-Series Feature Engineering.
- **Database:** Neon Serverless PostgreSQL / SQLite (local zero-setup development).
- **Deployment:** Render (Backend), Vercel (Frontend), Docker & Docker Compose.

---

## ⚡ Quick Start Guide (Local Setup)

### Prerequisites
- Python 3.11+
- Node.js v18+ & npm
- Git

### 1. Clone & Set Up Backend

```bash
# Navigate to backend
cd backend

# Create Python virtual environment
python -m venv .venv

# Activate virtual environment
# Windows (PowerShell):
.\.venv\Scripts\Activate.ps1
# Linux/macOS:
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run database migrations
alembic upgrade head

# Seed initial retail dataset (Store, Users, Catalog, 320 historical sales, batches)
python -m app.database.seed

# Start FastAPI development server
uvicorn app.main:app --reload --port 8000
```
Backend API will be running at: `http://localhost:8000`  
Swagger Interactive API Documentation: `http://localhost:8000/api/v1/docs`

---

### 2. Set Up Frontend

```bash
# Navigate to frontend (in a separate terminal)
cd frontend

# Install npm packages
npm install

# Start Vite React server
npm run dev
```
Frontend Web Application will be live at: `http://localhost:5173`

---

### 3. Run with Docker Compose (Alternative)

```bash
docker-compose up --build
```

---

## 👥 Demo User Credentials

The database seed initializes three role-based test accounts:

| Role | Username / Email | Password | Access Scope |
| :--- | :--- | :--- | :--- |
| **Admin** | `admin@stocksense.com` (`admin`) | `admin123` | Full system access, users, system settings, complete reports |
| **Store Manager** | `manager@stocksense.com` (`manager`) | `manager123` | Products, inventory, suppliers, purchase orders, sales reports |
| **Staff Cashier** | `staff@stocksense.com` (`staff`) | `staff123` | POS checkout, product search, stock view |

*Note: The login page includes quick-fill buttons for one-click testing of each role.*

---

## 🧪 Automated Test Suite

Run the comprehensive Pytest suite:

```bash
cd backend
$env:PYTHONPATH="."
.\.venv\Scripts\pytest -v
```

All 12 test modules (`backend/tests/test_*.py`) verify:
- API Health & Deployment Config (`test_deploy_config.py`)
- Registration, Portal Auth, JWT Authentication & 3-Role RBAC (`test_auth.py`, `test_portal_auth.py`, `test_three_role_rbac.py`)
- Store Onboarding, Staff Registration Lifecycle & Vacancy Recruitment (`test_store_onboarding.py`, `test_staff_registration_and_lifecycle.py`, `test_vacancy_recruitment.py`)
- Supplier Management, Calendar & Strict FEFO Batch Allocations (`test_supplier_management.py`, `test_calendar.py`, `test_inventory_fefo.py`)
- Pure NumPy Ridge ML Forecasting & Metrics Computation (`test_ml_forecasting.py`)
- Grounded AI Copilot Query Execution & Prompt-Injection Checks (`test_ai_copilot_advanced.py`)

---

## 🌐 Production Deployment

### Backend on Render
1. Create a **Web Service** on [Render.com](https://render.com) linked to your repository.
2. Select **Root Directory:** `backend`.
3. Set **Build Command:** `pip install -r requirements.txt && alembic upgrade head && python -m app.database.seed`.
4. Set **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
5. Add Environment Variables:
   - `DATABASE_URL`: Your Neon PostgreSQL Connection String (`postgresql+psycopg://...`).
   - `SECRET_KEY`: A 64-character random string.
   - `ALLOWED_ORIGINS`: Your Vercel frontend URL.

### Frontend on Vercel
1. Import the repository into [Vercel](https://vercel.com).
2. Set **Root Directory:** `frontend`.
3. Framework Preset: **Vite**.
4. Add Environment Variable:
   - `VITE_API_BASE_URL`: `https://your-render-backend-url.onrender.com/api/v1`.
5. Deploy. `vercel.json` handles all client-side routing rewrites automatically.

---

## Architecture & License

- See [`ARCHITECTURE.md`](ARCHITECTURE.md) for system architecture details.
- **Note:** Default branch is currently `master`. Demo accounts listed above are for local/seeded testing only; change all credentials and set a strong `SECRET_KEY` before production use.
- **License:** MIT License — see [`LICENSE`](LICENSE).
