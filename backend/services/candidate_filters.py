"""
Years and domain gates used before vector ranking.

A stated range supplies both a floor and a ceiling. 2-6 years means at least
2 and at most 6. A plus, such as 3+, has a floor and no ceiling. Sales and
Marketing share one group. Technical stays on its own. A missing domain or
an unreadable work history stays in the list.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any, Optional, Sequence


_TECHNICAL = {
    "technical", "engineer", "engineering", "software", "backend",
    "frontend", "python", "developer", "api",
}
_MARKETING = {"marketing", "brand", "campaign", "content", "social"}
_SALES = {"sales", "quota", "pipeline", "prospecting", "revenue", "account"}

_YEAR = re.compile(r"(19|20)\d{2}")
_RANGE = re.compile(r"(\d{1,2})\s*(?:-|–|—|to)+\s*(\d{1,2})")
_PLUS = re.compile(r"(\d{1,2})\s*\+")
_PRESENT = re.compile(r"present|current|now|ongoing", re.IGNORECASE)


def infer_domain(text: Any) -> Optional[str]:
    """Pick a domain from role and skill words when the parser left it blank."""
    tokens = set(re.findall(r"[a-z]+", str(text or "").lower()))
    scores = {
        "Technical": len(tokens & _TECHNICAL),
        "Marketing": len(tokens & _MARKETING),
        "Sales": len(tokens & _SALES),
    }
    best = max(scores.values())
    if best == 0:
        return None
    winners = [name for name, score in scores.items() if score == best]
    if len(winners) != 1:
        return None
    return winners[0]


def canonical_domain(value: Any) -> Optional[str]:
    text = str(value or "").strip().lower()
    if "market" in text:
        return "Marketing"
    if "sale" in text:
        return "Sales"
    if "tech" in text:
        return "Technical"
    return None


def domains_match(job_domain: Any, resume_domain: Any) -> bool:
    """Technical matches only Technical. Sales and Marketing match each other."""
    job = canonical_domain(job_domain)
    resume = canonical_domain(resume_domain)
    if job is None or resume is None:
        return True
    if job == "Technical" or resume == "Technical":
        return job == resume
    return True


def experience_bounds(yoe: Any) -> tuple[Optional[int], Optional[int]]:
    """Minimum and maximum years. A range sets both. A plus sets only the minimum."""
    text = str(yoe or "").strip().lower()
    if not text:
        return None, None
    ranged = _RANGE.search(text)
    if ranged:
        low = int(ranged.group(1))
        high = int(ranged.group(2))
        return min(low, high), max(low, high)
    plus = _PLUS.search(text)
    if plus:
        return int(plus.group(1)), None
    if text in {"0+", "0"}:
        return 0, None
    if re.search(r"\bat least\b|\bminimum\b|\bor more\b", text):
        bare = re.search(r"\d{1,2}", text)
        if bare:
            return int(bare.group(0)), None
    bare = re.search(r"\d{1,2}", text)
    if bare:
        number = int(bare.group(0))
        return number, number
    return None, None


def minimum_years(yoe: Any) -> Optional[int]:
    """The floor of a job's years requirement."""
    low, _high = experience_bounds(yoe)
    return low


def maximum_years(yoe: Any) -> Optional[int]:
    """The ceiling, when the job states one."""
    _low, high = experience_bounds(yoe)
    return high


def years_rejection(years: Optional[int], minimum: Optional[int], maximum: Optional[int]) -> Optional[str]:
    """Why a candidate is outside the job's year range, or None when they fit."""
    if years is None:
        return None
    if minimum is not None and years < minimum:
        return f"{years} years is under the {minimum} year minimum."
    if maximum is not None and years > maximum:
        return f"{years} years is above the {maximum} year maximum."
    return None


def years_from_experience(
    experience: Any,
    today: Optional[date] = None,
) -> Optional[int]:
    """Sum each role's end year minus start year. Present uses the current year."""
    if not isinstance(experience, Sequence) or isinstance(experience, (str, bytes)):
        return None
    current_year = (today or date.today()).year
    total = 0
    found = False
    for job in experience:
        if not isinstance(job, dict):
            continue
        period = job.get("period")
        if isinstance(period, dict):
            period = " ".join(
                str(period.get(key) or "")
                for key in ("start_date", "end_date", "start", "end")
            )
        else:
            period = " ".join(
                str(job.get(key) or "")
                for key in ("period", "dates", "startDate", "endDate", "start", "end", "start_date", "end_date")
            )
        span = _span_years(period, current_year)
        if span is None:
            continue
        found = True
        total += span
    if not found:
        return None
    return total


def _span_years(period: str, current_year: int) -> Optional[int]:
    years = [int(match.group(0)) for match in _YEAR.finditer(period or "")]
    present = bool(_PRESENT.search(period or ""))
    if not years and not present:
        return None
    if present and years:
        start = min(years)
        end = max(current_year, start)
    elif len(years) >= 2:
        start = min(years)
        end = max(years)
    elif len(years) == 1 and present:
        start = years[0]
        end = max(current_year, start)
    elif len(years) == 1:
        return 1
    else:
        return None
    span = end - start
    if span < 0:
        return None
    return min(span, 40)
