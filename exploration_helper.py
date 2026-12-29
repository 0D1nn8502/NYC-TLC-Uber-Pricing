"""Helpers for loading, cleaning and exploring NYC TLC trip records.

Used by the notebooks in this folder as `import exploration_helper as eh`.

Sections:
    1. Downloading and loading trips
    2. Data quality report
    3. Taxi zones
    4. Cleaning rules
    5. Exploring demand
"""

import urllib.request
from functools import cache
from itertools import product
from pathlib import Path
from typing import Literal, Sequence

import geopandas as gpd
import polars as pl


HERE = Path(__file__).parent
DATA_DIR = HERE / "data" / "raw"
SAMPLE_DIR = HERE / "data" / "sample"
ZONES_PATH = HERE / "data" / "nyc_taxi_zones.geojson"

BASE_URL = "https://d37ci6vzurychx.cloudfront.net/trip-data"

TaxiType = Literal["YELLOW", "HIGH_VOLUME_FOR_HIRE"]

FILE_PREFIX = {
    "YELLOW": "yellow_tripdata",
    "HIGH_VOLUME_FOR_HIRE": "fhvhv_tripdata",
}

# Each taxi type names its pickup/dropoff columns differently.
# load_trips renames them to pickup_at / dropoff_at.
PICKUP_COL = {
    "YELLOW": "tpep_pickup_datetime",
    "HIGH_VOLUME_FOR_HIRE": "pickup_datetime",
}
DROPOFF_COL = {
    "YELLOW": "tpep_dropoff_datetime",
    "HIGH_VOLUME_FOR_HIRE": "dropoff_datetime",
}

# Columns that together identify a trip. Whether a trip goes into the sample is
# decided by a hash of these, so the sample looks random but is the same every run.
SAMPLE_KEY = {
    "YELLOW": ["tpep_pickup_datetime", "tpep_dropoff_datetime", "PULocationID", "DOLocationID", "trip_distance"],
    "HIGH_VOLUME_FOR_HIRE": ["pickup_datetime", "dropoff_datetime", "PULocationID", "DOLocationID", "trip_miles"],
}


# ---------------------------------------------------------------------------
# 1. Downloading and loading trips
# ---------------------------------------------------------------------------

def build_tlc_urls(taxi_type: TaxiType, years: Sequence[int], months: Sequence[int]):
    """(year, month, url) for every month requested."""
    prefix = FILE_PREFIX[taxi_type]
    return [(y, m, f"{BASE_URL}/{prefix}_{y}-{m:02d}.parquet") for y, m in product(years, months)]


def get_file(url: str) -> Path:
    """Download a monthly file once, then reuse the local copy.

    The download goes to a temporary name first and is renamed only when it has
    finished, so a broken download never looks like a complete file.
    """
    path = DATA_DIR / url.rsplit("/", 1)[-1]
    if not path.exists():
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        try:
            urllib.request.urlretrieve(url, tmp)
            tmp.rename(path)
        except Exception:
            tmp.unlink(missing_ok=True)
            raise
    return path


def sample_path(taxi_type: TaxiType, y: int, m: int, pct: int = 5, seed: int = 42) -> Path:
    return SAMPLE_DIR / f"{FILE_PREFIX[taxi_type]}_{pct}pct_s{seed}_{y}-{m:02d}.parquet"


def build_sample(taxi_type: TaxiType, years, months, pct: int = 5, seed: int = 42) -> None:
    """Save pct% of each month's trips to data/sample.

    Uses the local raw file if there is one, otherwise reads straight from the TLC website.
    Months that already have a sample are skipped.
    """
    SAMPLE_DIR.mkdir(parents=True, exist_ok=True)
    key = pl.struct(SAMPLE_KEY[taxi_type])

    for y, m, url in build_tlc_urls(taxi_type, years, months):
        out = sample_path(taxi_type, y, m, pct, seed)
        if out.exists():
            continue

        local = DATA_DIR / url.rsplit("/", 1)[-1]
        # Write to a temporary name first. If the download breaks halfway, the
        # unfinished file never gets the real name and the month is rebuilt next time.
        tmp = out.with_suffix(".tmp")
        try:
            (
                pl.scan_parquet(local if local.exists() else url)
                .filter(key.hash(seed=seed) % 100 < pct)
                .sink_parquet(tmp)
            )
            tmp.rename(out)
            print(f"built {out.name}")
        except Exception as e:  # month not published yet, connection dropped, etc.
            tmp.unlink(missing_ok=True)
            print(f"skipped {y}-{m:02d}: {e}")


