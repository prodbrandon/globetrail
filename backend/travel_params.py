"""Deterministic trip fields. The model may suggest these; this module overwrites them."""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Any, Optional

from airports import AIRPORTS

MONTHS = {
    "january": 1, "jan": 1,
    "february": 2, "feb": 2,
    "march": 3, "mar": 3,
    "april": 4, "apr": 4,
    "may": 5,
    "june": 6, "jun": 6,
    "july": 7, "jul": 7,
    "august": 8, "aug": 8,
    "september": 9, "sep": 9, "sept": 9,
    "october": 10, "oct": 10,
    "november": 11, "nov": 11,
    "december": 12, "dec": 12,
}

WEEKDAYS = {
    "monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3,
    "friday": 4, "saturday": 5, "sunday": 6,
}

WORD_NUMBERS = {
    "a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
}

# Spoken names that are not the globe label.
ALIASES = {
    "nyc": "New York",
    "new york city": "New York",
    "la": "Los Angeles",
    "l.a.": "Los Angeles",
    "washington": "Washington DC",
    "dc": "Washington DC",
    "sf": "San Francisco",
    "san fran": "San Francisco",
    "rio": "Rio de Janeiro",
    "sao paulo": "São Paulo",
}

_MONTH_PATTERN = "|".join(sorted(MONTHS, key=len, reverse=True))
_STOP = re.compile(
    r"\b(under|below|over|for|leaving|departing|on|with|around|max|budget|returning|return)\b",
    re.IGNORECASE,
)


def date_prompt_rules(today: datetime) -> str:
    iso = today.strftime("%Y-%m-%d")
    weekday = today.strftime("%A")
    return f"""
    Today's date: {iso} ({weekday}).
    - outbound_date: YYYY-MM-DD only when the user named a specific day.
      Resolve dates against today. "December 18" is the next December 18 that is not in the past.
      "next Friday" is the coming Friday. "in two weeks" is 14 days after today.
      A month with no day ("in December") is not a date: use null.
      If the user names no date, use null.
      Never invent a date and never use a default of 30 days from today.
    - return_date: null for one-way. Use the user's return day when they named one, otherwise null.
    """


def stated_dates(text: str, today: Optional[datetime] = None) -> tuple[Optional[str], Optional[str]]:
    """Dates the user actually named, in the order they appear. Month-only phrases are ignored."""
    today = _midnight(today or datetime.now())
    found: list[tuple[int, int, datetime]] = []

    for match in re.finditer(r"\b(20\d{2})-(\d{2})-(\d{2})\b", text):
        parsed = _safe_date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
        if parsed:
            found.append((match.start(), match.end(), parsed))

    year_pattern = re.compile(
        rf"\b({_MONTH_PATTERN})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?(?:,)?\s+(20\d{{2}})\b",
        re.IGNORECASE,
    )
    for match in year_pattern.finditer(text):
        parsed = _safe_date(int(match.group(3)), MONTHS[match.group(1).lower()], int(match.group(2)))
        if parsed:
            found.append((match.start(), match.end(), parsed))

    month_day = re.compile(
        rf"\b({_MONTH_PATTERN})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?\b",
        re.IGNORECASE,
    )
    for match in month_day.finditer(text):
        parsed = _next_occurrence(MONTHS[match.group(1).lower()], int(match.group(2)), today)
        if parsed:
            found.append((match.start(), match.end(), parsed))

    day_month = re.compile(
        rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?({_MONTH_PATTERN})\b",
        re.IGNORECASE,
    )
    for match in day_month.finditer(text):
        parsed = _next_occurrence(MONTHS[match.group(2).lower()], int(match.group(1)), today)
        if parsed:
            found.append((match.start(), match.end(), parsed))

    for match in re.finditer(
        r"\b(next|this)\s+(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b",
        text,
        re.IGNORECASE,
    ):
        target = WEEKDAYS[match.group(2).lower()]
        delta = (target - today.weekday()) % 7
        if match.group(1).lower() == "next" and delta == 0:
            delta = 7
        found.append((match.start(), match.end(), today + timedelta(days=delta)))

    relative = re.compile(
        r"\b(?:in|after)\s+(\d+|a|an|one|two|three|four|five|six|seven|eight|nine|ten)\s+(day|days|week|weeks)\b",
        re.IGNORECASE,
    )
    for match in relative.finditer(text):
        count = _word_number(match.group(1))
        if count is None:
            continue
        days = count * 7 if match.group(2).lower().startswith("week") else count
        found.append((match.start(), match.end(), today + timedelta(days=days)))

    for word, offset in (("tomorrow", 1), ("today", 0)):
        match = re.search(rf"\b{word}\b", text, re.IGNORECASE)
        if match:
            found.append((match.start(), match.end(), today + timedelta(days=offset)))

    found.sort(key=lambda item: item[0])
    unique: list[datetime] = []
    covered_until = -1
    for start, end, parsed in found:
        if start < covered_until:
            continue
        unique.append(parsed)
        covered_until = end

    outbound = unique[0].strftime("%Y-%m-%d") if unique else None
    returning = unique[1].strftime("%Y-%m-%d") if len(unique) > 1 else None
    return outbound, returning


def extract_budget(text: str) -> Optional[float]:
    match = re.search(r"\$(\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{2})?", text)
    if not match:
        return None
    return float(match.group(1).replace(",", ""))


