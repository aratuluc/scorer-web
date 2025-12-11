from src.auto_scraper import refresh_matches_json
import time
import src.database as database
import pytz
import datetime
import json

def main():
    while True:
        try:
            print("Loading id-map")
            existing = database.existing_map()
            keys = database.get_keys()
            i=0
            
            for key in keys:
                if key not in existing:
                    id = database.add(key)
                    existing[key] = id
                    i+=1

            print("Loading predictions")
            database.sync_predictions()
            lives, is_any_match_live = database.refresh_database()

            if is_any_match_live:
                wait_time = 300
            else:
                wait_time = 900
            print("Saving FT matches.")
            database.fill_scores()
            save_timestamp()
            print(f"Waiting for {wait_time} seconds.")
            time.sleep(wait_time)
        except Exception as e:
            print(f"Error occured: {e}")
            time.sleep(60)
    
def save_timestamp():
    filepath = "static/timestamp.json"
    ist_time = get_ist_time()
    with open(filepath, "w") as timefile:
        json.dump({"last":ist_time}, timefile)

def get_ist_time():
    fmt = '%Y-%m-%d %H:%M:%S'
    istanbul = pytz.timezone('Europe/Istanbul')
    current_time = datetime.datetime.now(istanbul)
    return current_time.strftime(fmt)

if __name__ == "__main__":
    main()