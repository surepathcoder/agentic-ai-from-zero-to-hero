"""Chapter 16 - An agent that calls real web APIs.

Uses two free, keyless public APIs:
  * Open-Meteo (weather):   https://open-meteo.com
  * Frankfurter (currency): https://frankfurter.dev
"""

import os
import sys

import httpx
from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.agents.middleware import ToolErrorMiddleware
from langchain.tools import tool

# region client
# One shared HTTP client. The timeout stops a slow API from freezing
# the agent: give up after 10 seconds.
HTTP = httpx.Client(timeout=10.0, headers={"User-Agent": "northwind-demo"})
# endregion

# Prices in US dollars, from our own catalog.
PRODUCTS = {
    "aurora anc headphones": 149.00,
    "voltmax 65w charger": 39.00,
    "lumi smart bulb (4-pack)": 29.00,
}

WEATHER_CODES = {  # A few WMO weather codes used by Open-Meteo.
    0: "clear sky",
    1: "mainly clear",
    2: "partly cloudy",
    3: "overcast",
    45: "fog",
    61: "light rain",
    63: "rain",
    65: "heavy rain",
    71: "light snow",
    73: "snow",
    75: "heavy snow",
    95: "thunderstorm",
}


# region weather
@tool(parse_docstring=True)
def get_weather(city: str) -> dict:
    """Get the current weather in a city. Use it to judge delivery delays.

    Args:
        city: City name, for example Toronto.
    """
    try:
        # Step 1: turn the city name into coordinates.
        geo = HTTP.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": city, "count": 1},
        )
        # Turn HTTP errors (4xx and 5xx) into exceptions.
        geo.raise_for_status()
        places = geo.json().get("results")
        if not places:
            return {"error": f"Unknown city: {city}"}
        place = places[0]

        # Step 2: get the current weather at those coordinates.
        forecast = HTTP.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": place["latitude"],
                "longitude": place["longitude"],
                "current": "temperature_2m,weather_code,wind_speed_10m",
            },
        )
        forecast.raise_for_status()
        now = forecast.json()["current"]
    except httpx.TimeoutException:
        return {"error": "The weather service timed out. Try again later."}
    except httpx.HTTPError as error:
        return {"error": f"Weather service problem: {error}"}

    return {
        "city": f"{place['name']}, {place.get('country', '')}",
        "temperature_c": now["temperature_2m"],
        "wind_kmh": now["wind_speed_10m"],
        "conditions": WEATHER_CODES.get(now["weather_code"], "unknown"),
    }


# endregion


# region currency
@tool(parse_docstring=True)
def convert_price(amount: float, to_currency: str) -> dict:
    """Convert a US dollar amount into another currency at today's rate.

    Args:
        amount: The amount in US dollars.
        to_currency: Three-letter currency code, for example EUR or CAD.
    """
    code = to_currency.strip().upper()
    if len(code) != 3 or not code.isalpha():
        return {"error": "Use a three-letter currency code like EUR."}
    try:
        response = HTTP.get(
            "https://api.frankfurter.dev/v1/latest",
            params={"base": "USD", "symbols": code},
        )
        response.raise_for_status()
        data = response.json()
    except httpx.TimeoutException:
        return {"error": "The currency service timed out."}
    except httpx.HTTPError:
        return {"error": f"Could not get a rate for {code}."}

    rate = data["rates"][code]
    return {
        "usd": amount,
        "currency": code,
        "converted": round(amount * rate, 2),
        "rate": rate,
        "rate_date": data["date"],
    }


# endregion


# region catalog
@tool(parse_docstring=True)
def get_product_price(product_name: str) -> dict:
    """Get a Northwind product's price in US dollars.

    Args:
        product_name: Product name, for example VoltMax 65W Charger.
    """
    price = PRODUCTS.get(product_name.strip().lower())
    if price is None:
        return {"error": "Unknown product.", "products": list(PRODUCTS)}
    return {"product": product_name, "usd": price}


# endregion


# region agent
def build_agent(model=None):
    return create_agent(
        model=model or os.environ["MODEL"],
        tools=[get_product_price, convert_price, get_weather],
        system_prompt="You help international customers of Northwind "
        "Gadgets. Use tools for prices, exchange rates, and weather. "
        "Mention the exchange-rate date. Be brief.",
        # Any unexpected crash inside a tool becomes an error message.
        middleware=[ToolErrorMiddleware(lambda error, request: str(error))],
    )


if __name__ == "__main__":
    load_dotenv()
    question = " ".join(sys.argv[1:]) or (
        "How much is the VoltMax 65W Charger in euros? And could the "
        "weather in Toronto delay my delivery today?"
    )
    result = build_agent().invoke(
        {"messages": [{"role": "user", "content": question}]}
    )
    print(result["messages"][-1].text)
# endregion
