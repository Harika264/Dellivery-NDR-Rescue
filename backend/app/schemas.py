from __future__ import annotations

import datetime as dt
from typing import Any

from pydantic import BaseModel, Field


# --- Auth ---
class LoginRequest(BaseModel):
    email: str
    password: str


class UserOut(BaseModel):
    id: int
    email: str
    full_name: str
    role: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# --- EXACT Automated Evaluation Endpoint Schemas (DO NOT CHANGE) ---
class EvalCreateConversationRequest(BaseModel):
    awb: str
    tms_api_key: str


class EvalMessageItem(BaseModel):
    text: str


class EvalCreateConversationResponse(BaseModel):
    conversation_id: str
    messages: list[EvalMessageItem]


class EvalSendMessageRequest(BaseModel):
    text: str


class EvalSendMessageResponse(BaseModel):
    messages: list[EvalMessageItem]


# --- Ops Console ---
class MessageOut(BaseModel):
    id: int
    sender: str
    text: str
    language: str | None = None
    intent: str | None = None
    created_at: dt.datetime


class ShipmentEventOut(BaseModel):
    id: int
    event_type: str
    actor: str
    summary: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: dt.datetime


class ShipmentSummaryOut(BaseModel):
    awb: str
    ndr_id: str | None = None
    brand: str
    reason_code: str
    courier_remark: str | None = None
    attempt_no: int
    attempted_at: dt.datetime | None = None
    payment_mode: str
    cod_amount: float
    customer_name: str
    customer_phone_masked: str
    preferred_language: str | None = None
    address_city: str
    address_pincode: str
    status: str
    outcome_action: str | None = None
    outcome_summary: str | None = None
    data_source: str
    human_takeover: bool
    reminder_sent: bool
    opt_out: bool
    created_at: dt.datetime
    contacted_at: dt.datetime | None = None
    resolved_at: dt.datetime | None = None
    latest_conversation_id: str | None = None
    latest_language: str | None = None
    message_count: int = 0


class ShipmentListResponse(BaseModel):
    items: list[ShipmentSummaryOut]
    total: int
    page: int
    per_page: int


class ConversationOut(BaseModel):
    id: str
    shipment_awb: str
    status: str
    language: str
    source: str
    reminder_count: int
    created_at: dt.datetime
    updated_at: dt.datetime
    closed_at: dt.datetime | None = None
    messages: list[MessageOut] = Field(default_factory=list)


class ShipmentDetailOut(ShipmentSummaryOut):
    address_line1_masked: str
    address_landmark: str | None = None
    items: list[dict[str, Any]] = Field(default_factory=list)
    conversations: list[ConversationOut] = Field(default_factory=list)
    events: list[ShipmentEventOut] = Field(default_factory=list)


class OpsMessageRequest(BaseModel):
    text: str


class SyncResponse(BaseModel):
    synced_count: int
    created_count: int
    updated_count: int
    source: str
    message: str


# --- Customer Chat ---
class CustomerChatStartRequest(BaseModel):
    awb: str | None = None
    language: str | None = None


class CustomerChatMessageRequest(BaseModel):
    text: str


class CustomerChatStateOut(BaseModel):
    conversation_id: str
    awb: str
    brand: str
    reason_code: str
    cod_amount: float
    payment_mode: str
    customer_first_name: str
    address_city: str
    data_source: str
    status: str
    language: str
    opt_out: bool
    human_takeover: bool
    reminder_count: int
    outcome_action: str | None = None
    messages: list[MessageOut] = Field(default_factory=list)


# --- Metrics ---
class MetricsOut(BaseModel):
    resolution_rate_percentage: float = 0.0
    rto_rate_percentage: float = 0.0
    ai_cost_per_conversation_inr: float | None = None
    performance_by_language: list[dict] = []
    performance_by_reason: list[dict] = []
    total_shipments: int
    demo_shipments: int
    tms_shipments: int
    contacted_count: int
    resolved_count: int
    rescued_count: int
    rto_count: int
    opted_out_count: int
    awaiting_ops_count: int
    human_takeover_count: int
    open_count: int
    rescued_percentage: float
    contact_rate_percentage: float
    avg_time_to_resolve_minutes: float | None = None
    median_time_to_resolve_minutes: float | None = None
    total_ai_cost_inr: float
    cost_per_rescued_inr: float | None = None
    ai_calls_gemini: int
    ai_calls_deterministic: int
    by_reason: list[dict[str, Any]]
    by_status: list[dict[str, Any]]
    by_language: list[dict[str, Any]]
    by_outcome: list[dict[str, Any]]
