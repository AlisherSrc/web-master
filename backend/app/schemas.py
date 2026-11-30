"""Pydantic v2 request validation and response serialization schemas."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

ObservatoryType = Literal["space", "ground", "radio", "amateur"]
NoteType = Literal["comment", "verification", "correction", "spectroscopy"]

_USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,64}$")
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_TAG_SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


def _strip_required(value: str, field_name: str, min_len: int = 1) -> str:
    cleaned = value.strip()
    if len(cleaned) < min_len:
        raise ValueError(f"{field_name} must contain at least {min_len} non-whitespace character(s).")
    return cleaned


def _strip_optional(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned if cleaned else None


def _validate_username(value: str) -> str:
    cleaned = value.strip()
    if not _USERNAME_RE.match(cleaned):
        raise ValueError(
            "username must be 3–64 characters using only letters, digits, underscores, hyphens, or dots."
        )
    return cleaned


def _validate_email(value: str) -> str:
    cleaned = value.strip().lower()
    if len(cleaned) > 255 or not _EMAIL_RE.match(cleaned):
        raise ValueError("Please provide a valid email address.")
    return cleaned


def _validate_password_strength(value: str) -> str:
    if len(value) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    if len(value) > 128:
        raise ValueError("Password must be at most 128 characters long.")
    if not any(ch.isalpha() for ch in value) or not any(ch.isdigit() for ch in value):
        raise ValueError("Password must include at least one letter and one digit.")
    return value


# -----------------------------------------------------------------------------
# Auth, User & 1:1 Astronomer Profile
# -----------------------------------------------------------------------------
class ObservatorySummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    observatory_type: ObservatoryType


class AstronomerProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    full_name: str | None
    affiliation: str | None
    specialization: str | None
    bio: str | None
    home_observatory_id: int | None
    home_observatory: ObservatorySummary | None = None
    orcid: str | None
    updated_at: datetime


class UserMeOut(BaseModel):
    id: int
    username: str
    email: str
    is_active: bool
    created_at: datetime
    updated_at: datetime
    profile: AstronomerProfileOut
    classifications_count: int = 0
    notes_count: int = 0


class TokenPairOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int


class AuthResponse(TokenPairOut):
    user: UserMeOut


class SignupRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=64, examples=["nova_observer"])
    email: str = Field(..., min_length=5, max_length=255, examples=["nova@celestial.org"])
    password: str = Field(..., min_length=8, max_length=128, examples=["Cosmos2026!"])
    full_name: str | None = Field(default=None, max_length=150, examples=["Nova Alimova"])
    affiliation: str | None = Field(default=None, max_length=200, examples=["KBTU Observatory"])
    specialization: str | None = Field(default=None, max_length=150, examples=["Exoplanets"])
    home_observatory_id: int | None = Field(default=None, gt=0)

    @field_validator("username")
    @classmethod
    def check_username(cls, v: str) -> str:
        return _validate_username(v)

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return _validate_email(v)

    @field_validator("password")
    @classmethod
    def check_password(cls, v: str) -> str:
        return _validate_password_strength(v)

    @field_validator("full_name", "affiliation", "specialization")
    @classmethod
    def clean_opt(cls, v: str | None) -> str | None:
        return _strip_optional(v)


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=255, description="Username or email", examples=["astronomer"])
    password: str = Field(..., min_length=1, max_length=128, examples=["StarGazer2026!"])

    @field_validator("username")
    @classmethod
    def strip_username(cls, v: str) -> str:
        return _strip_required(v, "username", min_len=1)


class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(..., min_length=10)


class UserMeUpdate(BaseModel):
    """Update current user's username, email, and/or 1:1 AstronomerProfile fields."""

    username: str | None = Field(default=None, min_length=3, max_length=64)
    email: str | None = Field(default=None, min_length=5, max_length=255)
    full_name: str | None = Field(default=None, max_length=150)
    affiliation: str | None = Field(default=None, max_length=200)
    specialization: str | None = Field(default=None, max_length=150)
    bio: str | None = Field(default=None, max_length=1500)
    home_observatory_id: int | None = Field(default=None, gt=0)
    orcid: str | None = Field(default=None, max_length=32)

    @field_validator("username")
    @classmethod
    def check_username(cls, v: str | None) -> str | None:
        return _validate_username(v) if v is not None else None

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str | None) -> str | None:
        return _validate_email(v) if v is not None else None

    @field_validator("full_name", "affiliation", "specialization", "bio", "orcid")
    @classmethod
    def clean_opt(cls, v: str | None) -> str | None:
        return _strip_optional(v)


class UsernameUpdateRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=64, examples=["aria_kovalenko"])

    @field_validator("username")
    @classmethod
    def check_username(cls, v: str) -> str:
        return _validate_username(v)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def check_new_password(cls, v: str) -> str:
        return _validate_password_strength(v)


