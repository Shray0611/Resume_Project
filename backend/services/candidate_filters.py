"""
Years and domain gates used before vector ranking.

Experience is stored and compared in total months. Display uses years plus a
0–11 month remainder. A stated YOE range supplies floor and ceiling in years;
optional month fields refine the bounds.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any, Optional, Sequence, Tuple


_TECHNICAL = {
    "technical", "engineer", "engineering", "software", "backend",
    "frontend", "python", "developer", "api",
}
_MARKETING = {"marketing", "brand", "campaign", "content", "social"}
_SALES = {"sales", "quota", "pipeline", "prospecting", "revenue", "account"}

_YEAR = re.compile(r"(19|20)\d{2}")
_YM = re.compile(r"(?:19|20)\d{2}(?:[-/.](\d{1,2}))?")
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


def total_months_from_parts(years: int, months: int = 0) -> int:
    y = max(0, int(years))
    m = max(0, min(11, int(months)))
    return y * 12 + m


def duration_parts(total_months: int) -> Tuple[int, int]:
    total = max(0, int(total_months))
    return total // 12, total % 12


def format_experience_duration(
    total_months: Optional[int] = None,
    *,
    years: Optional[int] = None,
    months: Optional[int] = None,
) -> str:
    """Human label such as '7 years, 4 months'."""
    if total_months is not None:
        years, months = duration_parts(total_months)
    elif years is None:
        return ""
    months = months or 0
    y = int(years)
    m = max(0, min(11, int(months)))
    if y == 0 and m == 0:
        return "0 months"
    parts: list[str] = []
    if y:
        parts.append(f"{y} year" if y == 1 else f"{y} years")
    if m:
        parts.append(f"{m} month" if m == 1 else f"{m} months")
    return ", ".join(parts)


def job_requirement_total_months(
    min_years: Optional[int],
    min_months: Optional[int],
    max_years: Optional[int],
    max_months: Optional[int],
    yoe: Any = None,
) -> tuple[Optional[int], Optional[int]]:
    """Floor and ceiling in total months for a posting."""
    floor: Optional[int] = None
    ceiling: Optional[int] = None
    if min_years is not None:
        floor = total_months_from_parts(min_years, min_months or 0)
    if max_years is not None:
        ceiling = total_months_from_parts(max_years, max_months or 0)
    low, high = experience_bounds(yoe)
    if floor is None and low is not None:
        floor = low * 12
    if ceiling is None and high is not None:
        ceiling = high * 12
    return floor, ceiling


def experience_rejection(
    candidate_total_months: Optional[int],
    minimum_total_months: Optional[int],
    maximum_total_months: Optional[int],
) -> Optional[str]:
    """Why a candidate is outside the job's experience range, or None when they fit."""
    if candidate_total_months is None:
        return None
    label = format_experience_duration(candidate_total_months)
    if minimum_total_months is not None and candidate_total_months < minimum_total_months:
        need = format_experience_duration(minimum_total_months)
        return f"{label} is under the {need} minimum."
    if maximum_total_months is not None and candidate_total_months > maximum_total_months:
        cap = format_experience_duration(maximum_total_months)
        return f"{label} is above the {cap} maximum."
    return None


def years_rejection(years: Optional[int], minimum: Optional[int], maximum: Optional[int]) -> Optional[str]:
    """Compare whole-year shortcuts (legacy API)."""
    if years is None:
        return None
    candidate = years * 12
    floor = minimum * 12 if minimum is not None else None
    ceiling = maximum * 12 if maximum is not None else None
    return experience_rejection(candidate, floor, ceiling)


def _parse_year_month(fragment: str, *, default_month: int = 1) -> Optional[Tuple[int, int]]:
    text = str(fragment or "").strip()
    if not text or _PRESENT.search(text):
        return None
    match = _YM.search(text)
    if not match:
        bare = _YEAR.search(text)
        if bare:
            return int(bare.group(0)), default_month
        return None
    year = int(match.group(0)[:4])
    month_g = match.group(1)
    month = int(month_g) if month_g is not None else default_month
    month = max(1, min(12, month))
    return year, month


def _period_text(job: dict[str, Any]) -> str:
    period = job.get("period")
    if isinstance(period, dict):
        return " ".join(
            str(period.get(key) or "")
            for key in ("start_date", "end_date", "start", "end")
        )
    if isinstance(period, str):
        return period
    return " ".join(
        str(job.get(key) or "")
        for key in ("period", "dates", "startDate", "endDate", "start", "end", "start_date", "end_date")
    )


