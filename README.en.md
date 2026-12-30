# Radar Dengue Brasil

[Português](README.md) · [Live dashboard](https://guilhevimu.github.io/radar-dengue-brasil/)

Dengue and chikungunya monitoring for 155 Brazilian cities, updated twice a week from InfoDengue, with forecasts recorded before the data come out. It also ships weekly cases for every state and a common yardstick for short-term forecasts. No account, no API key.

```bash
pip install git+https://github.com/guilhevimu/radar-dengue-brasil
```

```python
import dengue_br as db

cases = db.casos("SP")          # weekly probable cases, rate, expected value, endemic limit
score = db.avaliar(forecast)    # your forecast against three references, on the same rows
```

**Forecast format.** Long table with `uf` (state code), `origem` (Sunday that starts the last known week), `h` (1 to 8 weeks ahead), `quantil` (0.025, 0.1, 0.25, 0.5, 0.75, 0.9, 0.975) and `casos` (predicted cases).

**Scoreboard**, 31,512 forecasts from 2022 to 2024, Weighted Interval Score on the log scale, lower is better:

| Method | WIS | Gain over persistence |
|---|---|---|
| Radar | 0.203 | 36% |
| Seasonal persistence | 0.229 | 28% |
| Persistence | 0.317 | 0% |

**Know before you use**
- State data end on 28 December 2024 and serve the retrospective benchmark. Live data are by city, in `docs/dados/monitor/`.
- `docs/dados/monitor/versoes/` keeps the data as they looked on each run, for real-time evaluation.
- Espírito Santo is missing from 2020 on, when the state moved to its own reporting system. It is `NaN`, never zero.
- Data are final revisions. Real-time performance would be worse.
- The test set is public. Tune on data up to 2021 and report how many times you ran the test.

**Need more?** [Mosqlimate](https://mosqlimate.org) and [InfoDengue](https://info.dengue.mat.br) offer city-level data, climate covariates and a yearly forecasting challenge.

Source: OpenDengue V1.4 (Clarke et al., *Sci Data* 2024, doi:10.1038/s41597-024-03120-7). Code under MIT.
