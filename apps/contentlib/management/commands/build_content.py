"""Build content artifacts for deployment."""
import json
from datetime import date

import yaml
from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand

from apps.contentlib.content_index import require_minimum_directions
from apps.contentlib.lesson_body import clear_lesson_body_cache
from apps.contentlib.markdown_renderer import lesson_render_to_meta, render_lesson_markdown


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

        lessons_dist = dist_path / "lessons"
        lessons_dist.mkdir(exist_ok=True)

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
                            rendered = render_lesson_markdown(body)
                            meta = lesson_render_to_meta(rendered)

                            lesson_key = f"{frontmatter['direction']}/{frontmatter['slug']}"
                            index["lessons"].append({
                                "key": lesson_key,
                                **frontmatter,
                                "word_count": rendered.word_count,
                            })

                            stem = lesson_key.replace("/", "_")
                            lesson_html_path = lessons_dist / f"{stem}.html"
                            lesson_html_path.write_text(rendered.html, encoding="utf-8")
                            meta_path = lessons_dist / f"{stem}.meta.json"
                            meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

        index_path = dist_path / "index.json"
        index_path.write_text(json.dumps(index, indent=2, ensure_ascii=False, cls=DateEncoder))

        require_minimum_directions(index_path, minimum=5)
        clear_lesson_body_cache()

        self.stdout.write(self.style.SUCCESS(f"✓ Built {len(index['lessons'])} lessons"))
        self.stdout.write(self.style.SUCCESS(f"✓ Index saved to {index_path}"))