class MessageOut(BaseModel):
    detail: str


# -----------------------------------------------------------------------------
# Categories
# -----------------------------------------------------------------------------
class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    slug: str
    label: str
    description: str
    is_celestial: bool
    classification_count: int = 0


# -----------------------------------------------------------------------------
# Observatories
# -----------------------------------------------------------------------------
class ObservatoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    location: str
    observatory_type: ObservatoryType
    aperture_meters: float | None
    description: str | None
    created_at: datetime
    classification_count: int = 0


class ObservatoryCreate(BaseModel):
    code: str = Field(
        ...,
        min_length=2,
        max_length=32,
        pattern=r"^[A-Za-z0-9_-]+$",
        description="Short unique observatory code (letters, digits, hyphens, underscores).",
        examples=["GEMINI_N"],
    )
    name: str = Field(..., min_length=2, max_length=150, examples=["Gemini North Observatory"])
    location: str = Field(..., min_length=2, max_length=200, examples=["Mauna Kea, Hawaii, USA"])
    observatory_type: ObservatoryType = Field(..., examples=["ground"])
    aperture_meters: float | None = Field(default=None, gt=0, le=1000, examples=[8.1])
    description: str | None = Field(default=None, max_length=2000)

    @field_validator("code")
    @classmethod
    def normalize_code(cls, v: str) -> str:
        return v.strip().upper()

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        return _strip_required(v, "name", min_len=2)

    @field_validator("location")
    @classmethod
    def validate_location(cls, v: str) -> str:
        return _strip_required(v, "location", min_len=2)

    @field_validator("description")
    @classmethod
    def clean_description(cls, v: str | None) -> str | None:
        return _strip_optional(v)


class ObservatoryReplace(ObservatoryCreate):
    """Full replacement payload for PUT /api/observatories/{id}."""


class ObservatoryUpdate(BaseModel):
    """Partial update payload for PATCH /api/observatories/{id}."""

    code: str | None = Field(default=None, min_length=2, max_length=32, pattern=r"^[A-Za-z0-9_-]+$")
    name: str | None = Field(default=None, min_length=2, max_length=150)
    location: str | None = Field(default=None, min_length=2, max_length=200)
    observatory_type: ObservatoryType | None = None
    aperture_meters: float | None = Field(default=None, gt=0, le=1000)
    description: str | None = Field(default=None, max_length=2000)

    @field_validator("code")
    @classmethod
    def normalize_code(cls, v: str | None) -> str | None:
        return v.strip().upper() if v is not None else None

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str | None) -> str | None:
        return _strip_required(v, "name", min_len=2) if v is not None else None

    @field_validator("location")
    @classmethod
    def validate_location(cls, v: str | None) -> str | None:
        return _strip_required(v, "location", min_len=2) if v is not None else None

    @field_validator("description")
    @classmethod
    def clean_description(cls, v: str | None) -> str | None:
        return _strip_optional(v)


# -----------------------------------------------------------------------------
# Tags (Many-to-Many with Classifications)
# -----------------------------------------------------------------------------
class TagSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    slug: str
    name: str
    color: str


class TagOut(TagSummary):
    description: str | None
    created_at: datetime
    classification_count: int = 0


class TagCreate(BaseModel):
    slug: str = Field(..., min_length=2, max_length=64, examples=["exoplanet-transit"])
    name: str = Field(..., min_length=2, max_length=80, examples=["Exoplanet Transit"])
    color: str = Field(default="#6366f1", examples=["#38bdf8"])
    description: str | None = Field(default=None, max_length=500)

    @field_validator("slug")
    @classmethod
    def normalize_slug(cls, v: str) -> str:
        cleaned = v.strip().lower().replace("_", "-").replace(" ", "-")
        if not _TAG_SLUG_RE.match(cleaned):
            raise ValueError("slug must contain lowercase letters, digits, and single hyphens.")
        return cleaned

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        return _strip_required(v, "name", min_len=2)

    @field_validator("color")
    @classmethod
    def validate_color(cls, v: str) -> str:
        cleaned = v.strip()
        if not _HEX_COLOR_RE.match(cleaned):
            raise ValueError("color must be a 6-digit hex code such as '#6366f1'.")
        return cleaned.lower()

    @field_validator("description")
    @classmethod
    def clean_desc(cls, v: str | None) -> str | None:
        return _strip_optional(v)


class TagReplace(TagCreate):
    """Full replacement payload for PUT /api/tags/{tag_id}."""


