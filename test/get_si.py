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

    response=session.get(url+"Invoices?$top=5")

    print(response.status_code)
    print(response.text)
    if response.status_code == 200:
        data= response.json()
        with open(os.path.join(folder,"invoices_top5.json"),"w") as f:
            json.dump(data,f,indent=4)



if __name__ == "__main__":
    test_get_quotation()