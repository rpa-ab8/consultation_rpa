from models import Company, Branch, location, series_no, sap_account, doctor_mapping
from database import sesion_lo
from logger import logger


class TableHandler:
    def __init__(self):
        self.db = sesion_lo()
        self._doctor_cache: dict[str, str] = self._load_doctor_cache()

    def close(self):
        self.db.close()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _load_doctor_cache(self) -> dict[str, str]:
        try:
            doctors = self.db.query(doctor_mapping).all()
            cache = {d.doctor_name: d.doctor_code for d in doctors}
            logger.info(f"Doctor cache loaded: {len(cache)} entries")
            return cache
        except Exception as e:
            logger.error(f"Failed to load doctor cache: {e}", exc_info=True)
            return {}

    # ------------------------------------------------------------------
    # Company
    # ------------------------------------------------------------------

    def get_companys(self):
        try:
            companies = self.db.query(Company).all()
            logger.debug(f"Fetched {len(companies)} companies")
            return companies
        except Exception as e:
            logger.error(f"Failed to fetch companies: {e}", exc_info=True)
            return []

    def get_company(self, id):
        try:
            c1 = self.db.query(Company).filter_by(id=id).first()
            if c1:
                logger.debug(f"Fetched company id={id}: {c1.name}")
            else:
                logger.warning(f"Company id={id} not found")
            return c1
        except Exception as e:
            logger.error(f"Failed to fetch company id={id}: {e}", exc_info=True)
            return None

    # ------------------------------------------------------------------
    # Branch
    # ------------------------------------------------------------------

    def get_branch(self, **kwargs):
        try:
            branch = self.db.query(Branch).filter_by(**kwargs).first()
            if branch:
                logger.debug(f"Fetched branch {kwargs}: id={branch.id}, name={branch.name}")
            else:
                logger.warning(f"Branch not found for filter: {kwargs}")
            return branch
        except Exception as e:
            logger.error(f"Failed to fetch branch {kwargs}: {e}", exc_info=True)
            return None

    def get_branchs(self, **kwargs):
        try:
            branchs = self.db.query(Branch).filter_by(**kwargs).all()
            logger.debug(f"Fetched {len(branchs)} branches for filter: {kwargs}")
            return branchs
        except Exception as e:
            logger.error(f"Failed to fetch branches {kwargs}: {e}", exc_info=True)
            return []

    def get_branchs_by_company_id(self, company_id):
        try:
            company = self.db.query(Company).filter_by(id=company_id).first()
            if company:
                logger.debug(f"Fetched {len(company.branches)} branches for company_id={company_id}")
                return company.branches
            logger.warning(f"Company id={company_id} not found")
            return []
        except Exception as e:
            logger.error(f"Failed to fetch branches for company_id={company_id}: {e}", exc_info=True)
            return []

    def get_company_by_branch_id(self, branch_id):
        try:
            branch = self.db.query(Branch).filter_by(id=branch_id).first()
            if branch:
                logger.debug(f"Fetched company '{branch.company.name}' for branch_id={branch_id}")
                return branch.company
            logger.warning(f"Branch id={branch_id} not found")
            return None
        except Exception as e:
            logger.error(f"Failed to fetch company for branch_id={branch_id}: {e}", exc_info=True)
            return None

    def add_branch_to_company(self, company_id, branch_name, bp_code, emr_code, emr_name):
        try:
            company = self.db.query(Company).filter_by(id=company_id).first()
            if company:
                new_branch = Branch(
                    name=branch_name,
                    bp_code=bp_code,
                    emr_code=emr_code,
                    emr_name=emr_name,
                    company=company
                )
                self.db.add(new_branch)
                self.db.commit()
                logger.info(f"Branch '{branch_name}' added to company '{company.name}' (id={company_id})")
            else:
                logger.warning(f"Cannot add branch: company id={company_id} not found")
        except Exception as e:
            logger.error(f"Failed to add branch '{branch_name}' to company id={company_id}: {e}", exc_info=True)

    # ------------------------------------------------------------------
    # SAP Accounts
    # ------------------------------------------------------------------

    def add_sap_account(self, branch_id, cash_account, doc_currency, transfer_account, credit_account, credit_card):
        try:
            branch = self.get_branch(id=branch_id)
            if not branch:
                logger.warning(f"Cannot add SAP account: branch id={branch_id} not found")
                return None

            company = branch.company
            if not company:
                logger.warning(f"Branch id={branch_id} has no associated company")
                return None

            new_sap_account = sap_account(
                company=company,
                branch=branch,
                cash_account=cash_account,
                doc_currency=doc_currency,
                transfer_account=transfer_account,
                credit_account=credit_account,
                credit_card=credit_card
            )
            self.db.add(new_sap_account)
            self.db.commit()
            logger.info(f"SAP account added for branch_id={branch_id}, company='{company.name}'")
            return new_sap_account
        except Exception as e:
            self.db.rollback()
            logger.error(f"Failed to add SAP account for branch_id={branch_id}: {e}", exc_info=True)
            return None

    def get_sap_accounts(self, **kwargs):
        try:
            accounts = self.db.query(sap_account).filter_by(**kwargs).all()
            logger.debug(f"Fetched {len(accounts)} SAP accounts for filter: {kwargs}")
            return accounts
        except Exception as e:
            logger.error(f"Failed to fetch SAP accounts {kwargs}: {e}", exc_info=True)
            return []

    def sap_account_details(self, branch: Branch) -> dict | None:
        """Return structured GL account dict for a branch. Accepts the Branch object directly."""
        try:
            accounts = branch.sap_accounts
            if not accounts:
                logger.warning(f"No SAP accounts found for branch id={branch.id}")
                return None
            acc = accounts[0]
            logger.debug(f"SAP account details fetched for branch id={branch.id}")
            return {
                "cash_d": {
                    "CashAccount": acc.cash_account,
                    "DocCurrency": acc.doc_currency,
                },
                "transfer_d": {
                    "TransferAccount": acc.transfer_account,
                    "DocCurrency": acc.doc_currency,
                },
                "credit_d": {
                    "CreditAcct": acc.credit_account,
                    "CreditCard": acc.credit_card,
                },
            }
        except Exception as e:
            logger.error(f"Failed to fetch SAP account details for branch id={branch.id}: {e}", exc_info=True)
            return None

    # ------------------------------------------------------------------
    # Doctor mapping (cache-backed — no DB hit per record)
    # ------------------------------------------------------------------

    def get_doctor_code(self, doc_name: str) -> str | None:
        code = self._doctor_cache.get(doc_name)
        if code:
            logger.debug(f"Doctor mapping (cache): '{doc_name}' -> '{code}'")
        else:
            logger.warning(f"No doctor mapping found for: '{doc_name}'")
        return code


if __name__ == "__main__":
    handler = TableHandler()
    sap_accounts = handler.get_sap_accounts(id=1)
    for account in sap_accounts:
        print(
            f"ID: {account.id}, Cash: {account.cash_account}, "
            f"Currency: {account.doc_currency}, Transfer: {account.transfer_account}, "
            f"Credit: {account.credit_account}, Card: {account.credit_card}"
        )
    handler.close()