#!/usr/bin/env python3
"""Vercel build script: install dependencies, build frontend and content."""
import os
import subprocess
import sys


def run_command(cmd, description):
    """Run a command and exit on failure."""
    print(f"\n{'='*60}")
    print(f"📦 {description}")
    print(f"{'='*60}")
    result = subprocess.run(cmd, shell=True)
    if result.returncode != 0:
        print(f"❌ {description} failed with code {result.returncode}")
        sys.exit(result.returncode)
    print(f"✅ {description} completed")


def main():
    print("🚀 Starting Vercel build process")

    if os.path.exists("package.json"):
        run_command("npm ci", "Installing npm dependencies")
        run_command("npm run build", "Building frontend with Vite")
    else:
        print("⚠️  No package.json found, skipping npm build")

    run_command("python manage.py build_content", "Building content artifacts")
    run_command("python manage.py collectstatic --noinput", "Collecting static files")

    print("\n" + "="*60)
    print("✅ Vercel build completed successfully!")
    print("✅ Static files will be served by WhiteNoise from function bundle")
    print("="*60)


if __name__ == "__main__":
    main()
