from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class AuditLogItem(BaseModel):
    id: int
    actor_id: Optional[int]
    actor_email: str
    action: str
    resource_type: str
    resource_id: Optional[str]
    ip_address: Optional[str]
    details: dict[str, Any]
    created_at: datetime


class AuditLogListResponse(BaseModel):
    items: list[AuditLogItem]
    total: int
    page: int
    page_size: int


class SettingItemResponse(BaseModel):
    key: str
    value: dict[str, Any]
    description: str
    updated_at: datetime


class SettingUpdateRequest(BaseModel):
    value: dict[str, Any] = Field(...)
