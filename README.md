# Islamabad Airport Flights Data

A small Python ETL pipeline that collects the previous day’s arrivals and departures from the [Islamabad International Airport schedule page](https://islamabadairport.com.pk/Schedule.aspx), cleans them with pandas and loads them into a Supabase table.

## How it works

1. **Extract:** `scraper.py` opens the schedule page and reproduces the “Yesterday” tab request, once for arrivals and once for departures. “Yesterday” is calculated in Pakistan time (`Asia/Karachi`).
2. **Transform:** the HTML rows are parsed into a DataFrame, limited to flights scheduled yesterday. Airline codes and delay in minutes are derived.
3. **Load:** `load_database.py` deletes any rows already scraped today, then inserts the new batch, making up to 3 attempts.

## Requirements

- Python 3.15 or newer
- [uv](https://docs.astral.sh/uv/)
- A [Supabase](https://supabase.com/) project

## Setup

```bash
git clone https://github.com/mohsinakbar787/islamabad-airport-flights-data.git
cd islamabad-airport-flights-data
uv sync
```

### Create the table

Run this in the Supabase SQL editor. You can choose another table name.

```sql
create table flights (
    id            bigint generated always as identity primary key,
    flight_type   text not null,
    flight_no     text,
    city          text,
    scheduled_at  timestamp not null,
    estimated_at  timestamp,
    estimated_raw text,
    status        text,
    airline_code  text,
    delay_min     double precision,
    scraped_on    timestamp not null
);
```

### Configure environment variables

Create a `.env` file in the project root:

```env
SUPABASE_URL=https://your-project-ref.supabase.co
SUPABASE_KEY=your-supabase-key
TABLE_NAME=flights
```

The key needs permission to select, insert and delete on the table. If you use a `service_role` or secret key, keep it on the server and never commit it. `.env` is already listed in `.gitignore`.

## Usage

```bash
uv run python src/islamabad_airport_flights/main.py
```

A successful run ends with a line such as `Loaded <n> rows into flights`.

Run it once a day, for example with cron or a scheduled CI job.

## Data dictionary

All times are Pakistan local time, stored without a timezone.

| Column | Description |
| --- | --- |
| `flight_type` | `Arrival` or `Departure` |
| `flight_no` | Flight number as shown on the website |
| `airline_code` | First part of the flight number |
| `city` | Origin (arrivals) or destination (departures) |
| `scheduled_at` | Scheduled date and time |
| `estimated_at` | Estimated date and time, empty if not available |
| `estimated_raw` | Estimated time text as scraped |
| `status` | Status label shown on the website |
| `delay_min` | `estimated_at` minus `scheduled_at` in minutes; positive is late, negative is early |
| `scraped_on` | When the row was scraped |

The website gives only a time for the estimate, so the date is inferred. An estimate more than 6 hours before the schedule counts as the next day, and one more than 18 hours after it counts as the previous day.

## Project structure

```text
src/islamabad_airport_flights/
├── __init__.py        # Placeholder package entry point
├── main.py            # Runs the pipeline and loads the results
├── scraper.py         # Extract and transform
└── load_database.py   # Supabase load
```

## Limitations

- Only yesterday’s flights are collected, so a missed day is not backfilled by this code.
- The scraper depends on the website’s current HTML and form fields, and may break if they change.
- The delete and insert are separate requests. If every insert attempt fails, rows from an earlier run that day will already have been removed.
- If either arrivals or departures returns no flights, the run stops and nothing is loaded.

## Disclaimer

This is a personal portfolio project and is not affiliated with Islamabad International Airport or the Pakistan Airports Authority. Check the website’s terms before reusing the data.
