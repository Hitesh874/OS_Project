#!/usr/bin/env python3
"""
AI-OS Doctor - Phase 1 Verification Script
Validates environment prerequisites, monorepo directory layout, and configuration files.
"""

import sys
import os
from pathlib import Path

REQUIRED_DIRECTORIES = [
    "agent/collectors",
    "backend/app/core",
    "backend/app/database",
    "backend/app/models",
    "backend/app/schemas",
    "backend/app/routes",
    "backend/app/services",
    "frontend/src/components",
    "frontend/src/pages",
    "frontend/src/services",
    "frontend/public",
    "ml/data/raw",
    "ml/data/processed",
    "ml/models",
    "ml/preprocessing",
    "ml/training",
    "ml/evaluation",
    "ml/inference",
    "ml/synthetic",
    "simulations",
    "tests",
    "docs",
    "docker",
]

REQUIRED_FILES = [
    ".gitignore",
    ".env.example",
    ".env",
    "requirements.txt",
    "agent/requirements.txt",
    "backend/requirements.txt",
    "ml/requirements.txt",
]


def test_python_version():
    print(f"[1/5] Checking Python Version... ", end="")
    version = sys.version_info
    if version.major == 3 and version.minor >= 10:
        print(f"PASSED (Python {version.major}.{version.minor}.{version.micro})")
        return True
    else:
        print(f"FAILED (Requires Python 3.10+, found {version.major}.{version.minor})")
        return False


def test_directories():
    print("[2/5] Checking Directory Structure... ")
    all_ok = True
    base_dir = Path(".")
    for d in REQUIRED_DIRECTORIES:
        p = base_dir / d
        if p.is_dir():
            print(f"  + [OK] {d}")
        else:
            print(f"  - [MISSING] {d}")
            all_ok = False
    return all_ok


def test_files():
    print("[3/5] Checking Core Configuration Files... ")
    all_ok = True
    base_dir = Path(".")
    for f in REQUIRED_FILES:
        p = base_dir / f
        if p.is_file():
            print(f"  + [OK] {f}")
        else:
            print(f"  - [MISSING] {f}")
            all_ok = False
    return all_ok


def test_virtualenv():
    print("[4/5] Checking Virtual Environment... ", end="")
    venv_dir = Path(".venv")
    if venv_dir.is_dir() and (venv_dir / "Scripts" / "python.exe").is_file():
        print(f"PASSED (Found active Windows virtual environment in .venv)")
        return True
    elif venv_dir.is_dir() and (venv_dir / "bin" / "python").is_file():
        print(f"PASSED (Found active Unix virtual environment in .venv)")
        return True
    else:
        print("WARNING (.venv directory not found or python executable missing)")
        return False


def test_env_parsing():
    print("[5/5] Checking .env configuration parsing... ", end="")
    try:
        with open(".env", "r") as f:
            lines = f.readlines()
        keys = [line.split("=")[0].strip() for line in lines if "=" in line and not line.startswith("#")]
        expected = ["APP_NAME", "SECRET_KEY", "DATABASE_URL", "AGENT_INGESTION_KEY"]
        missing = [k for k in expected if k not in keys]
        if not missing:
            print(f"PASSED (Found {len(keys)} configured variables)")
            return True
        else:
            print(f"FAILED (Missing expected keys: {missing})")
            return False
    except Exception as e:
        print(f"FAILED ({e})")
        return False


def main():
    print("=" * 65)
    print(" AI-OS DOCTOR: PHASE 1 ENVIRONMENT & STRUCTURE AUDIT")
    print("=" * 65)
    
    results = [
        test_python_version(),
        test_directories(),
        test_files(),
        test_virtualenv(),
        test_env_parsing(),
    ]
    
    print("-" * 65)
    if all(results):
        print(">>> ALL AUDITS PASSED: PHASE 1 IS VERIFIED AND READY! <<<")
        sys.exit(0)
    else:
        print(">>> AUDIT COMPLETED WITH ISSUES. PLEASE REVIEW ABOVE. <<<")
        sys.exit(1)


if __name__ == "__main__":
    main()

