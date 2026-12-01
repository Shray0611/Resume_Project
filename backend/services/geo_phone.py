"""
Phone extensions, nested places, and start/end dates.

The country code stays inside the phone string. Location is always
country, state, and city, with nulls where the resume does not say.
Countries are stored by a two-letter code (US, IN). State and city
codes start with that country code, so none of the place keys are random.
"""

from __future__ import annotations

import re
from typing import Any, Dict, Optional


# code, name, dial code without plus, aliases
COUNTRIES = [
    ("IN", "India", "91", ()),
    ("US", "United States", "1", ("usa", "us", "united states of america", "america")),
    ("GB", "United Kingdom", "44", ("uk", "u.k.", "britain", "great britain")),
    ("CA", "Canada", "1", ()),
    ("AU", "Australia", "61", ()),
    ("DE", "Germany", "49", ()),
    ("FR", "France", "33", ()),
    ("SG", "Singapore", "65", ()),
    ("AE", "United Arab Emirates", "971", ("uae", "u.a.e.")),
    ("IE", "Ireland", "353", ()),
    ("NL", "Netherlands", "31", ("holland",)),
    ("JP", "Japan", "81", ()),
    ("CN", "China", "86", ()),
    ("BR", "Brazil", "55", ()),
    ("MX", "Mexico", "52", ()),
    ("ES", "Spain", "34", ()),
    ("IT", "Italy", "39", ()),
    ("SE", "Sweden", "46", ()),
    ("CH", "Switzerland", "41", ()),
    ("NZ", "New Zealand", "64", ()),
    ("ZA", "South Africa", "27", ()),
    ("PK", "Pakistan", "92", ()),
    ("BD", "Bangladesh", "880", ()),
    ("LK", "Sri Lanka", "94", ()),
    ("NP", "Nepal", "977", ()),
    ("PH", "Philippines", "63", ()),
    ("ID", "Indonesia", "62", ()),
    ("MY", "Malaysia", "60", ()),
    ("SA", "Saudi Arabia", "966", ()),
    ("QA", "Qatar", "974", ()),
    ("IL", "Israel", "972", ()),
    ("KR", "South Korea", "82", ("korea",)),
]

# city, state, country
PLACES = [
    ("Hyderabad", "Telangana", "India"),
    ("Bengaluru", "Karnataka", "India"),
    ("Bangalore", "Karnataka", "India"),
    ("Mumbai", "Maharashtra", "India"),
    ("Pune", "Maharashtra", "India"),
    ("Chennai", "Tamil Nadu", "India"),
    ("Delhi", "Delhi", "India"),
    ("New Delhi", "Delhi", "India"),
    ("Kolkata", "West Bengal", "India"),
    ("Noida", "Uttar Pradesh", "India"),
    ("Gurgaon", "Haryana", "India"),
    ("Gurugram", "Haryana", "India"),
    ("San Francisco", "California", "United States"),
    ("New York", "New York", "United States"),
    ("Seattle", "Washington", "United States"),
    ("Austin", "Texas", "United States"),
    ("Boston", "Massachusetts", "United States"),
    ("Chicago", "Illinois", "United States"),
    ("Los Angeles", "California", "United States"),
    ("London", "England", "United Kingdom"),
    ("Dubai", "Dubai", "United Arab Emirates"),
    ("Singapore", None, "Singapore"),
    ("Toronto", "Ontario", "Canada"),
    ("Vancouver", "British Columbia", "Canada"),
    ("Berlin", "Berlin", "Germany"),
    ("Paris", "Ile-de-France", "France"),
    ("Sydney", "New South Wales", "Australia"),
    ("Melbourne", "Victoria", "Australia"),
]

US_STATES = {
    "al": "Alabama", "ak": "Alaska", "az": "Arizona", "ar": "Arkansas",
    "ca": "California", "co": "Colorado", "ct": "Connecticut", "de": "Delaware",
    "fl": "Florida", "ga": "Georgia", "hi": "Hawaii", "id": "Idaho",
    "il": "Illinois", "in": "Indiana", "ia": "Iowa", "ks": "Kansas",
    "ky": "Kentucky", "la": "Louisiana", "me": "Maine", "md": "Maryland",
    "ma": "Massachusetts", "mi": "Michigan", "mn": "Minnesota", "ms": "Mississippi",
    "mo": "Missouri", "mt": "Montana", "ne": "Nebraska", "nv": "Nevada",
    "nh": "New Hampshire", "nj": "New Jersey", "nm": "New Mexico", "ny": "New York",
    "nc": "North Carolina", "nd": "North Dakota", "oh": "Ohio", "ok": "Oklahoma",
    "or": "Oregon", "pa": "Pennsylvania", "ri": "Rhode Island", "sc": "South Carolina",
    "sd": "South Dakota", "tn": "Tennessee", "tx": "Texas", "ut": "Utah",
    "vt": "Vermont", "va": "Virginia", "wa": "Washington", "wv": "West Virginia",
    "wi": "Wisconsin", "wy": "Wyoming", "dc": "District of Columbia",
}

