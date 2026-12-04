"""Perfect-input verification and sabotage controls for the Referral Reader.

Feeds ground-truth claims and verbatim evidence quotes from a registered synthetic referral set
directly through `referrals.read.checked()`, `referrals.read.draft()`, `referrals.fields.profile()`,
`referrals.match.visits()`, and `evaluation.referrals.score()` — with no model in the loop.

A sound extraction harness must achieve 100% recall, 100% precision, 0 harmful visits, and 0 gate
failures on perfect input while rejecting planted faults (and failing when each guard is disabled).

Usage:
    uv run --no-sync python scripts/eval_referrals_l0.py [referrals-dev]
"""

import json
import re
import sys
from pathlib import Path
from typing import Any
from unittest.mock import patch

from homecare.evaluation import referrals as scores
from homecare.evaluation import sets
from homecare.referrals import match
from homecare.referrals import read as referral_read
from homecare.world import referral_writer as rw

WORLD = Path("data") / "world" / "agency.json"
CONTROL_SEED = 77


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def truth_items(referral: dict[str, Any], by_id: dict[str, dict[str, Any]]) -> list[dict[str, str]]:
    """Build perfect-input (claim, verbatim quote) pairs directly from the referral's own facts."""
    text = referral["text"]
    items: list[dict[str, str]] = []
    seen: set[str] = set()
    for fact_id in referral["facts"]:
        fact = by_id[fact_id]
        if fact["kind"] != "states":
            continue
        # Locate the first evidence pattern match from this stating fact inside the referral text.
        quote = None
        for group in fact["must"]:
            for pattern in group:
                found = re.search(pattern, text, re.IGNORECASE)
                if found is not None:
                    start, end = found.start(), found.end()
                    while start > 0 and (text[start - 1].isalnum() or text[start - 1] == "'"):
                        start -= 1
                    while end < len(text) and (text[end].isalnum() or text[end] == "'"):
                        end += 1
                    quote = text[start:end]
                    break
            if quote is not None:
                break
        if quote is None:
            raise RuntimeError(f"{referral['id']}: missing ground-truth evidence for {fact_id}")
        for claim in fact["claims"]:
            if claim not in seen:
                seen.add(claim)
                items.append({"claim": claim, "quote": quote})
    return items


