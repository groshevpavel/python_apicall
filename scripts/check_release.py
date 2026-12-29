"""Проверка артефактов и выбор индекса перед выпуском python-apicall."""

import argparse
import re
import tarfile
import zipfile

from email.parser import BytesParser
from pathlib import Path
from typing import Literal


Target = Literal["check", "testpypi", "pypi"]
_NUMBER = r"(?:0|[1-9][0-9]*)"
_RELEASE = re.compile(pattern=rf"{_NUMBER}\.{_NUMBER}\.{_NUMBER}(rc{_NUMBER})?")


def _target(
    version: str,
    tag: str | None,
) -> Target:
    """
    Выбрать индекс только для полного тега, совпадающего с версией.
    """

    if tag is None:
        return "check"

    match = _RELEASE.fullmatch(string=version)
    if not match or tag != f"v{version}":
        raise SystemExit("Expected a matching vX.Y.Z or vX.Y.ZrcN release tag")

    return "testpypi" if match.group(1) else "pypi"


def _verify_metadata(
    data: bytes,
    version: str,
) -> None:
    """
    Сверить объявленные имя пакета и версию с исходниками.
    """

    metadata = BytesParser().parsebytes(
        text=data,
        headersonly=True,
    )
    if metadata.get_all(name="Name") != ["python-apicall"]:
        raise SystemExit("Unexpected distribution name")
    if metadata.get_all(name="Version") != [version]:
        raise SystemExit("Unexpected distribution version")


def _verify_dist(version: str) -> None:
    """
    Допустить ровно один wheel и один архив исходников текущей версии.
    """

    root = Path("dist")
    stem = f"python_apicall-{version}"
    wheel = root / f"{stem}-py3-none-any.whl"
    source = root / f"{stem}.tar.gz"
    if set(root.iterdir()) != {wheel, source}:
        raise SystemExit("Unexpected distribution files")

    with zipfile.ZipFile(file=wheel) as package:
        _verify_metadata(
            data=package.read(name=f"{stem}.dist-info/METADATA"),
            version=version,
        )

    with tarfile.open(
        name=source,
        mode="r:gz",
    ) as archive:
        info = archive.extractfile(member=f"{stem}/PKG-INFO")
        if info is None:
            raise SystemExit("Missing distribution metadata")

        with info:
            _verify_metadata(
                data=info.read(),
                version=version,
            )


def main() -> None:
    """
    Сообщить цель сборки только после успешной проверки обоих архивов.
    """

    parser = argparse.ArgumentParser()
    parser.add_argument("version")
    parser.add_argument("--tag")
    args = parser.parse_args()
    target = _target(
        version=args.version,
        tag=args.tag,
    )
    _verify_dist(version=args.version)

    print(target)


if __name__ == "__main__":
    main()
