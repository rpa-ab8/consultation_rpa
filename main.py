from table_handling import TableHandler
from sap_api_fun import SAPAPI, SAPAuthError
from emr_api import get_data
from payload_builder import payload_builder
from logger import logger
import os
import json

OUTPUT_FOLDER = "output"


def process_record(
    record: dict,
    builder: payload_builder,
    sap: SAPAPI,
    bpi: int,
    sap_account: dict,
    table_handler: TableHandler,
) -> tuple[dict, dict | None]:
    """Build and post SI for one record. Returns (si_payload, ip_payload or None on failure)."""
    ap_code = record.get("appointment_number")
    mr_no = record.get("mr_no")
    doctor_code = table_handler.get_doctor_code(record.get("doctor_name"))

    logger.info(
        f"MR={mr_no} | Appt={ap_code} | "
        f"Doctor={record.get('doctor_name')} ({doctor_code}) | "
        f"Amount={record.get('total_amount')}"
    )

    si_payload = builder.sale_invoice_payload(
        record,
        BPL_IDAssignedToInvoice=bpi,
        NumAtCard=ap_code,
        U_Doctor=doctor_code,
    )

    si_res = sap.post(endpoint="Invoices", payload=si_payload)

    if not si_res.success:
        logger.error(
            f"SI FAILED | MR={mr_no} | Appt={ap_code} | "
            f"HTTP={si_res.status_code} | Error: {si_res.error}"
        )
        return si_payload, None

    doc_entry = si_res.data.get("DocEntry")
    doc_num = si_res.data.get("DocNum")
    logger.info(f"SI CREATED | MR={mr_no} | DocEntry={doc_entry} | DocNum={doc_num}")

    si_response = {
        "DocEntry":  doc_entry,
        "DocNum":    doc_num,
        "CardCode":  si_res.data.get("CardCode"),
        "DocDate":   si_res.data.get("DocDate"),
        "DocDueDate": si_res.data.get("DocDueDate"),
        "BPLID":     si_res.data.get("BPL_IDAssignedToInvoice"),
    }

    ip_payload = builder.incoming_payment_payload(record, **{**sap_account, **si_response})
    logger.debug(f"IP payload queued | MR={mr_no} | DocEntry={doc_entry}")
    return si_payload, ip_payload


def process_company(
    company_id: str,
    records: list,
    table_handler: TableHandler,
    builder: payload_builder,
) -> tuple[list, list, int, int]:
    """Process all records for one EMR company. Returns (si_list, ip_list, success, failed)."""
    si_list, ip_list = [], []
    success, failed = 0, 0

    logger.info(f"--- Processing company_id={company_id} | {len(records)} record(s) ---")

    branch = table_handler.get_branch(emr_code=int(company_id))
    if not branch:
        logger.error(f"Skipping company_id={company_id}: branch not found in DB")
        return si_list, ip_list, success, failed

    sap_account = table_handler.sap_account_details(branch)
    company = branch.company

    logger.info(
        f"Company: {company.name} | SAP DB: {company.sap_company_db} | "
        f"Branch: {branch.name} | BP Code: {branch.bp_code}"
    )

    sap = SAPAPI(
        company_db=company.sap_company_db,
        username=company.UserName,
        password=company.Password,
    )

    try:
        sap.login()

        for i, record in enumerate(records, start=1):
            logger.info(f"[{i}/{len(records)}]")
            si_payload, ip_payload = process_record(
                record, builder, sap, branch.bp_code, sap_account, table_handler
            )
            si_list.append(si_payload)
            if ip_payload:
                ip_list.append(ip_payload)
                success += 1
            else:
                failed += 1

    except SAPAuthError as e:
        logger.error(f"SAP authentication failed for company '{company.name}': {e}")
    finally:
        sap.logout()

    return si_list, ip_list, success, failed


def run():
    logger.info("=" * 60)
    logger.info("SAP Consultation Fee Automation - START")
    logger.info("=" * 60)

    os.makedirs(OUTPUT_FOLDER, exist_ok=True)

    table_handler = TableHandler()
    builder = payload_builder()

    logger.info("Fetching data from EMR API...")
    data = get_data()
    logger.info(f"EMR data fetched: {len(data)} company group(s)")

    all_si: list = []
    all_ip: list = []
    total_success, total_failed = 0, 0

    for company_id, records in data.items():
        si_list, ip_list, success, failed = process_company(
            company_id, records, table_handler, builder
        )
        all_si.extend(si_list)
        all_ip.extend(ip_list)
        total_success += success
        total_failed += failed

    table_handler.close()

    si_path = os.path.join(OUTPUT_FOLDER, "si_payload.json")
    ip_path = os.path.join(OUTPUT_FOLDER, "ip_payload.json")

    with open(si_path, "w") as f:
        json.dump({"data": all_si}, f, indent=4)
    with open(ip_path, "w") as f:
        json.dump({"data": all_ip}, f, indent=4)

    logger.info(f"SI payloads saved -> {si_path}")
    logger.info(f"IP payloads saved -> {ip_path}")
    logger.info("=" * 60)
    logger.info(
        f"DONE | SI created: {total_success} | "
        f"SI failed: {total_failed} | IP queued: {len(all_ip)}"
    )
    logger.info("=" * 60)


if __name__ == "__main__":
    run()