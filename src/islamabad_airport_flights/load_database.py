
import os
import pandas as pd
from dotenv import load_dotenv
from supabase import create_client
import time
from datetime import datetime
from zoneinfo import ZoneInfo

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

supabase = create_client(
    SUPABASE_URL,
    SUPABASE_KEY
)


def load_data(df, table_name, max_retries=3, retry_delay=5):

    df = df.copy()

    # Get today's date in Pakistan timezone
    today = datetime.now(ZoneInfo("Asia/Karachi")).date().isoformat()

    # Convert datetime columns
    datetime_cols = ["scheduled_at", "estimated_at", "scraped_on"]

    for col in datetime_cols:
        df[col] = pd.to_datetime(df[col])

    # Replace NaN and NaT with None
    df = df.astype(object).where(pd.notna(df), None)

    records = df.to_dict(orient="records")

    if not records:
        print("No records to insert.")
        return

    for attempt in range(1, max_retries + 1):
        try:
            # Delete records scraped today
            supabase.table(table_name) \
                .delete() \
                .filter("scraped_on", "gte", f"{today} 00:00:00") \
                .filter("scraped_on", "lt", f"{today} 23:59:59") \
                .execute()

            # Insert new records
            supabase.table(table_name) \
                .insert(records) \
                .execute()

            print(f"Successfully inserted {len(records)} records.")
            return

        except Exception as e:
            print(f"Attempt {attempt}/{max_retries} failed: {e}")

            if attempt < max_retries:
                print(f"Retrying in {retry_delay} seconds...")
                time.sleep(retry_delay)
            else:
                raise
