import requests
import json
import os
from config import settings
from datetime import datetime
from logger import logger

OUTPUT_FOLDER = "output"
DATE_FORMAT = "%Y-%m-%d"
API_DATE_FORMAT = "%d-%m-%Y"

PATIENT_FIELDS = [
    "mr_no", "name", "discount", "discount_amount", "cash_amount",
    "payment_mode", "payment_amount", "payment_mode_amount", "total_amount",
    "card_last_4_digits", "card_transaction_id", "appointment_datetime",
    "booking_date", "payment_status", "other_transaction_id", "company_id",
    "appointment_number", "doctor_name",
]


def call_api(page: int = 1, date: str = None) -> list:
    """Fetch a single page of patient data from the EMR API."""
    booking_date = date or datetime.now().strftime(API_DATE_FORMAT)
    params = {
        "token": settings.emr_token,
        "booking_date": booking_date,
        "page": page,
    }

    try:
        response = requests.get(settings.emr_url, params=params, timeout=10)
        response.raise_for_status()

        body = response.json()
        data = body.get("data")

        if not data:
            logger.info(f"No data on page {page} — end of results.")
            return []

        page_info = body.get("page_details", [{}])[0]
        logger.info(
            f"Page {page_info.get('current_page', page)}: "
            f"fetched {page_info.get('current_records', len(data))} patients."
        )
        return data

    except requests.HTTPError as e:
        logger.error(f"HTTP error on page {page}: {e}")
    except requests.RequestException as e:
        logger.error(f"Request failed on page {page}: {e}")
    except ValueError as e:
        logger.error(f"Failed to parse JSON on page {page}: {e}")

    return []


def fetch_all_patients(date: str = None) -> list:
    """Paginate through the API and collect all patient records."""
    all_patients, page = [], 1

    while True:
        batch = call_api(page, date)
        if not batch:
            break
        all_patients.extend(batch)
        page += 1

    logger.info(f"Total patients fetched: {len(all_patients)}")
    return all_patients


def filter_patients(patients: list) -> list:
    """Keep only completed payments with a positive total amount."""
    filtered = [
        p for p in patients
        if p.get("payment_status") == "completed" and (p.get("total_amount") or 0) > 0
    ]

    total_amount = sum(p.get("total_amount") or 0 for p in filtered)
    total_paid = sum(
        (p.get("payment_mode_amount") or 0) + (p.get("cash_amount") or 0)
        for p in filtered
    )
    logger.info(
        f"Patients after filter: {len(filtered)} | "
        f"Total amount: {total_amount} | Total paid: {total_paid}"
    )
    return filtered


def extract_fields(patient: dict) -> dict:
    """Pull only the required fields from a patient record."""
    record = {field: patient.get(field, "") for field in PATIENT_FIELDS}

    for numeric_field in (
        "discount", "discount_amount", "cash_amount",
        "payment_amount", "payment_mode_amount", "total_amount",
    ):
        record[numeric_field] = patient.get(numeric_field, 0)

    return record


def save_to_json(data: list) -> str:
    """Save patient records to a dated JSON file and return the file path."""
    os.makedirs(OUTPUT_FOLDER, exist_ok=True)
    file_path = os.path.join(OUTPUT_FOLDER, f"collection_{datetime.now().strftime(DATE_FORMAT)}.json")

    with open(file_path, "w") as f:
        json.dump(data, f, indent=4)

    logger.info(f"Saved {len(data)} records to {file_path}")
    return file_path


def transform_payment(record: dict) -> dict:
    """
    Convert a patient record into a flat payment summary.

    Payment mode logic:
      - cash_amount    : always from cash_amount field
      - transfer_amount: payment_mode == "upi"   and payment_mode_amount > 0
      - card_amount    : payment_mode == "cards" and payment_mode_amount > 0
    """
    payment_mode = (record.get("payment_mode") or "").lower()
    payment_mode_amount = record.get("payment_mode_amount") or 0

    is_upi = payment_mode == "upi"
    is_card = payment_mode == "cards"

    transfer_amount = payment_mode_amount if is_upi else None
    card_amount = payment_mode_amount if is_card else None

    return {
        "appointment_number": record.get("appointment_number") or None,
        "doctor_name":        record.get("doctor_name")        or None,
        "mr_no":              record.get("mr_no")              or None,
        "date":               record.get("booking_date")       or None,
        "total_amount":       record.get("total_amount")       or None,
        "cash_amount":        record.get("cash_amount")        or None,
        "transfer_amount":    transfer_amount if (transfer_amount and transfer_amount > 0) else None,
        "transaction_id":     record.get("other_transaction_id") or None if is_upi else None,
        "card_amount":        card_amount if (card_amount and card_amount > 0) else None,
        "card_number":        record.get("card_last_4_digits")  or None if is_card else None,
        "card_transaction_id": record.get("card_transaction_id") or None if is_card else None,
    }


def branch_split(records: list) -> dict:
    filtered = filter_patients(records)
    branch_map: dict[str, list] = {}

    for record in filtered:
        company_id = record.get("company_id")
        extracted = extract_fields(record)
        transformed = transform_payment(extracted)

        if company_id not in branch_map:
            branch_map[company_id] = []

        branch_map[company_id].append(transformed)

    return branch_map


def save_payments_json(payments: dict) -> str:
    """Save transformed payment records to output/payments_YYYY-MM-DD.json"""
    os.makedirs(OUTPUT_FOLDER, exist_ok=True)
    file_path = os.path.join(OUTPUT_FOLDER, f"payments_{datetime.now().strftime(DATE_FORMAT)}.json")

    with open(file_path, "w") as f:
        json.dump(payments, f, indent=4)

    total_records = sum(len(v) for v in payments.values())
    logger.info(f"Saved {total_records} payment records across {len(payments)} companies to {file_path}")
    return file_path


def get_data(date: str = None) -> dict:
    """Main pipeline: fetch → filter → transform → save. Pass date as DD-MM-YYYY to reprocess a past day."""
    patients = fetch_all_patients(date)
    branch_split_data = branch_split(patients)
    save_payments_json(branch_split_data)
    return branch_split_data


if __name__ == "__main__":
    get_data()