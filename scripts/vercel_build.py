#!/usr/bin/env python3
"""Vercel build script: install dependencies, build frontend and content."""
import os
import shutil
import subprocess
import sys
from pathlib import Path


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

    # Copy staticfiles to public/static for Vercel CDN
    print("\n" + "="*60)
    print("📦 Copying static files to public/ for Vercel CDN")
    print("="*60)
    
    staticfiles_dir = Path("staticfiles")
    public_static_dir = Path("public/static")
    
    if staticfiles_dir.exists():
        public_static_dir.parent.mkdir(exist_ok=True)
        if public_static_dir.exists():
            shutil.rmtree(public_static_dir)
        shutil.copytree(staticfiles_dir, public_static_dir)
        print(f"✅ Copied {staticfiles_dir} to {public_static_dir}")
    else:
        print(f"⚠️  {staticfiles_dir} not found, skipping copy")

    print("\n" + "="*60)
    print("✅ Vercel build completed successfully!")
    print("="*60)


if __name__ == "__main__":
    main()