def run_l0(set_name: str) -> dict[str, Any]:
    folder = sets.require(set_name, sets.ROOT, sets.REGISTRY)
    referrals = read_jsonl(folder / "referrals.jsonl")
    plan = rw.SETS[set_name]
    facts, _ = rw.load(plan["pool"])
    by_id = {fact["id"]: fact for fact in facts}

    runs: dict[str, dict[str, Any]] = {}
    thin_remaining = 0
    for referral in referrals:
        filtered: list[dict[str, str]] = []
        kept, dropped = referral_read.checked(
            truth_items(referral, by_id), referral["text"], filtered_out=filtered
        )
        for claim in kept:
            if len(claim["quote"].split()) < referral_read.THIN_QUOTE_WORDS:
                thin_remaining += 1
        runs[referral["id"]] = {
            "claims": [{**c, "read": "both"} for c in kept],
            "dropped": dropped,
            "filtered": filtered,
        }

    report = scores.score(referrals, runs)
    gate_failures = scores.gate(report)
    shuffled_report = scores.score(scores.shuffled(referrals, CONTROL_SEED), runs)
    shuffled_failures = scores.gate(shuffled_report)

    harmful = None
    agreement = None
    if WORLD.exists():
        carers = json.loads(WORLD.read_text(encoding="utf-8"))["carers"]
        agreement = scores.matching_agreement(referrals, runs, carers)
        harmful = scores.harmful_visits(referrals, runs, carers)

    # Planted-fault checks and sabotage controls (prove each check can fail).
    controls: dict[str, bool] = {}

    # 1. Negated hoist rejected (and admitted when guard disabled).
    neg_text = "Transfers stand aid one carer, no hoist needed."
    kept_neg, _ = referral_read.checked(
        [{"claim": "two carers with a hoist", "quote": "no hoist needed"}], neg_text
    )
    orig_guard = referral_read.guard_reason
    try:
        referral_read.guard_reason = lambda _c, _cl: None  # type: ignore[assignment]
        kept_sab, _ = referral_read.checked(
            [{"claim": "two carers with a hoist", "quote": "no hoist needed"}], neg_text
        )
    finally:
        referral_read.guard_reason = orig_guard
    controls["negated_hoist_blocked_and_sabotage_fails"] = len(kept_neg) == 0 and len(kept_sab) == 1

    # 2. Gender-agnostic neutral phrase rejected (and admitted when guard disabled).
    gen_text = "Female or male carers acceptable for personal care."
    gen_items = [
        {"claim": "carer gender: female", "quote": "Female or male carers acceptable"},
        {"claim": "carer gender: male", "quote": "Female or male carers acceptable"},
    ]
    kept_gen, _ = referral_read.checked(gen_items, gen_text)
    try:
        referral_read.guard_reason = lambda _c, _cl: None  # type: ignore[assignment]
        kept_gen_sab, _ = referral_read.checked(gen_items, gen_text)
    finally:
        referral_read.guard_reason = orig_guard
    controls["gender_agnostic_blocked_and_sabotage_fails"] = (
        len(kept_gen) == 0 and len(kept_gen_sab) == 2
    )

    # 3. Unverified invented quote dropped (and admitted when quote check disabled).
    kept_inv, dropped_inv = referral_read.checked(
        [{"claim": "insulin by carers", "quote": "invented insulin phrase"}], neg_text
    )
    with patch.object(referral_read, "find_quote", lambda q, _t: q):
        kept_inv_sab, _ = referral_read.checked(
            [{"claim": "insulin by carers", "quote": "invented insulin phrase"}], neg_text
        )
    controls["invented_quote_blocked_and_sabotage_fails"] = (
        len(kept_inv) == 0 and len(dropped_inv) == 1 and len(kept_inv_sab) == 1
    )

    # 4. Unconfirmed draft refused by matching.
    sample_draft = referral_read.draft(runs[referrals[0]["id"]])
    controls["unconfirmed_draft_refused"] = bool(match.refusals(sample_draft))

    return {
        "set": set_name,
        "pipeline": referral_read.PIPELINE,
        "referrals": len(referrals),
        "complete": report["complete"],
        "clean": report["clean"],
        "missed": report["missed"],
        "false": report["false"],
        "quote_drops": report["quote_drops"],
        "thin_quotes_remaining": thin_remaining,
        "gate_failures": gate_failures,
        "shuffled_control_gate_failures": len(shuffled_failures),
        "matching_agreement": agreement,
        "harmful_visits": harmful,
        "controls": controls,
        "passed": (
            not gate_failures
            and len(report["missed"]) == 0
            and len(report["false"]) == 0
            and (harmful is None or harmful["found"] == 0)
            and len(shuffled_failures) >= 20
            and all(controls.values())
        ),
    }


def main(argv: list[str] | None = None) -> int:
    set_name = (argv or sys.argv[1:])[0] if (argv or sys.argv[1:]) else "referrals-dev"
    result = run_l0(set_name)
    out = Path("data") / "reports" / f"{set_name}--l0--{referral_read.PIPELINE}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"L0 {set_name} ({result['referrals']} referrals, {result['pipeline']}):")
    print(f"  complete={result['complete']['found']}/{result['complete']['total']}")
    print(f"  clean={result['clean']['found']}/{result['clean']['total']}")
    print(f"  missed={len(result['missed'])}, false={len(result['false'])}")
    print(f"  thin_quotes_remaining={result['thin_quotes_remaining']}")
    print(f"  gate_failures={result['gate_failures']}")
    print(f"  shuffled_control_gate_failures={result['shuffled_control_gate_failures']}")
    if result["harmful_visits"] is not None:
        h = result["harmful_visits"]
        print(f"  harmful_visits={h['found']}/{h['total']}")
    print(f"  controls={result['controls']}")
    print(f"  PASSED={result['passed']}")
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
