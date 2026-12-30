"""Проверка исполняемых примеров из документации."""

from pathlib import Path
from runpy import run_path

import pytest


@pytest.mark.parametrize(
    argnames="name",
    argvalues=(
        "quickstart",
        "authentication",
        "pagination",
        "uploads",
        "concurrency",
        "graphql_builder",
        "testing",
        "processors",
        "retries",
        "partial_results",
    ),
)
def test_documentation_example(
    name: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """
    Запускает пример как самостоятельный скрипт с его проверками результата.
    """

    script = Path(__file__).resolve().parents[2] / "examples" / f"{name}.py"
    run_path(
        path_name=str(object=script),
        run_name="__main__",
    )
    output = capsys.readouterr()
    assert output.out.strip()
    assert "Bearer " not in output.out
    assert not output.err
