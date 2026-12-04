"""Run frozen `referrals-v3` (loaded verbatim from `main:src/homecare/referrals/read.py`)
against a registered referral set so `homecare evaluate referrals --compare referrals-v3` gives
an exact paired McNemar comparison on the same unseen referrals.

Usage:
    uv run --no-sync python scripts/run_frozen_referrals_v3.py --model gemma-4-26b-a4b <set>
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


def load_frozen_v3() -> Any:
    git = shutil.which("git")
    if git is None:
        raise RuntimeError("git executable not found on PATH")
    source = subprocess.check_output(
        [git, "show", "main:src/homecare/referrals/read.py"], text=True, encoding="utf-8"
    )
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "frozen_referrals_v3.py"
        path.write_text(source, encoding="utf-8", newline="\n")
        spec = importlib.util.spec_from_file_location("frozen_referrals_v3", path)
        if spec is None or spec.loader is None:
            raise RuntimeError("could not build module spec for frozen referrals v3")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    if module.PIPELINE != "referrals-v3":
        raise RuntimeError(f"unexpected pipeline {module.PIPELINE!r}")
    return module


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def append_jsonl(path: Path, row: dict[str, Any]) -> None:
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    parser.add_argument("sets", nargs="+")
    args = parser.parse_args(argv)

    frozen = load_frozen_v3()
    header = {
        "model": args.model,
        "sha256": models.entry(args.model)["sha256"],
        "prompt": frozen.PROMPT_HASH,
        "pipeline": frozen.PIPELINE,
    }
    folders = {name: sets.require(name, sets.ROOT, sets.REGISTRY) for name in args.sets}
    with models.served(args.model, PORT, DATA / "logs" / f"{args.model}-v3.log") as url:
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
            for referral in read_jsonl(folders[name] / "referrals.jsonl"):
                if referral["id"] in done:
                    continue
                result = frozen.read(url, referral["text"], cache)
                append_jsonl(out, {"id": referral["id"], **result})
                print(
                    f"[v3] {name} {referral['id']}",
                    [c["claim"] for c in result["claims"]],
                    flush=True,
                )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
