"""Check this repo's numbers against the two pipelines it cites.

`chartbook run` pins one commit of each pipeline in chartbook.lock. These
tests read the results of those commits, recompute this repo's numbers from
them without using build_results.py, and compare. They need no network, and
they write nothing in the project.
"""

import csv
import json
import math
import subprocess
from pathlib import Path

import pytest

from chartbook import claims, tables

ROOT = Path(__file__).resolve().parents[1]
PAPER = ROOT / "paper" / "main.tex"
CURVE = "us_treasury_curve:claim/curve_at_end"
EVAL = "treasury_rate_forecasts:table/forecast_eval"
HORIZONS = (1, 5, 20)


@pytest.fixture(scope="session", autouse=True)
def built():
    needed = ["chartbook.lock", "paper/chartbook-values.tex", "_output/rmse_by_horizon.tex"]
    missing = [name for name in needed if not (ROOT / name).is_file()]
    if missing:
        # One message, not one for each test
        pytest.exit(f"Not built yet ({', '.join(missing)} missing). Run `chartbook run` first.", returncode=1)


def curve(part, unit=None):
    value = claims.get(f"{CURVE}#{part}", as_unit=unit, project_dir=ROOT)
    return value if unit else value.value


def forecast(part, unit=None):
    value = tables.get(f"{EVAL}#{part}", as_unit=unit, project_dir=ROOT)
    return value if unit else value.value


def near(value, expected, decimals):
    """Whether *value* is *expected*, rounded to *decimals* places.

    The inputs are the same committed numbers, so rounding is the only
    difference allowed: half of the last digit, and a quarter more of that
    half because some numbers are rounded twice.
    """
    return abs(value - expected) <= 1.25 * 0.5 * 10**-decimals


# --- The three tables ---------------------------------------------------------


@pytest.mark.parametrize("h", HORIZONS)
@pytest.mark.parametrize("model, suffix", [("ar1", ""), ("no_change", "_rw")])
@pytest.mark.parametrize("column", ["rmse", "mae"])
def test_table_1_copies_the_forecast_errors(h, model, suffix, column):
    ours = tables.get(f"table/rmse_by_horizon#{model}/{h}/{column}", as_unit="bps", project_dir=ROOT)
    assert ours == forecast(f"h{h}/{column}{suffix}", "bps")  # a copy: no tolerance


@pytest.mark.parametrize("h", HORIZONS)
def test_table_2_copies_the_regression_estimates(h):
    for column, part in {
        "intercept": "intercept",
        "intercept_se": "intercept/se",
        "slope": "slope",
        "slope_se": "slope/se",
        "r2": "r2",
    }.items():
        ours = tables.get(f"table/ar1_estimates#{h}/{column}", project_dir=ROOT).value
        assert ours == forecast(f"h{h}/{part}"), column  # a copy: no tolerance


def band():
    """The 20-day forecast and two RMSEs either side, in percent."""
    point = forecast("h20/intercept", "pct") + forecast("h20/slope") * curve("ten_year", "pct")
    half = 2 * forecast("h20/rmse", "bps") / 100
    return point, half


def test_table_3_recomputes():
    with open(ROOT / "tables" / "forecast_band_summary.csv", encoding="utf-8", newline="") as f:
        ours = {row["metric"]: (float(row["value"]), row["unit"]) for row in csv.DictReader(f)}
    point, half = band()
    ten, two = curve("ten_year", "pct"), curve("two_year", "pct")
    expected = {
        "ten_year_yield": (ten, 4, "pct"),
        "two_year_yield": (two, 4, "pct"),
        "slope_10y_2y": ((ten - two) * 100, 1, "bps"),
        "forecast_20d": (point, 4, "pct"),
        "half_width_2rmse": (half * 100, 1, "bps"),
        "band_low": (point - half, 4, "pct"),
        "band_high": (point + half, 4, "pct"),
    }
    assert ours.keys() == expected.keys()
    for metric, (value, decimals, unit) in expected.items():
        assert ours[metric][1] == unit, metric
        assert near(ours[metric][0], value, decimals), f"{metric}: {ours[metric][0]}, expected {value}"


# --- The ten claims -----------------------------------------------------------


