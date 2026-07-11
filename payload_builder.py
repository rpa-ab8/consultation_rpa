from datetime import datetime
from logger import logger


class payload_builder:

    def __init__(self):
        pass

    def _today(self):
        return datetime.now().strftime('%Y-%m-%d')

    def _safe_get(self, data, key, default=None):
        return data.get(key, default) if data else default
    
    def _clean_payload(self, payload):
        if isinstance(payload, dict):
            cleaned = {
                k: self._clean_payload(v)
                for k, v in payload.items()
                if v is not None
            }
            return {
                k: v for k, v in cleaned.items()
                if v not in ({}, [])
            }

        elif isinstance(payload, list):
            cleaned_list = [
                self._clean_payload(item)
                for item in payload
                if item is not None
            ]
            return [
                item for item in cleaned_list
                if item not in ({}, [])
            ]

        else:
            return payload

    def sale_invoice_payload(self, json_data, **kwargs):
        mr_no = self._safe_get(json_data, "mr_no")
        total = self._safe_get(json_data, "total_amount")
        logger.debug(f"Building SI payload | MR={mr_no} | amount={total} | kwargs={list(kwargs.keys())}")

        today = self._today()

        payload = {
            "CardCode": None,
            "DocDate": today,
            "DocDueDate": today,
            "BPL_IDAssignedToInvoice": None,
            "NumAtCard": None,
            "U_Doctor": None,
            "DocumentLines": [
                {
                    "ItemCode": "OPDCC",
                    "Quantity": 1,
                    "UnitPrice": None,
                    "WarehouseCode": "PMP00",
                }
            ]
        }

        payload["CardCode"] = mr_no
        payload["DocumentLines"][0]["UnitPrice"] = total

        for key, value in kwargs.items():
            if key in payload:
                payload[key] = value
            elif key in payload["DocumentLines"][0]:
                payload["DocumentLines"][0][key] = value

        cleaned = self._clean_payload(payload)
        logger.debug(f"SI payload built | CardCode={cleaned.get('CardCode')} | NumAtCard={cleaned.get('NumAtCard')} | Doctor={cleaned.get('U_Doctor')}")
        return cleaned

    def incoming_payment_payload(self, json_data, **kwargs):
        mr_no = self._safe_get(json_data, "mr_no")
        logger.debug(
            f"Building IP payload | MR={mr_no} | "
            f"cash={json_data.get('cash_amount')} | "
            f"transfer={json_data.get('transfer_amount')} | "
            f"card={json_data.get('card_amount')}"
        )

        today = self._today()

        payload = {
            "CardCode": None,
            "DocDate": today,
            "BPLID": None,
            "CashAccount": None,
            "DocCurrency": None,
            "CashSum": None,
            "TransferAccount": None,
            "TransferSum": None,
            "PaymentInvoices": [
                {
                    "DocEntry": None,
                    "DocNum": None
                }
            ],
            "PaymentCreditCards": [
                {
                    "CreditCard": None,
                    "CreditAcct": None,
                    "CardValidUntil": None,
                    "VoucherNum": None,
                    "CreditSum": None
                }
            ]
        }

        # ✅ Required mapping
        payload["CardCode"] = self._safe_get(json_data, "mr_no")

        # ✅ Dynamic update
        for key, value in kwargs.items():
            if key in payload:
                payload[key] = value
            elif key in payload["PaymentInvoices"][0]:
                payload["PaymentInvoices"][0][key] = value

        # ✅ Payment logic (safe version)
        if json_data.get("total_amount") is not None:

            # CASH
            if json_data.get("cash_amount") is not None:
                cash_d = kwargs.get('cash_d', {})
                payload["CashSum"] = json_data.get("cash_amount", 0)
                payload["CashAccount"] = cash_d.get("CashAccount")
                payload["DocCurrency"] = cash_d.get("DocCurrency")

            # TRANSFER
            if json_data.get("transfer_amount") is not None:
                transfer_d = kwargs.get('transfer_d', {})
                payload["TransferSum"] = json_data.get("transfer_amount", 0)
                payload["TransferAccount"] = transfer_d.get("TransferAccount")
                payload["DocCurrency"] = transfer_d.get("DocCurrency")

            # CREDIT
            if json_data.get("card_amount") is not None:
                credit_d = kwargs.get('credit_d', {})
                payload["PaymentCreditCards"][0]["CreditSum"] = json_data.get("card_amount", 0)
                payload["PaymentCreditCards"][0]["CreditAcct"] = credit_d.get("CreditAcct")
                payload["PaymentCreditCards"][0]["CardValidUntil"] = json_data.get("CardValidUntil")
                payload["PaymentCreditCards"][0]["VoucherNum"] = json_data.get("card_number")
                payload["PaymentCreditCards"][0]["CreditCard"] = credit_d.get("CreditCard")  # Assuming '1' is a valid credit card code

        cleaned = self._clean_payload(payload)
        logger.debug(
            f"IP payload built | CardCode={cleaned.get('CardCode')} | "
            f"CashSum={cleaned.get('CashSum')} | "
            f"TransferSum={cleaned.get('TransferSum')} | "
            f"DocEntry={cleaned.get('PaymentInvoices', [{}])[0].get('DocEntry')}"
        )
        return cleaned