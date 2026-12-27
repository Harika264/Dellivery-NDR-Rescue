"""Per-brand conversation settings. A brand with no saved row gets the defaults."""
from __future__ import annotations

import json
import string
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy.orm import Session

from app.agent.policy import is_discount_or_refund_request
from app.models import BrandConfig

Language = Literal["en", "hi", "hinglish", "ta"]
Slot = Literal["morning", "afternoon", "evening"]


class BrandSettings(BaseModel):
    languages: list[Language] = Field(default=["en", "hi", "hinglish", "ta"], min_length=1)
    default_language: Language = "en"
    slots: list[Slot] = Field(default=["morning", "afternoon", "evening"], min_length=1)
    allow_prepaid: bool = True
    allow_address_change: bool = True
    reminder_after_minutes: int = Field(default=60, ge=5, le=1440)
    max_unclear_before_ops: int = Field(default=3, ge=1, le=5)
    # Optional opening message per language; this is where a brand sets its tone.
    greetings: dict[Language, str] = Field(default_factory=dict)

    @field_validator("greetings")
    @classmethod
    def safe_greetings(cls, value):
        cleaned = {}
        for lang, text in value.items():
            if not text.strip():
                continue
            fields = [f for _, f, spec, conv in string.Formatter().parse(text) if f is not None]
            if any(f not in ("name", "brand", "awb", "cod_amount") for f in fields) or "{{" in text:
                raise ValueError("Only {name}, {brand}, {awb} and {cod_amount} may be used")
            if len(text) > 500 or is_discount_or_refund_request(text):
                raise ValueError("Greeting is too long or mentions a discount, refund or offer")
            cleaned[lang] = text.strip()
        return cleaned

    @model_validator(mode="after")
    def default_is_enabled(self):
        if self.default_language not in self.languages:
            raise ValueError("default_language must be one of the enabled languages")
        return self


def get_brand_settings(db: Session, brand: str) -> BrandSettings:
    row = db.get(BrandConfig, brand)
    return BrandSettings(**json.loads(row.config_json)) if row else BrandSettings()


def save_brand_settings(db: Session, brand: str, settings: BrandSettings) -> None:
    db.merge(BrandConfig(brand=brand, config_json=settings.model_dump_json()))
    db.commit()
