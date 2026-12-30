# Compare weather in two cities

Use [Open-Meteo](https://open-meteo.com/en/docs) to fetch the current
temperature and wind in Berlin and Tokyo. Copy the
[complete script](#complete-script), then run it from its directory.

```bash
python open_meteo.py --live
```

One run produced the following output. The readings change over time.

```text
Berlin: 7.4 °C, 19.3 km/h
Tokyo: 3.3 °C, 4.7 km/h
Weather data by Open-Meteo (https://open-meteo.com/)
```

## Reuse the operation across cities

The client owns the `/v1` prefix, so `client.get(path="/forecast")`
targets `/v1/forecast`. The short form sends the coordinates and the
requested measurements as query parameters. Each city gets its own
pending call.

```python
--8<-- "examples/real_apis/open_meteo.py:call"
```

`asyncio.gather` returns results in argument order even if Tokyo replies
first. The two calls share a connection pool. Each `.run()` executes a
single branch once.

## Turn a nested object into a line of text

1. `after.json` checks the HTTP status and decodes the JSON.
2. `after.pick("current")` keeps the measurements and drops the surrounding metadata.
3. `after.as_model(Conditions)` validates the two numeric fields.
4. `describe` formats the validated model. Change this function to customize
   the display, or remove `.after(describe)` to return models.

The script uses the service's default units. If you request different units,
update the labels or read the unit names from `current_units` before selecting
the measurements.

## Limit each city's wait

The client allows ten seconds per HTTP phase. `.timeout(15)` overrides that
setting for Tokyo alone. A Tenacity `AsyncRetrying` template allows one
additional attempt on HTTP 503. Each city gets its own attempt counter.
Persistent failures reach the response processors and raise `ApiError`.
For an overall time limit, see [deadlines](../guide/timeouts.md).

Weather data comes from [Open-Meteo](https://open-meteo.com/) under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Keep attribution
when displaying the readings. The public endpoint used here is for
non-commercial use. Check the [service terms](https://open-meteo.com/en/terms)
before deploying an integration.

## Complete script

Save this file as `open_meteo.py` or open the [source on GitHub](https://github.com/groshevpavel/python_apicall/blob/main/examples/real_apis/open_meteo.py).

```python
--8<-- "examples/real_apis/open_meteo.py"
```