def month_path(taxi_type: TaxiType, y: int, m: int, source="sample", pct=5, seed=42) -> Path:
    """Where one month's file is (or would be) on disk."""
    if source == "raw":
        return DATA_DIR / f"{FILE_PREFIX[taxi_type]}_{y}-{m:02d}.parquet"
    return sample_path(taxi_type, y, m, pct, seed)


def missing_months(taxi_type: TaxiType, years, months, source="sample", pct=5, seed=42) -> list[str]:
    """The requested months that have no file on disk, as 'YYYY-MM'."""
    return [f"{y}-{m:02d}" for y, m, _ in build_tlc_urls(taxi_type, years, months)
            if not month_path(taxi_type, y, m, source, pct, seed).exists()]


def _scan_month(taxi_type: TaxiType, y: int, m: int, source="sample", pct=5, seed=42) -> pl.LazyFrame:
    path = month_path(taxi_type, y, m, source, pct, seed)
    return pl.scan_parquet(path).rename({PICKUP_COL[taxi_type]: "pickup_at", DROPOFF_COL[taxi_type]: "dropoff_at"})


def load_trips(taxi_type: TaxiType, years, months, columns=None,
               source="sample", pct=5, seed=42, allow_missing=False) -> pl.LazyFrame:
    """All trips for the given months as one LazyFrame.

    source="sample" reads the 5% samples, source="raw" the full monthly files
    (downloading any that aren't on disk yet).
    If a requested month has no file, this stops with an error rather than quietly
    leaving the month out. Pass allow_missing=True to skip missing months on purpose.
    """
    if source == "raw":
        for _, _, url in build_tlc_urls(taxi_type, years, months):
            get_file(url)

    missing = missing_months(taxi_type, years, months, source, pct, seed)
    if missing and not allow_missing:
        raise FileNotFoundError(
            f"No {source} file for {taxi_type} {', '.join(missing)}. "
            f"Build it with build_sample(), or pass allow_missing=True to leave these months out."
        )

    frames = []
    for y, m, _ in build_tlc_urls(taxi_type, years, months):
        if f"{y}-{m:02d}" in missing:
            continue

        lf = (
            _scan_month(taxi_type, y, m, source, pct, seed)
            # each file has a few stray rows dated in other months
            .filter((pl.col("pickup_at").dt.year() == y) & (pl.col("pickup_at").dt.month() == m))
        )
        if columns:
            lf = lf.select("pickup_at", "dropoff_at", *columns)
        frames.append(lf)

    return pl.concat(frames, how="diagonal_relaxed").with_columns(
        taxi_type=pl.lit(taxi_type),
        year=pl.col("pickup_at").dt.year(),
        month=pl.col("pickup_at").dt.month(),
    )


# ---------------------------------------------------------------------------
# 2. Data quality report
# ---------------------------------------------------------------------------

