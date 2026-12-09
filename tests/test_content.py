"""Tests for content validation and schemas."""
import pytest
from pydantic import ValidationError

from apps.contentlib.schemas import LessonFrontmatter, LessonLevel, LessonStatus


def test_valid_lesson_frontmatter():
    """Valid lesson frontmatter should pass validation."""
    data = {
        "title": "Test Lesson Title",
        "slug": "test-lesson",
        "direction": "test-direction",
        "module": "basics",
        "order": 10,
        "level": "basic",
        "est_minutes": 10,
        "summary": "This is a test summary that is long enough to pass validation requirements.",
        "outcomes": [
            "Learn something useful",
            "Practice a skill",
        ],
        "status": "published",
        "updated": "2026-12-09",
    }
    
    lesson = LessonFrontmatter(**data)
    assert lesson.slug == "test-lesson"
    assert lesson.level == LessonLevel.BASIC
    assert lesson.status == LessonStatus.PUBLISHED


def test_invalid_slug():
    """Invalid slug should raise validation error."""
    data = {
        "title": "Test",
        "slug": "Invalid_Slug",
        "direction": "test",
        "module": "basics",
        "order": 10,
        "level": "basic",
        "est_minutes": 10,
        "summary": "This is a test summary that is long enough to pass validation.",
        "outcomes": ["Learn", "Practice"],
        "status": "published",
        "updated": "2026-12-09",
    }
    
    with pytest.raises(ValidationError):
        LessonFrontmatter(**data)


def test_short_summary():
    """Too short summary should raise validation error."""
    data = {
        "title": "Test",
        "slug": "test",
        "direction": "test",
        "module": "basics",
        "order": 10,
        "level": "basic",
        "est_minutes": 10,
        "summary": "Too short",
        "outcomes": ["Learn something", "Practice something"],
        "status": "published",
        "updated": "2026-12-09",
    }
    
    with pytest.raises(ValidationError):
        LessonFrontmatter(**data)