def finalize_search_params(
    user_input: str,
    params: Optional[dict[str, Any]],
    locations: Optional[list] = None,
    trip_type: Optional[str] = None,
    budget: Optional[float] = None,
    today: Optional[datetime] = None,
) -> dict[str, Any]:
    resolved = dict(params or {})
    resolved.setdefault("adults", 1)
    resolved.setdefault("children", 0)
    resolved.setdefault("currency", "USD")
    resolved.setdefault("hl", "en")

    if trip_type == "one_way" or re.search(r"\bone[\s-]?way\b", user_input, re.IGNORECASE):
        resolved["type"] = "2"
    elif trip_type == "round_trip" or re.search(r"\bround[\s-]?trip\b", user_input, re.IGNORECASE):
        resolved["type"] = "1"
    else:
        resolved.setdefault("type", "1")

    outbound, returning = stated_dates(user_input, today)
    resolved["outbound_date"] = outbound
    if str(resolved.get("type")) == "2":
        resolved["return_date"] = None
    elif returning:
        resolved["return_date"] = returning
    elif outbound:
        start = datetime.strptime(outbound, "%Y-%m-%d")
        resolved["return_date"] = (start + timedelta(days=7)).strftime("%Y-%m-%d")
    else:
        resolved["return_date"] = None

    _apply_airports(user_input, resolved, locations)

    ceiling = budget if budget is not None else extract_budget(user_input)
    if ceiling is not None:
        resolved["max_price"] = ceiling

    resolved["adults"] = _positive_int(resolved.get("adults"), 1)
    resolved["children"] = _positive_int(resolved.get("children"), 0)
    resolved["type"] = "2" if str(resolved.get("type")) == "2" else "1"
    return resolved


def filter_flights(flights: list, ceiling: Optional[float]) -> tuple[list, int]:
    if ceiling is None:
        return flights, 0
    kept = []
    omitted = 0
    for flight in flights:
        price = _as_float(flight.get("price"))
        if price is not None and price > ceiling:
            omitted += 1
            continue
        kept.append(flight)
    return kept, omitted


def filter_hotels(hotels: list, ceiling: Optional[float]) -> tuple[list, int]:
    if ceiling is None:
        return hotels, 0
    kept = []
    omitted = 0
    for hotel in hotels:
        price = _hotel_price(hotel)
        if price is not None and price > ceiling:
            omitted += 1
            continue
        kept.append(hotel)
    return kept, omitted


def _apply_airports(text: str, params: dict[str, Any], locations: Optional[list]) -> None:
    if locations and len(locations) >= 2:
        origin = locations[0] or {}
        destination = locations[-1] or {}
        if origin.get("iata"):
            params["departure_id"] = origin["iata"]
        if origin.get("name"):
            params["origin_city"] = origin["name"]
        if destination.get("iata"):
            params["arrival_id"] = destination["iata"]
        if destination.get("name"):
            params["destination_city"] = destination["name"]
        return

    match = re.search(r"\bfrom\s+(.+?)\s+to\s+(.+)", text, re.IGNORECASE)
    if not match:
        match = re.search(r"\b([A-Za-z][^,]{1,40}?)\s+to\s+(.+)", text)
    if match:
        origin = _city_in(match.group(1))
        destination = _city_in(match.group(2))
        if origin:
            params["departure_id"] = origin[1]
            params["origin_city"] = origin[0]
        if destination:
            params["arrival_id"] = destination[1]
            params["destination_city"] = destination[0]

    # A code the user or the globe wrote in parentheses wins over the one-airport-per-city table.
    paren = re.findall(r"\(([A-Z]{3})\)", text)
    if len(paren) >= 2:
        params["departure_id"] = paren[0]
        params["arrival_id"] = paren[1]


def _city_in(fragment: str) -> Optional[tuple[str, str]]:
    fragment = _STOP.split(fragment, maxsplit=1)[0]
    lowered = fragment.lower()
    by_length = sorted(AIRPORTS, key=lambda row: len(row[0]), reverse=True)
    for name, _country, iata in by_length:
        if re.search(rf"\b{re.escape(name.lower())}\b", lowered):
            return name, iata
    for alias, canonical in sorted(ALIASES.items(), key=lambda item: len(item[0]), reverse=True):
        if re.search(rf"\b{re.escape(alias)}\b", lowered):
            for name, _country, iata in AIRPORTS:
                if name == canonical:
                    return name, iata
    return None


def _hotel_price(hotel: dict) -> Optional[float]:
    nightly = hotel.get("rate_per_night") or {}
    if isinstance(nightly, dict):
        for key in ("extracted_lowest", "extracted_before_taxes_fees", "lowest", "before_taxes_fees"):
            value = _as_float(nightly.get(key))
            if value is not None:
                return value
    total = hotel.get("total_rate") or {}
    if isinstance(total, dict):
        for key in ("extracted_lowest", "extracted_before_taxes_fees", "lowest"):
            value = _as_float(total.get(key))
            if value is not None:
                return value
    return _as_float(hotel.get("price_per_night"))


def _as_float(value: Any) -> Optional[float]:
    if value is None or value is False:
        return None
    if isinstance(value, (int, float)):
        return float(value) if value > 0 else None
    if isinstance(value, str):
        cleaned = value.replace("$", "").replace(",", "").strip()
        try:
            number = float(cleaned)
        except ValueError:
            return None
        return number if number > 0 else None
    return None


def _midnight(value: datetime) -> datetime:
    return value.replace(hour=0, minute=0, second=0, microsecond=0)


def _safe_date(year: int, month: int, day: int) -> Optional[datetime]:
    try:
        return datetime(year, month, day)
    except ValueError:
        return None


def _next_occurrence(month: int, day: int, today: datetime) -> Optional[datetime]:
    this_year = _safe_date(today.year, month, day)
    if this_year and this_year.date() >= today.date():
        return this_year
    return _safe_date(today.year + 1, month, day)


def _positive_int(value: Any, default: int) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return default
    return number if number >= 0 else default


def _word_number(token: str) -> Optional[int]:
    if token.isdigit():
        return int(token)
    return WORD_NUMBERS.get(token.lower())
