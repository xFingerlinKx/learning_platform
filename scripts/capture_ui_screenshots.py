#!/usr/bin/env python3
"""Скриншоты UI для отчёта (Playwright)."""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

ARTIFACTS = Path("/opt/cursor/artifacts")
BASE_URL = os.environ.get("SCREENSHOT_BASE_URL", "http://127.0.0.1:8765")
FILENAME_PREFIX = os.environ.get("SCREENSHOT_PREFIX", "m1v2")


def main() -> int:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "playwright"])
        subprocess.check_call([sys.executable, "-m", "playwright", "install", "chromium"])
        from playwright.sync_api import sync_playwright

    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    pages = [
        ("home", "/"),
        ("login", "/accounts/login/"),
        ("signup", "/accounts/signup/"),
    ]
    viewports = [
        ("desktop", 1440, 900),
        ("mobile", 390, 844),
    ]

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for page_slug, path in pages:
            for theme in ("light", "dark"):
                for vp_name, width, height in viewports:
                    context = browser.new_context(
                        viewport={"width": width, "height": height},
                        color_scheme=theme,
                    )
                    page = context.new_page()
                    if theme == "dark":
                        page.add_init_script(
                            'localStorage.setItem("theme", "dark"); '
                            'document.documentElement.classList.add("dark");'
                        )
                    else:
                        page.add_init_script(
                            'localStorage.setItem("theme", "light"); '
                            'document.documentElement.classList.remove("dark");'
                        )
                    page.goto(f"{BASE_URL}{path}", wait_until="networkidle")
                    time.sleep(0.3)
                    out = ARTIFACTS / f"{FILENAME_PREFIX}-{page_slug}-{theme}-{vp_name}.png"
                    page.screenshot(path=str(out), full_page=True)
                    context.close()
                    print(f"saved {out}")

        # Мобильное меню (светлая тема)
        context = browser.new_context(viewport={"width": 390, "height": 844}, color_scheme="light")
        page = context.new_page()
        page.add_init_script('localStorage.setItem("theme", "light");')
        page.goto(f"{BASE_URL}/", wait_until="networkidle")
        page.get_by_label("Меню").click()
        time.sleep(0.25)
        menu_out = ARTIFACTS / f"{FILENAME_PREFIX}-mobile-nav-light-mobile.png"
        page.screenshot(path=str(menu_out), full_page=True)
        print(f"saved {menu_out}")
        context.close()

        browser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())