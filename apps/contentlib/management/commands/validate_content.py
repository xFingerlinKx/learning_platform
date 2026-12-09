"""Validate content structure and frontmatter."""
import sys
from pathlib import Path

import yaml
from django.conf import settings
from django.core.management.base import BaseCommand
from pydantic import ValidationError

from apps.contentlib.schemas import Direction, LessonFrontmatter


class Command(BaseCommand):
    help = "Validate content structure and frontmatter"

    def handle(self, *args, **options):
        content_path = settings.CONTENT_SOURCE_PATH
        errors = []

        if not content_path.exists():
            self.stdout.write(self.style.WARNING(f"Content directory not found: {content_path}"))
            return

        for direction_path in content_path.iterdir():
            if not direction_path.is_dir() or direction_path.name.startswith("_") or direction_path.name == "assets":
                continue

            direction_file = direction_path / "_direction.yml"
            if not direction_file.exists():
                errors.append(f"Missing _direction.yml in {direction_path.name}")
                continue

            try:
                with open(direction_file) as f:
                    direction_data = yaml.safe_load(f)
                Direction(**direction_data)
                self.stdout.write(self.style.SUCCESS(f"✓ Direction {direction_path.name} valid"))
            except (ValidationError, yaml.YAMLError) as e:
                errors.append(f"Invalid direction {direction_path.name}: {e}")

            lessons_path = direction_path / "lessons"
            if lessons_path.exists():
                for lesson_file in lessons_path.glob("*.md"):
                    try:
                        with open(lesson_file, encoding="utf-8") as f:
                            content = f.read()

                        if content.startswith("---"):
                            parts = content.split("---", 2)
                            if len(parts) >= 3:
                                frontmatter = yaml.safe_load(parts[1])
                                LessonFrontmatter(**frontmatter)
                                self.stdout.write(self.style.SUCCESS(f"✓ Lesson {lesson_file.name} valid"))
                    except (ValidationError, yaml.YAMLError) as e:
                        errors.append(f"Invalid lesson {lesson_file.name}: {e}")

        if errors:
            self.stdout.write(self.style.ERROR("\nErrors found:"))
            for error in errors:
                self.stdout.write(self.style.ERROR(f"  - {error}"))
            sys.exit(1)
        else:
            self.stdout.write(self.style.SUCCESS("\n✓ All content valid"))
