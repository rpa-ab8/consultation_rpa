from sqlalchemy import (
    Column, Integer, String, ForeignKey, DateTime,
    Boolean, Date, Time, Text, Enum, Float
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum
from database import Base


class Company(Base):
    __tablename__ = 'companies'

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String)
    sap_company_db = Column(String)
    UserName = Column(String)
    Password = Column(String)
    active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    branches = relationship("Branch", back_populates="company")
    locations = relationship("location", back_populates="company")
    series_no = relationship("series_no", back_populates="company")
    sap_accounts = relationship("sap_account", back_populates="company")


class Branch(Base):
    __tablename__ = 'branches'

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey('companies.id'))
    name = Column(String)
    bp_code = Column(Integer)
    emr_code= Column(Integer)
    emr_name = Column(String)
    active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    company = relationship("Company", back_populates="branches")
    locations = relationship("location", back_populates="branch")
    series_no = relationship("series_no", back_populates="branch")
    sap_accounts = relationship("sap_account", back_populates="branch")

class location(Base):
    __tablename__ = 'locations'

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey('companies.id'))
    branch_id = Column(Integer, ForeignKey('branches.id'),nullable=True)
    location_code = Column(Integer)

    company = relationship("Company", back_populates="locations")
    branch = relationship("Branch", back_populates="locations")


class series_no(Base):
    __tablename__ = 'series_no'

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey('companies.id'))
    branch_id = Column(Integer, ForeignKey('branches.id'),nullable=True)
    series_code = Column(Integer)

    company = relationship("Company", back_populates="series_no")
    branch = relationship("Branch", back_populates="series_no")

class sap_account(Base):
    __tablename__ = 'sap_accounts'

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey('companies.id'))
    branch_id = Column(Integer, ForeignKey('branches.id'),nullable=True)
    cash_account = Column(Integer)
    doc_currency = Column(String)
    transfer_account = Column(Integer)
    credit_account = Column(Integer)
    credit_card = Column(Integer)

    

    company = relationship("Company", back_populates="sap_accounts")
    branch = relationship("Branch", back_populates="sap_accounts")


class doctor_mapping(Base):
    __tablename__ = 'doctor_mapping'

    id = Column(Integer, primary_key=True, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    doctor_name = Column(String)
    doctor_code = Column(String)