"""Build the us-rates-outlook pipeline. This file uses the `doit` Python package.

Six steps: pin what the paper cites, make its results, write the values
for LaTeX, check every number the paper cites, compile the PDF if TeX is
installed, and build the site.

ChartBook needs no TeX. `chartbook export tex` writes a plain text file
of macros; only compiling the PDF needs xelatex, and that step is skipped,
with a line saying so, where it is not installed.
"""

import os
import re
import shutil
import subprocess
from pathlib import Path

from doit.tools import config_changed

from chartbook import assets

DOIT_CONFIG = {
    "backend": "sqlite3",
    "dep_file": "./.doit-db.sqlite",
    "verbosity": 2,
}

LOCK_FILE = "./chartbook.lock"
PAPER = Path("./paper/main.tex")
EXPORT = "./paper/chartbook-values.tex"
APPENDIX = "./paper/fact-check.tex"
APPENDIX_XLSX = "./paper/fact-check.xlsx"
APPENDIX_MD = "./notes/fact-check.md"
PROOFREAD_PDF = Path("./paper/main-proofread.pdf")
#: The address of your catalog, for links in the proofreading PDF and the fact-check workbook. Not set: no links.
CATALOG_URL = os.environ.get("CHARTBOOK_CATALOG_URL", "").strip()
LINKS = f" --catalog-url {CATALOG_URL}" if CATALOG_URL else ""
#: In the proofreading PDF each linked number is underlined, so that a reader sees what to click
UNDERLINE = " --underline-links" if CATALOG_URL else ""
CLAIMS = [
    "band_asymmetry_check",
    "curve_slope",
    "error_growth",
    "forecast_band",
    "headline_risk_summary",
    "long_horizon_accuracy",
    "mae_to_rmse_ratio",
    "medium_horizon_accuracy",
    "short_horizon_parity",
    "sub_random_walk_scaling",
]
#: What the build writes that is committed in git: the numbers of the paper's claims and tables
RESULTS = [
    *(f"./claims/{name}.toml" for name in CLAIMS),
    "./tables/rmse_by_horizon.csv",
    "./tables/ar1_estimates.csv",
    "./tables/forecast_band_summary.csv",
]
#: Reviews, recorded with `chartbook review add`: the site shows them
REVIEWS = sorted(Path("./reviews").glob("*.toml"))
#: The write-ups the site shows
DOCS = [Path("./notes/yield_outlook.md"), *sorted(path for path in Path("./docs_src").rglob("*") if path.is_file())]
#: What it writes that is not
EXHIBITS = [
    assets.path("table/rmse_by_horizon"),
    assets.path("table/ar1_estimates"),
    assets.path("table/forecast_band_summary"),
    assets.path("chart/rmse_by_horizon"),
    assets.path("chart/rmse_by_horizon").with_suffix(".png"),
    assets.path("chart/forecast_band_visual"),
    assets.path("chart/forecast_band_visual").with_suffix(".png"),
    assets.path("chart/ar1_mean_reversion"),
    assets.path("chart/ar1_mean_reversion").with_suffix(".png"),
]


def pins_hold(task, values):
    """An uptodate check: whether `chartbook lock inputs --check` passes, so that `chartbook lock inputs` would change nothing."""
    chartbook = shutil.which("chartbook")
    return bool(chartbook) and subprocess.run([chartbook, "lock", "inputs", "--check"], capture_output=True).returncode == 0


def task_pin():
    """Pin the commits of us_treasury_curve and treasury_rate_forecasts whose results the paper cites"""
    return {
        # `mode = "results"`: the pin is a commit, and reads committed files
        # there. `chartbook lock inputs` never moves a pin; `chartbook lock inputs --update` does.
        # Up to date while the lockfile pins every dependency, from where
        # [dependencies] says: `chartbook run` pins before it runs doit the first time
        "actions": ["chartbook lock inputs"],
        "targets": [LOCK_FILE],
        "uptodate": [pins_hold],
    }


def task_results():
    """Make the paper's claims, tables and figures from the pinned results"""
    return {
        "actions": ["python ./src/build_results.py"],
        "file_dep": ["./src/build_results.py", "./src/chart_style.py", LOCK_FILE],
        "targets": [*RESULTS, *EXHIBITS],
    }