def _quality_checks(taxi_type: TaxiType) -> dict:
    """Problems to count in each month's file, by taxi type."""
    pickup, dropoff = pl.col("pickup_at"), pl.col("dropoff_at")
    checks = {"dropoff_not_after_pickup": (dropoff <= pickup).sum()}
    if taxi_type == "HIGH_VOLUME_FOR_HIRE":
        request, on_scene = pl.col("request_datetime"), pl.col("on_scene_datetime")
        checks.update(
            request_after_pickup=(request > pickup).sum(),
            request_after_driver_arrives=(request > on_scene).sum(),
            driver_arrives_after_pickup=(on_scene > pickup).sum(),
            missing_driver_arrival=on_scene.is_null().sum(),
            missing_fare=pl.col("base_passenger_fare").is_null().sum(),
            missing_driver_pay=pl.col("driver_pay").is_null().sum(),
        )
    else:
        checks.update(
            missing_fare=pl.col("fare_amount").is_null().sum(),
            missing_total=pl.col("total_amount").is_null().sum(),
        )
    return checks


def data_quality_report(taxi_type: TaxiType, years, months, rules: dict,
                        source="sample", pct=5, seed=42) -> pl.DataFrame:
    """One row per expected month: is the file there, how many trips it has,
    what looks wrong in it, and how many trips the cleaning rules remove.

    A month with no file shows up as 'missing' rather than being left out.
    """
    rows = []
    for y, m, _ in build_tlc_urls(taxi_type, years, months):
        row = {"month": f"{y}-{m:02d}"}
        if not month_path(taxi_type, y, m, source, pct, seed).exists():
            rows.append({**row, "file": "missing"})
            continue

        lf = _scan_month(taxi_type, y, m, source, pct, seed)
        in_month = (pl.col("pickup_at").dt.year() == y) & (pl.col("pickup_at").dt.month() == m)
        keep = pl.all_horizontal([rule.fill_null(False) for rule in rules.values()])
        renamed = {PICKUP_COL[taxi_type]: "pickup_at", DROPOFF_COL[taxi_type]: "dropoff_at"}
        trip_key = [renamed.get(column, column) for column in SAMPLE_KEY[taxi_type]]
        counts = lf.select(
            rows_in_file=pl.len(),
            rows_from_other_months=(~in_month).sum(),
            duplicate_trips=pl.len() - pl.struct(trip_key).n_unique(),
            **_quality_checks(taxi_type),
            kept_after_cleaning=(in_month & keep).sum(),
        ).collect().row(0, named=True)
        removed = counts["rows_in_file"] - counts["kept_after_cleaning"]
        rows.append({**row, "file": "ok", **counts,
                     "removed_pct": round(removed / counts["rows_in_file"] * 100, 2)})

    return pl.DataFrame(rows, infer_schema_length=None)


# ---------------------------------------------------------------------------
# 3. Taxi zones
# ---------------------------------------------------------------------------

@cache  # read the file only once per session
def load_zones() -> gpd.GeoDataFrame:
    return gpd.read_file(ZONES_PATH)[["LocationID", "zone", "borough", "geometry"]]


def zone_lookup() -> pl.LazyFrame:
    """Zone id, name and borough, without the map shapes."""
    return pl.from_pandas(load_zones().drop(columns="geometry")).lazy()


def add_zones(lf: pl.LazyFrame) -> pl.LazyFrame:
    """Add pickup and dropoff zone names and boroughs."""
    z = zone_lookup()
    return (
        lf.join(z.select(PULocationID="LocationID", pu_zone="zone", pu_borough="borough"),
                on="PULocationID", how="left")
        .join(z.select(DOLocationID="LocationID", do_zone="zone", do_borough="borough"),
              on="DOLocationID", how="left")
    )


# ---------------------------------------------------------------------------
# 4. Cleaning rules
#
# Each rule set is a dict of {label: condition}. A trip is kept only if it
# passes every condition. cleaning_report : shows how many trips each rule drops.
# ---------------------------------------------------------------------------

def _speed_mph():
    hours = (pl.col("dropoff_at") - pl.col("pickup_at")).dt.total_seconds() / 3600
    return pl.col("trip_distance") / hours


