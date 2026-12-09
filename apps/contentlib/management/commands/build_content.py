"""Build content artifacts for deployment."""
import json
from datetime import date
from pathlib import Path

import yaml
from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand


class DateEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, date):
            return obj.isoformat()
        return super().default(obj)


class Command(BaseCommand):
    help = "Build content artifacts"

    def handle(self, *args, **options):
        self.stdout.write("Validating content...")
        call_command("validate_content")

        content_path = settings.CONTENT_SOURCE_PATH
        dist_path = settings.CONTENT_DIST_PATH
        dist_path.mkdir(exist_ok=True)

        (dist_path / "lessons").mkdir(exist_ok=True)

        index = {
            "directions": [],
            "lessons": [],
            "meta": {
                "build_time": None,
                "version": "0.1.0",
            },
        }

        for direction_path in content_path.iterdir():
            if not direction_path.is_dir() or direction_path.name.startswith("_") or direction_path.name == "assets":
                continue

            direction_file = direction_path / "_direction.yml"
            if direction_file.exists():
                with open(direction_file) as f:
                    direction_data = yaml.safe_load(f)
                index["directions"].append(direction_data)

            lessons_path = direction_path / "lessons"
            if lessons_path.exists():
                for lesson_file in lessons_path.glob("*.md"):
                    with open(lesson_file, encoding="utf-8") as f:
                        content = f.read()

                    if content.startswith("---"):
                        parts = content.split("---", 2)
                        if len(parts) >= 3:
                            frontmatter = yaml.safe_load(parts[1])
                            body = parts[2].strip()

                            lesson_key = f"{frontmatter['direction']}/{frontmatter['slug']}"
                            index["lessons"].append({
                                "key": lesson_key,
                                **frontmatter,
                                "word_count": len(body.split()),
                            })

                            lesson_html_path = dist_path / "lessons" / f"{lesson_key.replace('/', '_')}.html"
                            lesson_html_path.write_text(f"<div class='lesson-body'><p>{body[:500]}...</p></div>")

        index_path = dist_path / "index.json"
        index_path.write_text(json.dumps(index, indent=2, ensure_ascii=False, cls=DateEncoder))

        self.stdout.write(self.style.SUCCESS(f"✓ Built {len(index['lessons'])} lessons"))
        self.stdout.write(self.style.SUCCESS(f"✓ Index saved to {index_path}"))