MONTHS = {
    "jan": "01", "january": "01", "feb": "02", "february": "02",
    "mar": "03", "march": "03", "apr": "04", "april": "04",
    "may": "05", "jun": "06", "june": "06", "jul": "07", "july": "07",
    "aug": "08", "august": "08", "sep": "09", "sept": "09", "september": "09",
    "oct": "10", "october": "10", "nov": "11", "november": "11",
    "dec": "12", "december": "12",
}

_PRESENT = re.compile(r"present|current|now|ongoing", re.IGNORECASE)


def _country_lookup() -> Dict[str, str]:
    table: Dict[str, str] = {}
    for _code, name, dial, aliases in COUNTRIES:
        table[name.lower()] = name
        for alias in aliases:
            table[alias.lower()] = name
        table[dial] = name
    return table


_COUNTRY_BY_KEY = _country_lookup()
_DIAL_BY_COUNTRY = {name: dial for _code, name, dial, _aliases in COUNTRIES}
_CODE_BY_COUNTRY = {name: code for code, name, _dial, _aliases in COUNTRIES}
_CITY_INDEX = {city.lower(): (city if city != "Bangalore" else "Bengaluru", state, country) for city, state, country in PLACES}

# Official short codes. The stored key is country-state, then country-state-city.
_STATE_ABBREV = {("US", name.lower()): abbr.upper() for abbr, name in US_STATES.items()}
_STATE_ABBREV.update({
    ("IN", "telangana"): "TG",
    ("IN", "karnataka"): "KA",
    ("IN", "maharashtra"): "MH",
    ("IN", "tamil nadu"): "TN",
    ("IN", "delhi"): "DL",
    ("IN", "west bengal"): "WB",
    ("IN", "uttar pradesh"): "UP",
    ("IN", "haryana"): "HR",
    ("GB", "england"): "EN",
    ("AE", "dubai"): "DU",
    ("CA", "ontario"): "ON",
    ("CA", "british columbia"): "BC",
    ("DE", "berlin"): "BE",
    ("FR", "ile-de-france"): "IF",
    ("AU", "new south wales"): "NS",
    ("AU", "victoria"): "VI",
})
_CITY_TOKEN = {
    "hyderabad": "HYD",
    "bengaluru": "BLR",
    "bangalore": "BLR",
    "mumbai": "BOM",
    "pune": "PNQ",
    "chennai": "MAA",
    "delhi": "DEL",
    "new delhi": "DEL",
    "kolkata": "CCU",
    "noida": "NOI",
    "gurgaon": "GGN",
    "gurugram": "GGN",
    "san francisco": "SFO",
    "new york": "NYC",
    "seattle": "SEA",
    "austin": "AUS",
    "boston": "BOS",
    "chicago": "CHI",
    "los angeles": "LAX",
    "london": "LON",
    "dubai": "DXB",
    "singapore": "SIN",
    "toronto": "YYZ",
    "vancouver": "YVR",
    "berlin": "BER",
    "paris": "PAR",
    "sydney": "SYD",
    "melbourne": "MEL",
}


def country_code_for(name: Optional[str]) -> Optional[str]:
    """Two-letter country key. US and IN come from the directory, not a random id."""
    if not name:
        return None
    known = _CODE_BY_COUNTRY.get(name)
    if known:
        return known
    letters = re.sub(r"[^A-Za-z]", "", name).upper()
    return letters[:2] or None


def place_keys(place: Any) -> Dict[str, Optional[str]]:
    """Stable country, state, and city codes. City and state codes start with the country code."""
    empty = {"country_code": None, "state_code": None, "city_code": None}
    if not isinstance(place, dict):
        return empty
    country = country_code_for(place.get("country"))
    if not country:
        return empty
    state_name = _clean(place.get("state"))
    city_name = _clean(place.get("city"))
    state = None
    if state_name:
        abbrev = _STATE_ABBREV.get((country, state_name.lower())) or _short_token(state_name)
        state = f"{country}-{abbrev}"
    city = None
    if city_name:
        token = _CITY_TOKEN.get(city_name.lower()) or _short_token(city_name)
        city = f"{state or country}-{token}"
    return {"country_code": country, "state_code": state, "city_code": city}


def _short_token(name: str) -> str:
    words = re.findall(r"[A-Za-z]+", name)
    if len(words) >= 2:
        return "".join(word[0] for word in words).upper()[:6]
    letters = re.sub(r"[^A-Za-z]", "", name).upper()
    return letters[:3] if len(letters) > 3 else letters


def empty_place() -> Dict[str, Optional[str]]:
    return {"country": None, "state": None, "city": None}


def canonical_country(value: Any) -> Optional[str]:
    text = str(value or "").strip().lower().rstrip(".")
    if not text:
        return None
    return _COUNTRY_BY_KEY.get(text)


def dial_code(country: Optional[str]) -> Optional[str]:
    if not country:
        return None
    return _DIAL_BY_COUNTRY.get(country)


