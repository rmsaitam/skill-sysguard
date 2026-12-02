from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for candidate in (ROOT, ROOT / "skills/sysguard/scripts", ROOT / "scripts"):
    value = str(candidate)
    if value not in sys.path:
        sys.path.insert(0, value)

VALID_REPORT = ROOT / "tests/fixtures/valid_sysguard_report.md"


@pytest.fixture
def valid_report_path() -> Path:
    return VALID_REPORT


@pytest.fixture
def valid_report_text() -> str:
    return VALID_REPORT.read_text(encoding="utf-8")


@pytest.fixture
def plugin_copy(tmp_path: Path) -> Path:
    target = tmp_path / "plugin"
    shutil.copytree(
        ROOT,
        target,
        ignore=shutil.ignore_patterns(
            ".git",
            ".pytest_cache",
            "__pycache__",
            ".venv",
            "htmlcov",
            ".coverage",
            "coverage.xml",
            "*.pyc",
        ),
    )
    return target


@pytest.fixture
def state_dir(tmp_path: Path) -> Path:
    return tmp_path / "state"
