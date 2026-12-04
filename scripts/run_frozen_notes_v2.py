"""Run frozen `v2` care-notes extractor (loaded from `main:src/homecare/notes/...`)
against a registered note set so we get an exact paired McNemar comparison (`v2` vs `v3`) on
unseen notes.

Usage:
    uv run --no-sync python scripts/run_frozen_notes_v2.py --model gemma-4-26b-a4b notes-fresh-v3
"""

import argparse
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from homecare import models
from homecare.evaluation import sets

DATA = Path("data")
PORT = 8081


def load_frozen_v2() -> Any:
    git = shutil.which("git")
    if git is None:
        raise RuntimeError("git executable not found on PATH")
    cat_src = subprocess.check_output(
        [git, "show", "main:src/homecare/notes/categories.py"], text=True, encoding="utf-8"
    )
    ext_src = subprocess.check_output(
        [git, "show", "main:src/homecare/notes/extract.py"], text=True, encoding="utf-8"
    )
    with tempfile.TemporaryDirectory() as folder:
        cat_path = Path(folder) / "frozen_notes_categories_v2.py"
        cat_path.write_text(cat_src, encoding="utf-8", newline="\n")
        cat_spec = importlib.util.spec_from_file_location("frozen_notes_categories_v2", cat_path)
        if cat_spec is None or cat_spec.loader is None:
            raise RuntimeError("could not build module spec for frozen categories v2")
        cat_mod = importlib.util.module_from_spec(cat_spec)
        cat_spec.loader.exec_module(cat_mod)

        patched = ext_src.replace(
            "from homecare.notes.categories import CATEGORIES, MEANINGS, band",
            "CATEGORIES = _FROZEN_CAT.CATEGORIES\n"
            "MEANINGS = _FROZEN_CAT.MEANINGS\n"
            "band = _FROZEN_CAT.band",
        )
        ext_path = Path(folder) / "frozen_notes_extract_v2.py"
        ext_path.write_text(patched, encoding="utf-8", newline="\n")
        ext_spec = importlib.util.spec_from_file_location("frozen_notes_extract_v2", ext_path)
        if ext_spec is None or ext_spec.loader is None:
            raise RuntimeError("could not build module spec for frozen extract v2")
        ext_mod = importlib.util.module_from_spec(ext_spec)
        ext_mod.__dict__["_FROZEN_CAT"] = cat_mod
        ext_spec.loader.exec_module(ext_mod)
    if ext_mod.PIPELINE != "v2":
        raise RuntimeError(f"unexpected pipeline {ext_mod.PIPELINE!r}")
    return ext_mod


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def append_jsonl(path: Path, row: dict[str, Any]) -> None:
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    parser.add_argument("sets", nargs="+")
    args = parser.parse_args(argv)

    frozen = load_frozen_v2()
    header = {
        "model": args.model,
        "sha256": models.entry(args.model)["sha256"],
        "prompt": frozen.PROMPT_HASH,
        "pipeline": frozen.PIPELINE,
    }
    folders = {name: sets.require(name, sets.ROOT, sets.REGISTRY) for name in args.sets}
    with models.served(args.model, PORT, DATA / "logs" / f"{args.model}-notes-v2.log") as url:
        for name in args.sets:
            out = DATA / "runs" / name / f"{args.model}--{frozen.PIPELINE}.jsonl"
            out.parent.mkdir(parents=True, exist_ok=True)
            done: set[str] = set()
            if out.exists() and read_jsonl(out)[:1] == [{"header": header}]:
                done = {r["id"] for r in read_jsonl(out)[1:]}
            elif out.exists():
                raise SystemExit(f"{out} holds a run with another header; move it first")
            else:
                out.write_text(
                    json.dumps({"header": header}, sort_keys=True) + "\n",
                    encoding="utf-8",
                    newline="\n",
                )
            cache: dict[str, Any] = {}
            for note in read_jsonl(folders[name] / "notes.jsonl"):
                if note["id"] in done:
                    continue
                result = frozen.extract(url, note["text"], cache)
                append_jsonl(out, {"id": note["id"], **result})
                print(
                    f"[v2] {name} {note['id']}",
                    [f["category"] for f in result["findings"]],
                    flush=True,
                )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
