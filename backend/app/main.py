"""Celestial Classifier — Fullstack FastAPI REST API with JWT Authentication.

Data Models & Relationships
---------------------------
One-to-One (1:1):
  - User              (1) ─── (1) AstronomerProfile

One-to-Many (1:N):
  - Category          (1) ──< (N) Classification
  - Observatory       (1) ──< (N) Classification
  - Classification    (1) ──< (N) ObservationNote
  - User              (1) ──< (N) Classification
  - User              (1) ──< (N) ObservationNote

Many-to-Many (M:N):
  - Classification    (M) >─< (N) Tag  (via `classification_tags`)

Authentication Policy
---------------------
- All GET endpoints (except GET /api/auth/me) are public.
- Auth signup/login/refresh endpoints are public.
- All entity POST, PUT, PATCH, and DELETE endpoints require a valid JWT Bearer token.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Request, Response, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session, selectinload

from .auth import create_token_pair, decode_token, get_current_user, hash_password, verify_password
from .classifier import ClassifierError, build_classifier
from .config import settings
from .db import engine, ensure_schema_and_seed, get_session, ping_db, wait_for_db
from .models import (
    AstronomerProfile,
    Category,
    Classification,
    ObservationNote,
    Observatory,
    Tag,
    User,
    classification_tags,
)
from .schemas import (
    AstronomerProfileOut,
    AuthResponse,
    CategoryOut,
    CategoryStat,
    ChangePasswordRequest,
    ClassificationCreate,
    ClassificationDetailOut,
    ClassificationOut,
    ClassificationPage,
    ClassificationReplace,
    ClassificationUpdate,
    HealthOut,
    LoginRequest,
    MessageOut,
    NoteType,
    ObservationNoteCreate,
    ObservationNoteOut,
    ObservationNoteReplace,
    ObservationNoteUpdate,
    ObservatoryClassificationCreate,
    ObservatoryCreate,
    ObservatoryOut,
    ObservatoryReplace,
    ObservatoryStat,
    ObservatorySummary,
    ObservatoryType,
    ObservatoryUpdate,
    RefreshTokenRequest,
    SignupRequest,
    StatsOut,
    TagCreate,
    TagOut,
    TagReplace,
    TagSummary,
    TagUpdate,
    TokenPairOut,
    UserMeOut,
    UserMeUpdate,
    UsernameUpdateRequest,
)

logging.basicConfig(
    level=settings.log_level.upper(),
    format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
)
log = logging.getLogger("celestial")

STATIC_DIR = Path(__file__).parent / "static"

# 1x1 dark-indigo PNG placeholder for manual JSON classification entries
TINY_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15c4"
    b"\x00\x00\x00\rIDATx\x9cc\xf8\xff\xff?\x00\x05\xfe\x02\xfe\r\xef\x0f\n\x00\x00\x00\x00IEND\xaeB`\x82"
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    wait_for_db()
    ensure_schema_and_seed()
    app.state.classifier = build_classifier(settings)
    log.info(
        "%s ready — classifier=%s model=%s",
        settings.app_name,
        app.state.classifier.mode,
        app.state.classifier.model_name,
    )
    yield
    engine.dispose()


app = FastAPI(
    title=settings.app_name,
    description=(
        "Fullstack REST API and relational observatory platform with JWT authentication. "
        "Demonstrates 1:1 (User ↔ AstronomerProfile), 1:N (Category/Observatory → Classification → ObservationNote), "
        "and M:N (Classification ↔ Tag) relationships."
    ),
    version="3.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# -----------------------------------------------------------------------------
# Serialization & Validation Helpers
# -----------------------------------------------------------------------------
def sniff_image_type(data: bytes) -> str | None:
    """Detect the real image type from magic bytes (never trust client headers)."""
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def _note_counts_for(db: Session, classification_ids: list[int]) -> dict[int, int]:
    if not classification_ids:
        return {}
    rows = db.execute(
        select(ObservationNote.classification_id, func.count(ObservationNote.id))
        .where(ObservationNote.classification_id.in_(classification_ids))
        .group_by(ObservationNote.classification_id)
    ).all()
    return {cid: count for cid, count in rows}


def to_user_me_out(db: Session, user: User) -> UserMeOut:
    profile = user.profile
    if profile is None:
        profile = AstronomerProfile(user_id=user.id, full_name=user.username)
        db.add(profile)
        db.commit()
        db.refresh(profile)

    clf_count = db.scalar(select(func.count(Classification.id)).where(Classification.created_by_user_id == user.id)) or 0
    note_count = db.scalar(select(func.count(ObservationNote.id)).where(ObservationNote.author_user_id == user.id)) or 0

    home_obs_summary = (
        ObservatorySummary.model_validate(profile.home_observatory, from_attributes=True)
        if profile.home_observatory is not None
        else None
    )
    profile_out = AstronomerProfileOut(
        id=profile.id,
        user_id=profile.user_id,
        full_name=profile.full_name,
        affiliation=profile.affiliation,
        specialization=profile.specialization,
        bio=profile.bio,
        home_observatory_id=profile.home_observatory_id,
        home_observatory=home_obs_summary,
        orcid=profile.orcid,
        updated_at=profile.updated_at,
    )
    return UserMeOut(
        id=user.id,
        username=user.username,
        email=user.email,
        is_active=user.is_active,
        created_at=user.created_at,
        updated_at=user.updated_at,
        profile=profile_out,
        classifications_count=clf_count,
        notes_count=note_count,
    )


def to_auth_response(db: Session, user: User) -> AuthResponse:
    tokens = create_token_pair(user)
    return AuthResponse(
        access_token=str(tokens["access_token"]),
        refresh_token=str(tokens["refresh_token"]),
        token_type="bearer",
        expires_in=int(tokens["expires_in"]),
        user=to_user_me_out(db, user),
    )


def to_observatory_out(obs: Observatory, classification_count: int = 0) -> ObservatoryOut:
    return ObservatoryOut(
        id=obs.id,
        code=obs.code,
        name=obs.name,
        location=obs.location,
        observatory_type=obs.observatory_type,  # type: ignore[arg-type]
        aperture_meters=float(obs.aperture_meters) if obs.aperture_meters is not None else None,
        description=obs.description,
        created_at=obs.created_at,
        classification_count=classification_count,
    )


def to_tag_out(tag: Tag, classification_count: int = 0) -> TagOut:
    return TagOut(
        id=tag.id,
        slug=tag.slug,
        name=tag.name,
        color=tag.color,
        description=tag.description,
        created_at=tag.created_at,
        classification_count=classification_count,
    )


def to_note_out(note: ObservationNote) -> ObservationNoteOut:
    return ObservationNoteOut.model_validate(note, from_attributes=True)


def to_classification_out(c: Classification, notes_count: int = 0) -> ClassificationOut:
    obs_summary = (
        ObservatorySummary.model_validate(c.observatory, from_attributes=True)
        if c.observatory is not None
        else None
    )
    tag_summaries = [TagSummary.model_validate(t, from_attributes=True) for t in (c.tags or [])]
    return ClassificationOut(
        id=c.id,
        original_name=c.original_name,
        mime_type=c.mime_type,
        image_size=c.image_size,
        image_url=f"/api/classifications/{c.id}/image",
        category=c.category,
        category_label=c.category_ref.label,
        is_celestial=c.category_ref.is_celestial,
        observatory_id=c.observatory_id,
        observatory=obs_summary,
        created_by_username=c.created_by.username if c.created_by is not None else None,
        confidence=float(c.confidence),
        object_name=c.object_name,
        description=c.description,
        visual_features=list(c.visual_features or []),
        fun_fact=c.fun_fact,
        model_used=c.model_used,
        tags=tag_summaries,
        notes_count=notes_count,
        created_at=c.created_at,
    )


def to_classification_detail(c: Classification) -> ClassificationDetailOut:
    base = to_classification_out(c, notes_count=len(c.notes))
    return ClassificationDetailOut(
        **base.model_dump(),
        notes=[to_note_out(n) for n in c.notes],
    )


def get_category_or_404(db: Session, slug: str) -> Category:
    category = db.get(Category, slug.strip().lower())
    if category is None:
        raise HTTPException(
            status_code=404,
            detail=f"Category '{slug}' not found. Use GET /api/categories to list valid slugs.",
        )
    return category


def validate_category_or_400(db: Session, slug: str) -> Category:
    category = db.get(Category, slug)
    if category is None:
        raise HTTPException(
            status_code=400,
            detail=f"Category '{slug}' is not valid. Use GET /api/categories to see available categories.",
        )
    return category


def get_observatory_or_404(db: Session, observatory_id: int) -> Observatory:
    obs = db.get(Observatory, observatory_id)
    if obs is None:
        raise HTTPException(status_code=404, detail=f"Observatory #{observatory_id} not found.")
    return obs


def get_tag_or_404(db: Session, tag_id: int) -> Tag:
    tag = db.get(Tag, tag_id)
    if tag is None:
        raise HTTPException(status_code=404, detail=f"Tag #{tag_id} not found.")
    return tag


def resolve_tags_or_400(db: Session, tag_ids: list[int]) -> list[Tag]:
    if not tag_ids:
        return []
    unique_ids = list(dict.fromkeys(tag_ids))
    tags = list(db.scalars(select(Tag).where(Tag.id.in_(unique_ids))).all())
    if len(tags) != len(unique_ids):
        found = {t.id for t in tags}
        missing = [tid for tid in unique_ids if tid not in found]
        raise HTTPException(status_code=400, detail=f"Unknown tag ID(s): {missing}.")
    return tags


def get_classification_or_404(db: Session, classification_id: int, *, load_notes: bool = False) -> Classification:
    if load_notes:
        record = db.scalar(
            select(Classification)
            .options(selectinload(Classification.notes), selectinload(Classification.tags))
            .where(Classification.id == classification_id)
        )
    else:
        record = db.get(Classification, classification_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Classification #{classification_id} not found.")
    return record


def get_note_or_404(db: Session, note_id: int) -> ObservationNote:
    note = db.get(ObservationNote, note_id)
    if note is None:
        raise HTTPException(status_code=404, detail=f"Observation note #{note_id} not found.")
    return note


def _check_unique_observatory_code(db: Session, code: str, *, exclude_id: int | None = None) -> None:
    stmt = select(Observatory).where(func.upper(Observatory.code) == code.upper())
    if exclude_id is not None:
        stmt = stmt.where(Observatory.id != exclude_id)
    if db.scalar(stmt) is not None:
        raise HTTPException(status_code=409, detail=f"An observatory with code '{code}' already exists.")


def _check_unique_tag_slug(db: Session, slug: str, *, exclude_id: int | None = None) -> None:
    stmt = select(Tag).where(func.lower(Tag.slug) == slug.lower())
    if exclude_id is not None:
        stmt = stmt.where(Tag.id != exclude_id)
    if db.scalar(stmt) is not None:
        raise HTTPException(status_code=409, detail=f"A tag with slug '{slug}' already exists.")


def _check_unique_username(db: Session, username: str, *, exclude_id: int | None = None) -> None:
    stmt = select(User).where(func.lower(User.username) == username.lower())
    if exclude_id is not None:
        stmt = stmt.where(User.id != exclude_id)
    if db.scalar(stmt) is not None:
        raise HTTPException(status_code=409, detail=f"Username '{username}' is already taken.")


def _check_unique_email(db: Session, email: str, *, exclude_id: int | None = None) -> None:
    stmt = select(User).where(func.lower(User.email) == email.lower())
    if exclude_id is not None:
        stmt = stmt.where(User.id != exclude_id)
    if db.scalar(stmt) is not None:
        raise HTTPException(status_code=409, detail=f"Email '{email}' is already registered.")


def _create_manual_classification(
    db: Session,
    *,
    category_slug: str,
    observatory_id: int | None,
    created_by_user_id: int,
    confidence: float,
    object_name: str | None,
    description: str | None,
    visual_features: list[str],
    fun_fact: str | None,
    original_name: str,
    tag_ids: list[int],
) -> ClassificationOut:
    validate_category_or_400(db, category_slug)
    if observatory_id is not None:
        get_observatory_or_404(db, observatory_id)
    tags = resolve_tags_or_400(db, tag_ids)

    record = Classification(
        original_name=original_name[:255],
        mime_type="image/png",
        image_size=len(TINY_PNG),
        image_data=TINY_PNG,
        category=category_slug,
        observatory_id=observatory_id,
        created_by_user_id=created_by_user_id,
        confidence=Decimal(f"{confidence:.3f}"),
        object_name=object_name,
        description=description,
        visual_features=visual_features,
        fun_fact=fun_fact,
        model_used="manual_entry",
        tags=tags,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    log.info(
        "Created manual classification #%d: category=%s observatory_id=%s user_id=%d",
        record.id,
        record.category,
        record.observatory_id,
        created_by_user_id,
    )
    return to_classification_out(record, notes_count=0)


# -----------------------------------------------------------------------------
# Authentication & User Profile (1:1 User <-> AstronomerProfile)
# -----------------------------------------------------------------------------
@app.post(
    "/api/auth/signup",
    response_model=AuthResponse,
    status_code=201,
    tags=["auth"],
    summary="Register a new astronomer account and receive JWT tokens",
)
def signup(payload: SignupRequest, db: Session = Depends(get_session)) -> AuthResponse:
    _check_unique_username(db, payload.username)
    _check_unique_email(db, payload.email)
    if payload.home_observatory_id is not None:
        get_observatory_or_404(db, payload.home_observatory_id)

    user = User(
        username=payload.username,
        email=payload.email,
        password_hash=hash_password(payload.password),
        is_active=True,
    )
    db.add(user)
    db.flush()

    profile = AstronomerProfile(
        user_id=user.id,
        full_name=payload.full_name or payload.username,
        affiliation=payload.affiliation,
        specialization=payload.specialization,
        home_observatory_id=payload.home_observatory_id,
    )
    db.add(profile)
    db.commit()
    db.refresh(user)
    log.info("Registered new user #%d (%s)", user.id, user.username)
    return to_auth_response(db, user)


@app.post(
    "/api/auth/login",
    response_model=AuthResponse,
    tags=["auth"],
    summary="Authenticate with username/email and password to receive JWT access & refresh tokens",
)
def login(payload: LoginRequest, db: Session = Depends(get_session)) -> AuthResponse:
    identifier = payload.username.strip().lower()
    user = db.scalar(
        select(User)
        .options(selectinload(User.profile))
        .where(or_(func.lower(User.username) == identifier, func.lower(User.email) == identifier))
    )
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is deactivated.")

    log.info("User #%d (%s) signed in", user.id, user.username)
    return to_auth_response(db, user)


@app.post(
    "/api/auth/refresh",
    response_model=TokenPairOut,
    tags=["auth"],
    summary="Exchange a valid JWT refresh token for a fresh access/refresh token pair",
)
def refresh_token(payload: RefreshTokenRequest, db: Session = Depends(get_session)) -> TokenPairOut:
    claims = decode_token(payload.refresh_token, expected_type="refresh")
    try:
        user_id = int(claims["sub"])
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=401, detail="Malformed refresh token.") from exc

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="User account not found or inactive.")

    tokens = create_token_pair(user)
    return TokenPairOut(
        access_token=str(tokens["access_token"]),
        refresh_token=str(tokens["refresh_token"]),
        token_type="bearer",
        expires_in=int(tokens["expires_in"]),
    )


@app.get(
    "/api/auth/me",
    response_model=UserMeOut,
    tags=["auth"],
    summary="Get the authenticated user's account and 1:1 astronomer profile",
)
def get_me(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
) -> UserMeOut:
    return to_user_me_out(db, current_user)


@app.patch(
    "/api/auth/me",
    response_model=AuthResponse,
    tags=["auth"],
    summary="Update current user's username, email, and/or 1:1 astronomer profile",
)
def update_me(
    payload: UserMeUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
) -> AuthResponse:
    if not payload.model_fields_set:
        raise HTTPException(status_code=400, detail="At least one field must be provided.")

    if "username" in payload.model_fields_set:
        if payload.username is None:
            raise HTTPException(status_code=400, detail="username cannot be null.")
        _check_unique_username(db, payload.username, exclude_id=current_user.id)
        current_user.username = payload.username

    if "email" in payload.model_fields_set:
        if payload.email is None:
            raise HTTPException(status_code=400, detail="email cannot be null.")
        _check_unique_email(db, payload.email, exclude_id=current_user.id)
        current_user.email = payload.email

    profile = current_user.profile
    if profile is None:
        profile = AstronomerProfile(user_id=current_user.id)
        db.add(profile)
        db.flush()

    if "home_observatory_id" in payload.model_fields_set:
        if payload.home_observatory_id is not None:
            get_observatory_or_404(db, payload.home_observatory_id)
        profile.home_observatory_id = payload.home_observatory_id

    for field_name in ("full_name", "affiliation", "specialization", "bio", "orcid"):
        if field_name in payload.model_fields_set:
            setattr(profile, field_name, getattr(payload, field_name))

    now = datetime.now(timezone.utc)
    current_user.updated_at = now
    profile.updated_at = now
    db.commit()
    db.refresh(current_user)
    db.refresh(profile)
    log.info("Updated profile for user #%d (%s)", current_user.id, current_user.username)
    return to_auth_response(db, current_user)


@app.patch(
    "/api/auth/me/username",
    response_model=AuthResponse,
    tags=["auth"],
    summary="Update the authenticated user's username",
)
def update_username(
    payload: UsernameUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
) -> AuthResponse:
    _check_unique_username(db, payload.username, exclude_id=current_user.id)
    current_user.username = payload.username
    current_user.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(current_user)
    log.info("Updated username for user #%d -> %s", current_user.id, current_user.username)
    return to_auth_response(db, current_user)


@app.post(
    "/api/auth/change-password",
    response_model=MessageOut,
    tags=["auth"],
    summary="Change the authenticated user's password",
)
def change_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
) -> MessageOut:
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    if payload.current_password == payload.new_password:
        raise HTTPException(status_code=400, detail="New password must differ from the current password.")

    current_user.password_hash = hash_password(payload.new_password)
    current_user.updated_at = datetime.now(timezone.utc)
    db.commit()
    log.info("Changed password for user #%d (%s)", current_user.id, current_user.username)
    return MessageOut(detail="Password updated successfully.")


# -----------------------------------------------------------------------------
# System
# -----------------------------------------------------------------------------
@app.get("/api/health", response_model=HealthOut, tags=["system"], summary="System health & database status")
def health(request: Request, response: Response) -> HealthOut:
    db_ok = ping_db()
    if not db_ok:
        response.status_code = 503
    clf = request.app.state.classifier
    return HealthOut(
        status="ok" if db_ok else "degraded",
        database="up" if db_ok else "down",
        classifier_mode=clf.mode,
        model=clf.model_name,
        max_upload_mb=settings.max_upload_mb,
    )


# -----------------------------------------------------------------------------
# Categories & Related Data (Public GET)
# -----------------------------------------------------------------------------
@app.get("/api/categories", response_model=list[CategoryOut], tags=["categories"], summary="List all categories")
def list_categories(
    is_celestial: bool | None = Query(default=None, description="Filter by celestial vs non-celestial"),
    db: Session = Depends(get_session),
) -> list[CategoryOut]:
    stmt = (
        select(Category, func.count(Classification.id))
        .outerjoin(Classification, Classification.category == Category.slug)
        .group_by(Category.slug)
        .order_by(Category.sort_order)
    )
    if is_celestial is not None:
        stmt = stmt.where(Category.is_celestial.is_(is_celestial))
    rows = db.execute(stmt).all()
    return [
        CategoryOut(
            slug=cat.slug,
            label=cat.label,
            description=cat.description,
            is_celestial=cat.is_celestial,
            classification_count=count,
        )
        for cat, count in rows
    ]


@app.get("/api/categories/{slug}", response_model=CategoryOut, tags=["categories"], summary="Get single category by slug")
def get_category(slug: str, db: Session = Depends(get_session)) -> CategoryOut:
    cat = get_category_or_404(db, slug)
    count = db.scalar(select(func.count(Classification.id)).where(Classification.category == cat.slug)) or 0
    return CategoryOut(
        slug=cat.slug,
        label=cat.label,
        description=cat.description,
        is_celestial=cat.is_celestial,
        classification_count=count,
    )


@app.get(
    "/api/categories/{slug}/classifications",
    response_model=ClassificationPage,
    tags=["categories"],
    summary="List classifications belonging to a category",
)
def list_category_classifications(
    slug: str,
    observatory_id: int | None = Query(default=None, gt=0, description="Optional filter by observatory ID"),
    limit: int = Query(default=12, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_session),
) -> ClassificationPage:
    cat = get_category_or_404(db, slug)
    query = select(Classification).where(Classification.category == cat.slug)
    count_query = select(func.count(Classification.id)).where(Classification.category == cat.slug)
    if observatory_id is not None:
        query = query.where(Classification.observatory_id == observatory_id)
        count_query = count_query.where(Classification.observatory_id == observatory_id)

    total = db.scalar(count_query) or 0
    rows = db.scalars(
        query.order_by(Classification.created_at.desc(), Classification.id.desc()).limit(limit).offset(offset)
    ).all()
    note_counts = _note_counts_for(db, [r.id for r in rows])
    return ClassificationPage(
        items=[to_classification_out(r, notes_count=note_counts.get(r.id, 0)) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


# -----------------------------------------------------------------------------
# Observatories CRUD & Related Data (GET public; POST/PUT/PATCH/DELETE protected)
# -----------------------------------------------------------------------------
@app.get("/api/observatories", response_model=list[ObservatoryOut], tags=["observatories"], summary="List observatories")
def list_observatories(
    observatory_type: ObservatoryType | None = Query(default=None, description="Filter by space, ground, radio, or amateur"),
    search: str | None = Query(default=None, min_length=1, max_length=100, description="Case-insensitive substring match"),
    db: Session = Depends(get_session),
) -> list[ObservatoryOut]:
    stmt = (
        select(Observatory, func.count(Classification.id))
        .outerjoin(Classification, Classification.observatory_id == Observatory.id)
        .group_by(Observatory.id)
        .order_by(Observatory.id.asc())
    )
    if observatory_type is not None:
        stmt = stmt.where(Observatory.observatory_type == observatory_type)
    if search is not None:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            Observatory.name.ilike(pattern)
            | Observatory.code.ilike(pattern)
            | Observatory.location.ilike(pattern)
        )
    rows = db.execute(stmt).all()
    return [to_observatory_out(obs, classification_count=count) for obs, count in rows]


@app.post(
    "/api/observatories",
    response_model=ObservatoryOut,
    status_code=201,
    tags=["observatories"],
    summary="Create a new observatory (requires JWT)",
)
def create_observatory(
    payload: ObservatoryCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
) -> ObservatoryOut:
    _check_unique_observatory_code(db, payload.code)
    obs = Observatory(
        code=payload.code,
        name=payload.name,
        location=payload.location,
        observatory_type=payload.observatory_type,
        aperture_meters=Decimal(f"{payload.aperture_meters:.2f}") if payload.aperture_meters is not None else None,
        description=payload.description,
    )
    db.add(obs)
    db.commit()
    db.refresh(obs)
    log.info("User %s created observatory #%d: %s", current_user.username, obs.id, obs.code)
    return to_observatory_out(obs, classification_count=0)


@app.get(
    "/api/observatories/{observatory_id}",
    response_model=ObservatoryOut,
    tags=["observatories"],
    summary="Get an observatory by ID",
)
def get_observatory(observatory_id: int, db: Session = Depends(get_session)) -> ObservatoryOut:
    obs = get_observatory_or_404(db, observatory_id)
    count = db.scalar(select(func.count(Classification.id)).where(Classification.observatory_id == obs.id)) or 0
    return to_observatory_out(obs, classification_count=count)


@app.put(
    "/api/observatories/{observatory_id}",
    response_model=ObservatoryOut,
    tags=["observatories"],
    summary="Replace an observatory (requires JWT)",
)
def replace_observatory(
    observatory_id: int,
    payload: ObservatoryReplace,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
) -> ObservatoryOut:
    obs = get_observatory_or_404(db, observatory_id)
    _check_unique_observatory_code(db, payload.code, exclude_id=obs.id)

    obs.code = payload.code
    obs.name = payload.name
    obs.location = payload.location
    obs.observatory_type = payload.observatory_type
    obs.aperture_meters = Decimal(f"{payload.aperture_meters:.2f}") if payload.aperture_meters is not None else None
    obs.description = payload.description

    db.commit()
    db.refresh(obs)
    count = db.scalar(select(func.count(Classification.id)).where(Classification.observatory_id == obs.id)) or 0
    return to_observatory_out(obs, classification_count=count)


@app.patch(
    "/api/observatories/{observatory_id}",
    response_model=ObservatoryOut,
    tags=["observatories"],
    summary="Partially update an observatory (requires JWT)",
)
def update_observatory(
    observatory_id: int,
    payload: ObservatoryUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
) -> ObservatoryOut:
    obs = get_observatory_or_404(db, observatory_id)
    if not payload.model_fields_set:
        raise HTTPException(status_code=400, detail="At least one field must be provided for PATCH.")

    if "code" in payload.model_fields_set:
        if payload.code is None:
            raise HTTPException(status_code=400, detail="code cannot be null.")
        _check_unique_observatory_code(db, payload.code, exclude_id=obs.id)
        obs.code = payload.code
    if "name" in payload.model_fields_set:
        if payload.name is None:
            raise HTTPException(status_code=400, detail="name cannot be null.")
        obs.name = payload.name
    if "location" in payload.model_fields_set:
        if payload.location is None:
            raise HTTPException(status_code=400, detail="location cannot be null.")
        obs.location = payload.location
    if "observatory_type" in payload.model_fields_set:
        if payload.observatory_type is None:
            raise HTTPException(status_code=400, detail="observatory_type cannot be null.")
        obs.observatory_type = payload.observatory_type
    if "aperture_meters" in payload.model_fields_set:
        obs.aperture_meters = (
            Decimal(f"{payload.aperture_meters:.2f}") if payload.aperture_meters is not None else None
        )
    if "description" in payload.model_fields_set:
        obs.description = payload.description

    db.commit()
    db.refresh(obs)
    count = db.scalar(select(func.count(Classification.id)).where(Classification.observatory_id == obs.id)) or 0
    return to_observatory_out(obs, classification_count=count)


@app.delete(
    "/api/observatories/{observatory_id}",
    status_code=204,
    tags=["observatories"],
    summary="Delete an observatory (requires JWT)",
)
def delete_observatory(
    observatory_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
) -> Response:
    obs = get_observatory_or_404(db, observatory_id)
    db.delete(obs)
    db.commit()
    log.info("User %s deleted observatory #%d", current_user.username, observatory_id)
    return Response(status_code=204)


@app.get(
    "/api/observatories/{observatory_id}/classifications",
    response_model=ClassificationPage,
    tags=["observatories"],
    summary="List classifications captured by an observatory",
)
def list_observatory_classifications(
    observatory_id: int,
    category: str | None = Query(default=None, description="Optional filter by category slug"),
    limit: int = Query(default=12, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_session),
) -> ClassificationPage:
    obs = get_observatory_or_404(db, observatory_id)
    query = select(Classification).where(Classification.observatory_id == obs.id)
    count_query = select(func.count(Classification.id)).where(Classification.observatory_id == obs.id)
    if category is not None:
        query = query.where(Classification.category == category.strip().lower())
        count_query = count_query.where(Classification.category == category.strip().lower())

    total = db.scalar(count_query) or 0
    rows = db.scalars(
        query.order_by(Classification.created_at.desc(), Classification.id.desc()).limit(limit).offset(offset)
    ).all()
    note_counts = _note_counts_for(db, [r.id for r in rows])
    return ClassificationPage(
        items=[to_classification_out(r, notes_count=note_counts.get(r.id, 0)) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@app.post(
    "/api/observatories/{observatory_id}/classifications",
    response_model=ClassificationOut,
    status_code=201,
    tags=["observatories"],
    summary="Create a classification under a specific observatory (requires JWT)",
)
def create_observatory_classification(
    observatory_id: int,
    payload: ObservatoryClassificationCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
) -> ClassificationOut:
    obs = get_observatory_or_404(db, observatory_id)
    return _create_manual_classification(
        db,
        category_slug=payload.category,
        observatory_id=obs.id,
        created_by_user_id=current_user.id,
        confidence=payload.confidence,
        object_name=payload.object_name,
        description=payload.description,
        visual_features=payload.visual_features,
        fun_fact=payload.fun_fact,
        original_name=payload.original_name,
        tag_ids=payload.tag_ids,
    )


# -----------------------------------------------------------------------------
# Tags CRUD & Many-to-Many Relationships (GET public; POST/PUT/PATCH/DELETE protected)
# -----------------------------------------------------------------------------
@app.get("/api/tags", response_model=list[TagOut], tags=["tags"], summary="List all scientific tags")
def list_tags(db: Session = Depends(get_session)) -> list[TagOut]:
    stmt = (
        select(Tag, func.count(classification_tags.c.classification_id))
        .outerjoin(classification_tags, classification_tags.c.tag_id == Tag.id)
        .group_by(Tag.id)
        .order_by(Tag.id.asc())
    )
    rows = db.execute(stmt).all()
    return [to_tag_out(tag, classification_count=count) for tag, count in rows]


@app.post(
    "/api/tags",
    response_model=TagOut,
    status_code=201,
    tags=["tags"],
    summary="Create a new scientific tag (requires JWT)",
)
def create_tag(
    payload: TagCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
) -> TagOut:
    _check_unique_tag_slug(db, payload.slug)
    tag = Tag(
        slug=payload.slug,
        name=payload.name,
        color=payload.color,
        description=payload.description,
    )
    db.add(tag)
    db.commit()
    db.refresh(tag)
    log.info("User %s created tag #%d (%s)", current_user.username, tag.id, tag.slug)
    return to_tag_out(tag, classification_count=0)


@app.get("/api/tags/{tag_id}", response_model=TagOut, tags=["tags"], summary="Get a single tag by ID")
def get_tag(tag_id: int, db: Session = Depends(get_session)) -> TagOut:
    tag = get_tag_or_404(db, tag_id)
    count = (
        db.scalar(
            select(func.count(classification_tags.c.classification_id)).where(classification_tags.c.tag_id == tag.id)
        )
        or 0
    )
    return to_tag_out(tag, classification_count=count)


@app.put(
    "/api/tags/{tag_id}",
    response_model=TagOut,
    tags=["tags"],
    summary="Replace a tag (requires JWT)",
)
def replace_tag(
    tag_id: int,
    payload: TagReplace,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
) -> TagOut:
    tag = get_tag_or_404(db, tag_id)
    _check_unique_tag_slug(db, payload.slug, exclude_id=tag.id)
    tag.slug = payload.slug
    tag.name = payload.name
    tag.color = payload.color
    tag.description = payload.description
    db.commit()
    db.refresh(tag)
    count = (
        db.scalar(
            select(func.count(classification_tags.c.classification_id)).where(classification_tags.c.tag_id == tag.id)
        )
        or 0
    )
    return to_tag_out(tag, classification_count=count)


@app.patch(
    "/api/tags/{tag_id}",
    response_model=TagOut,
    tags=["tags"],
    summary="Partially update a tag (requires JWT)",
)
def update_tag(
    tag_id: int,
    payload: TagUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
) -> TagOut:
    tag = get_tag_or_404(db, tag_id)
    if not payload.model_fields_set:
        raise HTTPException(status_code=400, detail="At least one field must be provided for PATCH.")

    if "slug" in payload.model_fields_set:
        if payload.slug is None:
            raise HTTPException(status_code=400, detail="slug cannot be null.")
        _check_unique_tag_slug(db, payload.slug, exclude_id=tag.id)
        tag.slug = payload.slug
    if "name" in payload.model_fields_set:
        if payload.name is None:
            raise HTTPException(status_code=400, detail="name cannot be null.")
        tag.name = payload.name
    if "color" in payload.model_fields_set:
        if payload.color is None:
            raise HTTPException(status_code=400, detail="color cannot be null.")
        tag.color = payload.color
    if "description" in payload.model_fields_set:
        tag.description = payload.description

    db.commit()
    db.refresh(tag)
    count = (
        db.scalar(
            select(func.count(classification_tags.c.classification_id)).where(classification_tags.c.tag_id == tag.id)
        )
        or 0
    )
    return to_tag_out(tag, classification_count=count)


@app.delete(
    "/api/tags/{tag_id}",
    status_code=204,
    tags=["tags"],
    summary="Delete a tag (requires JWT)",
)
def delete_tag(
    tag_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
) -> Response:
    tag = get_tag_or_404(db, tag_id)
    db.delete(tag)
    db.commit()
    log.info("User %s deleted tag #%d", current_user.username, tag_id)
    return Response(status_code=204)


@app.get(
    "/api/tags/{tag_id}/classifications",
    response_model=ClassificationPage,
    tags=["tags"],
    summary="List classifications associated with a tag (M:N)",
)
def list_tag_classifications(
    tag_id: int,
    limit: int = Query(default=12, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_session),
) -> ClassificationPage:
    tag = get_tag_or_404(db, tag_id)
    query = (
        select(Classification)
        .join(classification_tags, classification_tags.c.classification_id == Classification.id)
        .where(classification_tags.c.tag_id == tag.id)
    )
    count_query = select(func.count(classification_tags.c.classification_id)).where(
        classification_tags.c.tag_id == tag.id
    )
    total = db.scalar(count_query) or 0
    rows = db.scalars(
        query.order_by(Classification.created_at.desc(), Classification.id.desc()).limit(limit).offset(offset)
    ).all()
    note_counts = _note_counts_for(db, [r.id for r in rows])
    return ClassificationPage(
        items=[to_classification_out(r, notes_count=note_counts.get(r.id, 0)) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


# -----------------------------------------------------------------------------
# Classifications CRUD (GET public; POST/PUT/PATCH/DELETE protected)
# -----------------------------------------------------------------------------
@app.post(
    "/api/classify",
    response_model=ClassificationOut,
    status_code=201,
    tags=["classifications"],
    summary="Upload and classify an astronomical image (requires JWT)",
)
def classify(
    request: Request,
    file: UploadFile = File(..., description="JPEG, PNG or WEBP image"),
    observatory_id: int | None = Form(default=None, gt=0, description="Optional observatory ID"),
    tag_ids: str | None = Form(default=None, description="Optional comma-separated tag IDs (e.g. '1,2')"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
) -> ClassificationOut:
    if observatory_id is not None:
        get_observatory_or_404(db, observatory_id)

    parsed_tag_ids: list[int] = []
    if tag_ids:
        for chunk in tag_ids.split(","):
            s = chunk.strip()
            if not s:
                continue
            try:
                parsed_tag_ids.append(int(s))
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=f"Invalid tag_id '{s}'.") from exc
    tags = resolve_tags_or_400(db, parsed_tag_ids)

    max_bytes = settings.max_upload_bytes
    data = file.file.read(max_bytes + 1)
    if not data:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")
    if len(data) > max_bytes:
        raise HTTPException(status_code=413, detail=f"Image is too large (max {settings.max_upload_mb} MB).")

    mime_type = sniff_image_type(data)
    if mime_type is None:
        raise HTTPException(status_code=415, detail="Unsupported file type. Please upload a JPEG, PNG or WEBP image.")

    categories = db.scalars(select(Category).order_by(Category.sort_order)).all()
    if not categories:
        raise HTTPException(status_code=500, detail="No categories configured in the database.")

    try:
        result = request.app.state.classifier.classify(data, mime_type, categories)
    except ClassifierError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    record = Classification(
        original_name=(file.filename or "upload")[:255],
        mime_type=mime_type,
        image_size=len(data),
        image_data=data,
        observatory_id=observatory_id,
        created_by_user_id=current_user.id,
        tags=tags,
        **result,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    log.info(
        "User %s saved classification #%d: %s (%.0f%%)",
        current_user.username,
        record.id,
        record.category,
        float(record.confidence) * 100,
    )
    return to_classification_out(record, notes_count=0)


@app.post(
    "/api/classifications",
    response_model=ClassificationOut,
    status_code=201,
    tags=["classifications"],
    summary="Create a classification via JSON (requires JWT)",
)
def create_classification(
    payload: ClassificationCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
) -> ClassificationOut:
    return _create_manual_classification(
        db,
        category_slug=payload.category,
        observatory_id=payload.observatory_id,
        created_by_user_id=current_user.id,
        confidence=payload.confidence,
        object_name=payload.object_name,
        description=payload.description,
        visual_features=payload.visual_features,
        fun_fact=payload.fun_fact,
        original_name=payload.original_name,
        tag_ids=payload.tag_ids,
    )


@app.get(
    "/api/classifications",
    response_model=ClassificationPage,
    tags=["classifications"],
    summary="List paginated and filterable classifications",
)
def list_classifications(
    category: str | None = Query(default=None, description="Filter by category slug"),
    observatory_id: int | None = Query(default=None, gt=0, description="Filter by observatory ID"),
    tag_id: int | None = Query(default=None, gt=0, description="Filter by M:N tag ID"),
    is_celestial: bool | None = Query(default=None, description="Filter by celestial vs non-celestial"),
    min_confidence: float | None = Query(default=None, ge=0.0, le=1.0, description="Minimum confidence threshold"),
    limit: int = Query(default=12, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_session),
) -> ClassificationPage:
    query = select(Classification)
    count_query = select(func.count(Classification.id))

    if is_celestial is not None:
        query = query.join(Category, Classification.category == Category.slug).where(
            Category.is_celestial.is_(is_celestial)
        )
        count_query = count_query.join(Category, Classification.category == Category.slug).where(
            Category.is_celestial.is_(is_celestial)
        )
    if tag_id is not None:
        query = query.join(classification_tags, classification_tags.c.classification_id == Classification.id).where(
            classification_tags.c.tag_id == tag_id
        )
        count_query = count_query.join(
            classification_tags, classification_tags.c.classification_id == Classification.id
        ).where(classification_tags.c.tag_id == tag_id)
    if category is not None:
        cat_slug = category.strip().lower()
        query = query.where(Classification.category == cat_slug)
        count_query = count_query.where(Classification.category == cat_slug)
    if observatory_id is not None:
        query = query.where(Classification.observatory_id == observatory_id)
        count_query = count_query.where(Classification.observatory_id == observatory_id)
    if min_confidence is not None:
        threshold = Decimal(f"{min_confidence:.3f}")
        query = query.where(Classification.confidence >= threshold)
        count_query = count_query.where(Classification.confidence >= threshold)

    total = db.scalar(count_query) or 0
    rows = db.scalars(
        query.order_by(Classification.created_at.desc(), Classification.id.desc()).limit(limit).offset(offset)
    ).all()
    note_counts = _note_counts_for(db, [r.id for r in rows])
    return ClassificationPage(
        items=[to_classification_out(r, notes_count=note_counts.get(r.id, 0)) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@app.get(
    "/api/classifications/{classification_id}",
    response_model=ClassificationDetailOut,
    tags=["classifications"],
    summary="Get a single classification with observatory, tags, and notes",
)
def get_classification(classification_id: int, db: Session = Depends(get_session)) -> ClassificationDetailOut:
    record = get_classification_or_404(db, classification_id, load_notes=True)
    return to_classification_detail(record)


@app.put(
    "/api/classifications/{classification_id}",
    response_model=ClassificationOut,
    tags=["classifications"],
    summary="Replace classification attributes (requires JWT)",
)
def replace_classification(
    classification_id: int,
    payload: ClassificationReplace,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
) -> ClassificationOut:
    record = get_classification_or_404(db, classification_id)
    validate_category_or_400(db, payload.category)
    if payload.observatory_id is not None:
        get_observatory_or_404(db, payload.observatory_id)
    tags = resolve_tags_or_400(db, payload.tag_ids)

    record.category = payload.category
    record.observatory_id = payload.observatory_id
    record.confidence = Decimal(f"{payload.confidence:.3f}")
    record.object_name = payload.object_name
    record.description = payload.description
    record.fun_fact = payload.fun_fact
    record.visual_features = payload.visual_features
    record.tags = tags

    db.commit()
    db.refresh(record)
    note_count = (
        db.scalar(select(func.count(ObservationNote.id)).where(ObservationNote.classification_id == record.id)) or 0
    )
    return to_classification_out(record, notes_count=note_count)


@app.patch(
    "/api/classifications/{classification_id}",
    response_model=ClassificationOut,
    tags=["classifications"],
    summary="Partially update classification attributes (requires JWT)",
)
def update_classification(
    classification_id: int,
    payload: ClassificationUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
) -> ClassificationOut:
    record = get_classification_or_404(db, classification_id)
    if not payload.model_fields_set:
        raise HTTPException(status_code=400, detail="At least one field must be provided for PATCH.")

    if "category" in payload.model_fields_set:
        if payload.category is None:
            raise HTTPException(status_code=400, detail="category cannot be null.")
        validate_category_or_400(db, payload.category)
        record.category = payload.category

    if "observatory_id" in payload.model_fields_set:
        if payload.observatory_id is not None:
            get_observatory_or_404(db, payload.observatory_id)
        record.observatory_id = payload.observatory_id

    if "confidence" in payload.model_fields_set:
        if payload.confidence is None:
            raise HTTPException(status_code=400, detail="confidence cannot be null.")
        record.confidence = Decimal(f"{payload.confidence:.3f}")

    if "object_name" in payload.model_fields_set:
        record.object_name = payload.object_name

    if "description" in payload.model_fields_set:
        record.description = payload.description

    if "fun_fact" in payload.model_fields_set:
        record.fun_fact = payload.fun_fact

    if "visual_features" in payload.model_fields_set:
        if payload.visual_features is None:
            raise HTTPException(status_code=400, detail="visual_features cannot be null.")
        record.visual_features = payload.visual_features

    if "tag_ids" in payload.model_fields_set:
        if payload.tag_ids is None:
            raise HTTPException(status_code=400, detail="tag_ids cannot be null.")
        record.tags = resolve_tags_or_400(db, payload.tag_ids)

    db.commit()
    db.refresh(record)
    note_count = (
        db.scalar(select(func.count(ObservationNote.id)).where(ObservationNote.classification_id == record.id)) or 0
    )
    return to_classification_out(record, notes_count=note_count)


@app.get(
    "/api/classifications/{classification_id}/image",
    tags=["classifications"],
    summary="Stream stored classification image bytes",
)
def get_classification_image(classification_id: int, db: Session = Depends(get_session)) -> Response:
    record = get_classification_or_404(db, classification_id)
    return Response(
        content=record.image_data,
        media_type=record.mime_type,
        headers={"Cache-Control": "public, max-age=86400, immutable"},
    )


@app.delete(
    "/api/classifications/{classification_id}",
    status_code=204,
    tags=["classifications"],
    summary="Delete a classification and its notes (requires JWT)",
)
def delete_classification(
    classification_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
) -> Response:
    record = get_classification_or_404(db, classification_id)
    db.delete(record)
    db.commit()
    log.info("User %s deleted classification #%d", current_user.username, classification_id)
    return Response(status_code=204)


@app.get(
    "/api/classifications/{classification_id}/tags",
    response_model=list[TagSummary],
    tags=["classifications"],
    summary="List tags attached to a classification (M:N)",
)
def list_classification_tags(classification_id: int, db: Session = Depends(get_session)) -> list[TagSummary]:
    record = get_classification_or_404(db, classification_id)
    return [TagSummary.model_validate(t, from_attributes=True) for t in record.tags]


@app.post(
    "/api/classifications/{classification_id}/tags/{tag_id}",
    response_model=ClassificationOut,
    status_code=201,
    tags=["classifications"],
    summary="Attach a tag to a classification (M:N, requires JWT)",
)
def attach_tag_to_classification(
    classification_id: int,
    tag_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
) -> ClassificationOut:
    record = get_classification_or_404(db, classification_id)
    tag = get_tag_or_404(db, tag_id)
    if all(t.id != tag.id for t in record.tags):
        record.tags.append(tag)
        db.commit()
        db.refresh(record)
    note_count = (
        db.scalar(select(func.count(ObservationNote.id)).where(ObservationNote.classification_id == record.id)) or 0
    )
    return to_classification_out(record, notes_count=note_count)


@app.delete(
    "/api/classifications/{classification_id}/tags/{tag_id}",
    status_code=204,
    tags=["classifications"],
    summary="Detach a tag from a classification (M:N, requires JWT)",
)
def detach_tag_from_classification(
    classification_id: int,
    tag_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
) -> Response:
    record = get_classification_or_404(db, classification_id)
    tag = get_tag_or_404(db, tag_id)
    if any(t.id == tag.id for t in record.tags):
        record.tags = [t for t in record.tags if t.id != tag.id]
        db.commit()
    return Response(status_code=204)


# -----------------------------------------------------------------------------
# Observation Notes CRUD (GET public; POST/PUT/PATCH/DELETE protected)
# -----------------------------------------------------------------------------
@app.get(
    "/api/notes",
    response_model=list[ObservationNoteOut],
    tags=["notes"],
    summary="List all observation notes",
)
def list_all_notes(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_session),
) -> list[ObservationNoteOut]:
    rows = db.scalars(
        select(ObservationNote)
        .order_by(ObservationNote.created_at.desc(), ObservationNote.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return [to_note_out(r) for r in rows]


@app.get(
    "/api/classifications/{classification_id}/notes",
    response_model=list[ObservationNoteOut],
    tags=["notes"],
    summary="List all notes for a classification",
)
def list_classification_notes(
    classification_id: int,
    note_type: NoteType | None = Query(default=None, description="Filter by note type"),
    is_verified: bool | None = Query(default=None, description="Filter by peer-verification flag"),
    db: Session = Depends(get_session),
) -> list[ObservationNoteOut]:
    get_classification_or_404(db, classification_id)
    stmt = select(ObservationNote).where(ObservationNote.classification_id == classification_id)
    if note_type is not None:
        stmt = stmt.where(ObservationNote.note_type == note_type)
    if is_verified is not None:
        stmt = stmt.where(ObservationNote.is_verified.is_(is_verified))
    rows = db.scalars(stmt.order_by(ObservationNote.created_at.desc(), ObservationNote.id.desc())).all()
    return [to_note_out(r) for r in rows]


@app.post(
    "/api/classifications/{classification_id}/notes",
    response_model=ObservationNoteOut,
    status_code=201,
    tags=["notes"],
    summary="Add a research/review note to a classification (requires JWT)",
)
def create_classification_note(
    classification_id: int,
    payload: ObservationNoteCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
) -> ObservationNoteOut:
    get_classification_or_404(db, classification_id)
    default_author = (
        current_user.profile.full_name
        if current_user.profile and current_user.profile.full_name
        else current_user.username
    )
    note = ObservationNote(
        classification_id=classification_id,
        author_user_id=current_user.id,
        author_name=payload.author_name or default_author,
        note_type=payload.note_type,
        content=payload.content,
        is_verified=payload.is_verified,
    )
    db.add(note)
    db.commit()
    db.refresh(note)
    log.info("User %s added note #%d to classification #%d", current_user.username, note.id, classification_id)
    return to_note_out(note)


@app.get(
    "/api/notes/{note_id}",
    response_model=ObservationNoteOut,
    tags=["notes"],
    summary="Get a single observation note by ID",
)
def get_note(note_id: int, db: Session = Depends(get_session)) -> ObservationNoteOut:
    return to_note_out(get_note_or_404(db, note_id))


@app.put(
    "/api/notes/{note_id}",
    response_model=ObservationNoteOut,
    tags=["notes"],
    summary="Replace an observation note (requires JWT)",
)
def replace_note(
    note_id: int,
    payload: ObservationNoteReplace,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
) -> ObservationNoteOut:
    note = get_note_or_404(db, note_id)
    note.author_name = payload.author_name
    note.note_type = payload.note_type
    note.content = payload.content
    note.is_verified = payload.is_verified
    note.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(note)
    return to_note_out(note)


@app.patch(
    "/api/notes/{note_id}",
    response_model=ObservationNoteOut,
    tags=["notes"],
    summary="Partially update an observation note (requires JWT)",
)
def update_note(
    note_id: int,
    payload: ObservationNoteUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
) -> ObservationNoteOut:
    note = get_note_or_404(db, note_id)
    if not payload.model_fields_set:
        raise HTTPException(status_code=400, detail="At least one field must be provided for PATCH.")

    if "author_name" in payload.model_fields_set:
        if payload.author_name is None:
            raise HTTPException(status_code=400, detail="author_name cannot be null.")
        note.author_name = payload.author_name
    if "note_type" in payload.model_fields_set:
        if payload.note_type is None:
            raise HTTPException(status_code=400, detail="note_type cannot be null.")
        note.note_type = payload.note_type
    if "content" in payload.model_fields_set:
        if payload.content is None:
            raise HTTPException(status_code=400, detail="content cannot be null.")
        note.content = payload.content
    if "is_verified" in payload.model_fields_set:
        if payload.is_verified is None:
            raise HTTPException(status_code=400, detail="is_verified cannot be null.")
        note.is_verified = payload.is_verified

    note.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(note)
    return to_note_out(note)


@app.delete(
    "/api/notes/{note_id}",
    status_code=204,
    tags=["notes"],
    summary="Delete an observation note (requires JWT)",
)
def delete_note(
    note_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
) -> Response:
    note = get_note_or_404(db, note_id)
    db.delete(note)
    db.commit()
    log.info("User %s deleted note #%d", current_user.username, note_id)
    return Response(status_code=204)


# -----------------------------------------------------------------------------
# Analytics (Public GET)
# -----------------------------------------------------------------------------
@app.get("/api/stats", response_model=StatsOut, tags=["stats"], summary="Aggregate observatory statistics")
def stats(db: Session = Depends(get_session)) -> StatsOut:
    cat_rows = db.execute(
        select(
            Category.slug,
            Category.label,
            Category.is_celestial,
            func.count(Classification.id),
            func.avg(Classification.confidence),
        )
        .outerjoin(Classification, Classification.category == Category.slug)
        .group_by(Category.slug, Category.label, Category.is_celestial, Category.sort_order)
        .order_by(Category.sort_order)
    ).all()

    obs_rows = db.execute(
        select(
            Observatory.id,
            Observatory.code,
            Observatory.name,
            Observatory.observatory_type,
            func.count(Classification.id),
            func.avg(Classification.confidence),
        )
        .outerjoin(Classification, Classification.observatory_id == Observatory.id)
        .group_by(Observatory.id, Observatory.code, Observatory.name, Observatory.observatory_type)
        .order_by(Observatory.id.asc())
    ).all()

    totals = db.execute(
        select(
            func.count(Classification.id),
            func.coalesce(func.sum(case((Category.is_celestial.is_(True), 1), else_=0)), 0),
            func.avg(Classification.confidence),
            func.max(Classification.created_at),
        ).join(Category, Classification.category == Category.slug)
    ).one()

    total_observatories = db.scalar(select(func.count(Observatory.id))) or 0
    total_notes = db.scalar(select(func.count(ObservationNote.id))) or 0
    total_tags = db.scalar(select(func.count(Tag.id))) or 0
    total_users = db.scalar(select(func.count(User.id))) or 0

    total, celestial, avg_conf, last_at = totals
    return StatsOut(
        total=total,
        celestial=int(celestial),
        not_celestial=total - int(celestial),
        total_observatories=total_observatories,
        total_notes=total_notes,
        total_tags=total_tags,
        total_users=total_users,
        avg_confidence=float(avg_conf) if avg_conf is not None else None,
        last_classified_at=last_at,
        by_category=[
            CategoryStat(
                slug=slug,
                label=label,
                is_celestial=is_cel,
                count=count,
                avg_confidence=float(avg) if avg is not None else None,
            )
            for slug, label, is_cel, count, avg in cat_rows
        ],
        by_observatory=[
            ObservatoryStat(
                id=obs_id,
                code=code,
                name=name,
                observatory_type=obs_type,  # type: ignore[arg-type]
                count=count,
                avg_confidence=float(avg) if avg is not None else None,
            )
            for obs_id, code, name, obs_type, count, avg in obs_rows
        ],
    )


# -----------------------------------------------------------------------------
# Legacy Static Fallback on Backend Port
# -----------------------------------------------------------------------------
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")
