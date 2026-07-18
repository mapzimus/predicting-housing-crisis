"""Stage 01 — fetch every static source file into data/raw/ (idempotent).

The ACS API pull lives in 02; everything here is a plain HTTPS download and
works without any key. URLs live in config/variables.yml, not in code.
"""

import zipfile

from _util import RAW, die, download, load_config, log


def main() -> None:
    cfg = load_config("variables.yml")
    failures = []
    for name, src in cfg["sources"].items():
        dest = RAW / src["dest"]
        try:
            download(src["url"], dest)
        except Exception as exc:  # noqa: BLE001 — collect and report all failures
            failures.append((name, src["url"], str(exc)))
            continue
        if dest.suffix == ".zip":
            bad = zipfile.ZipFile(dest).testzip()
            if bad is not None:
                failures.append((name, src["url"], f"corrupt zip member {bad}"))

    if failures:
        for name, url, err in failures:
            log(f"FAILED {name}: {url} -> {err}")
        die(f"{len(failures)} download(s) failed")
    log("stage 01 complete — all raw sources present")


if __name__ == "__main__":
    main()
