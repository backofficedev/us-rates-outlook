# US Rates Outlook

A short LaTeX paper on Treasury yields that cites two other ChartBook pipelines and checks every cited number against its source.

## Quickstart

You need git and [uv](https://docs.astral.sh/uv/). Install the `chartbook` command once, for every project:

```bash
uv tool install chartbook-cli
```

Then build this one:

```bash
git clone https://github.com/backofficedev/us-rates-outlook.git
cd us-rates-outlook
chartbook run
uv run pytest
```

The first run asks once whether to trust the folder. To see what was built, open `docs/index.html` in a browser, and `paper/main.pdf` if you have LaTeX.

## What it builds

| | |
|---|---|
| Paper | `paper/main.pdf`, from [`paper/main.tex`](paper/main.tex). It needs a full LaTeX with `xelatex`; without it the build says so, skips the PDF and makes the rest |
| Note | The same results as a web page, in `docs/` |
| Claims | Ten, such as the 20-day forecast band of the 10-year yield, in [`claims/`](https://github.com/backofficedev/us-rates-outlook/tree/main/claims) |
| Tables | Forecast errors, regression estimates and the forecast band, in [`tables/`](https://github.com/backofficedev/us-rates-outlook/tree/main/tables) |
| Charts | Forecast error by horizon, the forecast band, and the AR(1) slope by horizon |
| Fact-check | Every number the paper cites, with its source: `paper/fact-check.xlsx` |

## How the numbers are checked

This repo has no data of its own and repeats no published table. Its numbers come from the committed results of two other repos:

| Number | In the paper | At the source |
|---|---|---|
| 10-year yield, December 31, 2025 | 4.26% | 4.2568 in us-treasury-curve, [`curve_at_end`](https://github.com/backofficedev/us-treasury-curve/blob/main/claims/curve_at_end.toml) |
| 10-year minus 2-year yield | 79 bps | 0.7851 percentage points, same file |
| Forecast error (RMSE), 1 day ahead | 5.47 bps | 5.47 in treasury-rate-forecasts, [`forecast_eval`](https://github.com/backofficedev/treasury-rate-forecasts/blob/main/tables/forecast_eval.toml) |
| 20-day forecast band | 3.78% to 4.74% | computed here from both |

- In the paper, `\cbcheck{4.26\%}{us_treasury_curve:claim/curve_at_end\#ten_year}` ties a number to its source. The build stops if they differ.
- [`src/test_results.py`](src/test_results.py) recomputes every claim and table from the two sources.
- `chartbook audit` shows what each claim rests on and who reviewed it.

`mode = "results"` in [`chartbook.toml`](chartbook.toml) means only the committed claims and tables of the other repos are read, from GitHub, so you do not build them. `chartbook.lock` records which commits; commit it in your own project, only this tutorial leaves it out of git.

### Try it

After the quickstart, make a number wrong. On line 91 of `paper/main.tex`, change `4.26\%` to `4.30\%`, then run:

```bash
chartbook claims check-tex
```

It fails, naming the line, `paper/main.tex:91`, and the right value: `the text says '4.30\%', the data says '4.26\%'`. Undo it with `git checkout paper/main.tex`.

## The tutorial

Four small repositories that show how ChartBook projects fit together:

- [us-macro-indicators](https://github.com/backofficedev/us-macro-indicators): charts and notebooks from FRED. It stands alone.
- [us-treasury-curve](https://github.com/backofficedev/us-treasury-curve): the Treasury yield curve and short-term funding rates.
- [treasury-rate-forecasts](https://github.com/backofficedev/treasury-rate-forecasts): forecasts of the 10-year yield, made from the snapshot of `us-treasury-curve`.
- [us-rates-outlook](https://github.com/backofficedev/us-rates-outlook) (this repo): a paper that cites the committed results of `us-treasury-curve` and `treasury-rate-forecasts`.

To go through them step by step, see the tutorial [Three Projects, One Catalog](https://backofficedev.github.io/chartbook/tutorials/explore-a-catalog.html).
