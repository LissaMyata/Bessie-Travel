"""Thread-safe, atomic JSON file persistence engine with automatic backups."""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import threading
from pathlib import Path

from storage.models import TransitNetworkDocument, utc_now_iso


class JsonStore:
    """Manages atomic, thread-safe read/write operations for the transit JSON store."""

    def __init__(self, file_path: str | Path = "data/transit_network.json") -> None:
        self._file_path = Path(file_path)
        self._lock = threading.RLock()

    @property
    def file_path(self) -> Path:
        """Return the target JSON file path."""
        return self._file_path

    @property
    def backup_path(self) -> Path:
        """Return the backup snapshot path (`*.bak.json`) alongside the main file."""
        return self._file_path.with_name(
            f"{self._file_path.stem}.bak{self._file_path.suffix}"
        )

    @property
    def lock(self) -> threading.RLock:
        """Return the re-entrant lock protecting this store."""
        return self._lock

    def exists(self) -> bool:
        """Return True if the backing JSON file currently exists on disk."""
        with self._lock:
            return self._file_path.exists()

    def load(self) -> TransitNetworkDocument:
        """Load and validate the transit network from disk.

        Returns an empty TransitNetworkDocument if the file does not yet exist.
        """
        with self._lock:
            if not self._file_path.exists():
                return TransitNetworkDocument()

            with self._file_path.open("r", encoding="utf-8") as fh:
                raw_data = json.load(fh)

            return TransitNetworkDocument.from_dict(raw_data)

    def save(
        self,
        document: TransitNetworkDocument,
        *,
        create_backup: bool = True,
    ) -> None:
        """Atomically persist the transit network document to disk.

        Writes to a temporary file in the same directory, flushes & fsyncs,
        optionally snapshots the existing file to `*.bak.json`, and swaps via
        `os.replace()` so a crash never leaves a half-written JSON file.
        """
        with self._lock:
            parent_dir = self._file_path.parent
            parent_dir.mkdir(parents=True, exist_ok=True)

            document.updated_at = utc_now_iso()
            payload = document.to_dict()

            if create_backup and self._file_path.exists():
                self._write_backup_snapshot()

            tmp_path: str | None = None
            try:
                with tempfile.NamedTemporaryFile(
                    mode="w",
                    encoding="utf-8",
                    dir=parent_dir,
                    prefix=f".{self._file_path.stem}_",
                    suffix=".tmp",
                    delete=False,
                ) as tmp_file:
                    tmp_path = tmp_file.name
                    json.dump(payload, tmp_file, indent=2, ensure_ascii=False)
                    tmp_file.write("\n")
                    tmp_file.flush()
                    os.fsync(tmp_file.fileno())

                os.replace(tmp_path, self._file_path)
                tmp_path = None
            finally:
                if tmp_path is not None and os.path.exists(tmp_path):
                    try:
                        os.remove(tmp_path)
                    except OSError:
                        pass

    def _write_backup_snapshot(self) -> None:
        """Create an atomic backup copy of the current JSON file at `backup_path`."""
        tmp_bak: str | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="wb",
                dir=self._file_path.parent,
                prefix=f".{self.backup_path.stem}_",
                suffix=".tmp",
                delete=False,
            ) as tmp_file:
                tmp_bak = tmp_file.name
                with self._file_path.open("rb") as src:
                    shutil.copyfileobj(src, tmp_file)
                tmp_file.flush()
                os.fsync(tmp_file.fileno())

            os.replace(tmp_bak, self.backup_path)
            tmp_bak = None
        finally:
            if tmp_bak is not None and os.path.exists(tmp_bak):
                try:
                    os.remove(tmp_bak)
                except OSError:
                    pass
