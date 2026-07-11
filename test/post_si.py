import requests
import json
import os


def test_get_quotation():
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

    payload = {
        "CardCode": "P/2425/052089",
        "DocDate": "2026-03-13",
        "DocDueDate": "2026-03-13",
        "BPL_IDAssignedToInvoice": 1,
        "NumAtCard": "OPC/24-25/36893",
        "U_Doctor": "SH",
        "DocumentLines": [
            {
                "ItemCode": "OPDCC",
                "Quantity": 1,
                "UnitPrice": 1400,
                "WarehouseCode": "PMP00",
            }
        ]
    }

    response = session.post(url + "Invoices", json=payload)

    print(response.status_code)
    if response.status_code == 201:
        data= response.json()
        with open(os.path.join(folder,"si_response.json"),"w") as f:
            json.dump(data,f,indent=4)


    

    



if __name__ == "__main__":
    test_get_quotation()