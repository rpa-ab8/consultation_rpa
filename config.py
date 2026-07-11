from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

class Settings(BaseSettings):
    company_db: str = Field(..., alias="SAP_COMPANY_DB")
    username: str = Field(..., alias="SAP_USERNAME")
    password: str = Field(..., alias="SAP_PASSWORD")
    sap_base_url: str = Field(default="https://103.98.12.27:50000/b1s/v1/", alias="SAP_BASE_URL")

    db_user: str = Field(..., alias="DB_USER")
    db_pass: str = Field(..., alias="DB_PASS")
    db_host: str = Field(..., alias="DB_HOST")
    db_port: int = Field(..., alias="DB_PORT")
    db_name: str = Field(..., alias="DB_NAME")

    emr_token: str = Field(..., alias="EMR_TOKEN")
    emr_url: str = Field(..., alias="EMR_URL")

    def  db_url(self):
        return f"postgresql://{self.db_user}:{self.db_pass}@{self.db_host}:{self.db_port}/{self.db_name}"

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        populate_by_name=True,
        extra="ignore"
    )

settings = Settings()