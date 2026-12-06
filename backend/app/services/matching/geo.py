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


# "Anywhere" means the student can work or relocate to any country.
ANYWHERE = "anywhere"

# Other names and big cities listings use for a country, so "Remote (USA)" and
# "San Francisco, CA" both count for "United States".
COUNTRY_ALIASES: dict[str, tuple[str, ...]] = {
    "united states": ("united states", "usa", "u.s.", "us", "america", "new york", "san francisco",
                      "seattle", "austin", "boston", "chicago", "los angeles", "bay area",
                      "mountain view", "palo alto", "menlo park", "denver", "atlanta"),
    "united kingdom": ("united kingdom", "uk", "u.k.", "england", "scotland", "wales", "london",
                       "manchester", "edinburgh", "cambridge", "oxford"),
    "canada": ("canada", "toronto", "vancouver", "montreal", "ottawa", "waterloo"),
    "germany": ("germany", "deutschland", "berlin", "munich", "münchen", "hamburg", "frankfurt"),
    "netherlands": ("netherlands", "amsterdam", "rotterdam", "utrecht", "eindhoven"),
    "france": ("france", "paris", "lyon"),
    "ireland": ("ireland", "dublin"),
    "singapore": ("singapore",),
    "united arab emirates": ("united arab emirates", "uae", "dubai", "abu dhabi"),
    "australia": ("australia", "sydney", "melbourne", "brisbane"),
    "japan": ("japan", "tokyo", "osaka"),
    "switzerland": ("switzerland", "zurich", "zürich", "geneva", "lausanne"),
    "spain": ("spain", "madrid", "barcelona"),
    "poland": ("poland", "warsaw", "krakow", "kraków", "wroclaw"),
    "sweden": ("sweden", "stockholm"),
    "israel": ("israel", "tel aviv"),
    "bangladesh": ("bangladesh", "dhaka"),
    "pakistan": ("pakistan", "karachi", "lahore", "islamabad"),
    "nepal": ("nepal", "kathmandu"),
    "sri lanka": ("sri lanka", "colombo"),
    "indonesia": ("indonesia", "jakarta"),
    "philippines": ("philippines", "manila"),
    "nigeria": ("nigeria", "lagos"),
    "kenya": ("kenya", "nairobi"),
}  # fmt: skip


def countries(country: str) -> list[str]:
    """The preference may list several countries: "India, Singapore"."""
    return [c.strip().lower() for c in re.split(r"[,;/]", country) if c.strip()]


def is_anywhere(country: str) -> bool:
    return not countries(country) or ANYWHERE in countries(country)


def _mentions_one(low: str, country: str) -> bool:
    if country == "india":
        places: tuple[str, ...] = INDIA_PLACES
    else:
        places = COUNTRY_ALIASES.get(country, (country,))
    return any(re.search(rf"(?<!\w){re.escape(place)}(?!\w)", low) for place in places)


def mentions_country(location: str, country: str) -> bool:
    low = location.lower()
    return any(_mentions_one(low, c) for c in countries(country))


def onsite_ok(location: str, country: str, preferred: list[str]) -> bool:
    """On-site/hybrid jobs must be in a preferred city if any are set, else in the country."""
    low = location.lower()
    if preferred:
        return any(p.lower() in low for p in preferred) or any(
            p.lower() in ("bangalore", "bengaluru") and ("bangalore" in low or "bengaluru" in low)
            for p in preferred
        )
    return is_anywhere(country) or mentions_country(location, country) or not location.strip()


def remote_ok(location: str, country: str) -> bool:
    """Remote jobs restricted to other regions ("Remote - US") don't count."""
    if (
        is_anywhere(country)
        or not location.strip()
        or mentions_country(location, country)
        or _OPEN_REMOTE.search(location)
    ):
        return True
    return not _OTHER_REGIONS.search(location)