# Yellow taxis
CLEANING_RULES = {
    "fare_amount > 0": pl.col("fare_amount") > 0,
    "total_amount > 3": pl.col("total_amount") > 3,
    "distance > 0": pl.col("trip_distance") > 0,
    # Real long trips (airport to New Jersey or upstate) exist, but so do odometer
    # errors like 25,000 miles in 14 minutes. Keep a long trip only if its speed is possible.
    "long trip plausible": (pl.col("trip_distance") <= 75) | (_speed_mph() <= 80),
    "valid pickup zone": pl.col("PULocationID").is_between(1, 263),
    "dropoff after pickup": pl.col("dropoff_at") > pl.col("pickup_at"),
}

# High-volume for-hire (Uber, Lyft)
HVFHV_RULES = {
    "fare > 0": pl.col("base_passenger_fare") > 0,
    "miles > 0": pl.col("trip_miles") > 0,
    "valid pickup zone": pl.col("PULocationID").is_between(1, 263),
    "dropoff after pickup": pl.col("dropoff_at") > pl.col("pickup_at"),
}

# For price comparisons, leave out Access-A-Ride and shared trips, which are priced differently,
# and trips whose times are out of order (they would give negative waits).
HVFHV_PRICING_RULES = {
    **HVFHV_RULES,
    "not Access-A-Ride trips": pl.col("access_a_ride_flag") == "N",
    "not shared": (pl.col("shared_match_flag") == "N") & (pl.col("shared_request_flag") == "N"),
    "request before pickup": pl.col("request_datetime") <= pl.col("pickup_at"),
    # the driver's arrival time is blank for some Lyft trips; only check it when it's there
    "driver arrives between request and pickup": pl.col("on_scene_datetime").is_null()
        | pl.col("on_scene_datetime").is_between(pl.col("request_datetime"), pl.col("pickup_at")),
    "driver pay recorded": pl.col("driver_pay").is_not_null(),
}

# Extra rules for grouping trips into types.
# Sub-minute trips are real charges (the minimum fare) but not real journeys.
MIN_DURATION = {"at least 1 minute": (pl.col("dropoff_at") - pl.col("pickup_at")) >= pl.duration(minutes=1)}
MIN_DISTANCE = {"at least 0.1 miles": pl.col("trip_distance") >= 0.1}
# Above 60 mph, yellow fares no longer match the distance: the odometer is wrong.
MAX_SPEED = {"at most 60 mph": _speed_mph() <= 60}
# Yellow trips over 3 hours have fares that don't fit their length (e.g. 23 h, 2 miles, $14.55):
# the dropoff time is wrong. Yellow only, as long Uber/Lyft out-of-town trips are genuine.
MAX_DURATION = {"at most 3 hours": (pl.col("dropoff_at") - pl.col("pickup_at")) <= pl.duration(hours=3)}

YELLOW_CLUSTER_RULES = {**CLEANING_RULES, **MIN_DURATION, **MAX_DURATION, **MIN_DISTANCE, **MAX_SPEED}
HVFHV_CLUSTER_RULES = {**HVFHV_RULES, **MIN_DURATION}


def clean_trips(lf: pl.LazyFrame, rules: dict = CLEANING_RULES) -> pl.LazyFrame:
    """Keep only the trips that pass every rule."""
    return lf.filter(*rules.values())


def cleaning_report(lf: pl.LazyFrame, rules: dict = CLEANING_RULES, by=None) -> pl.DataFrame:
    """How many trips each rule drops, and how many are dropped in total (optionally per group)."""
    # A rule on a missing value gives null, and filter() drops those rows,
    # so count nulls as dropped here too.
    keep = [rule.fill_null(False) for rule in rules.values()]
    counts = dict(
        total_rows=pl.len(),
        **{name: (~k).sum() for name, k in zip(rules, keep)},
        dropped_any=(~pl.all_horizontal(keep)).sum(),
    )
    if by is None:
        return lf.select(**counts).collect()
    return lf.group_by(by).agg(**counts).sort(by).collect()


# ---------------------------------------------------------------------------
# 5. Exploring demand
# ---------------------------------------------------------------------------