def nest_location(value: Any) -> Dict[str, Optional[str]]:
    """Turn a free-text place, or a partial object, into country, state, and city."""
    if isinstance(value, dict):
        country = canonical_country(value.get("country"))
        state = _clean(value.get("state"))
        city = _clean(value.get("city"))
        if city and city.lower() in _CITY_INDEX:
            known_city, known_state, known_country = _CITY_INDEX[city.lower()]
            city = known_city
            state = state or known_state
            country = country or known_country
        if state and state.lower() in US_STATES:
            state = US_STATES[state.lower()]
            country = country or "United States"
        return {"country": country, "state": state, "city": city}

    text = _clean(value)
    if not text:
        return empty_place()
    parts = [part.strip() for part in re.split(r"[,/|]", text) if part.strip()]
    country = None
    state = None
    city = None
    for part in parts:
        token = part.lower().rstrip(".")
        if len(token) == 2 and token in US_STATES:
            state = US_STATES[token]
            country = country or "United States"
            continue
        found = canonical_country(part)
        if found:
            country = found
            continue
        if token in US_STATES:
            state = US_STATES[token]
            country = country or "United States"
            continue
        if token in _CITY_INDEX:
            known_city, known_state, known_country = _CITY_INDEX[part.lower()]
            city = known_city
            state = state or known_state
            country = country or known_country
            continue
        if city is None:
            city = part
        elif state is None:
            state = part
    if city and city.lower() in _CITY_INDEX:
        known_city, known_state, known_country = _CITY_INDEX[city.lower()]
        city = known_city
        state = state or known_state
        country = country or known_country
    return {"country": country, "state": state, "city": city}


def place_label(place: Any) -> str:
    if isinstance(place, str):
        return place
    if not isinstance(place, dict):
        return ""
    return ", ".join(
        part for part in (place.get("city"), place.get("state"), place.get("country")) if part
    )


def with_extension(raw: Any, country: Optional[str] = None) -> str:
    """Keep a calling code that is already in the number, or add one when the country is known. A number with no code stays as written."""
    text = str(raw or "").strip()
    if not text:
        return ""
    digits = re.sub(r"\D", "", text)
    if not digits:
        return text
    if text.startswith("00"):
        digits = digits[2:]
        text = f"+{digits}"
    dial = dial_code(country)
    if text.startswith("+"):
        return _split_international(digits)
    if dial and digits.startswith(dial) and len(digits) > len(dial) + 6:
        return f"+{dial} {digits[len(dial):]}"
    if dial:
        return f"+{dial} {digits}"
    if len(digits) == 12 and digits.startswith("91"):
        return f"+91 {digits[2:]}"
    if len(digits) == 11 and digits.startswith("1"):
        return f"+1 {digits[1:]}"
    return text


def _split_international(digits: str) -> str:
    """Match the longest known dial code at the front of an already international number."""
    match = None
    for _name, dial, _aliases in ((name, dial, aliases) for _code, name, dial, aliases in COUNTRIES):
        if digits.startswith(dial) and (match is None or len(dial) > len(match[0])):
            match = (dial, _name)
    if match is None:
        return f"+{digits}"
    dial, _name = match
    national = digits[len(dial):]
    return f"+{dial} {national}" if national else f"+{dial}"


def parse_period(value: Any, start: Any = None, end: Any = None) -> Dict[str, Optional[str]]:
    """Return start_date and end_date. Present stays the word Present."""
    if isinstance(value, dict):
        start = start or value.get("start_date") or value.get("start") or value.get("startDate")
        end = end or value.get("end_date") or value.get("end") or value.get("endDate")
        if start or end:
            return {"start_date": _one_date(start), "end_date": _one_date(end)}
        value = value.get("period") or value.get("text") or ""
    text = _clean(value)
    if not text and not start and not end:
        return {"start_date": None, "end_date": None}
    if start or end:
        return {"start_date": _one_date(start), "end_date": _one_date(end)}
    pieces = [part.strip() for part in re.split(r"\s*(?:-|–|—|to)\s*", text) if part.strip()]
    if len(pieces) >= 2:
        return {"start_date": _one_date(pieces[0]), "end_date": _one_date(pieces[-1])}
    if pieces and _PRESENT.search(pieces[0]):
        return {"start_date": None, "end_date": "Present"}
    if pieces:
        return {"start_date": _one_date(pieces[0]), "end_date": None}
    return {"start_date": None, "end_date": None}


def format_period(period: Any) -> str:
    if isinstance(period, dict):
        start = period.get("start_date")
        end = period.get("end_date")
        if start and end:
            return f"{start} - {end}"
        return start or end or ""
    return _clean(period) or ""


def _one_date(value: Any) -> Optional[str]:
    text = _clean(value)
    if not text:
        return None
    if _PRESENT.search(text):
        return "Present"
    year = re.search(r"(19|20)\d{2}", text)
    if not year:
        return text
    month = None
    for word, number in MONTHS.items():
        if re.search(rf"\b{word}\b", text.lower()):
            month = number
            break
    if month:
        return f"{year.group(0)}-{month}"
    return year.group(0)


def _clean(value: Any) -> Optional[str]:
    text = " ".join(str(value or "").split())
    return text or None
