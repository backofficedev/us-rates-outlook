**What it shows.** The root mean squared error of two forecasts of the 10-year zero-coupon yield, in basis points: the AR(1) model of the `treasury_rate_forecasts` pipeline, and no change (the yield stays where it is). At 1, 5 and 20 trading days, against a dashed line: the one-day error times the square root of the horizon, which is how the error would grow were daily changes independent. The table of forecast errors has the numbers; the figure shows that both forecasts grow a little more slowly than that line.

**Where the numbers come from.** `treasury_rate_forecasts`'s table `forecast_eval`, read from git at the commit `chartbook.lock` pins. This pipeline has no data of its own.

**In the paper.** The PNG beside the chart, placed with `\cbchart[width=0.82\linewidth]{rmse_by_horizon}`.
