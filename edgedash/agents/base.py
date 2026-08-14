"""
Base contract for every EdgeDash agent.

Every agent must expose:
  - name: str            – used in logs and console output
  - run(config, db_path) – does the work; returns AgentResult

AgentResult carries everything the Orchestrator needs to log and report.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from edgedash.config import Config


@dataclass
class AgentResult:
    agent: str
    status: str          # "ok" | "failed"
    records_touched: int
    notes: str = ""


class Agent(Protocol):
    name: str

    def run(self, config: Config, db_path: str) -> AgentResult:
        ...
