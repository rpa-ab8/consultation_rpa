# SAP Consultation Fee Automation

Automates the daily posting of outpatient consultation fees from the hospital EMR (Odoo) into SAP Business One. For each completed appointment payment, the system creates a **Sales Invoice (SI)** and an **Incoming Payment (IP)** in SAP, then saves an audit trail to dated JSON files.

---

## Table of Contents

1. [Architecture Overview](#1-architecture-overview)
2. [Project Structure](#2-project-structure)
3. [Prerequisites](#3-prerequisites)
4. [Installation](#4-installation)
5. [Configuration](#5-configuration)
6. [Database Schema](#6-database-schema)
7. [Module Reference](#7-module-reference)
8. [Data Flow](#8-data-flow)
9. [Running the Application](#9-running-the-application)
10. [Output Files](#10-output-files)
11. [Logging](#11-logging)
12. [Error Handling & Retry Strategy](#12-error-handling--retry-strategy)
13. [Payment Method Logic](#13-payment-method-logic)

---

## 1. Architecture Overview

```
┌─────────────────────┐        ┌──────────────────────┐
│   Odoo EMR API      │        │   PostgreSQL DB       │
│  (Patient Records)  │        │  (Config / Mapping)   │
└────────┬────────────┘        └──────────┬───────────┘
         │ paginated JSON                  │ branch, accounts,
         │ appointment + payment           │ doctor mapping
         ▼                                 ▼
┌────────────────────────────────────────────────────┐
│                     main.py                        │
│  ┌──────────────┐   ┌───────────┐  ┌───────────┐  │
│  │  emr_api.py  │   │table_     │  │payload_   │  │
│  │  fetch+      │   │handling   │  │builder    │  │
│  │  transform   │   │.py (DAO)  │  │.py        │  │
│  └──────────────┘   └───────────┘  └───────────┘  │
└───────────────────────────┬────────────────────────┘
                            │ SI + IP payloads
                            ▼
                 ┌──────────────────────┐
                 │  SAP B1 Service Layer│
                 │  POST /Invoices      │
                 │  POST /IncomingPay.. │
                 └──────────────────────┘
                            │
                            ▼
                    output/*.json  +  logs/app.log
```

---

## 2. Project Structure

```
sap_consultation_fee_auto/
│
├── main.py               # Entry point — orchestrates the full workflow
├── config.py             # Pydantic settings loaded from .env
├── logger.py             # Shared rotating logger (logs/app.log)
├── database.py           # SQLAlchemy engine, session factory, create_all
├── models.py             # ORM table definitions
│
├── emr_api.py            # EMR API client: fetch, filter, transform, save
├── sap_api_fun.py        # SAP B1 Service Layer REST client with retry
├── payload_builder.py    # Builds SI and IP JSON payloads for SAP
├── table_handling.py     # DAO — all database read/write operations
│
├── fake_api.py           # Mock patient records for offline testing
├── test.py               # Validation: compares Excel export vs JSON
│
├── .env                  # Secrets and connection strings (not committed)
├── requirement.txt       # Python dependencies
│
├── test/                 # Standalone SAP endpoint test scripts
│   ├── get_bp.py         # Fetch Business Partners
│   ├── get_si.py         # Fetch Sales Invoices
│   ├── get_ip.py         # Fetch Incoming Payments
│   ├── post_si.py        # Post a test Sales Invoice
│   └── post_ip.py        # Post a test Incoming Payment
│
├── output/               # Generated at runtime
│   ├── si_payload.json           # All SI payloads for today's run
│   ├── ip_payload.json           # All IP payloads for today's run
│   ├── collection_YYYY-MM-DD.json  # Raw EMR records
│   └── payments_YYYY-MM-DD.json    # Transformed payment records
│
└── logs/
    └── app.log           # Rotating application log (5 MB × 5 backups)
```

---

## 3. Prerequisites

| Requirement | Version |
|---|---|
| Python | 3.10 + |
| PostgreSQL | 13 + |
| SAP Business One | Service Layer enabled |
| Network access | SAP server `103.98.12.27:50000` and EMR `odoo.abatemr.com` |

---

## 4. Installation

```bash
# Clone / copy the project
cd sap_consultation_fee_auto

# Create and activate virtual environment
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # Linux / macOS

# Install dependencies
pip install -r requirement.txt
```

Database tables are created automatically on first run via `Base.metadata.create_all()` in `database.py`.

---

## 5. Configuration

All configuration is read from a `.env` file in the project root.

```env
# SAP Business One - Service Layer
SAP_COMPANY_DB=PRUDENTIAL          # SAP company database name
SAP_USERNAME=manager               # SAP login user
SAP_PASSWORD=Admin@1993            # SAP login password

# PostgreSQL - Configuration Database
DB_USER=postgres
DB_PASS=root0305
DB_HOST=localhost
DB_PORT=5432
DB_NAME=consutation_rpa

# Odoo EMR API
EMR_TOKEN=<your_api_token>
EMR_URL=https://odoo.abatemr.com/api/patient_list/get
```

> **Note:** The `.env` file contains credentials and must never be committed to version control.

Settings are loaded in [`config.py`](config.py) via Pydantic `BaseSettings`. A singleton `settings` object is available throughout the app:

```python
from config import settings
print(settings.emr_url)
```

---

## 6. Database Schema

The PostgreSQL database stores all configuration needed to map EMR data to SAP. It is **not** a transactional database — it holds reference data only.

### `companies`
| Column | Type | Description |
|---|---|---|
| id | Integer (PK) | Auto-increment |
| name | String | Hospital / company name |
| sap_company_db | String | SAP company DB identifier |
| UserName | String | SAP login user for this company |
| Password | String | SAP login password for this company |
| active | Boolean | Soft-disable flag |
| created_at | DateTime | Auto-set on insert |

### `branches`
| Column | Type | Description |
|---|---|---|
| id | Integer (PK) | Auto-increment |
| company_id | FK → companies | Parent company |
| name | String | Branch name |
| bp_code | Integer | SAP Business Partner ID (`BPL_IDAssignedToInvoice`) |
| emr_code | Integer | EMR `company_id` — used to match incoming records |
| emr_name | String | EMR branch display name |
| active | Boolean | Soft-disable flag |
| created_at | DateTime | Auto-set on insert |

### `locations`
| Column | Type | Description |
|---|---|---|
| id | Integer (PK) | Auto-increment |
| company_id | FK → companies | Parent company |
| branch_id | FK → branches (nullable) | Branch scope |
| location_code | Integer | SAP warehouse / location code |

### `series_no`
| Column | Type | Description |
|---|---|---|
| id | Integer (PK) | Auto-increment |
| company_id | FK → companies | Parent company |
| branch_id | FK → branches (nullable) | Branch scope |
| series_code | Integer | SAP document series |

### `sap_accounts`
| Column | Type | Description |
|---|---|---|
| id | Integer (PK) | Auto-increment |
| company_id | FK → companies | Parent company |
| branch_id | FK → branches (nullable) | Branch scope |
| cash_account | Integer | SAP GL account for cash receipts |
| doc_currency | String | Document currency (e.g. `INR`) |
| transfer_account | Integer | SAP GL account for UPI / bank transfers |
| credit_account | Integer | SAP GL account for credit card |
| credit_card | Integer | SAP credit card code |

### `doctor_mapping`
| Column | Type | Description |
|---|---|---|
| id | Integer (PK) | Auto-increment |
| created_at | DateTime | Auto-set on insert |
| doctor_name | String | Full doctor name as it appears in EMR |
| doctor_code | String | Short code posted to SAP field `U_Doctor` |

**Current doctor codes:**

| Doctor Name | Code |
|---|---|
| Dr. Rammia R | RR |
| Dr. Syed Faris | SF |
| Dr. Divya Menon | DM |
| Dr. Muhemmed Swadique | MS |
| Dr. Reshma Padmaram | RP |
| Dr. Hameed Obedulla | HO |
| Dr. Juleena M | JM |
| Dr. Abdul Shameer S | ASH |
| Dr. Shaji Hussain | SH |
| Dr. Safarulla M A | SMA |
| Dr. LAKSHMI E | LK |
| Dr. Mohamed Faheem P K | MF |
| Dr. Rajesh P | RJP |
| Dr. AZHAR MOHAMMED | AZM |
| Dr. Asif Ali | AS |
| Dr. Pradhosh | PM |

---

## 7. Module Reference

### `config.py`
Loads all environment variables using Pydantic `BaseSettings`. Provides a `db_url()` method that constructs the PostgreSQL connection string.

```python
from config import settings
settings.emr_url        # EMR endpoint
settings.db_url()       # postgresql://user:pass@host:port/db
```

---

### `logger.py`
Configures a single named logger `sap_service` shared across all modules. Writes to both the console and a rotating file.

| Setting | Value |
|---|---|
| Log file | `logs/app.log` |
| Max file size | 5 MB |
| Backup count | 5 |
| Default level | DEBUG |
| Format | `TIMESTAMP \| LEVEL \| filename:line \| message` |

Import in any module:
```python
from logger import logger
logger.info("...")
logger.error("...", exc_info=True)
```

---

### `database.py`
Creates the SQLAlchemy engine and session factory. Calls `Base.metadata.create_all()` on import — any model added to `models.py` will have its table created automatically on the next run.

```python
from database import sesion_lo
db = sesion_lo()
```

Connection pool settings: `pool_size=20`, `max_overflow=30`, `pool_timeout=60`, `pool_pre_ping=True`.

---

### `models.py`
Defines all six SQLAlchemy ORM models. Relationships are declared with `back_populates` for two-way navigation (e.g. `branch.company`, `company.branches`).

---

### `emr_api.py`
Fetches and transforms patient appointment records from the Odoo EMR REST API.

| Function | Description |
|---|---|
| `call_api(page)` | Fetches a single paginated page from the EMR endpoint |
| `fetch_all_patients()` | Paginates until no data is returned; returns all records |
| `filter_patients(patients)` | Keeps only `payment_status == "completed"` with `total_amount > 0` |
| `extract_fields(patient)` | Pulls the 18 required fields; defaults numeric fields to `0` |
| `transform_payment(record)` | Converts raw record into flat payment dict with `cash_amount`, `transfer_amount`, `card_amount` |
| `branch_split(records)` | Filters, extracts, transforms and groups records by `company_id` |
| `save_to_json(data)` | Saves raw records to `output/collection_YYYY-MM-DD.json` |
| `save_payments_json(payments)` | Saves transformed records to `output/payments_YYYY-MM-DD.json` |
| `get_data()` | Main pipeline: calls all of the above in order; returns branch-grouped dict |

EMR records are fetched for **today's date** (`booking_date = DD-MM-YYYY`).

---

### `sap_api_fun.py`
REST client for the SAP Business One Service Layer.

**Class: `SAPAPI`**

```python
sap = SAPAPI(company_db="PRUDENTIAL", username="manager", password="Admin@1993")
sap.login()
response = sap.post("Invoices", payload)
response.success    # bool
response.data       # dict (parsed JSON)
response.error      # str or None
response.status_code
```

| Method | Description |
|---|---|
| `login()` | Authenticates and stores session cookie; raises `SAPAuthError` on failure |
| `logout()` | Ends the SAP session |
| `get(endpoint, params)` | GET request; auto-logins if not authenticated |
| `post(endpoint, payload)` | POST request; used for creating SI and IP |
| `patch(endpoint, payload)` | PATCH request; used for updates |
| `_request(method, endpoint, ...)` | Internal handler — enforces timeout, handles 401 re-auth |

**Retry strategy:** 5 retries, backoff factor 2, on HTTP `412 / 500 / 502 / 503 / 504`.

**Custom exceptions:**
- `SAPAuthError` — raised when login fails
- `SAPRequestError` — raised when the HTTP request itself fails (network error)

---

### `payload_builder.py`
Constructs the JSON payloads sent to SAP.

**Class: `payload_builder`**

#### `sale_invoice_payload(json_data, **kwargs)`
Builds the SAP Sales Invoice payload.

```python
payload = builder.sale_invoice_payload(
    record,
    BPL_IDAssignedToInvoice=1,   # Branch / BP ID
    NumAtCard="AP-12345",         # Appointment number
    U_Doctor="SF"                 # Doctor code
)
```

Key fields in output:

| SAP Field | Source |
|---|---|
| `CardCode` | `record["mr_no"]` — patient MR number |
| `DocDate` / `DocDueDate` | Today's date |
| `BPL_IDAssignedToInvoice` | Branch `bp_code` from DB |
| `NumAtCard` | Appointment number from EMR |
| `U_Doctor` | Doctor code from `doctor_mapping` table |
| `DocumentLines[0].ItemCode` | Hardcoded `"OPDCC"` |
| `DocumentLines[0].UnitPrice` | `record["total_amount"]` |
| `DocumentLines[0].WarehouseCode` | Hardcoded `"PMP00"` |

#### `incoming_payment_payload(json_data, **kwargs)`
Builds the SAP Incoming Payment payload and links it to the Sales Invoice via `DocEntry`.

| SAP Field | Source |
|---|---|
| `CardCode` | `record["mr_no"]` |
| `CashSum` | `record["cash_amount"]` |
| `CashAccount` | `sap_accounts.cash_account` from DB |
| `TransferSum` | `record["transfer_amount"]` (UPI) |
| `TransferAccount` | `sap_accounts.transfer_account` from DB |
| `PaymentCreditCards[0].CreditSum` | `record["card_amount"]` |
| `PaymentCreditCards[0].CreditAcct` | `sap_accounts.credit_account` from DB |
| `PaymentInvoices[0].DocEntry` | `DocEntry` from SI response |

`_clean_payload()` removes all `None` and empty `{}`/`[]` fields before returning.

---

### `table_handling.py`
Data Access Object (DAO) for all database queries.

**Class: `TableHandler`**

| Method | Description |
|---|---|
| `get_companys()` | Returns all company records |
| `get_company(id)` | Returns a single company by PK |
| `get_branch(**kwargs)` | Returns first branch matching kwargs (e.g. `emr_code=3`) |
| `get_branchs(**kwargs)` | Returns all branches matching kwargs |
| `get_branchs_by_company_id(id)` | Returns all branches for a company |
| `get_company_by_branch_id(id)` | Returns the company that owns a branch |
| `add_branch_to_company(...)` | Creates a new branch record |
| `add_sap_account(...)` | Creates a new SAP account record for a branch |
| `get_sap_accounts(**kwargs)` | Returns SAP account records |
| `sap_account_details(**kwargs)` | Returns structured account dict ready for payload builder |
| `get_doctor_code(doc_name)` | Looks up doctor short code by full name |

`sap_account_details()` returns:
```python
{
    "cash_d":     {"CashAccount": ..., "DocCurrency": ...},
    "transfer_d": {"TransferAccount": ..., "DocCurrency": ...},
    "credit_d":   {"CreditAcct": ..., "CreditCard": ...}
}
```

---

## 8. Data Flow

```
1. EMR API  ──►  fetch_all_patients()
                  │ paginate until empty
                  ▼
              filter_patients()
                  │ status=completed, total_amount > 0
                  ▼
              transform_payment()  ──►  save_payments_json()
                  │ cash / transfer / card split
                  ▼
              branch_split()
                  │ group by company_id
                  ▼
2. main.py  ──►  for each company_id:
                  │
                  ├─ get_branch(emr_code)          [DB lookup]
                  ├─ sap_account_details(branch_id) [DB lookup]
                  ├─ SAPAPI.login()
                  │
                  └─ for each record:
                      ├─ get_doctor_code(doctor_name) [DB lookup]
                      ├─ sale_invoice_payload()
                      ├─ SAPAPI.post("Invoices")  ──►  SAP
                      │                                 │ DocEntry, DocNum
                      │                                 ◄─────────────────
                      ├─ incoming_payment_payload()
                      │   (links to DocEntry from SI response)
                      └─ queue IP payload

3. Output   ──►  si_payload.json
                 ip_payload.json
                 logs/app.log
```

---

## 9. Running the Application

```bash
# Activate virtual environment
venv\Scripts\activate

# Run the full daily automation
python main.py
```

The application processes **today's date** automatically. It is intended to be run once per day (e.g. via Windows Task Scheduler or a cron job).

**Test scripts** (do not post to production SAP):
```bash
python test/get_bp.py     # List Business Partners
python test/get_si.py     # List Sales Invoices
python test/post_si.py    # Post a test Sales Invoice
python test/post_ip.py    # Post a test Incoming Payment
```

**Add a new doctor mapping:**
```python
python -c "
import database
from database import sesion_lo
from models import doctor_mapping
db = sesion_lo()
db.add(doctor_mapping(doctor_name='Dr. New Doctor', doctor_code='ND'))
db.commit()
db.close()
print('Done')
"
```

---

## 10. Output Files

All output is written to the `output/` directory.

| File | Created | Content |
|---|---|---|
| `collection_YYYY-MM-DD.json` | Each run | Raw filtered EMR patient records |
| `payments_YYYY-MM-DD.json` | Each run | Transformed payment records grouped by company |
| `si_payload.json` | Each run | All Sales Invoice payloads sent to SAP |
| `ip_payload.json` | Each run | All Incoming Payment payloads queued |

> `si_payload.json` and `ip_payload.json` are overwritten on each run. The dated files (`collection_*`, `payments_*`) accumulate daily.

---

## 11. Logging

Logs are written to both the console and `logs/app.log`.

**Format:**
```
2026-04-22 09:15:02,341 | INFO  | main.py:11     | SAP Consultation Fee Automation - START
2026-04-22 09:15:03,120 | INFO  | emr_api.py:39  | Page 1: fetched 42 patients.
2026-04-22 09:15:04,880 | INFO  | main.py:88     | SI CREATED | MR=MR00123 | DocEntry=5021 | DocNum=1042
2026-04-22 09:15:05,001 | ERROR | main.py:80     | SI FAILED | MR=MR00124 | HTTP=400 | Error: ...
```

**Log levels used:**

| Level | Used for |
|---|---|
| `DEBUG` | Payload contents, DB query results, individual field values |
| `INFO` | Workflow milestones, per-record processing, SI/IP success |
| `WARNING` | Missing mappings, branch not found, no accounts configured |
| `ERROR` | SAP API failures, DB errors, skipped records (with `exc_info=True`) |

**Rotation:** The log file rotates at 5 MB and keeps 5 backups (`app.log.1` … `app.log.5`).

---

## 12. Error Handling & Retry Strategy

**HTTP Retries (SAP API)**
- Retries up to 5 times on HTTP `412`, `500`, `502`, `503`, `504`
- Exponential backoff: `2^retry` seconds between attempts
- Applies to `GET`, `POST`, `PATCH`, `PUT`

**Session Expiry**
- On HTTP `401`, the client automatically re-authenticates once and retries the request
- If re-auth fails, `SAPAuthError` is raised

**Record-level errors**
- If a Sales Invoice fails to post, the record is logged as `SI FAILED` and skipped — no Incoming Payment is created for it
- Processing continues for the remaining records in the batch

**Database errors**
- All DB methods catch exceptions, log with `exc_info=True` (full traceback), and return `None` / `[]`
- Write operations (`add_sap_account`) call `db.rollback()` on failure

---

## 13. Payment Method Logic

A single patient record can have up to three payment components:

| Payment Type | EMR Source Field | Condition | SAP Target |
|---|---|---|---|
| Cash | `cash_amount` | `cash_amount > 0` | `CashSum` + `CashAccount` |
| UPI / Transfer | `payment_mode_amount` | `payment_mode == "upi"` | `TransferSum` + `TransferAccount` |
| Credit Card | `payment_mode_amount` | `payment_mode == "cards"` | `PaymentCreditCards[0].CreditSum` |

Mixed payments (e.g. part cash + part UPI) are supported. Fields with a `None` or `0` value are stripped from the payload by `_clean_payload()` before posting to SAP.

**GL Account mapping (branch-specific, stored in `sap_accounts` table):**

| Payment | SAP GL Account field |
|---|---|
| Cash | `cash_account` |
| Transfer / UPI | `transfer_account` |
| Credit Card | `credit_account` + `credit_card` code |
