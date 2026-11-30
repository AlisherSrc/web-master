"""SQLAlchemy 2.0 ORM models — mirror the relational schema in db/init.sql.

Entities & Relationships:
    One-to-One (1:1):
        - User             (1) ─── (1) AstronomerProfile

    One-to-Many (1:N):
        - Category         (1) ──< (N) Classification
        - Observatory      (1) ──< (N) Classification
        - Classification   (1) ──< (N) ObservationNote
        - User             (1) ──< (N) Classification
        - User             (1) ──< (N) ObservationNote
        - Observatory      (1) ──< (N) AstronomerProfile (home observatory)

    Many-to-Many (M:N):
        - Classification   (M) >─< (N) Tag  (via `classification_tags`)
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    LargeBinary,
    Numeric,
    String,
    Table,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

JSONType = JSON().with_variant(JSONB(), "postgresql")


class Base(DeclarativeBase):
    pass


# Many-to-Many association table: classifications <-> tags
classification_tags = Table(
    "classification_tags",
    Base.metadata,
    Column(
        "classification_id",
        Integer,
        ForeignKey("classifications.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "tag_id",
        Integer,
        ForeignKey("tags.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "created_at",
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    ),
)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    # One-to-One: each user has exactly one astronomer profile
    profile: Mapped[AstronomerProfile | None] = relationship(
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    # One-to-Many: user logs many classifications and notes
    classifications: Mapped[list[Classification]] = relationship(back_populates="created_by")
    notes: Mapped[list[ObservationNote]] = relationship(back_populates="author_user")


class AstronomerProfile(Base):
    __tablename__ = "astronomer_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    full_name: Mapped[str | None] = mapped_column(String(150), nullable=True)
    affiliation: Mapped[str | None] = mapped_column(String(200), nullable=True)
    specialization: Mapped[str | None] = mapped_column(String(150), nullable=True)
    bio: Mapped[str | None] = mapped_column(Text, nullable=True)
    home_observatory_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("observatories.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    orcid: Mapped[str | None] = mapped_column(String(32), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    user: Mapped[User] = relationship(back_populates="profile")
    home_observatory: Mapped[Observatory | None] = relationship(
        back_populates="resident_profiles",
        lazy="joined",
    )


class Category(Base):
    __tablename__ = "categories"

    slug: Mapped[str] = mapped_column(String(64), primary_key=True)
    label: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    is_celestial: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # One-to-Many: one category contains many classifications
    classifications: Mapped[list[Classification]] = relationship(
        back_populates="category_ref",
        passive_deletes=True,
    )


class Observatory(Base):
    __tablename__ = "observatories"
    __table_args__ = (
        CheckConstraint(
            "observatory_type IN ('space', 'ground', 'radio', 'amateur')",
            name="ck_observatories_type",
        ),
        CheckConstraint(
            "aperture_meters IS NULL OR aperture_meters > 0",
            name="ck_observatories_aperture_positive",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    location: Mapped[str] = mapped_column(String(200), nullable=False)
    observatory_type: Mapped[str] = mapped_column(String(32), nullable=False)
    aperture_meters: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    # One-to-Many: one observatory captures many classifications
    classifications: Mapped[list[Classification]] = relationship(
        back_populates="observatory",
    )
    resident_profiles: Mapped[list[AstronomerProfile]] = relationship(
        back_populates="home_observatory",
    )


class Tag(Base):
    __tablename__ = "tags"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    color: Mapped[str] = mapped_column(String(16), nullable=False, default="#6366f1")
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    # Many-to-Many: tags <-> classifications
    classifications: Mapped[list[Classification]] = relationship(
        secondary=classification_tags,
        back_populates="tags",
    )


class Classification(Base):
    __tablename__ = "classifications"
    __table_args__ = (
        CheckConstraint("image_size > 0", name="ck_classifications_image_size_positive"),
        CheckConstraint("confidence >= 0 AND confidence <= 1", name="ck_classifications_confidence_range"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    original_name: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(64), nullable=False)
    image_size: Mapped[int] = mapped_column(Integer, nullable=False)
    # Deferred: list/stat queries never load the (large) image bytes.
    image_data: Mapped[bytes] = mapped_column(LargeBinary, nullable=False, deferred=True)
    category: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("categories.slug", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    observatory_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("observatories.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    created_by_user_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    confidence: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False)
    object_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    visual_features: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    fun_fact: Mapped[str | None] = mapped_column(Text, nullable=True)
    model_used: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), index=True
    )

    category_ref: Mapped[Category] = relationship(back_populates="classifications", lazy="joined")
    observatory: Mapped[Observatory | None] = relationship(back_populates="classifications", lazy="joined")
    created_by: Mapped[User | None] = relationship(back_populates="classifications", lazy="joined")
    # One-to-Many: one classification can have many peer-review / research notes
    notes: Mapped[list[ObservationNote]] = relationship(
        back_populates="classification",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ObservationNote.created_at.desc(), ObservationNote.id.desc()",
    )
    # Many-to-Many: one classification can carry multiple scientific tags
    tags: Mapped[list[Tag]] = relationship(
        secondary=classification_tags,
        back_populates="classifications",
        lazy="selectin",
        order_by="Tag.name.asc()",
    )


class ObservationNote(Base):
    __tablename__ = "observation_notes"
    __table_args__ = (
        CheckConstraint(
            "note_type IN ('comment', 'verification', 'correction', 'spectroscopy')",
            name="ck_observation_notes_type",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    classification_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("classifications.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    author_user_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    author_name: Mapped[str] = mapped_column(String(120), nullable=False)
    note_type: Mapped[str] = mapped_column(String(32), nullable=False, default="comment")
    content: Mapped[str] = mapped_column(Text, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    classification: Mapped[Classification] = relationship(back_populates="notes")
    author_user: Mapped[User | None] = relationship(back_populates="notes", lazy="joined")
