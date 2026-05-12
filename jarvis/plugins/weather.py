"""
J.A.R.V.I.S. — Weather Plugin
Free weather via wttr.in — no API key required.
"""

import requests


class WeatherPlugin:

    @staticmethod
    def get_weather(location: str = "") -> str:
        """
        Get current weather for a location.
        Leaves location blank for auto-detection by IP.
        """
        try:
            loc = requests.utils.quote(location.strip()) if location.strip() else ""
            url = f"https://wttr.in/{loc}?format=j1"
            resp = requests.get(url, timeout=6, headers={"User-Agent": "JARVIS/3.0"})
            resp.raise_for_status()
            data = resp.json()

            current = data["current_condition"][0]
            area    = data["nearest_area"][0]

            city    = area["areaName"][0]["value"]
            country = area["country"][0]["value"]
            temp_c  = current["temp_C"]
            feels_c = current["FeelsLikeC"]
            desc    = current["weatherDesc"][0]["value"]
            humidity   = current["humidity"]
            wind_kmph  = current["windspeedKmph"]

            return (
                f"Currently in {city}, {country}: {desc}. "
                f"Temperature is {temp_c}°C, feels like {feels_c}°C. "
                f"Humidity {humidity}%, wind at {wind_kmph} km/h."
            )

        except requests.exceptions.ConnectionError:
            return "No internet connection available for weather data, sir."
        except Exception as e:
            return f"Weather data unavailable: {e}"
