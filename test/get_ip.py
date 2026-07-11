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
        "CompanyDB": "PRUDENTIAL",
        "UserName": "manager",
        "Password": "Admin@1993"
    }

    response = session.post(url + "Login", json=payload)
    print(response.status_code)

    all_payments = []
    skip = 0
    top = 20
    while len(all_payments) < 200:
        response = session.get(url + f"IncomingPayments?$top={top}&$orderby=DocEntry desc&$skip={skip}")
        print(f"Fetching with skip={skip}, status: {response.status_code}")
        if response.status_code == 200:
            data = response.json()
            payments = data.get('value', [])
            all_payments.extend(payments)
            if len(payments) < top:
                break  # No more data
            skip += top
        else:
            print(f"Error fetching data: {response.status_code}")
            break

    print(f"Total incoming payments fetched: {len(all_payments)}")
    if all_payments:
        with open(os.path.join(folder, "incoming_payments.json"), "w") as f:
            json.dump({"value": all_payments}, f, indent=4)



if __name__ == "__main__":
    test_get_quotation()