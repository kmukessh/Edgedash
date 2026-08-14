"""
Orchestrator — reads state, decides what to run, delegates to agents,
logs every result, and prints a human-readable cycle summary.

To swap in a real agent, replace the class in _AGENT_REGISTRY.
The Orchestrator never fetches or scores data directly.
"""

from __future__ import annotations

import textwrap
from datetime import datetime, timezone

from edgedash import storage
from edgedash.agents.base import Agent, AgentResult
from edgedash.agents.mock_fetcher import MockFetcher
from edgedash.config import Config

# ---------------------------------------------------------------------------
# Agent registry
# One entry per agent slot. Swap the class to upgrade from mock to real.
# ---------------------------------------------------------------------------

class _ScorerPlaceholder:
    name: str = "Scorer"

    def run(self, config: Config, db_path: str) -> AgentResult:
        return AgentResult(
            agent=self.name,
            status="ok",
            records_touched=0,
            notes="NOT IMPLEMENTED YET — skipped.",
        )


class _GapAnalyzerPlaceholder:
    name: str = "GapAnalyzer"

    def run(self, config: Config, db_path: str) -> AgentResult:
        return AgentResult(
            agent=self.name,
            status="ok",
            records_touched=0,
            notes="NOT IMPLEMENTED YET — skipped.",
        )


# Ordered list of agents the Orchestrator will run in sequence.
# Swap MockFetcher -> Fetcher when the real one is ready.
_AGENT_REGISTRY: list[Agent] = [
    MockFetcher(),           # replace with Fetcher() in week 2
    _ScorerPlaceholder(),    # replace with Scorer() in week 2
    _GapAnalyzerPlaceholder(),  # replace with GapAnalyzer() in week 3
]

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_SEP  = "─" * 60
_SEP2 = "═" * 60

def _utc_now() -> str:
    return datetime.now(tz=timezone.utc).isoformat()

def _fmt_time(iso: str | None) -> str:
    if iso is None:
        return "never"
    # Trim microseconds for readability: 2026-08-11T14:03:22+00:00
    return iso[:19].replace("T", " ") + " UTC"

def _print_state(last_fetch: str | None, unscored: int) -> None:
    print(_SEP)
    print("  STATE")
    print(_SEP)
    print(f"  Last fetch     : {_fmt_time(last_fetch)}")
    print(f"  Unscored rows  : {unscored}")
    print()

def _print_plan(decisions: list[tuple[Agent, str]]) -> None:
    print(_SEP)
    print("  PLAN")
    print(_SEP)
    for agent, reason in decisions:
        print(f"  {'RUN':<6}  {agent.name:<22}  {reason}")
    print()

def _print_agent_result(result: AgentResult, elapsed_ms: int) -> None:
    icon = "✓" if result.status == "ok" else "✗"
    print(f"  {icon} {result.agent}")
    print(f"    status          : {result.status}")
    print(f"    records touched : {result.records_touched}")
    if result.notes:
        wrapped = textwrap.fill(result.notes, width=54, subsequent_indent="                      ")
        print(f"    notes           : {wrapped}")
    print(f"    elapsed         : {elapsed_ms} ms")
    print()

def _print_summary(results: list[AgentResult], cycle_start: str) -> None:
    total   = sum(r.records_touched for r in results)
    passed  = sum(1 for r in results if r.status == "ok")
    failed  = len(results) - passed

    print(_SEP2)
    print("  CYCLE SUMMARY")
    print(_SEP2)
    print(f"  Started         : {_fmt_time(cycle_start)}")
    print(f"  Agents run      : {len(results)}")
    print(f"  Passed / Failed : {passed} / {failed}")
    print(f"  Total records   : {total}")
    print(_SEP2)

# ---------------------------------------------------------------------------
# Orchestrator
# ---------------------------------------------------------------------------

def _decide(
    agents: list[Agent],
    last_fetch: str | None,
    unscored: int,
) -> list[tuple[Agent, str]]:
    """
    Return (agent, reason) pairs for agents that should run this cycle.
    The Scorer and GapAnalyzer only make sense after listings exist.
    """
    decisions: list[tuple[Agent, str]] = []

    for agent in agents:
        if agent.name in ("MockFetcher", "Fetcher"):
            decisions.append((agent, "always runs to pull latest listings"))
        elif agent.name == "Scorer":
            if unscored > 0:
                decisions.append((agent, f"{unscored} unscored listing(s) waiting"))
            else:
                decisions.append((agent, "no unscored listings — will skip (placeholder)"))
        elif agent.name == "GapAnalyzer":
            if last_fetch is not None:
                decisions.append((agent, "listings present — will analyse gaps"))
            else:
                decisions.append((agent, "no listings yet — will skip (placeholder)"))
        else:
            decisions.append((agent, "registered agent — running"))

    return decisions


def run_cycle(config: Config) -> None:
    print()
    print(_SEP2)
    print("  EDGEDASH  —  cycle start")
    print(_SEP2)
    print()

    # a. Initialise DB
    storage.init_db(config.db_path)

    # b. Read state
    last_fetch = storage.last_fetch_time(config.db_path)
    unscored   = storage.count_unscored(config.db_path)
    _print_state(last_fetch, unscored)

    # c. Decide and print the plan
    decisions = _decide(_AGENT_REGISTRY, last_fetch, unscored)
    _print_plan(decisions)

    # d + e. Run each agent, log every result
    cycle_start = _utc_now()
    results: list[AgentResult] = []

    print(_SEP)
    print("  AGENT RUNS")
    print(_SEP)
    print()

    for agent, _ in decisions:
        started_at = _utc_now()
        t0 = datetime.now(tz=timezone.utc)

        try:
            result = agent.run(config, config.db_path)
        except Exception as exc:
            result = AgentResult(
                agent=agent.name,
                status="failed",
                records_touched=0,
                notes=str(exc),
            )

        finished_at  = _utc_now()
        elapsed_ms   = int((datetime.now(tz=timezone.utc) - t0).total_seconds() * 1000)

        storage.log_cycle(
            path=config.db_path,
            agent=result.agent,
            started_at=started_at,
            finished_at=finished_at,
            records_touched=result.records_touched,
            status=result.status,
            notes=result.notes,
        )

        results.append(result)
        _print_agent_result(result, elapsed_ms)

    # f. Summary table
    _print_summary(results, cycle_start)
    print()
