"""
MockFetcher — returns 12 realistic fake job listings without making any
network calls.

Deduplication guarantee
-----------------------
Listings at index 0-3 are STABLE: their source and url never change between
runs, so their SHA-256 id is identical every run.  On a second run, those
4 rows will be silently ignored by INSERT OR IGNORE and the returned
new-count will reflect only the 8 genuinely new rows (or 0 if all 12 are
already stored).
"""

from __future__ import annotations

from datetime import date

from edgedash.agents.base import Agent, AgentResult
from edgedash.config import Config
from edgedash import storage

# ---------------------------------------------------------------------------
# Fixture data
# ---------------------------------------------------------------------------

_TODAY = date.today().isoformat()

# Listings 0-3: STABLE ids — identical every run (used to prove dedup).
_STABLE: list[dict] = [
    {
        "source": "mock",
        "url": "https://jobs.example.com/stable/1001",
        "title": "Data Analyst",
        "company": "Flipkart",
        "location": "Bengaluru, Karnataka",
        "description": (
            "Work with large-scale transactional datasets using SQL and Python. "
            "Build dashboards in Tableau; partner with product and engineering "
            "to define KPIs. 2+ years experience, strong pandas and data "
            "visualisation skills required."
        ),
        "posted_at": _TODAY,
    },
    {
        "source": "mock",
        "url": "https://jobs.example.com/stable/1002",
        "title": "Senior Data Analyst",
        "company": "Swiggy",
        "location": "Bengaluru, Karnataka",
        "description": (
            "Own end-to-end analytics for the growth team. Deep SQL expertise, "
            "Python scripting, A/B testing, and experience with dbt or similar "
            "transformation tools. Present findings to senior leadership weekly."
        ),
        "posted_at": _TODAY,
    },
    {
        "source": "mock",
        "url": "https://jobs.example.com/stable/1003",
        "title": "Data Analyst — Marketing",
        "company": "Meesho",
        "location": "Bengaluru, Karnataka",
        "description": (
            "Analyse campaign performance across paid and organic channels. "
            "Tools: SQL, Excel, Power BI. You will build automated reports "
            "and surface actionable insights to the CMO's team. 1-3 yrs exp."
        ),
        "posted_at": _TODAY,
    },
    {
        "source": "mock",
        "url": "https://jobs.example.com/stable/1004",
        "title": "Business Intelligence Analyst",
        "company": "PhonePe",
        "location": "Bengaluru, Karnataka",
        "description": (
            "Design and maintain BI dashboards using Power BI and Looker. "
            "Write complex SQL queries against Redshift. Work with data "
            "engineers to improve pipeline reliability and data quality."
        ),
        "posted_at": _TODAY,
    },
]

# Listings 4-11: vary on every logical run (different posted_at kept static
# here for simplicity, but their URLs are distinct from the stable set).
_VARIABLE: list[dict] = [
    {
        "source": "mock",
        "url": "https://jobs.example.com/v/2001",
        "title": "Junior Data Analyst",
        "company": "Ola",
        "location": "Bengaluru, Karnataka",
        "description": (
            "Entry-level role on the driver-economics team. You will clean "
            "datasets, run SQL queries, and produce weekly Excel reports. "
            "Familiarity with Python is a plus."
        ),
        "posted_at": _TODAY,
    },
    {
        "source": "mock",
        "url": "https://jobs.example.com/v/2002",
        "title": "Product Analyst",
        "company": "CRED",
        "location": "Bengaluru, Karnataka",
        "description": (
            "Translate product questions into data investigations. Heavy SQL, "
            "Python (pandas, numpy), and experiment design. Experience with "
            "Mixpanel or Amplitude preferred."
        ),
        "posted_at": _TODAY,
    },
    {
        "source": "mock",
        "url": "https://jobs.example.com/v/2003",
        "title": "Data Analyst — Supply Chain",
        "company": "Ninjacart",
        "location": "Bengaluru, Karnataka",
        "description": (
            "Model supply-demand dynamics using Python and SQL. Build "
            "forecasting dashboards in Tableau. Strong statistics background "
            "and 2-4 years of relevant experience required."
        ),
        "posted_at": _TODAY,
    },
    {
        "source": "mock",
        "url": "https://jobs.example.com/v/2004",
        "title": "Senior BI Developer",
        "company": "Razorpay",
        "location": "Bengaluru, Karnataka",
        "description": (
            "Build self-serve analytics on top of our payments data lake. "
            "Expert-level Power BI, strong SQL, and experience modelling "
            "schemas for finance-domain reporting."
        ),
        "posted_at": _TODAY,
    },
    {
        "source": "mock",
        "url": "https://jobs.example.com/v/2005",
        "title": "Data Analyst — Risk",
        "company": "BrowserStack",
        "location": "Bengaluru, Karnataka",
        "description": (
            "Develop risk-scoring models and monitor fraud signals. Python "
            "(scikit-learn), SQL, and comfort with statistical hypothesis "
            "testing are essential. R experience is a bonus."
        ),
        "posted_at": _TODAY,
    },
    {
        "source": "mock",
        "url": "https://jobs.example.com/v/2006",
        "title": "Analytics Engineer",
        "company": "Zepto",
        "location": "Bengaluru, Karnataka",
        "description": (
            "Bridge analytics and engineering: write production-grade dbt "
            "models, maintain data quality tests, and partner with analysts. "
            "Strong SQL and Python; Airflow exposure preferred."
        ),
        "posted_at": _TODAY,
    },
    {
        "source": "mock",
        "url": "https://jobs.example.com/v/2007",
        "title": "Data Analyst — Growth",
        "company": "Udaan",
        "location": "Bengaluru, Karnataka",
        "description": (
            "Own funnel analytics and cohort analysis for B2B marketplace "
            "growth. Daily use of SQL and Python; Tableau for visualisation. "
            "2+ years in a high-growth startup preferred."
        ),
        "posted_at": _TODAY,
    },
    {
        "source": "mock",
        "url": "https://jobs.example.com/v/2008",
        "title": "Lead Data Analyst",
        "company": "InMobi",
        "location": "Bengaluru, Karnataka",
        "description": (
            "Lead a team of 3 analysts covering ad-tech performance reporting. "
            "Advanced SQL and Python, strong stakeholder management, and "
            "experience presenting to C-suite. dbt and Spark are nice-to-have."
        ),
        "posted_at": _TODAY,
    },
]

_ALL_LISTINGS: list[dict] = _STABLE + _VARIABLE


# ---------------------------------------------------------------------------
# Agent implementation
# ---------------------------------------------------------------------------

class MockFetcher:
    name: str = "MockFetcher"

    def run(self, config: Config, db_path: str) -> AgentResult:
        try:
            new_count = storage.upsert_listings(db_path, _ALL_LISTINGS)
            return AgentResult(
                agent=self.name,
                status="ok",
                records_touched=new_count,
                notes=(
                    f"Offered {len(_ALL_LISTINGS)} listings to storage "
                    f"({new_count} new, "
                    f"{len(_ALL_LISTINGS) - new_count} duplicate/skipped). "
                    f"4 stable listings are intentional duplicates for dedup testing."
                ),
            )
        except Exception as exc:
            raise RuntimeError(f"{self.name} failed: {exc}") from exc
