"""Aggregate real paired experiment records. Never generates success data or calls models."""

import argparse
import json
import math
from pathlib import Path
import random
from statistics import mean

CONDITIONS = ("single_agent", "manual_transcript", "raw_context", "torus")
METRICS = ("cost_usd", "reviewer_minutes", "recovery_seconds", "context_requests", "fact_retention")


def percentile(values, probability):
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, max(0, round((len(ordered) - 1) * probability)))]


def analyze(records, seed=7):
    if not isinstance(records, list) or not records:
        raise ValueError("Supply a nonempty JSON list of reviewed real experiment records")
    normalized, seen = [], set()
    for row in records:
        if row.get("condition") not in CONDITIONS or not row.get("sample_id") or row.get("synthetic") is not False:
            raise ValueError("Each record needs sample_id, a known condition, and synthetic=false")
        identity = (row["sample_id"], row["condition"])
        if identity in seen:
            raise ValueError("Duplicate sample/condition pair")
        seen.add(identity)
        if type(row.get("verified_completion")) is not bool:
            raise ValueError("verified_completion must be an explicit reviewer boolean")
        for field in (*METRICS[:-1], "facts_retained", "facts_total", "budget_usd"):
            value = row.get(field)
            if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value) or value < 0:
                raise ValueError(f"{field} must be a finite nonnegative measurement")
        if row["facts_total"] <= 0 or row["facts_retained"] > row["facts_total"]:
            raise ValueError("Fact counts must satisfy 0 <= retained <= total and total > 0")
        if not row.get("task_version") or not row.get("provider_model") or not row.get("reviewer_note"):
            raise ValueError("Include task_version, provider_model and reviewer_note for provenance")
        normalized.append({**row, "fact_retention": row["facts_retained"] / row["facts_total"]})
    summaries = {}
    for condition in CONDITIONS:
        group = [r for r in normalized if r["condition"] == condition]
        summaries[condition] = {"status": "observed" if group else "not_run", "sample_count": len(group)}
        if group:
            summaries[condition].update(completion_rate=mean(r["verified_completion"] for r in group),
                budget_overruns=sum(r["cost_usd"] > r["budget_usd"] for r in group),
                means={field: mean(r[field] for r in group) for field in METRICS})
    generator, comparisons = random.Random(seed), {}
    torus = {r["sample_id"]: r for r in normalized if r["condition"] == "torus"}
    for baseline in CONDITIONS[:-1]:
        paired = [(torus[r["sample_id"]], r) for r in normalized if r["condition"] == baseline and r["sample_id"] in torus]
        for left, right in paired:
            if left["task_version"] != right["task_version"] or left["budget_usd"] != right["budget_usd"]:
                raise ValueError("Paired tasks must use identical task_version and budget_usd")
        deltas = {}
        for field in METRICS:
            values = [left[field] - right[field] for left, right in paired]
            if not values:
                continue
            # A single observation cannot establish empirical uncertainty.
            interval = None
            if len(values) >= 2:
                samples = [mean(generator.choices(values, k=len(values))) for _ in range(2000)]
                interval = [percentile(samples, .025), percentile(samples, .975)]
            deltas[field] = {"mean_torus_minus_baseline": mean(values), "paired_bootstrap_95_percent": interval}
        comparisons[baseline] = {"paired_sample_count": len(paired), "deltas": deltas}
    return {"kind": "reviewed_real_paired_experiment_summary", "record_count": len(normalized), "conditions": summaries,
            "paired_comparisons": comparisons, "seed": seed,
            "limitations": ["Inputs are reviewer-provided measurements, not independently verified by this script.",
                "Small samples and nonrandomized trials do not establish general superiority.",
                "Failures are retained. Missing conditions are not_run. Negative deltas indicate lower cost/time/request count; positive retention deltas indicate more retained facts."]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("records", type=Path)
    parser.add_argument("--output", type=Path, default=Path(".data/benchmark-summary.json"))
    args = parser.parse_args()
    report = analyze(json.loads(args.records.read_text(encoding="utf-8")))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Summarized {report['record_count']} observed records: {args.output}")


if __name__ == "__main__":
    main()