def _job_span_months(job: dict[str, Any], today: date) -> Optional[int]:
    period = job.get("period")
    start: Optional[Tuple[int, int]] = None
    end: Optional[Tuple[int, int]] = None
    if isinstance(period, dict):
        start_raw = period.get("start_date") or period.get("start")
        end_raw = period.get("end_date") or period.get("end")
        if start_raw:
            start = _parse_year_month(str(start_raw))
        if end_raw:
            if _PRESENT.search(str(end_raw)):
                end = (today.year, today.month)
            else:
                end = _parse_year_month(str(end_raw))
    if start is None:
        for key in ("start_date", "startDate", "start"):
            if job.get(key):
                start = _parse_year_month(str(job.get(key)))
                break
    if end is None:
        for key in ("end_date", "endDate", "end"):
            raw = job.get(key)
            if raw:
                if _PRESENT.search(str(raw)):
                    end = (today.year, today.month)
                else:
                    end = _parse_year_month(str(raw))
                break
    if start and end:
        return _months_between(start, end)
    return _span_months(_period_text(job), today)


def _months_between(start: Tuple[int, int], end: Tuple[int, int]) -> Optional[int]:
    months = (end[0] - start[0]) * 12 + (end[1] - start[1])
    if months < 0:
        return None
    if months == 0:
        months = 1
    return min(months, 40 * 12)


def _span_months(period: str, today: date) -> Optional[int]:
    text = period or ""
    present = bool(_PRESENT.search(text))
    starts: list[Tuple[int, int]] = []
    ends: list[Tuple[int, int]] = []
    for match in _YM.finditer(text):
        year = int(match.group(0)[:4])
        month_g = match.group(1)
        month = int(month_g) if month_g else 1
        month = max(1, min(12, month))
        token = (year, month)
        if not starts:
            starts.append(token)
        else:
            ends.append(token)
    if not starts and not present:
        return None
    if present and not ends:
        start = starts[0]
        end = (today.year, today.month)
    elif len(starts) == 1 and len(ends) == 1:
        start = starts[0]
        end = ends[0]
    elif len(starts) >= 1 and not ends and not present:
        if len(starts) == 1:
            return 12
        start = min(starts)
        end = max(starts)
    else:
        all_pts = starts + ends
        start = min(all_pts)
        end = max(all_pts)
        if present:
            end = max(end, (today.year, today.month))
    months = (end[0] - start[0]) * 12 + (end[1] - start[1])
    if months < 0:
        return None
    if months == 0 and (start != end or present):
        months = 1
    return min(months, 40 * 12)


def months_from_experience(
    experience: Any,
    today: Optional[date] = None,
) -> Optional[int]:
    """Sum each role's span in months. Present uses today's year and month."""
    if not isinstance(experience, Sequence) or isinstance(experience, (str, bytes)):
        return None
    anchor = today or date.today()
    total = 0
    found = False
    for job in experience:
        if not isinstance(job, dict):
            continue
        span = _job_span_months(job, anchor)
        if span is None:
            continue
        found = True
        total += span
    if not found:
        return None
    return total


def years_from_experience(
    experience: Any,
    today: Optional[date] = None,
) -> Optional[int]:
    """Whole years part of summed experience (floor of total months / 12)."""
    total = months_from_experience(experience, today)
    if total is None:
        return None
    return total // 12


def resolve_experience_total_months(
    data: Optional[dict[str, Any]],
    experience: Any = None,
    today: Optional[date] = None,
) -> Optional[int]:
    """Prefer stored total months, then years+months fields, then job dates."""
    payload = data or {}
    raw_total = payload.get("experience_total_months")
    if raw_total is not None:
        try:
            return max(0, int(raw_total))
        except (TypeError, ValueError):
            pass
    years = payload.get("years_experience")
    if years is not None:
        try:
            y = int(years)
            m = int(payload.get("experience_months") or 0)
            return total_months_from_parts(y, m)
        except (TypeError, ValueError):
            pass
    exp = experience if experience is not None else payload.get("experience")
    return months_from_experience(exp, today)


def apply_experience_duration_fields(
    data: dict[str, Any],
    *,
    experience: Any = None,
    today: Optional[date] = None,
) -> None:
    """Write experience_total_months, years_experience, and experience_months on data."""
    exp = experience if experience is not None else data.get("experience")
    total = resolve_experience_total_months(data, exp, today)
    if total is None:
        return
    years, months = duration_parts(total)
    data["experience_total_months"] = total
    data["years_experience"] = years
    data["experience_months"] = months