class TagUpdate(BaseModel):
    slug: str | None = Field(default=None, min_length=2, max_length=64)
    name: str | None = Field(default=None, min_length=2, max_length=80)
    color: str | None = Field(default=None)
    description: str | None = Field(default=None, max_length=500)

    @field_validator("slug")
    @classmethod
    def normalize_slug(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip().lower().replace("_", "-").replace(" ", "-")
        if not _TAG_SLUG_RE.match(cleaned):
            raise ValueError("slug must contain lowercase letters, digits, and single hyphens.")
        return cleaned

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str | None) -> str | None:
        return _strip_required(v, "name", min_len=2) if v is not None else None

    @field_validator("color")
    @classmethod
    def validate_color(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip()
        if not _HEX_COLOR_RE.match(cleaned):
            raise ValueError("color must be a 6-digit hex code such as '#6366f1'.")
        return cleaned.lower()

    @field_validator("description")
    @classmethod
    def clean_desc(cls, v: str | None) -> str | None:
        return _strip_optional(v)


# -----------------------------------------------------------------------------
# Observation Notes
# -----------------------------------------------------------------------------
class ObservationNoteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    classification_id: int
    author_user_id: int | None = None
    author_name: str
    note_type: NoteType
    content: str
    is_verified: bool
    created_at: datetime
    updated_at: datetime


class ObservationNoteCreate(BaseModel):
    author_name: str | None = Field(default=None, min_length=2, max_length=120, examples=["Dr. Elena Rostova"])
    note_type: NoteType = Field(default="comment", examples=["verification"])
    content: str = Field(
        ...,
        min_length=3,
        max_length=2000,
        examples=["Spectral line analysis confirms ionized H-alpha emission across the outer filaments."],
    )
    is_verified: bool = Field(default=False)

    @field_validator("author_name")
    @classmethod
    def validate_author(cls, v: str | None) -> str | None:
        return _strip_required(v, "author_name", min_len=2) if v is not None else None

    @field_validator("content")
    @classmethod
    def validate_content(cls, v: str) -> str:
        return _strip_required(v, "content", min_len=3)


class ObservationNoteReplace(BaseModel):
    author_name: str = Field(..., min_length=2, max_length=120)
    note_type: NoteType = Field(...)
    content: str = Field(..., min_length=3, max_length=2000)
    is_verified: bool = Field(...)

    @field_validator("author_name")
    @classmethod
    def validate_author(cls, v: str) -> str:
        return _strip_required(v, "author_name", min_len=2)

    @field_validator("content")
    @classmethod
    def validate_content(cls, v: str) -> str:
        return _strip_required(v, "content", min_len=3)


class ObservationNoteUpdate(BaseModel):
    author_name: str | None = Field(default=None, min_length=2, max_length=120)
    note_type: NoteType | None = None
    content: str | None = Field(default=None, min_length=3, max_length=2000)
    is_verified: bool | None = None

    @field_validator("author_name")
    @classmethod
    def validate_author(cls, v: str | None) -> str | None:
        return _strip_required(v, "author_name", min_len=2) if v is not None else None

    @field_validator("content")
    @classmethod
    def validate_content(cls, v: str | None) -> str | None:
        return _strip_required(v, "content", min_len=3) if v is not None else None


# -----------------------------------------------------------------------------
# Classifications
# -----------------------------------------------------------------------------
class ClassificationOut(BaseModel):
    id: int
    original_name: str
    mime_type: str
    image_size: int
    image_url: str
    category: str
    category_label: str
    is_celestial: bool
    observatory_id: int | None
    observatory: ObservatorySummary | None
    created_by_username: str | None = None
    confidence: float
    object_name: str | None
    description: str | None
    visual_features: list[str]
    fun_fact: str | None
    model_used: str
    tags: list[TagSummary] = []
    notes_count: int = 0
    created_at: datetime


class ClassificationDetailOut(ClassificationOut):
    notes: list[ObservationNoteOut] = []


def _clean_visual_features(v: list[str]) -> list[str]:
    cleaned: list[str] = []
    for item in v:
        s = item.strip()
        if not s:
            raise ValueError("visual_features cannot contain empty strings.")
        if len(s) > 120:
            raise ValueError("Each visual feature must be at most 120 characters.")
        cleaned.append(s)
    return cleaned


class ClassificationCreate(BaseModel):
    category: str = Field(..., min_length=1, max_length=64, examples=["nebula"])
    observatory_id: int | None = Field(default=None, gt=0, examples=[1])
    object_name: str | None = Field(default=None, max_length=200, examples=["Carina Nebula (NGC 3372)"])
    description: str | None = Field(default=None, max_length=2000)
    fun_fact: str | None = Field(default=None, max_length=1000)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0, examples=[0.985])
    visual_features: list[str] = Field(default_factory=list, max_length=6)
    tag_ids: list[int] = Field(default_factory=list, max_length=15)
    original_name: str = Field(default="manual_observation.jpg", min_length=1, max_length=255)

    @field_validator("category")
    @classmethod
    def normalize_category(cls, v: str) -> str:
        return _strip_required(v, "category", min_len=1).lower()

    @field_validator("object_name", "description", "fun_fact")
    @classmethod
    def clean_optional_text(cls, v: str | None) -> str | None:
        return _strip_optional(v)

    @field_validator("original_name")
    @classmethod
    def clean_original_name(cls, v: str) -> str:
        return _strip_required(v, "original_name", min_len=1)

    @field_validator("visual_features")
    @classmethod
    def clean_features(cls, v: list[str]) -> list[str]:
        return _clean_visual_features(v)


