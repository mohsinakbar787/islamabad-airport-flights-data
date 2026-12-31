from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import requests
from bs4 import BeautifulSoup

URL = "https://islamabadairport.com.pk/Schedule.aspx"
PREFIX = "ctl00$ContentPlaceHolder1$"
FLIGHT_TYPES = ["Arrival", "Departure"]


# ---------- Extract ----------
def get_yesterday_date():
    """Return yesterday's date in Pakistan time, whatever the server's timezone."""
    return datetime.now(ZoneInfo("Asia/Karachi")).date() - timedelta(days=1)


def fetch_raw(flight_type):
    """
    Fetch yesterday's flights from the airport website.

    Loads the page to get a cookie and hidden form fields, then imitates
    a click on the Yesterday tab.

    Args:
        flight_type: "Arrival" or "Departure".
    Returns:
        The raw response text, which contains the flight rows as HTML.
    """
    session = requests.Session()
    session.headers["User-Agent"] = "Mozilla/5.0 (personal portfolio project)"

    page = session.get(URL, params={"Type": flight_type}, timeout=30)
    page.raise_for_status()
    soup = BeautifulSoup(page.text, "html.parser")

    data = {i["name"]: i.get("value", "")
            for i in soup.select("input[type=hidden][name]")}
    data.update({
        PREFIX + "ScriptManager1": f"{PREFIX}ScriptManager1|{PREFIX}btnYesterday",
        PREFIX + "hdnType": flight_type,
        PREFIX + "ddlAirline": "",
        PREFIX + "ddlOriginDestination": "",
        PREFIX + "ddlFlight": "",
        PREFIX + "btnYesterday": "",
        "__ASYNCPOST": "true",
    })

    response = session.post(page.url, data=data, timeout=60, headers={
        "X-MicrosoftAjax": "Delta=true",
        "X-Requested-With": "XMLHttpRequest",
    })
    response.raise_for_status()
    response.encoding = "utf-8"
    return response.text


# ---------- Transform ----------
def get_text(row, css):
    """Return the trimmed text of an element in a row, or "" if it's missing."""
    element = row.select_one(css)
    return element.get_text(strip=True) if element else ""


def get_estimated_at(scheduled_at, estimated_raw):
    """
    Turn the time-only estimate into a full datetime.

    An estimate more than 6 hours before the schedule is treated as the next
    day. One more than 18 hours after it is treated as the previous day.
    Returns None if the value is blank or not a time.
    """
    try:
        time = datetime.strptime(estimated_raw, "%H:%M").time()
    except ValueError:
        return None

    estimated_at = datetime.combine(scheduled_at.date(), time)
    if estimated_at - scheduled_at < timedelta(hours=-6):
        estimated_at += timedelta(days=1)
    elif estimated_at - scheduled_at > timedelta(hours=18):
        estimated_at -= timedelta(days=1)
    return estimated_at


def parse_row(row, flight_type):
    """Convert one flight's HTML row into a dictionary."""
    scheduled_at = datetime.strptime(
        f"{get_text(row, '.fs-date')} {get_text(row, '.fs-time')}",
        "%d %b %Y %H:%M")
    estimated_raw = get_text(row, ".fs-eta")
    return {
        "flight_type": flight_type,
        "flight_no": get_text(row, ".fs-num"),
        "city": get_text(row, ".fs-city"),
        "scheduled_at": scheduled_at,
        "estimated_at": get_estimated_at(scheduled_at, estimated_raw),
        "estimated_raw": estimated_raw,
        "status": get_text(row, ".fs-badge"),
    }


def transform(raw_html, flight_type, day):
    """
    Build a clean DataFrame from a raw response.

    Keeps only flights scheduled on the given day and adds delay_min
    (positive means late, negative means early).
    Raises ValueError if no flights are found.
    """
    soup = BeautifulSoup(raw_html, "html.parser")
    records = [parse_row(row, flight_type)
               for row in soup.select("div.fs-row")
               if get_text(row, ".fs-date")]
    records = [r for r in records if r["scheduled_at"].date() == day]
    if not records:
        raise ValueError(f"No {flight_type} flights found for {day}")

    df = pd.DataFrame(records)
    df["airline_code"] = df["flight_no"].str.split().str[0]
    df["estimated_at"] = pd.to_datetime(df["estimated_at"])
    df["delay_min"] = (df["estimated_at"] - df["scheduled_at"]).dt.total_seconds() / 60
    df["scraped_on"] = datetime.now(ZoneInfo("Asia/Karachi")).strftime("%Y-%m-%d %H:%M:%S")
    df["scraped_on"] = pd.to_datetime(df["scraped_on"])

    # save_transformed(df, day)
    return df


# ---------- Store ----------
def save_raw(raw_html, flight_type, day):
    """Save the untouched response to the raw/ folder for later reprocessing."""
    Path("raw").mkdir(exist_ok=True)
    path = Path("raw") / f"{flight_type}_{day}.txt"
    path.write_text(raw_html, encoding="utf-8")


def save_transformed(df, day):
    """Save the cleaned data to processed/ as one CSV per day."""
    Path("processed").mkdir(exist_ok=True)
    df.to_csv(Path("processed") / f"flights_{day}.csv", index=False)


# ---------- Run ----------
def run_pipeline():
    """
    Run the whole pipeline for yesterday's arrivals and departures.

    Fetches, saves the raw data, transforms it and saves the result.
    Returns the combined DataFrame.
    """
    day = get_yesterday_date()
    frames = []

    for flight_type in FLIGHT_TYPES:
        raw_html = fetch_raw(flight_type)
        # save_raw(raw_html, flight_type, day)
        frames.append(transform(raw_html, flight_type, day))

    df = pd.concat(frames, ignore_index=True)
    # save_transformed(df, day)
    return df