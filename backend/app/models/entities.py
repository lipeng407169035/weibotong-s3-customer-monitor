"""SQLAlchemy ORM models for the Weibotong S3 Customer Monitoring System."""
from datetime import date, datetime
from typing import Optional

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Department(Base):
    __tablename__ = "departments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    region: Mapped[str] = mapped_column(String(64), nullable=False, default="全国")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    users: Mapped[list["User"]] = relationship(back_populates="department")


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    display_name: Mapped[str] = mapped_column(String(64), nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String(128))
    role_level: Mapped[str] = mapped_column(String(8), nullable=False, default="L3")  # L1, L2, L3
    department_id: Mapped[Optional[int]] = mapped_column(ForeignKey("departments.id"))
    crm_sales_id: Mapped[Optional[str]] = mapped_column(String(64), index=True)
    wecom_userid: Mapped[Optional[str]] = mapped_column(String(64), index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    must_change_password: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    department: Mapped[Optional["Department"]] = relationship(back_populates="users")


class CustomerEntity(Base):
    """Normalized end-customer (甲方单位) deduplication pool with aliases."""

    __tablename__ = "customer_entities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    canonical_name: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    credit_code: Mapped[Optional[str]] = mapped_column(String(64))
    industry: Mapped[str] = mapped_column(String(32), default="政府")  # 政府 / 教育 / 医疗 / 企业
    province: Mapped[str] = mapped_column(String(64), default="")
    city: Mapped[str] = mapped_column(String(64), default="")
    aliases: Mapped[list] = mapped_column(JSON, default=list)  # e.g. ["XX大学信息中心", "XX大"]
    last_tender_sync_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    projects: Mapped[list["Project"]] = relationship(back_populates="customer")


class ResellerEntity(Base):
    """Normalized reseller / SI (中间商) pool with 180-day QCC cache and risk health."""

    __tablename__ = "reseller_entities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    canonical_name: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    credit_code: Mapped[Optional[str]] = mapped_column(String(64))
    legal_person: Mapped[Optional[str]] = mapped_column(String(64))
    reg_status: Mapped[str] = mapped_column(String(64), default="存续")
    reg_capital: Mapped[Optional[str]] = mapped_column(String(64))
    risk_level: Mapped[str] = mapped_column(String(16), default="green")  # green / yellow / red
    risk_score: Mapped[int] = mapped_column(Integer, default=0)
    risk_summary: Mapped[Optional[str]] = mapped_column(Text)
    crm_reported_count: Mapped[int] = mapped_column(Integer, default=0)
    crm_won_count: Mapped[int] = mapped_column(Integer, default=0)
    recent_bid_wins: Mapped[list] = mapped_column(JSON, default=list)
    qcc_base_cached_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    qcc_risk_synced_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    raw_qcc_profile: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    projects: Mapped[list["Project"]] = relationship(back_populates="reseller")
    risk_events: Mapped[list["ResellerRiskEvent"]] = relationship(
        back_populates="reseller", cascade="all, delete-orphan"
    )


class Project(Base):
    """CRM S3 (and optional high-value S2) opportunity synced read-only."""

    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    crm_project_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    project_name: Mapped[str] = mapped_column(String(255), nullable=False)
    stage: Mapped[str] = mapped_column(String(16), nullable=False, default="S3", index=True)  # S3 / S2
    customer_id: Mapped[int] = mapped_column(ForeignKey("customer_entities.id"), nullable=False)
    reseller_id: Mapped[Optional[int]] = mapped_column(ForeignKey("reseller_entities.id"))

    product_model: Mapped[str] = mapped_column(String(128), nullable=False)
    estimated_amount: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    industry: Mapped[str] = mapped_column(String(32), default="教育")
    province: Mapped[str] = mapped_column(String(64), default="")
    city: Mapped[str] = mapped_column(String(64), default="")

    owner_crm_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    owner_name: Mapped[str] = mapped_column(String(64), nullable=False)
    owner_email: Mapped[Optional[str]] = mapped_column(String(128))
    owner_wecom_id: Mapped[Optional[str]] = mapped_column(String(64))
    department_code: Mapped[str] = mapped_column(String(64), default="EAST")

    entered_stage_at: Mapped[Optional[date]] = mapped_column(Date)
    expected_close_date: Mapped[Optional[date]] = mapped_column(Date)
    last_followup_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    stagnant_days: Mapped[int] = mapped_column(Integer, default=0)

    # Monitoring enrichment flags
    health_status: Mapped[str] = mapped_column(String(16), default="normal")  # normal / warning / critical
    has_strong_xinchuang_alert: Mapped[bool] = mapped_column(Boolean, default=False)
    has_multi_si_conflict: Mapped[bool] = mapped_column(Boolean, default=False)
    conflict_project_ids: Mapped[list] = mapped_column(JSON, default=list)
    eip_suspected_shipped: Mapped[bool] = mapped_column(Boolean, default=False)
    eip_shipment_note: Mapped[Optional[str]] = mapped_column(Text)
    sales_feedback_status: Mapped[Optional[str]] = mapped_column(String(64))
    sales_feedback_note: Mapped[Optional[str]] = mapped_column(Text)

    # AI analysis snapshot (generated via outbound-sanitized DeepSeek gateway)
    ai_summary: Mapped[Optional[str]] = mapped_column(Text)
    ai_risk_tags: Mapped[list] = mapped_column(JSON, default=list)
    ai_cross_check_status: Mapped[str] = mapped_column(String(32), default="consistent")
    # consistent | external_ahead | suspected_loss | xinchuang_blocker
    ai_cross_check_detail: Mapped[Optional[str]] = mapped_column(Text)
    ai_next_action: Mapped[Optional[str]] = mapped_column(Text)
    ai_analyzed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)

    synced_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    customer: Mapped["CustomerEntity"] = relationship(back_populates="projects")
    reseller: Mapped[Optional["ResellerEntity"]] = relationship(back_populates="projects")
    followups: Mapped[list["FollowupRecord"]] = relationship(
        back_populates="project", cascade="all, delete-orphan", order_by="desc(FollowupRecord.recorded_at)"
    )
    tender_links: Mapped[list["ProjectTenderLink"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )


class FollowupRecord(Base):
    """Structured CRM follow-up record with author and timestamp."""

    __tablename__ = "followup_records"
    __table_args__ = (UniqueConstraint("project_id", "crm_followup_id", name="uq_project_crm_followup"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), nullable=False, index=True)
    crm_followup_id: Mapped[str] = mapped_column(String(64), nullable=False)
    author_name: Mapped[str] = mapped_column(String(64), nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    is_system_event: Mapped[bool] = mapped_column(Boolean, default=False)

    project: Mapped["Project"] = relationship(back_populates="followups")


class TenderNotice(Base):
    """External bidding/procurement notice from commercial aggregation API."""

    __tablename__ = "tender_notices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_provider: Mapped[str] = mapped_column(String(32), nullable=False)
    external_notice_id: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    notice_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    # 采购意向公开 / 招标公告 / 更正延期 / 中标结果 / 废标公告
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    purchaser_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    winner_name: Mapped[Optional[str]] = mapped_column(String(255))
    province: Mapped[str] = mapped_column(String(64), default="")
    budget_amount: Mapped[Optional[float]] = mapped_column(Float)
    publish_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    deadline_date: Mapped[Optional[date]] = mapped_column(Date)
    source_url: Mapped[str] = mapped_column(String(512), default="")
    content_snippet: Mapped[str] = mapped_column(Text, default="")

    # Scoring & classification outputs
    match_score: Mapped[int] = mapped_column(Integer, default=0)
    matched_keywords: Mapped[list] = mapped_column(JSON, default=list)
    matched_competitors: Mapped[list] = mapped_column(JSON, default=list)
    score_breakdown: Mapped[list] = mapped_column(JSON, default=list)
    is_strong_xinchuang: Mapped[bool] = mapped_column(Boolean, default=False)
    is_noise_filtered: Mapped[bool] = mapped_column(Boolean, default=False)
    noise_reason: Mapped[Optional[str]] = mapped_column(String(255))
    deadline_days_left: Mapped[Optional[int]] = mapped_column(Integer)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    project_links: Mapped[list["ProjectTenderLink"]] = relationship(
        back_populates="tender", cascade="all, delete-orphan"
    )


class ProjectTenderLink(Base):
    """Association between an S3 project and a matched external tender notice."""

    __tablename__ = "project_tender_links"
    __table_args__ = (UniqueConstraint("project_id", "tender_id", name="uq_project_tender"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), nullable=False, index=True)
    tender_id: Mapped[int] = mapped_column(ForeignKey("tender_notices.id"), nullable=False, index=True)
    match_reason: Mapped[str] = mapped_column(String(255), default="")
    review_status: Mapped[str] = mapped_column(String(24), default="pending")
    # pending | confirmed | false_positive
    reviewed_by: Mapped[Optional[str]] = mapped_column(String(64))
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)

    project: Mapped["Project"] = relationship(back_populates="tender_links")
    tender: Mapped["TenderNotice"] = relationship(back_populates="project_links")


class ResellerRiskEvent(Base):
    """Qichacha risk event for a reseller/SI."""

    __tablename__ = "reseller_risk_events"
    __table_args__ = (UniqueConstraint("reseller_id", "external_event_id", name="uq_reseller_event"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    reseller_id: Mapped[int] = mapped_column(ForeignKey("reseller_entities.id"), nullable=False, index=True)
    external_event_id: Mapped[str] = mapped_column(String(128), nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    # 司法涉诉 / 失信被执行 / 经营异常 / 欠税公告 / 法人高管变更
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")  # high / medium / low
    event_date: Mapped[date] = mapped_column(Date, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    detail: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    reseller: Mapped["ResellerEntity"] = relationship(back_populates="risk_events")


class AIAnalysisLog(Base):
    """Audit trail proving sensitive business fields were anonymized before leaving intranet."""

    __tablename__ = "ai_analysis_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), nullable=False, index=True)
    model_name: Mapped[str] = mapped_column(String(64), nullable=False)
    sanitized_prompt_preview: Mapped[str] = mapped_column(Text, nullable=False)
    replaced_token_count: Mapped[int] = mapped_column(Integer, default=0)
    raw_leak_check_passed: Mapped[bool] = mapped_column(Boolean, default=True)
    response_summary: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class AlertLog(Base):
    """WeCom push alerts, daily digests, Monday heartbeats, and maintainer-only error alerts."""

    __tablename__ = "alert_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    alert_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    # high_priority | daily_digest | monday_heartbeat | ops_error
    channel: Mapped[str] = mapped_column(String(32), default="wecom")
    recipient_userids: Mapped[str] = mapped_column(String(255), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    project_id: Mapped[Optional[int]] = mapped_column(Integer)
    delivery_status: Mapped[str] = mapped_column(String(32), default="dry_run")  # sent / dry_run / failed
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)


class SystemSetting(Base):
    """Hot-configurable settings editable by L1 admin without code changes."""

    __tablename__ = "system_settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    description: Mapped[str] = mapped_column(String(255), default="")
    updated_by: Mapped[str] = mapped_column(String(64), default="system")
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class ApiUsageLog(Base):
    """Tracks external API calls for cost control and cache hit visibility."""

    __tablename__ = "api_usage_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    provider: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    endpoint: Mapped[str] = mapped_column(String(128), nullable=False)
    cache_hit: Mapped[bool] = mapped_column(Boolean, default=False)
    status_code: Mapped[int] = mapped_column(Integer, default=200)
    estimated_cost_cny: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
