"""Strict Pydantic validation schemas for Verdant Pantry tools and checkout."""

import re
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

_SESSION_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{3,63}$")
_UUID_OR_KEY_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{7,127}$")


def _validate_session_id(value: str) -> str:
    if not isinstance(value, str) or not _SESSION_ID_RE.match(value.strip()):
        raise ValueError(
            "session_id must be 4-64 alphanumeric, hyphen, or underscore characters."
        )
    return value.strip()


class CartItemInput(BaseModel):
    """Validated product and quantity pair (1 to 20 units)."""

    model_config = ConfigDict(extra="forbid")

    product_id: int = Field(gt=0, description="Positive integer product ID.")
    quantity: int = Field(default=1, gt=0, le=20, description="Quantity between 1 and 20.")


class ProductSearchInput(BaseModel):
    """Validated catalog search filters."""

    model_config = ConfigDict(extra="forbid")

    keyword: Optional[str] = Field(default=None, max_length=100)
    category: Optional[str] = Field(default=None, max_length=40)
    max_price: Optional[float] = Field(default=None, gt=0, le=100000)
    min_price: Optional[float] = Field(default=None, ge=0, le=100000)
    organic_only: bool = False
    min_rating: Optional[float] = Field(default=None, ge=0.0, le=5.0)

    @model_validator(mode="after")
    def check_price_bounds(self) -> "ProductSearchInput":
        if (
            self.min_price is not None
            and self.max_price is not None
            and self.min_price > self.max_price
        ):
            raise ValueError("min_price cannot be greater than max_price.")
        return self


class SessionInput(BaseModel):
    """Validated shopping session identifier."""

    model_config = ConfigDict(extra="forbid")

    session_id: str

    @field_validator("session_id")
    @classmethod
    def check_session_id(cls, v: str) -> str:
        return _validate_session_id(v)


class CartAddInput(SessionInput):
    """Validated request to add units of a product by ID or exact/partial name."""

    product_id: Optional[int] = Field(default=None, gt=0, description="Positive integer product ID.")
    product_name: Optional[str] = Field(
        default=None, min_length=2, max_length=120, description="Product name or query to resolve."
    )
    quantity: int = Field(default=1, gt=0, le=20, description="Quantity between 1 and 20.")

    @model_validator(mode="after")
    def require_id_or_name(self) -> "CartAddInput":
        if self.product_id is None and (not self.product_name or not self.product_name.strip()):
            raise ValueError("Provide either product_id or product_name.")
        return self


class CartUpdateInput(SessionInput):
    """Validated request to update (or remove when quantity=0) a cart line."""

    product_id: int = Field(gt=0)
    quantity: int = Field(ge=0, le=20)


class PreviewOrderInput(SessionInput):
    """Validated request to build a non-destructive order preview."""

    ttl_seconds: int = Field(default=600, gt=0, le=3600)


class ConfirmOrderInput(SessionInput):
    """Validated request to execute an explicit order confirmation."""

    preview_id: str
    idempotency_key: str

    @field_validator("preview_id", "idempotency_key")
    @classmethod
    def check_token(cls, v: str) -> str:
        if not isinstance(v, str) or not _UUID_OR_KEY_RE.match(v.strip()):
            raise ValueError("Identifier must be 8-128 alphanumeric/hyphen/underscore characters.")
        return v.strip()


class DirectOrderInput(SessionInput):
    """Validated multi-item order input used by place_order."""

    product_ids: list[int] = Field(min_length=1, max_length=50)
    idempotency_key: Optional[str] = None

    @field_validator("product_ids")
    @classmethod
    def check_product_ids(cls, values: list[int]) -> list[int]:
        for pid in values:
            if isinstance(pid, bool) or not isinstance(pid, int) or pid <= 0:
                raise ValueError(f"Invalid product ID: {pid}. All IDs must be positive integers.")
        return values

    @field_validator("idempotency_key")
    @classmethod
    def check_optional_key(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        if not isinstance(v, str) or not _UUID_OR_KEY_RE.match(v.strip()):
            raise ValueError("idempotency_key must be 8-128 alphanumeric/hyphen/underscore characters.")
        return v.strip()


class ReviewSubmitInput(SessionInput):
    """Validated input for submitting or editing a user product review."""

    product_id: int = Field(gt=0)
    rating: int = Field(ge=1, le=5)
    reviewer_name: str = Field(default="Pantry Customer", min_length=2, max_length=40)
    review_text: str = Field(min_length=10, max_length=600)

    @field_validator("rating", mode="before")
    @classmethod
    def check_int_rating(cls, v: Any) -> int:
        if isinstance(v, bool) or not isinstance(v, int):
            raise ValueError("Rating must be an integer between 1 and 5.")
        return v

    @field_validator("reviewer_name", "review_text", mode="before")
    @classmethod
    def strip_text(cls, v: Any) -> str:
        if not isinstance(v, str):
            raise ValueError("Value must be a text string.")
        return v.strip()


class ReviewUpdateInput(ReviewSubmitInput):
    """Validated input for editing an existing user review."""

    review_id: int = Field(gt=0)


def format_validation_error(exc: ValidationError) -> dict[str, Any]:
    """Convert a Pydantic ValidationError into a clean structured error payload."""
    details = [
        {
            "field": ".".join(str(part) for part in err.get("loc", ())) or "input",
            "message": err.get("msg", "Invalid value"),
        }
        for err in exc.errors()
    ]
    summary = "; ".join(f"{d['field']}: {d['message']}" for d in details)
    return {
        "success": False,
        "error": f"Validation error: {summary}",
        "validation_errors": details,
    }
