"""Pydantic schemas for content validation."""
from datetime import date
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator


class LessonLevel(str, Enum):
    INTRO = "intro"
    BASIC = "basic"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"
    EXPERT = "expert"


class LessonKind(str, Enum):
    LESSON = "lesson"
    PRACTICE = "practice"
    CHEATSHEET = "cheatsheet"
    INTERVIEW = "interview"


class LessonStatus(str, Enum):
    DRAFT = "draft"
    PUBLISHED = "published"


class LessonFrontmatter(BaseModel):
    title: str = Field(..., min_length=1, max_length=80)
    slug: str = Field(..., pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")
    direction: str = Field(..., pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")
    module: str
    order: int = Field(..., ge=0)
    level: LessonLevel
    kind: LessonKind = LessonKind.LESSON
    est_minutes: int = Field(..., ge=3, le=60)
    summary: str = Field(..., min_length=60, max_length=200)
    outcomes: List[str] = Field(..., min_length=2, max_length=5)
    prerequisites: List[str] = Field(default_factory=list, max_length=3)
    tags: List[str] = Field(default_factory=list, max_length=8)
    applies_to: List[str] = Field(default_factory=list)
    sources: List[dict] = Field(default_factory=list)
    aliases: List[str] = Field(default_factory=list)
    lang: str = Field(default="ru", pattern=r"^(ru|en)$")
    status: LessonStatus = LessonStatus.PUBLISHED
    updated: date

    @field_validator("outcomes")
    @classmethod
    def validate_outcomes(cls, v):
        for outcome in v:
            if not outcome or len(outcome) < 10:
                raise ValueError("Каждый outcome должен быть не короче 10 символов")
        return v


class DirectionModule(BaseModel):
    slug: str = Field(..., pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")
    title: str
    summary: str
    order: int = Field(..., ge=0)


class DirectionStatus(str, Enum):
    DRAFT = "draft"
    PUBLISHED = "published"


class Direction(BaseModel):
    slug: str = Field(..., pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")
    title: str
    tagline: str
    description: str = Field(..., max_length=1200)
    icon: str
    accent: str
    order: int = Field(..., ge=0)
    modules: List[DirectionModule] = Field(..., min_length=1)
    status: DirectionStatus = DirectionStatus.PUBLISHED
    audience: Optional[str] = None
    prerequisites_note: Optional[str] = None