class ObservatoryClassificationCreate(BaseModel):
    """Create a classification under a specific observatory (observatory_id comes from the path)."""

    category: str = Field(..., min_length=1, max_length=64, examples=["galaxy"])
    object_name: str | None = Field(default=None, max_length=200, examples=["Whirlpool Galaxy (M51)"])
    description: str | None = Field(default=None, max_length=2000)
    fun_fact: str | None = Field(default=None, max_length=1000)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0, examples=[0.97])
    visual_features: list[str] = Field(default_factory=list, max_length=6)
    tag_ids: list[int] = Field(default_factory=list, max_length=15)
    original_name: str = Field(default="observatory_capture.jpg", min_length=1, max_length=255)

    @field_validator("category")
    @classmethod
    def normalize_category(cls, v: str) -> str:
        return _strip_required(v, "category", min_len=1).lower()

    @field_validator("object_name", "description", "fun_fact")
    @classmethod
    def clean_optional_text(cls, v: str | None) -> str | None:
        return _strip_optional(v)

    @field_validator("original_name")
    @classmethod
    def clean_original_name(cls, v: str) -> str:
        return _strip_required(v, "original_name", min_len=1)

    @field_validator("visual_features")
    @classmethod
    def clean_features(cls, v: list[str]) -> list[str]:
        return _clean_visual_features(v)


class ClassificationReplace(BaseModel):
    """Full replacement payload for PUT /api/classifications/{id}."""

    category: str = Field(..., min_length=1, max_length=64)
    observatory_id: int | None = Field(default=None, gt=0)
    object_name: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    fun_fact: str | None = Field(default=None, max_length=1000)
    confidence: float = Field(..., ge=0.0, le=1.0)
    visual_features: list[str] = Field(default_factory=list, max_length=6)
    tag_ids: list[int] = Field(default_factory=list, max_length=15)

    @field_validator("category")
    @classmethod
    def normalize_category(cls, v: str) -> str:
        return _strip_required(v, "category", min_len=1).lower()

    @field_validator("object_name", "description", "fun_fact")
    @classmethod
    def clean_optional_text(cls, v: str | None) -> str | None:
        return _strip_optional(v)

    @field_validator("visual_features")
    @classmethod
    def clean_features(cls, v: list[str]) -> list[str]:
        return _clean_visual_features(v)


class ClassificationUpdate(BaseModel):
    """Partial update payload for PATCH /api/classifications/{id}."""

    category: str | None = Field(default=None, min_length=1, max_length=64)
    observatory_id: int | None = Field(default=None, gt=0)
    object_name: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    fun_fact: str | None = Field(default=None, max_length=1000)
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    visual_features: list[str] | None = Field(default=None, max_length=6)
    tag_ids: list[int] | None = Field(default=None, max_length=15)

    @field_validator("category")
    @classmethod
    def normalize_category(cls, v: str | None) -> str | None:
        return _strip_required(v, "category", min_len=1).lower() if v is not None else None

    @field_validator("object_name", "description", "fun_fact")
    @classmethod
    def clean_optional_text(cls, v: str | None) -> str | None:
        return _strip_optional(v)

    @field_validator("visual_features")
    @classmethod
    def clean_features(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return None
        return _clean_visual_features(v)


class ClassificationPage(BaseModel):
    items: list[ClassificationOut]
    total: int
    limit: int
    offset: int


# -----------------------------------------------------------------------------
# Analytics & Health
# -----------------------------------------------------------------------------
class CategoryStat(BaseModel):
    slug: str
    label: str
    is_celestial: bool
    count: int
    avg_confidence: float | None


class ObservatoryStat(BaseModel):
    id: int
    code: str
    name: str
    observatory_type: ObservatoryType
    count: int
    avg_confidence: float | None


class StatsOut(BaseModel):
    total: int
    celestial: int
    not_celestial: int
    total_observatories: int
    total_notes: int
    total_tags: int
    total_users: int
    avg_confidence: float | None
    last_classified_at: datetime | None
    by_category: list[CategoryStat]
    by_observatory: list[ObservatoryStat]


class HealthOut(BaseModel):
    status: str
    database: str
    classifier_mode: str
    model: str
    max_upload_mb: int
