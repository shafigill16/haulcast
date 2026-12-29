"""Place search from Open-Meteo. It returns the time zone, which the departure time needs."""

import httpx

from .errors import ProviderError, reading

URL = "https://geocoding-api.open-meteo.com/v1/search"
COUNTRIES = {"US", "CA", "MX"}


def search(client: httpx.Client, query: str) -> list[dict]:
    try:
        response = client.get(URL, params={"name": query, "count": 30, "language": "en"})
        response.raise_for_status()
    except httpx.HTTPError:
        raise ProviderError("Place search did not answer. Please try again.") from None
    with reading("Place search"):
        places = response.json().get("results", [])
        return [
            {
                "name": ", ".join(filter(None, (p["name"], p.get("admin1"), p["country_code"]))),
                "lat": p["latitude"],
                "lon": p["longitude"],
                "timezone": p["timezone"],
            }
            for p in places
            if p.get("country_code") in COUNTRIES and p.get("timezone")
        ][:8]