MONTH_LABELS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def trip_demand(lf: pl.LazyFrame, by=("year", "month")) -> pl.DataFrame:
    """Number of trips per group (per month by default)."""
    by = list(by)
    return lf.group_by(by).agg(trips=pl.len()).sort(by).collect()


def year_over_year(df: pl.DataFrame, value="trips", index="month", on="year") -> pl.DataFrame:
    """One row per month, one column per year."""
    return df.pivot(on=on, index=index, values=value).sort(index)


def demand_map(lf: pl.LazyFrame, value="trips", zone_col="PULocationID", ax=None, **plot_kw):
    """Map of trips per zone."""
    counts = (
        lf.group_by(zone_col).agg(trips=pl.len())
        .collect().to_pandas()
        .rename(columns={zone_col: "LocationID"})
    )
    zones = load_zones().merge(counts, on="LocationID", how="left")
    return zones.plot(column=value, cmap="viridis", legend=True, ax=ax,
                      missing_kwds={"color": "lightgrey"}, **plot_kw)


def monthly_top_zones(lf: pl.LazyFrame, top: int = 5) -> pl.DataFrame:
    """The busiest pickup zones in each month, with their share of that month's trips."""
    return (
        lf.group_by("year", "month", "PULocationID")
        .agg(n=pl.len())
        .with_columns(
            share=pl.col("n") / pl.col("n").sum().over("year", "month"),
            rank=pl.col("n").rank("ordinal", descending=True).over("year", "month"),
        )
        .filter(pl.col("rank") <= top)
        .sort("year", "month", "rank")
        .collect()
        .join(zone_lookup().collect(), left_on="PULocationID", right_on="LocationID", how="left")
    )


def top_zone_trends(lf: pl.LazyFrame, zone_ids=None, top: int = 5) -> pl.DataFrame:
    """Trips per day for a fixed set of pickup zones, every month.

    By default, uses every zone that was in a month's top `top` at least once.
    Pass zone_ids to compare another taxi type on the same zones.
    """
    if zone_ids is None:
        zone_ids = monthly_top_zones(lf, top)["PULocationID"].unique().sort().to_list()
    return (
        lf.filter(pl.col("PULocationID").is_in(zone_ids))
        .group_by("taxi_type", "year", "month", "PULocationID")
        .agg(num_trips=pl.len())
        # months have different lengths, so compare trips per day, not raw counts
        .with_columns(days_in_month=pl.date(pl.col("year"), pl.col("month"), 1).dt.month_end().dt.day())
        .with_columns(trips_per_day=pl.col("num_trips") / pl.col("days_in_month"))
        .sort("taxi_type", "PULocationID", "year", "month")
        .collect()
        .join(zone_lookup().collect(), left_on="PULocationID", right_on="LocationID", how="left")
    )


def plot_zone_trends(trends: pl.DataFrame, title: str, sharey: bool = True):
    """One panel per zone, one line per year (takes the output of top_zone_trends)."""
    import seaborn as sns

    # year as text gives each year its own colour instead of a gradient
    pdf = trends.with_columns(pl.col("year").cast(pl.String)).to_pandas()
    years = sorted(pdf["year"].unique())
    g = sns.relplot(
        data=pdf, x="month", y="trips_per_day",
        hue="year", hue_order=years, palette=["tab:orange", "tab:blue", "tab:green"][:len(years)],
        col="zone", col_wrap=3, kind="line",
        marker="o", markersize=4, linewidth=1.8, height=3.4, aspect=1.35,
        facet_kws={"sharex": False, "sharey": sharey},
    )
    g.set(xticks=range(1, 13))
    g.set_xticklabels(MONTH_LABELS, rotation=45, ha="right", fontsize=8)
    g.set_titles("{col_name}", size=10, weight="bold")
    g.set_axis_labels("Month", "Trips per day (5% sample)")
    if g.legend is not None:
        g.legend.set_title("Year")
    g.figure.subplots_adjust(top=0.90, hspace=0.35, wspace=0.15)
    g.figure.suptitle(title, fontsize=13)
    return g
