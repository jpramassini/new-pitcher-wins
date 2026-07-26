from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path


OUTPUT_RE = re.compile(
    r"^(?P<source>.+)_(?P<start>\d{4})_(?P<end>\d{4})_(?P<kind>pitcher_games|pitcher_seasons|coverage)\.csv$"
)


@dataclass(frozen=True)
class ProcessedFile:
    path: Path
    source: str
    start_year: int
    end_year: int
    kind: str

    def contains(self, other: "ProcessedFile") -> bool:
        return (
            self.source == other.source
            and self.kind == other.kind
            and self.start_year <= other.start_year
            and self.end_year >= other.end_year
            and (self.start_year, self.end_year) != (other.start_year, other.end_year)
        )


def selected_processed_files(directory: Path, kind: str) -> list[Path]:
    parsed: list[ProcessedFile] = []
    unparsed: list[Path] = []
    for path in sorted(directory.glob(f"*_{kind}.csv")):
        match = OUTPUT_RE.match(path.name)
        if not match:
            unparsed.append(path)
            continue
        parsed.append(
            ProcessedFile(
                path=path,
                source=match.group("source"),
                start_year=int(match.group("start")),
                end_year=int(match.group("end")),
                kind=match.group("kind"),
            )
        )

    selected = [
        candidate.path
        for candidate in parsed
        if not any(other.contains(candidate) for other in parsed)
    ]
    return sorted(unparsed + selected)