def expected_claims():
    """Every number of every claim: {claim: {part: (value, decimals, unit)}}."""
    ten, two = curve("ten_year", "pct"), curve("two_year", "pct")
    point, half = band()
    low, high = point - half, point + half
    rmse = {h: forecast(f"h{h}/rmse", "bps") for h in HORIZONS}
    no_change = {h: forecast(f"h{h}/rmse_rw", "bps") for h in HORIZONS}
    mae = {h: forecast(f"h{h}/mae", "bps") for h in HORIZONS}
    # The claims give the percent and the gap between the two growth numbers as written, at 2 decimals
    growth, independent = round(rmse[20] / rmse[1], 2), round(math.sqrt(20), 2)
    slower = (independent - growth) / independent * 100
    return {
        "curve_slope": {
            "ten_year": (ten, 2, "pct"),
            "two_year": (two, 2, "pct"),
            "slope_10y_2y": (ten - two, 4, "pct"),
        },
        "error_growth": {
            "rmse_1d": (rmse[1], 2, "bps"),
            "rmse_20d": (rmse[20], 2, "bps"),
            "growth": (rmse[20] / rmse[1], 2, None),
            "independent_growth": (math.sqrt(20), 2, None),
        },
        "forecast_band": {
            "ten_year": (ten, 4, "pct"),
            "forecast": (point, 4, "pct"),
            "low": (low, 4, "pct"),
            "high": (high, 4, "pct"),
            "half_width": (half * 100, 2, "bps"),
        },
        "short_horizon_parity": {
            "rmse_ar1": (rmse[1], 2, "bps"),
            "rmse_rw": (no_change[1], 2, "bps"),
            "diff_bps": (rmse[1] - no_change[1], 2, "bps"),
        },
        "medium_horizon_accuracy": {
            "rmse_5d": (rmse[5], 2, "bps"),
            "rmse_rw_5d": (no_change[5], 2, "bps"),
            "mae_5d": (mae[5], 2, "bps"),
            "diff_bps": (rmse[5] - no_change[5], 2, "bps"),
        },
        "long_horizon_accuracy": {
            "rmse_20d": (rmse[20], 2, "bps"),
            "rmse_rw_20d": (no_change[20], 2, "bps"),
            "mae_20d": (mae[20], 2, "bps"),
            "diff_bps": (rmse[20] - no_change[20], 2, "bps"),
        },
        "mae_to_rmse_ratio": {
            **{f"ratio_{h}d": (mae[h] / rmse[h], 3, None) for h in HORIZONS},
            "gaussian_benchmark": (math.sqrt(2 / math.pi), 3, None),  # MAE/RMSE of a normal distribution
        },
        "sub_random_walk_scaling": {
            "actual_growth": (growth, 2, None),
            "independent_growth": (independent, 2, None),
            "gap": (independent - growth, 2, None),
            "pct_below_rw": (slower, 1, "pct"),
        },
        "band_asymmetry_check": {
            "ten_year": (ten, 2, "pct"),
            "low": (low, 2, "pct"),
            "high": (high, 2, "pct"),
            "span_bps": (2 * half * 100, 1, "bps"),
            "rmse_20d": (rmse[20], 1, "bps"),
        },
        "headline_risk_summary": {
            "ten_year": (ten, 2, "pct"),
            "slope_10y_2y": (ten - two, 4, "pct"),
            "band_half_width": (half * 100, 1, "bps"),
            "pct_below_rw": (slower, 1, "pct"),
            "low": (low, 2, "pct"),
            "high": (high, 2, "pct"),
        },
    }


def test_every_claim_recomputes():
    expected = expected_claims()
    # Each claim in claims/ is checked, and each number of it
    assert {path.stem for path in (ROOT / "claims").glob("*.toml")} == expected.keys()
    wrong = []
    for name, parts in expected.items():
        assert set(claims.load(f"claim/{name}", project_dir=ROOT).keys()) - {"as_of"} == parts.keys(), name
        for part, (value, decimals, unit) in parts.items():
            ours = claims.get(f"claim/{name}#{part}", project_dir=ROOT)
            if ours.unit != unit or not near(ours.value, value, decimals):
                wrong.append(f"claim/{name}#{part} is {ours.value} {ours.unit}, expected {value:.6g} {unit}")
    assert not wrong, "\n".join(wrong)


@pytest.mark.parametrize("name", ["curve_slope", "forecast_band"])
def test_claims_are_dated_by_the_curve(name):
    assert claims.get(f"claim/{name}#as_of", project_dir=ROOT).value == curve("as_of")


# --- The paper ----------------------------------------------------------------


def check_tex(*args):
    """What `chartbook claims check-tex --json` finds, and its exit code."""
    done = subprocess.run(
        ["chartbook", "claims", "check-tex", "--json", *map(str, args)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert done.stdout.strip(), done.stderr
    return json.loads(done.stdout)["result"], done.returncode


def test_every_number_the_paper_cites_is_right():
    checked, code = check_tex()
    found = checked["citations"]
    bad = [f"{Path(c['file']).name}:{c['line']}: {c['message']}" for c in found if not c["passed"] or c["unchecked"]]
    assert not bad and checked["passed"] and code == 0, "\n".join(bad)
    # The paper's own citations, and those in the three tables it reads in
    files = {Path(c["file"]).name for c in found}
    assert files >= {"main.tex", "rmse_by_horizon.tex", "ar1_estimates.tex", "forecast_band_summary.tex"}
    in_paper = [c for c in found if Path(c["file"]).name == "main.tex" and c["macro"] == "cbcheck"]
    assert len(in_paper) == PAPER.read_text(encoding="utf-8").count(r"\cbcheck{")


def test_a_wrong_number_is_caught(tmp_path):
    """The README's example, on a copy of the paper."""
    text = PAPER.read_text(encoding="utf-8")
    right, wrong = rf"\cbcheck{{4.26\%}}{{{CURVE}\#ten_year}}", rf"\cbcheck{{4.30\%}}{{{CURVE}\#ten_year}}"
    assert right in text
    copy = tmp_path / "main.tex"
    copy.write_text(text.replace(right, wrong), encoding="utf-8")
    checked, code = check_tex("--no-follow-inputs", copy)
    bad = [c for c in checked["citations"] if not c["passed"]]
    assert code != 0 and not checked["passed"] and len(bad) == 1
    assert "expected 4.26 pct" in bad[0]["message"]


def test_what_the_paper_says_in_words():
    slope = {h: forecast(f"h{h}/slope") for h in HORIZONS}
    two_se = {h: 2 * forecast(f"h{h}/slope/se") for h in HORIZONS}
    # "At one and five days, the confidence band straddles 1.0; by twenty days, the estimate separates"
    assert all(slope[h] - two_se[h] < 1 < slope[h] + two_se[h] for h in (1, 5))
    assert slope[20] + two_se[20] < 1
    # "R^2 remains above 0.985"
    assert min(forecast(f"h{h}/r2") for h in HORIZONS) > 0.985
    # The title "The 20-day forecast band spans 95.2 basis points" cannot hold a \cbcheck
    span = claims.get("claim/band_asymmetry_check#span_bps", project_dir=ROOT).value
    assert rf"\section{{The 20-day forecast band spans {span} basis points}}" in PAPER.read_text(encoding="utf-8")
