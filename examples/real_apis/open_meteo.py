"""Compare current conditions in Berlin and Tokyo using Open-Meteo."""

import argparse
import asyncio

import httpx

from pydantic import BaseModel
from tenacity import (
    AsyncRetrying,
    retry_if_result,
    stop_after_attempt,
    wait_fixed,
)

from api_call import ApiClient
from api_call.processors import after


CURRENT = "temperature_2m,wind_speed_10m"


class Conditions(BaseModel):
    """
    Read the current temperature and wind speed in the default metric units.
    """

    temperature_2m: float
    wind_speed_10m: float


def describe(weather: Conditions) -> str:
    """
    Format the measurements after Pydantic has validated them.
    """

    return f"{weather.temperature_2m:.1f} °C, {weather.wind_speed_10m:.1f} km/h"


async def main(
    *,
    transport: httpx.AsyncBaseTransport | None = None,
) -> None:
    """
    Fetch both cities concurrently and retry a 503 once.
    """

    async with ApiClient(
        base_url="https://api.open-meteo.com/v1",
        transport=transport,
        timeout=10,
        retry=AsyncRetrying(
            retry=retry_if_result(predicate=lambda r: r.status_code == 503),
            stop=stop_after_attempt(max_attempt_number=2),
            wait=wait_fixed(wait=0.5),
        ),
    ) as client:
        # --8<-- [start:call]
        current = (
            client.get(path="/forecast")
            .after(
                after.json,
                after.pick("current"),
                after.as_model(Conditions),
            )
            .after(describe)
        )
        berlin = current(
            latitude=52.52,
            longitude=13.41,
            current=CURRENT,
        )
        tokyo = current(
            latitude=35.68,
            longitude=139.69,
            current=CURRENT,
        ).timeout(15)
        first, second = await asyncio.gather(berlin.run(), tokyo.run())
        # --8<-- [end:call]
        print(f"Berlin: {first}")
        print(f"Tokyo: {second}")
        print("Weather data by Open-Meteo (https://open-meteo.com/)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--live", action="store_true")
    if parser.parse_args().live:
        asyncio.run(main=main())
    else:
        parser.print_help()
