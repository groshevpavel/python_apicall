"""Read country details with a GraphQL document and a small query builder."""

import argparse
import asyncio

import httpx

from pydantic import BaseModel

from api_call import ApiClient, GraphQLResult
from api_call.processors import after


DOCUMENT = """
    query Country($code: ID!) {
        country(code: $code) { name capital languages { name } }
    }
"""


class CountryQuery:
    """
    Provide a GraphQL payload without an external query builder.
    """

    def __init__(
        self,
        *,
        code: str,
    ) -> None:
        """
        Pass the code as a variable so the document stays constant.
        """

        self.payload: dict[str, object] = {
            "query": DOCUMENT,
            "operationName": "Country",
            "variables": {"code": code},
        }


class Language(BaseModel):
    """
    A language listed for the country.
    """

    name: str


class Country(BaseModel):
    """
    Both selected countries have a capital.
    """

    name: str
    capital: str
    languages: list[Language]


async def main(
    *,
    transport: httpx.AsyncBaseTransport | None = None,
) -> None:
    """
    Compare the builder and document results for Japan.
    """

    async with ApiClient(
        base_url="https://countries.trevorblades.com",
        transport=transport,
    ) as client:
        # --8<-- [start:call]
        query = client.graphql(
            path="/",
            document=DOCUMENT,
            operation_name="Country",
        )
        result: GraphQLResult = await query(code="JP")
        japan = Country.model_validate(obj=result.require_data()["country"])
        lookup = query.after(
            after.graphql.require_data,
            after.pick("country"),
            after.as_model(Country),
        )
        germany = await lookup.variables(code="DE")
        # --8<-- [end:call]

        built = client.graphql(
            path="/",
            build=CountryQuery,
        )
        same = await built.arguments(code="JP")
        other = Country.model_validate(obj=same.require_data()["country"])
        if japan != other:
            raise ValueError("The country queries disagree")

        for country in (japan, germany):
            names = []
            for language in country.languages:
                names.append(language.name)
            print(f"{country.name}: {country.capital} ({', '.join(names)})")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--live", action="store_true")
    if parser.parse_args().live:
        asyncio.run(main=main())
    else:
        parser.print_help()
