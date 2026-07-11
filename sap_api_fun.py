import requests
import urllib3
from config import settings
from logger import logger
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from datetime import datetime


# Disable SSL warning since verify=False is used
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


class SAPAuthError(Exception):
    """Raised when SAP authentication fails"""
    pass


class SAPRequestError(Exception):
    """Raised when SAP request fails"""
    pass


class SAPResponse:
    def __init__(self, success: bool, data=None, error=None, status_code=None):
        self.success = success
        self.data = data
        self.error = error
        self.status_code = status_code

    def to_dict(self):
        return {
            "success": self.success,
            "data": self.data,
            "error": self.error,
            "status_code": self.status_code
        }


class SAPAPI:
    def __init__(self, company_db=None, username=None, password=None):
        self.base_url = settings.sap_base_url
        self.company_db = company_db
        self.username = username 
        self.password = password

        self.session = requests.Session()
        self.session.verify = False  # as requested

        retry_strategy = Retry(
            total=5,
            read=5,
            connect=5,
            backoff_factor=2,
            status_forcelist=[412, 500, 502, 503, 504],
            allowed_methods=["GET", "POST", "PATCH", "PUT"],
            raise_on_status=False
        )

        adapter = HTTPAdapter(max_retries=retry_strategy)
        self.session.mount("https://", adapter)
        self.session.mount("http://", adapter)

        self.logged_in = False
        self.login_time = None

        logger.info("SAPAPI initialized with retry strategy")

    # ==========================
    # Core Request Handler
    # ==========================
    def _request(self, method, endpoint, retry_auth=True, **kwargs):
        url = self.base_url + endpoint

        # Always enforce timeout
        kwargs.setdefault("timeout", 20)

        logger.debug(f"{method} Request -> {url}")
        logger.debug(f"Payload - > {kwargs.get('json', {})}")

        try:
            response = self.session.request(method, url, **kwargs)

            logger.debug(f"Response Status -> {response.status_code}")

            # Handle session expiration automatically
            if response.status_code == 401 and retry_auth:
                logger.warning("Session expired. Re-authenticating...")
                self.login()
                return self._request(method, endpoint, retry_auth=False, **kwargs)

            return response

        except requests.RequestException as e:
            logger.exception(f"Request failed -> {url}")
            raise SAPRequestError(str(e))

    # ==========================
    # Login
    # ==========================
    def login(self):
        payload = {
            "CompanyDB": self.company_db,
            "UserName": self.username,
            "Password": self.password
        }

        logger.info("Logging in to SAP B1 Service Layer")

        response = self.session.post(
            self.base_url + "Login",
            json=payload,
            timeout=20
        )

        if response.status_code == 200:
            self.logged_in = True
            self.login_time = datetime.now()
            logger.info("SAP Login Successful")
            return SAPResponse(True, data="Login successful", status_code=200)

        logger.error(f"Login Failed -> {response.text}")
        raise SAPAuthError(f"Login failed: {response.text}")

    # ==========================
    # Logout
    # ==========================
    def logout(self):
        logger.info("Logging out from SAP")

        response = self._request("POST", "Logout")

        if response.status_code == 204:
            self.logged_in = False
            logger.info("Logout successful")
            return SAPResponse(True, data="Logout successful", status_code=204)

        logger.error(f"Logout failed -> {response.text}")
        return SAPResponse(False, error=response.text, status_code=response.status_code)

    # ==========================
    # Generic GET
    # ==========================
    def get(self, endpoint, params=None):

        if not self.logged_in:
            self.login()

        response = self._request(
            "GET",
            endpoint,
            params=params
        )

        if response.ok:
            return SAPResponse(True, data=response.json(), status_code=response.status_code)

        return SAPResponse(
            False,
            error=response.text,
            status_code=response.status_code
        )

    def post(self, endpoint, payload):

        if not self.logged_in:
            self.login()

        response = self._request(
            "POST",
            endpoint,
            json=payload
        )

        if response.ok:
            return SAPResponse(True, data=response.json(), status_code=response.status_code)

        return SAPResponse(
            False,
            error=response.text,
            status_code=response.status_code
        )

    # ==========================
    # Generic PATCH
    # ==========================
    def patch(self, endpoint, payload):

        if not self.logged_in:
            self.login()

        response = self._request(
            "PATCH",
            endpoint,
            json=payload
        )

        if response.ok:
            return SAPResponse(True, data=response.json(), status_code=response.status_code)

        return SAPResponse(
            False,
            error=response.text,
            status_code=response.status_code
        )


if __name__ == "__main__":
    sap_api = SAPAPI()
    try:
        login_response = sap_api.login()
        print(login_response.to_dict())
    except SAPAuthError as e:
        print(f"Authentication failed: {e}")