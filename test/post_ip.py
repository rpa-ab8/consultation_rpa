import requests
import json
import os


def test_post_only_cash():
    folder = "output"
    os.makedirs(folder, exist_ok=True)
    url =  "https://103.98.12.27:50000/b1s/v1/"

    session = requests.Session()
    session.verify = False 
    payload = {
        "CompanyDB": "ZTEST_PRUDENTIAL",
        "UserName": "manager",
        "Password": "Admin@1993"
    }

    response = session.post(url + "Login", json=payload)
    print(response.status_code)


    payload={
            "CardCode": "P/2425/052089",
            "DocDate": "2026-03-13",
            "BPLID": 1,
            "CashAccount": "1014304",
            "DocCurrency": "INR",
            "CashSum": 300,
            "PaymentInvoices": [
                {
                    "DocEntry": 444696,
                    "DocNum": 19917,
                }]
    }

    response=session.post(url+"IncomingPayments", json=payload)

    print(response.status_code)
    print(response.text)
    if response.status_code == 201:
        data= response.json()
        with open(os.path.join(folder,"response_ip_post_only_cash.json"),"w") as f:
            json.dump(data,f,indent=4)



def test_post_only_transfer():

    folder = "output"
    os.makedirs(folder, exist_ok=True)
    url =  "https://103.98.12.27:50000/b1s/v1/"

    session = requests.Session()
    session.verify = False 
    payload = {
        "CompanyDB": "ZTEST_PRUDENTIAL",
        "UserName": "manager",
        "Password": "Admin@1993"
    }

    response = session.post(url + "Login", json=payload)
    print(response.status_code)


    payload={
            "CardCode": "P/2425/052089",
            "DocDate": "2026-03-13",
            "BPLID": 1,
            "TransferAccount": "1014407",
            "TransferSum": 500,
            "PaymentInvoices": [
                {
                    "DocEntry": 444698,
                }]
    }

    response=session.post(url+"IncomingPayments", json=payload)

    print(response.status_code)
    print(response.text)
    if response.status_code == 201:
        data= response.json()
        with open(os.path.join(folder,"response_ip_post_only_transfer.json"),"w") as f:
            json.dump(data,f,indent=4)

def test_post_card_only():
    folder = "output"
    os.makedirs(folder, exist_ok=True)
    url =  "https://103.98.12.27:50000/b1s/v1/"

    session = requests.Session()
    session.verify = False 
    payload = {
        "CompanyDB": "ZTEST_PRUDENTIAL",
        "UserName": "manager",
        "Password": "Admin@1993"
    }

    response = session.post(url + "Login", json=payload)
    print(response.status_code)


    payload={
            "CardCode": "P/2425/052089",
            "DocDate": "2026-03-13",
            "BPLID": 1,
            "TaxDate": "2026-03-13",
            "PaymentInvoices": [
                {
                    "DocEntry": 444700,
                }],

            "PaymentCreditCards": [
                {
                    "CreditCard": 1,
                    "CreditAcct": "1014404",
                    "CardValidUntil": "2026-12-31T00:00:00Z",
                    "VoucherNum": "3556",
                    "CreditSum": 600
                }
            ]
    }

    response=session.post(url+"IncomingPayments", json=payload)

    print(response.status_code)
    print(response.text)
    if response.status_code == 201:
        data= response.json()
        with open(os.path.join(folder,"response_ip_post_only_card.json"),"w") as f:
            json.dump(data,f,indent=4)


def post_ip_all():
    folder = "output"
    os.makedirs(folder, exist_ok=True)
    url =  "https://103.98.12.27:50000/b1s/v1/"

    session = requests.Session()
    session.verify = False 
    payload = {
        "CompanyDB": "ZTEST_PRUDENTIAL",
        "UserName": "manager",
        "Password": "Admin@1993"
    }

    response = session.post(url + "Login", json=payload)
    print(response.status_code)


    payload={
            "CardCode": "P/2425/052089",
            "DocDate": "2026-03-13",
            "BPLID": 1,
            "CashAccount": "1014304",
            "DocCurrency": "INR",
            "CashSum": 300,
            "TransferAccount": "1014407",
            "TransferSum": 500,
            "PaymentInvoices": [
                {
                    "DocEntry": 444702,
                }],

            "PaymentCreditCards": [
                {
                    "CreditCard": 1,
                    "CreditAcct": "1014404",
                    "CardValidUntil": "2026-12-31T00:00:00Z",
                    "VoucherNum": "3556",
                    "CreditSum": 600
                }
            ]
    }

    response=session.post(url+"IncomingPayments", json=payload)

    print(response.status_code)
    print(response.text)
    if response.status_code == 201:
        data= response.json()
        with open(os.path.join(folder,"response_ip_post_all.json"),"w") as f:
            json.dump(data,f,indent=4)

if __name__ == "__main__":
    #test_post_only_cash()
    #test_post_only_transfer()
    #test_post_card_only()
    post_ip_all()