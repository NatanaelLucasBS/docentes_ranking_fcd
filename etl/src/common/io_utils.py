"""
Utilitários compartilhados de I/O, hashing SHA-256, caminhos Medallion e
normalização textual/numérica para todo o pipeline ETL.
"""

from __future__ import annotations

import csv
import hashlib
import math
import re
import unicodedata
from pathlib import Path
from typing import Any, Iterator

PROJECT_ROOT = Path(__file__).resolve().parents[3]
CONFIG_DIR = PROJECT_ROOT / "config"
DATA_DIR = PROJECT_ROOT / "data"
BRONZE_DIR = DATA_DIR / "bronze"
SILVER_DIR = DATA_DIR / "silver"
GOLD_DIR = DATA_DIR / "gold"


def norm_text(val: str | None, alnum_only: bool = False) -> str:
    """Remove acentos, caracteres de controle e espaços extras em UPPERCASE."""
    if not val:
        return ""
    cleaned = unicodedata.normalize("NFKD", val).encode("ascii", "ignore").decode("ascii").upper()
    if alnum_only:
        cleaned = re.sub(r"[^A-Z0-9\s]", " ", cleaned)
    return " ".join(cleaned.split())


def parse_int(val: str | None, default: int = 0) -> int:
    if not val:
        return default
    s = val.strip().replace(",", ".")
    if not s or s.lower() in {"null", "nan", "none"}:
        return default
    try:
        return int(float(s))
    except ValueError:
        return default


def parse_float(val: str | None, default: float | None = None) -> float | None:
    if not val:
        return default
    s = val.strip().replace(",", ".")
    if not s or s.lower() in {"null", "nan", "none"}:
        return default
    try:
        num = float(s)
        return num if math.isfinite(num) else default
    except ValueError:
        return default


def parse_year(val: str | None) -> int | None:
    if not val:
        return None
    s = val.strip()
    if len(s) >= 4 and s[:4].isdigit():
        y = int(s[:4])
        if 1960 <= y <= 2035:
            return y
    val_i = parse_int(s, -1)
    return val_i if 1960 <= val_i <= 2035 else None


def parse_date_iso(val: str | None) -> str:
    if not val:
        return ""
    s = val.strip()[:10].replace("/", "-")
    if len(s) == 10 and s[:4].isdigit() and 1950 <= int(s[:4]) <= 2035:
        return s
    return ""


def sha256_file(path: Path) -> str:
    """Calcula hash SHA-256 em streaming para auditoria das camadas Bronze e Gold."""
    hasher = hashlib.sha256()
    with open(path, "rb") as fh:
        while chunk := fh.read(256 * 1024):
            hasher.update(chunk)
    return hasher.hexdigest()


def iter_semicolon_csv(path: Path, delimiter: str = ";") -> Iterator[dict[str, str]]:
    """Lê CSVs brutos do SIGAA/CKAN tolerando BOM UTF-8, bytes inválidos pontuais e NUL."""
    raw = path.read_bytes()
    if b"\x00" in raw:
        raw = raw.replace(b"\x00", b"")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("utf-8-sig", errors="replace")
    yield from csv.DictReader(text.splitlines(), delimiter=delimiter)


def read_utf8_csv(path: Path) -> list[dict[str, str]]:
    with open(path, "r", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def write_utf8_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
