# NYC taxi and Uber trips: trip types, tipping and high fares

An analysis of public NYC Taxi & Limousine Commission (TLC) trip records from January 2024 to 2026, in three notebooks. What I set out to answer was **when do Uber rides cost more than usual, and why?**. Does a **usual** even exist? The trip data doesn't record surge pricing, so I built a measure of unusually high fares, a possible sign of surge, from the fares themselves, then used it to study storms, holidays and big events.

**Read the notebooks online, with charts:** https://0d1nn8502.github.io/NYC-TLC-Uber-Pricing/

## The notebooks

| Notebook | Question | Data |
|---|---|---|
| [uber_demand_shocks.ipynb](uber_demand_shocks.ipynb) (**main piece**) | When something sudden happens (a snowstorm, New Year's Eve, a concert letting out), how do Uber fares react, what goes with them rising, and how much of the fare reaches the driver? | Uber, Jan 2024 – Aug 2026, about 21 million trips, plus hourly weather |
| [hvfhv_peak_pricing.ipynb](hvfhv_peak_pricing.ipynb) | Can unusually high fares be measured from fares alone? Builds and tests the measure used in the main piece. | Uber, March 2024 |
| [taxi_trip_types_and_tipping.ipynb](taxi_trip_types_and_tipping.ipynb) | What kinds of yellow taxi trips are there, and do riders tip differently on them? | Yellow taxis, 34 months, about 6 million trips |

Read them in that order of interest. The high-fare notebook (hvfhv_peak_pricing) is Part 1 of the main piece.

## Approach

**Measuring high fares without surge data.** Each trip's **usual fare** is defined by: the median fare for a trip of that duration and distance in the quiet hours (Tue–Thu, 10:00–14:59) of the same month. A trip that costs **1.5× or more** its usual fare is called a *high-fare trip*. In a normal hour about 8–10% of trips are. A high fare is a possible sign of surge pricing, not proof: the data has no surge multiplier or ride type.

**Testing the measure.** The usual fare was tried on quiet weeks it hadn't been built from (typical ratio 0.98–1.02), with cut-offs from 1.3× to 2×, with bigger bands, and with separate usual fares for Manhattan and airport trips. The headline share of high fares moves with these choices, but the pattern and the main results don't. Most high fares (about 80%) are Manhattan pickups.

**Comparing events with ordinary weeks.** This is a simple *event study*. Each storm, holiday or event is compared with the same hours (same weekday, same time, same pickup zones) 1–5 weeks before and after, so time of day, day of the week and season are held fixed. The event itself is never part of its own normal.

**Checking the results aren't flukes.** The data is a 5% sample, so I added two checks:
- a margin of error for every event, from resampling whole nights or hours rather than single trips (trips on the same night move together, so the simple poll formula would be about 5 times too narrow), plus a range for the event-minus-normal gap that includes the normal's own uncertainty
- a *placebo test* ("fake event" test): the same calculation run on the same hours in every other week of the 32 months. An event only counts if it stands well outside what ordinary weeks show.

**Avoiding a hand-picked story.** The biggest high-fare spikes were first found from the trip data alone, with no list of events, ranked by how far above normal they went, and only labelled afterwards with possible explanations. Events that showed nothing are kept in the results.

**Matching weather to trips carefully.** Open-Meteo's hourly rain and snow are totals for the hour *before* each time stamp, so they're moved back an hour. Weather is downloaded in UTC and converted to New York time, and rain is kept separate from snow. Trips are assigned to the month they were requested in, not the pickup-month file they sit in.

## Main findings

**Uber fares (main piece)**
1. **The biggest spikes come with bad weather and a few big nights.** Of the 30 largest spikes, 16 came with weather (snowstorms, deep freezes, heavy rain) and 8 with calendar nights (New Year's Eve, the Super Bowl, Halloween, SantaCon). The most extreme hour was the morning after the January 2026 snowstorm: 87% of trips had a high fare, against 11% normally.
2. **Bad weather goes with more high fares, most of all when the city is already busy.** In busy hours, snow adds about 9 percentage points of high-fare trips, deep cold about 6 and rain about 5. In quiet hours the effect is about half as big, and heat barely matters.
3. **Venue exits and the biggest nights spike sharply, but not every famous event does.** At venue exits (Governors Ball, US Open, World Series, Marathon, Times Square at midnight), 39–74% of pickups had a high fare. Christmas Eve had *fewer* high fares than a normal evening, and the July 4th fireworks were no clearer than ordinary July evenings.
4. **High fares go with longer waits, not with more trips.** Hours with many more recorded trips but normal waits saw almost no rise. Hours where riders waited a minute or more longer saw a clear rise, and every one of the 356 spike hours had a longer wait than normal. At events, high fares rise in the same hour the waits start and fall back as soon as the rush is over. This is a link, not proof of cause: both could come from fewer free drivers, which the data doesn't record.
5. **How much of the fare reaches the driver depends on the event.** "Uber's observed share" here is fare minus driver pay, as a share of the fare: not Uber's profit or exact commission. At venue exits it grew (about 30–38%, against 16–28% normally). On New Year's Eve and most Super Bowls, drivers got the larger share of the rise. In bad weather the split hardly changed. Across all high-fare trips, though, the observed share is much bigger: in every year since 2024 it was about 42% on fares priced 1.5× or more, against about 22% at the usual price, and about 43% against 25% when comparing only trips of the same distance and duration.

**Taxi trip types and tipping**
- Yellow taxi trips fall into six useful types: four kinds of short trip by time of day and two kinds of long airport-style trip. Long trips are about 1 in 5 trips but 40% of what passengers paid. Five or seven groups fit about as well, so six is a choice, and trips drift slowly away from the groups as long trips get shorter.
- How much people tip barely depends on the trip. For more than half of card tippers the tip is exactly 20% of the bill, the first suggested amount on the screen (the data can't show whether they tapped it or typed it). Among riders who tipped, the average is 18–19% for every trip type. Cash tips aren't recorded.
- The no-tip rate rose from 5.6% to 8.8% of card trips (2024 to 2026), but mostly because of one growing kind of trip (rate code 99, "unknown") that never records a tip. Without it, the rise is from 4.2% to 4.9%.

## Limits

- The fare ratios are only my estimate, the data does not have anything about Uber's actual surge multipliers. A high fare is a possible sign of surge, not proof.
- The data only has trips that happened. It can't show riders who couldn't get a car, cancelled, or gave up because of the price, or how many drivers were available, so trip counts aren't demand.
- Fare minus driver pay isn't Uber's profit or commission. Driver pay may include bonuses, and Uber's costs aren't in the data.
- The data doesn't say which ride type (UberX, XL, Black) a trip was.
- The results are patterns in historical data, not a controlled experiment.
- For single-night events the error ranges resample hours, which are still somewhat linked, so those ranges are a little narrow; the fake-event test is the main evidence there. With 37 events tested, one or two borderline results could be luck.
- Event dates and times were written into the code by hand and checked against news reports and official schedules (linked in the notebook).

## Next: forecasting price spikes

The next step is a predictive model to answer: **can tomorrow's high-fare hours be forecast today?** Rider waits go closely with high fares, but waits are only known on the night. Weather forecasts and the calendar are known a day ahead.

The plan:
- **Target:** whether an hour will be a spike hour (15+ points more high-fare trips than normal), city-wide and later per area.
- **Inputs available a day ahead:** the weather *forecast* for that hour (from the [Open-Meteo historical forecast API](https://open-meteo.com/en/docs/historical-forecast-api), so the model only sees what was known at the time), recent trip activity, hour, weekday, month, holidays and scheduled events. Not the actual weather, the actual waits or the trip durations, which are only known afterwards.
- **Models, simplest first:** a "same hour last week" baseline and a hand-written weather rule, then logistic regression, then a gradient-boosted tree model.
- **Testing:** train on 2024–2025 and test on 2026, so the model is always judged on a future it hasn't seen. The "normal" levels and usual fares will be built from past data only. Spikes are rare, so I'll judge it on how many real spikes it catches and how many of its warnings are right (recall, precision and PR-AUC), not on overall accuracy. A final stretch of months stays untouched until the very end.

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

To update the online versions, export the notebooks to `docs/` and push:

```bash
jupyter nbconvert --to html --output-dir docs uber_demand_shocks.ipynb hvfhv_peak_pricing.ipynb taxi_trip_types_and_tipping.ipynb
sed -i '' -E 's/(hvfhv_peak_pricing|taxi_trip_types_and_tipping|uber_demand_shocks)\.ipynb/\1.html/g' docs/*.html
```

`exploration_helper.py` holds the shared code for loading trips, a data quality report, taxi zones, cleaning rules and a few exploration charts. `load_trips` stops with an error if a requested month has no file, and `data_quality_report` lists every expected month with its trip count, duplicates, out-of-order timestamps, missing values and how many trips cleaning removes.
