"""Проверки выбора индекса и соответствия архивов тегу выпуска."""

import io
import subprocess
import sys
import tarfile
import zipfile

from pathlib import Path

import pytest


_SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "check_release.py"


def _invoke(
    root: Path,
    version: str,
    tag: str | None,
) -> subprocess.CompletedProcess[str]:
    """
    Запустить настоящую команду выпуска без обращения к сети.
    """

    args: list[str | Path] = [sys.executable, "-I", _SCRIPT, version]
    if tag is not None:
        args.extend(("--tag", tag))

    return subprocess.run(
        args=args,
        cwd=root,
        text=True,
        capture_output=True,
        check=False,
        timeout=15,
    )


def _archives(
    root: Path,
    version: str,
    wheel_name: str = "python-apicall",
    source_version: str | None = None,
) -> None:
    """
    Собрать небольшие архивы с независимыми полями метаданных.
    """

    dist = root / "dist"
    dist.mkdir()
    stem = f"python_apicall-{version}"
    with zipfile.ZipFile(
        file=dist / f"{stem}-py3-none-any.whl",
        mode="w",
    ) as wheel:
        wheel.writestr(
            zinfo_or_arcname=f"{stem}.dist-info/METADATA",
            data=f"Name: {wheel_name}\nVersion: {version}\n\n",
        )

    content = (
        f"Name: python-apicall\nVersion: {source_version or version}\n\n"
    ).encode()
    member = tarfile.TarInfo(name=f"{stem}/PKG-INFO")
    member.size = len(content)
    with tarfile.open(
        name=dist / f"{stem}.tar.gz",
        mode="w:gz",
    ) as archive:
        archive.addfile(
            tarinfo=member,
            fileobj=io.BytesIO(initial_bytes=content),
        )


@pytest.mark.parametrize(
    argnames=("version", "tag", "target"),
    argvalues=(
        ("0.1.0.dev0", None, "check"),
        ("0.1.0", None, "check"),
        ("0.1.0rc1", "v0.1.0rc1", "testpypi"),
        ("0.1.0", "v0.1.0", "pypi"),
    ),
)
def test_publish_target(
    tmp_path: Path,
    version: str,
    tag: str | None,
    target: str,
) -> None:
    """
    Различать локальную проверку, кандидата в релиз и стабильную версию.
    """

    _archives(
        root=tmp_path,
        version=version,
    )
    result = _invoke(
        root=tmp_path,
        version=version,
        tag=tag,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == target


@pytest.mark.parametrize(
    argnames=("version", "tag"),
    argvalues=(
        ("0.1.0", "v0.2.0"),
        ("0.1.0", "0.1.0"),
        ("0.1.0", ""),
        ("0.1.0.dev0", "v0.1.0.dev0"),
        ("0.1.0b1", "v0.1.0b1"),
        ("0.01.0", "v0.01.0"),
    ),
)
def test_reject_invalid_tag(
    tmp_path: Path,
    version: str,
    tag: str,
) -> None:
    """
    Блокировать чужой тег, неподдерживаемую версию и пустое имя тега.
    """

    _archives(
        root=tmp_path,
        version=version,
    )
    result = _invoke(
        root=tmp_path,
        version=version,
        tag=tag,
    )

    assert result.returncode != 0
    assert result.stdout == ""
    assert "tag" in result.stderr


@pytest.mark.parametrize(
    argnames="defect",
    argvalues=("missing", "extra", "name", "version"),
)
def test_reject_unexpected_artifacts(
    tmp_path: Path,
    defect: str,
) -> None:
    """
    Остановить отправку неполного или несогласованного набора архивов.
    """

    _archives(
        root=tmp_path,
        version="0.1.0",
        wheel_name="unrelated" if defect == "name" else "python-apicall",
        source_version="0.2.0" if defect == "version" else None,
    )
    dist = tmp_path / "dist"
    if defect == "missing":
        next(dist.glob(pattern="*.whl")).rename(target=tmp_path / "old.whl")
    if defect == "extra":
        (dist / "old.whl").touch()

    result = _invoke(
        root=tmp_path,
        version="0.1.0",
        tag="v0.1.0",
    )
    assert result.returncode != 0
    assert result.stdout == ""
    assert "distribution" in result.stderr
