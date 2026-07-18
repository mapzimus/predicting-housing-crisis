"""Shared plumbing for the pipeline: paths, config, .env, downloads, ranking."""

from __future__ import annotations

import sys
import time
from pathlib import Path

import pandas as pd
import requests
import yaml

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
MAPS = ROOT / "outputs" / "maps"
TABLES = ROOT / "outputs" / "tables"

# huduser.gov sits behind an AWS WAF that challenges non-browser agents, and
# nothing else objects to a browser UA, so every download uses one.
BROWSER_UA = (
    "Mozilla/5.0 (X11; Linux x86_64; rv:128.0) Gecko/20100101 Firefox/128.0"
)

# Marker written by 02 when it runs without a key so downstream stages know the
# ACS layer is absent by choice rather than by failure.
ACS_SKIPPED_MARKER = PROCESSED / ".acs_skipped"


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def die(msg: str, code: int = 1) -> None:
    print(f"ERROR: {msg}", file=sys.stderr, flush=True)
    sys.exit(code)


def load_config(name: str) -> dict:
    with open(ROOT / "config" / name) as f:
        return yaml.safe_load(f)


def load_env() -> dict[str, str]:
    """Minimal .env reader (KEY=VALUE lines); avoids a python-dotenv dep."""
    env: dict[str, str] = {}
    path = ROOT / ".env"
    if path.exists():
        for line in path.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, _, value = line.partition("=")
                env[key.strip()] = value.strip()
    return env


def census_api_key() -> str | None:
    import os

    return os.environ.get("CENSUS_API_KEY") or load_env().get("CENSUS_API_KEY") or None


def download(url: str, dest: Path, retries: int = 3, timeout: int = 120) -> Path:
    """Stream url to dest unless it already exists (idempotent re-runs)."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0:
        log(f"cached  {dest.relative_to(ROOT)}")
        return dest
    headers = {"User-Agent": BROWSER_UA}
    for attempt in range(1, retries + 1):
        try:
            with requests.get(url, headers=headers, timeout=timeout, stream=True) as r:
                r.raise_for_status()
                tmp = dest.with_suffix(dest.suffix + ".part")
                with open(tmp, "wb") as f:
                    for chunk in r.iter_content(chunk_size=1 << 16):
                        f.write(chunk)
                tmp.rename(dest)
            log(f"fetched {dest.relative_to(ROOT)} ({dest.stat().st_size:,} bytes)")
            return dest
        except Exception as exc:  # noqa: BLE001 — retry any transport failure
            if attempt == retries:
                raise
            wait = 2**attempt
            log(f"retry {attempt}/{retries} for {url} in {wait}s ({exc})")
            time.sleep(wait)
    raise RuntimeError("unreachable")


def ensure_geoid(df: pd.DataFrame, col: str, width: int) -> pd.DataFrame:
    """GEOIDs are strings, always — leading zeros die in numeric columns."""
    df[col] = df[col].astype(str).str.strip().str.zfill(width)
    bad = df[~df[col].str.fullmatch(rf"\d{{{width}}}")]
    if len(bad):
        die(f"{len(bad)} malformed GEOIDs in column {col!r}: {bad[col].head().tolist()}")
    return df


def pct_rank(s: pd.Series, invert: bool = False) -> pd.Series:
    """Statewide percentile rank scaled 0-100; NaN stays NaN."""
    r = s.rank(pct=True) * 100.0
    return 100.0 - r if invert else r


def normalize(s: pd.Series, method: str, invert: bool = False) -> pd.Series:
    if method == "percentile":
        return pct_rank(s, invert=invert)
    if method == "minmax":
        span = s.max() - s.min()
        v = (s - s.min()) / span * 100.0 if span else s * 0.0
        return 100.0 - v if invert else v
    if method == "zscore":
        v = (s - s.mean()) / s.std(ddof=0)
        v = (v.clip(-3, 3) + 3) / 6 * 100.0
        return 100.0 - v if invert else v
    die(f"unknown normalization method {method!r}")
    raise RuntimeError("unreachable")


def null_acs_sentinels(s: pd.Series) -> pd.Series:
    """ACS suppression sentinels (-666666666 family) -> NaN."""
    s = pd.to_numeric(s, errors="coerce")
    return s.mask(s <= -111111111)
