"""Compare deterministic policy scenarios in two macroeconomic models."""

import csv
import json
import math
from pathlib import Path

from macro.loanable_funds import LoanableFundsModel
from macro.phillips import PhillipsCurve


def _loanable_funds(value):
    result = LoanableFundsModel(government_borrowing=value).equilibrium()
    return {key: result[key] for key in ("interest_rate", "investment", "savings")}


def _phillips(value):
    curve = PhillipsCurve()
    return {"inflation": curve.inflation_at(value)}


MODELS = {
    "loanable_funds": ("government_borrowing", _loanable_funds),
    "phillips": ("unemployment_rate", _phillips),
}


def sweep(config_path: Path, out: Path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    config = json.loads(config_path.read_bytes())
    if not isinstance(config, dict) or not config or not config.keys() <= MODELS.keys():
        raise ValueError("configure at least one supported model: loanable_funds or phillips")
    studies = []
    for name, spec in config.items():
        if not isinstance(spec, dict):
            raise ValueError(f"{name} configuration must be an object")
        parameter, evaluate = MODELS[name]
        baseline, levels = spec.get("baseline"), spec.get("levels")
        if not isinstance(levels, list) or not levels or not all(
            type(value) in (int, float) and math.isfinite(value) and value >= 0
            for value in [baseline, *levels]
        ):
            raise ValueError(f"{name} requires finite nonnegative baseline and levels")
        if len(set(levels)) != len(levels):
            raise ValueError(f"{name} levels must be unique")
        if name == "phillips" and max(baseline, *levels) > 100:
            raise ValueError("unemployment rate cannot exceed 100%")
        references = evaluate(baseline)
        for level in sorted(levels):
            for metric, value in evaluate(level).items():
                studies.append({
                    "model": name, "parameter": parameter, "level": level,
                    "baseline": baseline, "metric": metric, "value": value,
                    "baseline_value": references[metric], "delta": value - references[metric],
                })

    out.mkdir(parents=True, exist_ok=True)
    with (out / "scenarios.csv").open("w", encoding="utf-8", newline="") as table:
        writer = csv.DictWriter(table, fieldnames=list(studies[0]))
        writer.writeheader()
        writer.writerows(studies)
    for name in config:
        rows = [row for row in studies if row["model"] == name]
        metrics = list(dict.fromkeys(row["metric"] for row in rows))
        figure, axes = plt.subplots(len(metrics), 1, figsize=(7, 2.8 * len(metrics)), squeeze=False)
        for axis, metric in zip(axes[:, 0], metrics):
            points = [row for row in rows if row["metric"] == metric]
            axis.plot([point["level"] for point in points], [point["value"] for point in points],
                      marker="o", label="Scenario")
            axis.axhline(points[0]["baseline_value"], linestyle="--", label="Baseline")
            axis.set(xlabel=points[0]["parameter"], ylabel=metric)
            axis.legend()
        figure.tight_layout()
        figure.savefig(out / f"{name}.png", dpi=140)
        plt.close(figure)
