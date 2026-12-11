"""Cities, read the way listings write them: "Bangalore" finds "Bengaluru", and "Delhi NCR"
finds Gurugram and Noida too."""

from sqlalchemy import ColumnElement, or_

from app.models import Job

# The key is what the City filter sends; the names are matched anywhere in a job's location.
CITIES: dict[str, tuple[str, ...]] = {
    "bengaluru": ("bengaluru", "bangalore"),
    "delhi-ncr": ("delhi", "gurgaon", "gurugram", "noida", "ghaziabad", "faridabad"),
    "mumbai": ("mumbai", "thane"),
    "pune": ("pune",),
    "hyderabad": ("hyderabad", "secunderabad"),
    "chennai": ("chennai", "madras"),
    "kolkata": ("kolkata", "calcutta"),
    "ahmedabad": ("ahmedabad",),
    "kochi": ("kochi", "cochin"),
}

# How each key is shown.
CITY_NAMES = {
    "bengaluru": "Bengaluru", "delhi-ncr": "Delhi NCR", "mumbai": "Mumbai", "pune": "Pune",
    "hyderabad": "Hyderabad", "chennai": "Chennai", "kolkata": "Kolkata",
    "ahmedabad": "Ahmedabad", "kochi": "Kochi",
}  # fmt: skip


def escape_like(text: str) -> str:
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def place_names(place: str) -> tuple[str, ...]:
    """Every name a place goes by: a City filter key, one of a city's names, or the text as
    typed."""
    key = place.strip().lower()
    if key in CITIES:
        return CITIES[key]
    for names in CITIES.values():
        if key in names:
            return names
    return (key,) if key else ()


def place_clause(place: str) -> ColumnElement[bool]:
    return or_(
        *(Job.location.ilike(f"%{escape_like(name)}%", escape="\\") for name in place_names(place))
    )


def in_place(location: str, place: str) -> bool:
    """`place_clause` for one job in memory (saved-search alerts)."""
    text = location.lower()
    return any(name in text for name in place_names(place))
