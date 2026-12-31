import os
from dotenv import load_dotenv
from load_database import load_data
from scraper import run_pipeline

TABLE_NAME = os.getenv("TABLE_NAME")

def main():
    df = run_pipeline()

    if df.empty:
        raise RuntimeError("Scraper returned no data")

    load_data(df, TABLE_NAME)
    print(f"Loaded {len(df)} rows into {TABLE_NAME}")


if __name__ == "__main__":
    main()