# US Rates Outlook

A short note on Treasury yields, written in LaTeX, in which every number is tied to the pipeline that made it. ChartBook checks each one when the paper is built—if upstream data moves, the build stops at the line whose number no longer matches.

## About this project

This pipeline has no data of its own. It cites the committed results of two upstream pipelines:

- [`us_treasury_curve`](https://github.com/backofficedev/us-treasury-curve): where the curve stood at the end of the sample (`claim/curve_at_end`).
- [`treasury_rate_forecasts`](https://github.com/backofficedev/treasury-rate-forecasts): an AR(1) forecast of the 10-year yield and its errors (`table/forecast_eval`).

On [December 31, 2025](cb:us_treasury_curve:claim/curve_at_end#as_of) the 10-year yield was [4.26%](cb:us_treasury_curve:claim/curve_at_end#ten_year), [79 bps](cb:us_treasury_curve:claim/curve_at_end#slope_10y_2y) above the 2-year. At one day the forecast misses by [5.47 bps](cb:treasury_rate_forecasts:table/forecast_eval#h1/rmse), as much as assuming no change. Each of those numbers is a link that ChartBook verifies on every build.

![Table 1: forecast errors by horizon](cb:table/rmse_by_horizon)

![Figure 1: forecast errors by horizon](cb:chart/rmse_by_horizon)

![How far the 10-year yield may move in a month](cb:claim/forecast_band)

The paper is [`paper/main.tex`](paper/main.tex).

## Quick Start

On the first run, `chartbook run` prompts once to trust the folder, pins the two upstream repositories at their committed results, builds the paper's tables and charts, verifies every `\cbcheck` citation, and compiles `paper/main.pdf` (if `xelatex` or `pdflatex` is on `PATH`; otherwise PDF compilation is skipped):

```bash
uv run chartbook run
uv run chartbook snapshot
```

If `chartbook` is already installed in your shell, you can omit `uv run`.

## Why `mode = "results"`

A coauthor editing prose does not need the Fed's data or upstream builds to compile the PDF. In `chartbook.toml`:

```toml
[dependencies]
"backofficedev/us_treasury_curve" = { git = "https://github.com/backofficedev/us-treasury-curve", mode = "results" }
"backofficedev/treasury_rate_forecasts" = { git = "https://github.com/backofficedev/treasury-rate-forecasts", mode = "results" }
```

`mode = "results"` reads only committed claims and tables from git at the commit `chartbook.lock` pins—no upstream build or store snapshot is required.

## What to try

```bash
uv run chartbook run --check                 # every link, embed, \cbcheck, and review rule
uv run chartbook claims check-tex            # verify the paper's numbers alone
uv run chartbook audit                       # each claim and table, its reviews, and upstream cone
uv run chartbook audit --impact treasury_rate_forecasts:table/forecast_eval
uv run chartbook tables show table/rmse_by_horizon
uv run chartbook claims get claim/forecast_band#half_width --as pp
```

Try changing `4.26\%` to `4.30\%` in `paper/main.tex` (`\cbcheck{4.26\%}{us_treasury_curve:claim/curve_at_end\#ten_year}`) and run `chartbook claims check-tex`: ChartBook names the exact line and expected value.

## Reviews and updating pins

`[[policy.reviews]]` in `chartbook.toml` requires a current human `definition` review for every claim cited by the paper (recorded in `reviews/` with `chartbook review add`).

When upstream repositories commit updated results, nothing here moves until you run:

```bash
uv run chartbook lock inputs --update
uv run chartbook run
```

If a build rewrites `claims/*.toml` or `tables/*.csv`, review the `git diff` and commit the updated results before running `chartbook snapshot`.

## A note on `chartbook.lock`

In your own project, **commit `chartbook.lock`**. This tutorial repo git-ignores it so each clone can pin freshly built upstream commits cleanly.