def task_export_tex():
    """Write the values and exhibits the paper inputs"""
    return {
        # It reads the paper too: a value of another pipeline is exported
        # where the paper cites it, with \\cbval or \\cbcheck
        "actions": [f"chartbook export tex {EXPORT}{LINKS}{UNDERLINE}"],
        "file_dep": ["./chartbook.toml", LOCK_FILE, PAPER, *RESULTS, *EXHIBITS],
        "targets": [EXPORT],
        "uptodate": [config_changed({"catalog_url": CATALOG_URL, "underline": UNDERLINE})],
    }


def task_fact_check():
    """Check every number the paper cites, and write the fact-checker summaries"""
    return {
        # Fails the build on a number that no longer matches its source. After
        # the export, so that tables input through it are read too.
        "actions": [
            f"chartbook claims check-tex --appendix {APPENDIX} --appendix {APPENDIX_XLSX} --appendix {APPENDIX_MD}{LINKS}"
        ],
        "file_dep": ["./chartbook.toml", LOCK_FILE, PAPER, EXPORT, *RESULTS, *EXHIBITS],
        "targets": [APPENDIX, APPENDIX_XLSX, APPENDIX_MD],
        "uptodate": [config_changed({"catalog_url": CATALOG_URL})],
    }


def tex():
    """The xelatex this machine has, or None. The paper's fonts need it: pdflatex cannot compile the paper."""
    return shutil.which("xelatex")


#: What xelatex prints when the paper is fine but a LaTeX package or font is not installed
NOT_INSTALLED = re.compile(r"File `[^']+\.(?:sty|cls|def|tex)' not found|[Tt]he font \"[^\"]+\" cannot be found")


def compile_pdf():
    """Compile main.pdf, and main-proofread.pdf if there is a catalog to link to, if xelatex is installed."""
    if not tex():
        print("paper/main.pdf: SKIPPED, no xelatex on PATH. Everything else is built.")
        return True
    builds = [
        # Print version: \cbPrintMode sets \cbLinksfalse (body ink, no hyperlinks)
        ("main", r"\def\cbPrintMode{}\input{" + PAPER.name + "}"),
    ]
    if CATALOG_URL:
        # Proofreading version: hyperlinked numbers in OutlookOrange
        builds.append(("main-proofread", PAPER.name))
    for jobname, source in builds:
        command = ["xelatex", "-interaction=nonstopmode", "-halt-on-error", f"-jobname={jobname}", source]
        for _ in range(2):  # the second run fills in the contents and the exhibit numbers
            done = subprocess.run(
                command,
                cwd=PAPER.parent,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                env={**os.environ, "max_print_line": "1000"},  # one message, one line
            )
            if done.returncode != 0:
                missing = NOT_INSTALLED.search(done.stdout)
                if missing:
                    print(f"paper/{jobname}.pdf: SKIPPED, your LaTeX lacks something the paper needs: {missing.group()}.")
                    print("A full TeX Live or MacTeX has it. Everything else is built.")
                    return True
                print("\n".join(done.stdout.splitlines()[-30:]))
                print(f"paper/{jobname}.pdf: xelatex failed. The whole log is paper/{jobname}.log.")
                return False
        print(f"Wrote paper/{jobname}.pdf")
    if not CATALOG_URL:
        print("Optional: set CHARTBOOK_CATALOG_URL to your catalog's https address to also make paper/main-proofread.pdf, with a link on each number.")
    return True


def task_paper_pdf():
    """Compile the PDF, and the proofreading PDF if CHARTBOOK_CATALOG_URL is set, if TeX is installed"""
    return {
        "actions": [compile_pdf],
        "file_dep": [PAPER, "./paper/chartbook_outlook.sty", EXPORT, *EXHIBITS],
        # With no TeX there is no PDF to make, and nothing is out of date: the
        # step is not run again until TeX is installed, which changes this
        "targets": [PAPER.with_suffix(".pdf"), *([PROOFREAD_PDF] if CATALOG_URL else [])] if tex() else [],
        "uptodate": [config_changed({"tex": tex(), "catalog_url": CATALOG_URL})],
    }


def task_compile_sphinx_docs():
    """Compile the documentation site"""
    return {
        "actions": ["chartbook docs build -f"],
        "targets": ["./docs/index.html"],
        "file_dep": ["./README.md", "./chartbook.toml", LOCK_FILE, PAPER, APPENDIX_MD, *RESULTS, *EXHIBITS, *REVIEWS, *DOCS],
        "clean": True,
    }
