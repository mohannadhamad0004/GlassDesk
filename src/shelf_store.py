"""Persist the island shelf's file references alongside GlassDesk settings."""

from collections.abc import Iterable
import json
import logging
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from config_paths import config_path


_log = logging.getLogger(__name__)


def _unique_paths(paths: Iterable[str]) -> list[str]:
    unique = {}
    for value in paths:
        if isinstance(value, str) and value and "\0" not in value:
            path = os.path.abspath(value)
            unique.setdefault(os.path.normcase(path), path)
    return list(unique.values())


class ShelfStore:
    def __init__(self, path: Path | None = None):
        self.path = Path(path) if path is not None else config_path().with_name("shelf.json")

    def load(self) -> list[str]:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return []
        except ValueError:
            _log.warning("Could not read the shelf JSON")
            return []
        if not isinstance(data, list):
            _log.warning("Expected a list of file references in the shelf JSON")
            return []
        return _unique_paths(data)

    def add(self, paths: Iterable[str]) -> list[str]:
        previous = self.load()
        updated = _unique_paths([*previous, *paths])
        if updated != previous:
            self._save(updated)
        return updated

    def clear(self) -> None:
        self._save([])

    def _save(self, paths: list[str]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = None
        try:
            with NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.path.parent, delete=False) as output:
                temporary = Path(output.name)
                json.dump(paths, output, indent=2)
                output.write("\n")
                output.flush()
                os.fsync(output.fileno())
            os.replace(temporary, self.path)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
