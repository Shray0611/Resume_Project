"""Save a nested place into countries, states, and cities."""

from typing import Any, Dict, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from db.models import City, Country, State
from services.geo_phone import dial_code, place_keys


async def remember_place(db: AsyncSession, place: Any) -> Dict[str, Optional[str]]:
    """Insert the country, state, and city under their stable codes."""
    keys = place_keys(place)
    country = keys["country_code"]
    state_code = keys["state_code"]
    city_code = keys["city_code"]
    if not country or not isinstance(place, dict):
        return {"country_code": None, "state_code": None, "city_code": None}

    existing = await db.execute(select(Country).where(Country.code == country))
    if existing.scalar_one_or_none() is None:
        db.add(Country(
            code=country,
            name=place.get("country") or country,
            dial_code=dial_code(place.get("country")) or "",
        ))
        await db.flush()

    if state_code and place.get("state"):
        found = await db.execute(select(State).where(State.code == state_code))
        if found.scalar_one_or_none() is None:
            db.add(State(code=state_code, country_code=country, name=place["state"]))
            await db.flush()

    if city_code and place.get("city"):
        found = await db.execute(select(City).where(City.code == city_code))
        if found.scalar_one_or_none() is None:
            db.add(City(
                code=city_code,
                state_code=state_code,
                country_code=country,
                name=place["city"],
            ))
            await db.flush()

    return {"country_code": country, "state_code": state_code, "city_code": city_code}
