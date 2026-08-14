"""
Load and validate the EdgeDash user configuration from config.yaml.

All user-specific values (role, city, skills, etc.) live here.
No other module should contain hardcoded profile data.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# PyYAML is the only reasonable standard way to parse YAML in Python.
# The stdlib has no YAML parser; pyyaml is the de-facto standard (1 import,
# no transitive deps beyond itself).
try:
    import yaml
except ModuleNotFoundError as exc:
    sys.exit(
        "pyyaml is required but not installed. "
        "Run: pip install pyyaml\n"
        f"Original error: {exc}"
    )

_REPO_ROOT = Path(__file__).resolve().parent.parent
_CONFIG_PATH = _REPO_ROOT / "config.yaml"

_DEFAULTS: dict[str, Any] = {
    "target_role": "Software Engineer",
    "target_city": "Remote",
    "keywords": [],
    "my_skills": [],
    "experience_years": 0,
    "db_path": "edgedash.db",
    "min_fit_score": 60,
}


@dataclass
class Config:
    target_role: str
    target_city: str
    keywords: list[str]
    my_skills: list[str]
    experience_years: int
    db_path: str
    min_fit_score: int


def load_config(path: Path = _CONFIG_PATH) -> Config:
    """Read config.yaml and return a validated Config instance."""
    if not path.exists():
        raise FileNotFoundError(
            f"config.yaml not found at {path}. "
            "Copy the example file and fill in your profile before running EdgeDash."
        )

    with path.open("r", encoding="utf-8") as fh:
        raw: dict[str, Any] = yaml.safe_load(fh) or {}

    merged = {**_DEFAULTS, **raw}

    return Config(
        target_role=str(merged["target_role"]),
        target_city=str(merged["target_city"]),
        keywords=list(merged["keywords"]),
        my_skills=list(merged["my_skills"]),
        experience_years=int(merged["experience_years"]),
        db_path=str(merged["db_path"]),
        min_fit_score=int(merged["min_fit_score"]),
    )
