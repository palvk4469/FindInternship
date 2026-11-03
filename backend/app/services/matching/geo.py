"""Is a listing's location usable for a student in a given country?"""

import re

INDIA_PLACES = (
    "india", "bangalore", "bengaluru", "mumbai", "navi mumbai", "thane", "pune", "hyderabad",
    "secunderabad", "chennai", "delhi", "new delhi", "ncr", "gurgaon", "gurugram", "noida",
    "greater noida", "faridabad", "ghaziabad", "kolkata", "ahmedabad", "gandhinagar", "surat",
    "vadodara", "jaipur", "lucknow", "kanpur", "indore", "bhopal", "chandigarh", "mohali",
    "panchkula", "kochi", "cochin", "trivandrum", "thiruvananthapuram", "coimbatore", "madurai",
    "mysore", "mysuru", "mangalore", "visakhapatnam", "vizag", "vijayawada", "nagpur", "nashik",
    "aurangabad", "bhubaneswar", "patna", "ranchi", "guwahati", "dehradun", "goa", "raipur",
    "ludhiana", "amritsar", "jodhpur", "udaipur", "varanasi", "allahabad", "prayagraj", "agra",
    "meerut", "itanagar", "shillong", "imphal", "jammu", "srinagar", "karnataka", "maharashtra",
    "tamil nadu", "telangana", "kerala", "gujarat", "rajasthan", "uttar pradesh", "west bengal",
    "haryana", "punjab", "odisha", "bihar", "assam", "madhya pradesh", "andhra pradesh",
)  # fmt: skip

_OPEN_REMOTE = re.compile(
    r"\b(worldwide|anywhere|global(ly)?|international|apac|asia|emerging markets)\b", re.I
)
_OTHER_REGIONS = re.compile(
    r"\b(us|usa|u\.s\.|united states|americas?|north america|canada|mexico|latam|brazil|uk|"
    r"united kingdom|england|london|ireland|europe|eu|emea|germany|france|spain|netherlands|"
    r"poland|portugal|italy|sweden|switzerland|australia|new zealand|singapore|japan|china|"
    r"philippines|vietnam|indonesia|israel|uae|dubai|south africa|nigeria|kenya|"
    r"new york|san francisco|seattle|austin|boston|chicago|toronto|berlin|amsterdam|paris)\b",
    re.I,
)


def mentions_country(location: str, country: str) -> bool:
    low = location.lower()
    if country.lower() == "india":
        return any(re.search(rf"\b{re.escape(place)}\b", low) for place in INDIA_PLACES)
    return country.lower() in low


def onsite_ok(location: str, country: str, preferred: list[str]) -> bool:
    """On-site/hybrid jobs must be in a preferred city if any are set, else in the country."""
    low = location.lower()
    if preferred:
        return any(p.lower() in low for p in preferred) or any(
            p.lower() in ("bangalore", "bengaluru") and ("bangalore" in low or "bengaluru" in low)
            for p in preferred
        )
    return mentions_country(location, country) or not location.strip()


def remote_ok(location: str, country: str) -> bool:
    """Remote jobs restricted to other regions ("Remote - US") don't count."""
    if not location.strip() or mentions_country(location, country) or _OPEN_REMOTE.search(location):
        return True
    return not _OTHER_REGIONS.search(location)
