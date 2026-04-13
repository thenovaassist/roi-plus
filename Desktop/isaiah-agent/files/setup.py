#!/usr/bin/env python3
"""
Quick setup script — run this first to get everything installed and configured.
"""
import subprocess
import sys
import os
from pathlib import Path


def run(cmd):
    print(f"  → {cmd}")
    subprocess.run(cmd, shell=True, check=True)


def main():
    print("""
    ╔══════════════════════════════════════════╗
    ║   SETUP — Isaiah AI Prospecting Agent    ║
    ╚══════════════════════════════════════════╝
    """)

    # 1. Install Python packages
    print("[1/4] Installing Python packages...")
    run(f"{sys.executable} -m pip install playwright requests python-dotenv anthropic pytz schedule httpx --quiet")

    # 2. Install Playwright browsers
    print("[2/4] Installing Chromium browser...")
    run(f"{sys.executable} -m playwright install chromium")

    # 3. Create directories
    print("[3/4] Creating directories...")
    Path("logs").mkdir(exist_ok=True)
    Path("browser_state").mkdir(exist_ok=True)

    # 4. Create .env if it doesn't exist
    env_file = Path(".env")
    if not env_file.exists():
        print("[4/4] Creating .env file...")
        example = Path(".env.example")
        if example.exists():
            import shutil
            shutil.copy(example, env_file)
            print("  → .env created from .env.example")
            print("  ⚠️  IMPORTANT: Edit .env with your actual credentials!")
        else:
            print("  ⚠️  No .env.example found — create .env manually")
    else:
        print("[4/4] .env already exists ✓")

    # Verify
    print()
    print("=" * 50)
    print("  SETUP COMPLETE!")
    print("=" * 50)
    print()
    print("  Next steps:")
    print("  1. Edit .env with your credentials")
    print("     - FUB_API_KEY (already have this)")
    print("     - FUB_EMAIL + FUB_PASSWORD")
    print("     - ANTHROPIC_API_KEY (for AI message generation)")
    print()
    print("  2. Run the agent:")
    print("     python main.py")
    print()
    print("  3. The browser will open FUB and start prospecting!")
    print()


if __name__ == "__main__":
    main()
