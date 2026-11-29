"""Database models (SQLite for the prototype; schema is PostgreSQL-compatible)."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import (
    JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint,
    create_engine, event,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship, sessionmaker

from .config import get_settings


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


# ---------------------------------------------------------------- users / roles
class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    role: Mapped[str] = mapped_column(String(20))  # employee | accountant
    full_name: Mapped[str] = mapped_column(String(200))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    employee: Mapped[Optional["Employee"]] = relationship(back_populates="user", uselist=False)


class Employee(Base):
    __tablename__ = "employees"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True)
    employee_code: Mapped[str] = mapped_column(String(32), unique=True)
    department: Mapped[str] = mapped_column(String(100), default="Sales")
    user: Mapped[User] = relationship(back_populates="employee")


# ---------------------------------------------------------------- master data
class CompanyMaster(Base):
    __tablename__ = "company_master"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(300), default="")
    name_en: Mapped[str] = mapped_column(String(300), default="")
    tax_id: Mapped[str] = mapped_column(String(13))
    address: Mapped[str] = mapped_column(Text, default="")
    province: Mapped[str] = mapped_column(String(100), default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class ExpenseCategory(Base):
    __tablename__ = "expense_categories"
    code: Mapped[str] = mapped_column(String(40), primary_key=True)
    name_th: Mapped[str] = mapped_column(String(200))
    name_en: Mapped[str] = mapped_column(String(200))
    gl_code: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)  # set by accountant; never invented
    reimbursable: Mapped[bool] = mapped_column(Boolean, default=True)
    requires_client: Mapped[bool] = mapped_column(Boolean, default=False)


# ---------------------------------------------------------------- receipts
class Receipt(Base):
    __tablename__ = "receipts"
    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    status: Mapped[str] = mapped_column(String(30), default="DRAFT", index=True)
    ai_status: Mapped[str] = mapped_column(String(20), default="PENDING")  # PASS | REVIEW | FAIL | PENDING
    category: Mapped[Optional[str]] = mapped_column(ForeignKey("expense_categories.code"), nullable=True)
    category_source: Mapped[str] = mapped_column(String(20), default="ai")  # ai | employee | accountant
    category_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    category_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    client_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    client_company: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    quality: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    # provenance / cost
    provider: Mapped[str] = mapped_column(String(40), default="")
    model: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    is_mock: Mapped[bool] = mapped_column(Boolean, default=False)
    latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    input_tokens: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    output_tokens: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    cost_usd: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # duplicate detection keys
    dedup_key: Mapped[Optional[str]] = mapped_column(String(200), nullable=True, index=True)
    duplicate_of_id: Mapped[Optional[int]] = mapped_column(ForeignKey("receipts.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    submitted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    decided_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    reviewer_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)

    owner: Mapped[User] = relationship(foreign_keys=[owner_id])
    reviewer: Mapped[Optional[User]] = relationship(foreign_keys=[reviewer_id])
    images: Mapped[list["ReceiptImage"]] = relationship(back_populates="receipt", cascade="all, delete-orphan")
    extracted: Mapped[Optional["ExtractedData"]] = relationship(back_populates="receipt", uselist=False,
                                                                cascade="all, delete-orphan")
    validations: Mapped[list["ValidationResult"]] = relationship(back_populates="receipt",
                                                                 cascade="all, delete-orphan")
    history: Mapped[list["StatusHistory"]] = relationship(back_populates="receipt", cascade="all, delete-orphan",
                                                          order_by="StatusHistory.id")
    comments: Mapped[list["Comment"]] = relationship(back_populates="receipt", cascade="all, delete-orphan",
                                                     order_by="Comment.id")


class ReceiptImage(Base):
    __tablename__ = "receipt_images"
    id: Mapped[int] = mapped_column(primary_key=True)
    receipt_id: Mapped[int] = mapped_column(ForeignKey("receipts.id"), index=True)
    stored_path: Mapped[str] = mapped_column(String(500))       # original upload
    preview_path: Mapped[str] = mapped_column(String(500))      # normalized PNG/JPEG for display/AI
    original_name: Mapped[str] = mapped_column(String(300))
    mime_type: Mapped[str] = mapped_column(String(100))
    size_bytes: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    phash: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    receipt: Mapped[Receipt] = relationship(back_populates="images")


class ExtractedData(Base):
    __tablename__ = "extracted_data"
    id: Mapped[int] = mapped_column(primary_key=True)
    receipt_id: Mapped[int] = mapped_column(ForeignKey("receipts.id"), unique=True)
    document_type: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    invoice_number: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)
    invoice_date: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)  # ISO yyyy-mm-dd
    seller_name: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    seller_tax_id: Mapped[Optional[str]] = mapped_column(String(20), nullable=True, index=True)
    seller_address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    seller_phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    buyer_name: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    buyer_tax_id: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    buyer_address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    subtotal: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    vat_amount: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    total_amount: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    payment_status: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    items: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    field_status: Mapped[dict[str, str]] = mapped_column(JSON, default=dict)      # present | absent | unreadable
    confidence: Mapped[dict[str, float]] = mapped_column(JSON, default=dict)
    ai_values: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)          # untouched AI output
    edited_fields: Mapped[dict[str, str]] = mapped_column(JSON, default=dict)      # field -> who edited
    raw_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    receipt: Mapped[Receipt] = relationship(back_populates="extracted")


class ValidationResult(Base):
    __tablename__ = "validation_results"
    id: Mapped[int] = mapped_column(primary_key=True)
    receipt_id: Mapped[int] = mapped_column(ForeignKey("receipts.id"), index=True)
    rule_code: Mapped[str] = mapped_column(String(10))
    rule_name: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(20))  # PASS | FAIL | REVIEW | NOT_APPLICABLE
    message: Mapped[str] = mapped_column(Text)
    details: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    receipt: Mapped[Receipt] = relationship(back_populates="validations")


class ApprovalRecord(Base):
    __tablename__ = "approval_records"
    id: Mapped[int] = mapped_column(primary_key=True)
    receipt_id: Mapped[int] = mapped_column(ForeignKey("receipts.id"), index=True)
    actor_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    decision: Mapped[str] = mapped_column(String(30))  # APPROVED | REJECTED | NEED_CORRECTION
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Comment(Base):
    __tablename__ = "comments"
    id: Mapped[int] = mapped_column(primary_key=True)
    receipt_id: Mapped[int] = mapped_column(ForeignKey("receipts.id"), index=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    receipt: Mapped[Receipt] = relationship(back_populates="comments")
    author: Mapped[User] = relationship()


class StatusHistory(Base):
    __tablename__ = "status_history"
    id: Mapped[int] = mapped_column(primary_key=True)
    receipt_id: Mapped[int] = mapped_column(ForeignKey("receipts.id"), index=True)
    actor_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)
    from_status: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    to_status: Mapped[str] = mapped_column(String(30))
    note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    receipt: Mapped[Receipt] = relationship(back_populates="history")
    actor: Mapped[Optional[User]] = relationship()


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    actor_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)
    action: Mapped[str] = mapped_column(String(60), index=True)
    entity: Mapped[str] = mapped_column(String(60))
    entity_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    old_value: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    new_value: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    actor: Mapped[Optional[User]] = relationship()


class AICallLog(Base):
    """One row per AI provider call — feeds the cost / latency report (A6)."""
    __tablename__ = "ai_call_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    receipt_id: Mapped[Optional[int]] = mapped_column(ForeignKey("receipts.id"), nullable=True)
    provider: Mapped[str] = mapped_column(String(40))
    model: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    ok: Mapped[bool] = mapped_column(Boolean)
    latency_ms: Mapped[float] = mapped_column(Float)
    input_tokens: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    output_tokens: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    cost_usd: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# ---------------------------------------------------------------- engine
_engine = None
_SessionLocal: Optional[sessionmaker] = None


def get_engine():
    global _engine, _SessionLocal
    if _engine is None:
        url = get_settings().database_url
        if url.startswith("sqlite:///./"):
            from .config import ROOT_DIR
            url = f"sqlite:///{ROOT_DIR / url[len('sqlite:///./'):]}"
        if url.startswith("sqlite"):
            from pathlib import Path
            Path(url.replace("sqlite:///", "")).parent.mkdir(parents=True, exist_ok=True)
        _engine = create_engine(url, connect_args={"check_same_thread": False} if url.startswith("sqlite") else {})
        if url.startswith("sqlite"):
            @event.listens_for(_engine, "connect")
            def _fk_on(dbapi_conn, _):  # enforce FKs in SQLite
                dbapi_conn.execute("PRAGMA foreign_keys=ON")
        _SessionLocal = sessionmaker(bind=_engine, expire_on_commit=False)
    return _engine


def reset_engine() -> None:
    global _engine, _SessionLocal
    if _engine is not None:
        _engine.dispose()
    _engine, _SessionLocal = None, None


# columns added after the first release: SQLite create_all() does not alter existing tables
_ADDED_COLUMNS = [("company_master", "name_en", "VARCHAR(300) DEFAULT ''"),
                  ("extracted_data", "payment_status", "VARCHAR(10)")]


def init_db() -> None:
    from sqlalchemy import inspect, text
    eng = get_engine()
    Base.metadata.create_all(eng)
    insp = inspect(eng)
    with eng.begin() as con:
        for table, col, ddl in _ADDED_COLUMNS:
            if col not in {c["name"] for c in insp.get_columns(table)}:
                con.execute(text(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}"))


def get_db():
    get_engine()
    assert _SessionLocal is not None
    db: Session = _SessionLocal()
    try:
        yield db
    finally:
        db.close()


def session_scope() -> Session:
    get_engine()
    assert _SessionLocal is not None
    return _SessionLocal()
