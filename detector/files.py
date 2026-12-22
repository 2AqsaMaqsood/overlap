"""Reading submission files from disk and writing the CSV report."""
from __future__ import annotations

import csv
from pathlib import Path


def read_text(path: Path) -> str:
    """Read a .txt file saved by Notepad, Word or any normal editor."""
    data = path.read_bytes()
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", errors="replace")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def load_folder(folder: Path) -> list[tuple[str, str]]:
    paths = sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() == ".txt")
    return [(p.name, read_text(p)) for p in paths]


def _safe_cell(value: str) -> str:
    """Stop a file name such as '=cmd.txt' running as a spreadsheet formula."""
    return "'" + value if value.startswith(("=", "+", "-", "@", "\t")) else value


def write_csv(result: dict, path: Path, threshold: float) -> None:
    names = [d["name"] for d in result["documents"]]
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        out = csv.writer(handle)
        out.writerow(["rank", "document_a", "document_b", "similarity_percent",
                      "containment_percent", "shared_shingles", "flagged"])
        for rank, p in enumerate(result["pairs"], 1):
            out.writerow([rank, _safe_cell(names[p["a"]]), _safe_cell(names[p["b"]]),
                          p["similarity"], p["containment"], p["shared"],
                          "yes" if p["similarity"] > threshold else "no"])
