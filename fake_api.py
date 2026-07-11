def mock_patient_data(event_type):
    base = {
        "mr_no": "P/2425/052089",
        "amount": 1000
    }

    if event_type == "cash":
        base["cash"] = 1000

    elif event_type == "transfer":
        base["transfer"] = 1000

    elif event_type == "card":
        base["credit"] = 1000
        base["CardValidUntil"] = "2026-12-31"
        base["VoucherNum"] = "V123"

    elif event_type == "cash_card":
        base["cash"] = 500
        base["credit"] = 500
        base["CardValidUntil"] = "2026-12-31"
        base["VoucherNum"] = "V124"

    elif event_type == "card_transfer":
        base["credit"] = 400
        base["transfer"] = 600
        base["CardValidUntil"] = "2026-12-31"
        base["VoucherNum"] = "V125"

    elif event_type == "cash_transfer":
        base["cash"] = 300
        base["transfer"] = 700

    elif event_type == "all":
        base["cash"] = 300
        base["transfer"] = 300
        base["credit"] = 400
        base["CardValidUntil"] = "2026-12-31"
        base["VoucherNum"] = "V126"

    return base






def mock_config():
    return {
        "cash_d": {
            "CashAccount": "1014304",
            "DocCurrency": "INR"
        },
        "transfer_d": {
            "TransferAccount": "1014407",
            "DocCurrency": "INR"
        },
        "credit_d": {
            "CreditAcct": "1014404",
            "CreditCard":1
        }
    }

def mock_sap_response():
    return {
        "DocEntry": 12345,
        "DocNum": 67890,
        "CardCode": "P/2425/052089",
        "DocDate": "2026-03-13",
        "BPLID": 1
    }

if __name__ == "__main__":
    print(mock_patient_data("cash"))
    print(mock_patient_data("transfer"))
    print(mock_patient_data("card"))
    print(mock_patient_data("cash_card"))
    print(mock_patient_data("card_transfer"))
    print(mock_patient_data("cash_transfer"))
    print(mock_patient_data("all"))