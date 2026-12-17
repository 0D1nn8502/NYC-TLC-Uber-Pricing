# NYC taxi and Uber trips: trip types, tipping and peak pricing

An analysis of public NYC Taxi & Limousine Commission (TLC) trip records from January 2024 to 2026, in three notebooks. What I set out to answer was **when do Uber rides cost more than usual, and why?**. Does a **usual** even exist? The trip data doesn't record surge pricing, so I built a way to measure it from the fares, then used it to study storms, holidays and big events.

## The notebooks

| Notebook | Question | Data |
|---|---|---|
| [uber_demand_shocks.ipynb](uber_demand_shocks.ipynb) (**main piece**) | When demand suddenly jumps (a snowstorm, New Year's Eve, a concert letting out), how do Uber prices react, what makes them rise, and who keeps the extra money? | Uber, Jan 2024 – Aug 2026, about 22 million trips, plus hourly weather |
| [hvfhv_peak_pricing.ipynb](hvfhv_peak_pricing.ipynb) | Can peak pricing be measured from fares alone? Builds and tests the measure used in the main piece. | Uber, March 2024 |
| [taxi_trip_types_and_tipping.ipynb](taxi_trip_types_and_tipping.ipynb) | What kinds of yellow taxi trips are there, and do riders tip differently on them? | Yellow taxis, 34 months, about 6 million trips |

Read them in that order of interest. The peak-pricing notebook is Part 1 of the main piece.

## Approach

**Measuring peak pricing without surge data.** Each trip's **usual fare** is defined by: the median fare for a trip of that duration and distance in the quiet hours (Tue–Thu, 10:00–14:59) of the same month. A trip that costs **1.5× or more** its usual fare is called *peak-priced*. In a normal hour about 8–10% of trips are.

**Comparing events with ordinary weeks.** This is a simple *event study*. Each storm, holiday or event is compared with the same hours (same weekday, same time, same pickup zones) in the weeks around it, so time of day, day of the week and season are held fixed.

**Checking the results aren't flukes.** The data is a 5% sample, so I added two checks:
- a margin of error for every event, worked out the way polls report theirs
- a *placebo test* ("fake event" test): the same calculation run on the same hours in every other week of the 32 months. An event only counts if it stands well outside what ordinary weeks show.

**Avoiding a hand-picked story.** The biggest price spikes were first found from the trip data alone, with no list of events, and only labelled afterwards. Events that showed nothing are kept in the results.

## Main findings

**Uber prices (main piece)**
1. **The biggest spikes come from bad weather and a few big nights.** Of the 30 largest spikes, 15 were weather (snowstorms, deep freezes, rain at rush hour) and 8 were calendar nights (New Year's Eve, the Super Bowl, Halloween, SantaCon). The worst hour was the morning after the January 2026 snowstorm: 84% of trips peak-priced, against 12% on a normal Monday morning.
2. **Weather raises prices most when the city is already busy.** In busy hours, snow adds about 10 percentage points of peak-priced trips, deep cold about 5 and rain about 4. Quiet-hour rain changes little, and heat doesn't raise prices at all.
3. **Venue exits and the biggest nights spike sharply, but not every famous event does.** At venue exits (Governors Ball, US Open, World Series, Marathon, Times Square at midnight), 39–75% of pickups were peak-priced. Christmas Eve had *fewer* high prices than a normal evening, and the July 4th fireworks were no clearer than ordinary July evenings.
4. **Prices follow waiting time, not high demand.** Hours with many more trips but normal waits saw almost no price rise. Hours where riders waited a minute or more longer saw a clear rise, and 98% of spike hours had longer waits. At events, prices rise in the same hour the waits start and fall back as soon as the rush is over.
5. **Who keeps the extra money depends on the event.** At venue exits Uber kept a bigger cut of the fare (about 30–38%, against 16–28% normally). On New Year's Eve and the Super Bowl, drivers got the larger share of the rise. In bad weather the split hardly changed. Across all high-priced trips, though, Uber keeps the extra: in every year since 2024 it kept about 42% of fares priced 1.5× or more, against about 22% at the usual price. The typical fare roughly doubles while the typical driver pay rises by about 60%.

**Taxi trip types and tipping**
- Yellow taxi trips fall into six recognisable types: four kinds of short trip by time of day and two kinds of long airport-style trip. Long trips are about 1 in 5 trips but 40% of the money.
- How much people tip barely depends on the trip. More than half of card tippers press the 20% button, and the average tip is 18–19% for every trip type. The payment screen matters more than the journey.

## Limits

- The fare ratios are only my estimate, the data does not have anything about Uber's actual surge multipliers.
- The data doesn't say which ride type (UberX, XL, Black) a trip was.
- The results are patterns in historical data, not a controlled experiment.
- Event dates and times were written into the code by hand and checked against news reports and official schedules (linked in the notebook).

## Next: forecasting price spikes

The next step is a predictive model to answer: **can tomorrow's peak-pricing hours be forecast today?** Rider waits drive prices, but waits are only known on the night. Weather forecasts and the calendar are known a day ahead.

The plan:
- **Target:** whether an hour will be a spike hour (15+ points more peak-priced trips than normal), city-wide and later per area.
- **Inputs available a day ahead:** the weather *forecast* for that hour (from the [Open-Meteo historical forecast API](https://open-meteo.com/en/docs/historical-forecast-api), so the model only sees what was known at the time), hour, weekday, month, holidays and scheduled events.
- **Models, simplest first:** a "same hour last week" baseline and a hand-written weather rule, then logistic regression, then a gradient-boosted tree model.
- **Testing:** train on 2024–2025 and test on 2026, so the model is always judged on a future it hasn't seen. The "normal" levels and usual fares will be built from past data only. Spikes are rare, so I'll judge it on how many real spikes it catches and how many of its warnings are right, not on overall accuracy.

## Data

| Data | Source | In this repo? |
|---|---|---|
| Trip records | [NYC TLC trip record data](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page), one Parquet file per month | No (too large). `exploration_helper.build_sample` downloads them and keeps a fixed 5% sample in `data/sample/` |
| Hourly weather, Central Park | [Open-Meteo historical weather API](https://open-meteo.com/en/docs/historical-weather-api) | Yes, `data/weather_*.csv` |
| Taxi zone shapes | NYC TLC taxi zones | Yes, `data/nyc_taxi_zones.geojson` |

The yellow taxi data dictionary is on the [TLC website](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page).

## Running it

```bash
pip install -r requirements.txt
```

Then build the 5% samples, one month at a time if the TLC site starts refusing downloads:

```python
import exploration_helper as eh
eh.build_sample("HIGH_VOLUME_FOR_HIRE", [2024, 2025, 2026], range(1, 13))
eh.build_sample("YELLOW", [2024, 2025, 2026], range(1, 13))
```

`exploration_helper.py` holds the shared code for loading trips, taxi zones, cleaning rules and a few exploration charts.
