import requests
import json
import os
from dotenv import load_dotenv
from pprint import pprint
import re

load_dotenv()
eval_type = os.getenv("EVAL")

TEAM_NAME_MAP = {
    "fatih karagümrük": "Karagümrük",
    "kayserispor": "Kayseri",
    "kocaelispor": "Kocaeli",
    "alanyaspor": "Alanya",
    "trabzonspor": "Trabzon",
    "eyüpspor": "Eyüp",
    "antalyaspor": "Antalya",
    "başakşehir fk": "Başakşehir",
    "galatasaray": "Galatasaray",
    "göztepe": "Göztepe",
    "gençlerbirliği": "Gençlerbirliği",
    "gençler": "Gençlerbirliği",
    "konyaspor": "Konya",
    "kasımpaşa": "Kasımpaşa",
    "beşiktaş": "Beşiktaş",
    "gaziantep fk": "Gaziantep",
    "fenerbahçe": "Fenerbahçe",
    "samsunspor": "Samsun",
    "çaykur rizespor": "Rize",
}

MATCHES_FILE_PATH = f"data/{eval_type}/matches.json"

def refresh_matches_json():
    target_weeks = get_weeks_to_fill()

    if not target_weeks:
        print("No missing matches found. Exiting")
        return
    
    f_results = {}
    f_live_results = {}
    f_live_flag = False

    latest_week = get_last_week()

    for n in range(latest_week, 0, -1):
        final, live, is_live = load_week(n)
        f_results.update(final)
        f_live_results.update(live)
        if f_live_flag or is_live:
            f_live_flag = True

    for week in target_weeks:
        week_number = week["weeknum"]
        print(f"Processing Week {week_number}...")


        for key, value in week["matches"].items():
            score = f_results.get(normalize_team_name(key))
            if score:
                modify_json(week_number, value, score)
            else: 
                print(f"No scores found for {key}. Skipping...")

    print(f_live_results)
    return f_live_results, f_live_flag

                    
def load_week(weeknum):
    print(f"Fetching Week {weeknum}")
    data_point = f"https://arsiv.mackolik.com/AjaxHandlers/FixtureHandler.aspx?command=getMatches&id=70381&week={weeknum}"
    response = requests.get(data_point)
    return parse_week(response.text)

def load_week_db(weeknum):
    print(f"Fetching Week {weeknum} for database.")
    data_point = f"https://arsiv.mackolik.com/AjaxHandlers/FixtureHandler.aspx?command=getMatches&id=70381&week={weeknum}"
    response = requests.get(data_point)
    return parse_week_db(response.text, weeknum)

def get_last_week():
    file = load_file()
    return len(file)

def parse_week(text):
    result = {}
    live_result = {}
    is_live = False
    text = re.sub(r",{2,}", ",", text)
    text = text.replace(",,", ",")
    text = text.replace("'", '"')
    lst = json.loads(text)
    for mac in lst:
        try:
            mac[2] = int(mac[2])
        except ValueError:
            pass
        if isinstance(mac[2], int) or mac[2].strip()=="IY":
            print("found a live score")
            is_live = True
            live_result[f"{normalize_team_name(mac[4])}-{normalize_team_name(mac[6])}"]= f"{mac[8]}-{mac[9]}"
        elif "MS" in str(mac[2]):
            result[f"{normalize_team_name(mac[4])}-{normalize_team_name(mac[6])}"]= f"{mac[8]}-{mac[9]}"
        else:
            result[f"{normalize_team_name(mac[4])}-{normalize_team_name(mac[6])}"]= None

    return result, live_result, is_live

def parse_week_db(text, weeknum):
    result = {}
    live_result = {}
    is_live = False
    text = re.sub(r",{2,}", ",", text)
    text = text.replace(",,", ",")
    text = text.replace("'", '"')
    lst = json.loads(text)
    for mac in lst:
        try:
            mac[2] = int(mac[2])
        except ValueError:
            pass
        if isinstance(mac[2], int) or mac[2].strip()=="IY":
            print("Found live match!")
            is_live = True
            live_result[(weeknum, normalize_team_name(mac[4]),normalize_team_name(mac[6]))]= (mac[8],mac[9])
        elif "MS" in str(mac[2]):
            result[(weeknum, normalize_team_name(mac[4]),normalize_team_name(mac[6]))]= (mac[8],mac[9])
        else:
            result[(weeknum, normalize_team_name(mac[4]),normalize_team_name(mac[6]))]= None

    return result, live_result, is_live


def modify_json(weeknum, match_id, score):
    """Updates the JSON file with the found score."""
    with open(MATCHES_FILE_PATH, "r+") as f:
        data = json.load(f)
        week = data[weeknum - 1]
        for match in week:
            if match["id"] == match_id:
                home_score, away_score = map(int, score.split("-"))
                match["home_score"] = home_score
                match["away_score"] = away_score
                break
        f.seek(0)
        json.dump(data, f, ensure_ascii=False, indent=4)
        f.truncate()


def get_weeks_to_fill():
    to_fill = []
    match_file = load_file()
    for i, week in enumerate(match_file):
        weekl = {"weeknum": i + 1}
        mtchs = {}
        for match in week:
            if match.get("home_score") is None or match.get("away_score") is None:
                mtchs[f'{match.get("home")}-{match.get("away")}'] =  match.get("id")
        if mtchs:
            weekl["matches"] = mtchs
            to_fill.append(weekl)
    return to_fill


def load_file():
    with open(MATCHES_FILE_PATH) as file:
        return json.load(file)


def normalize_team_name(name):
    if "-" in name:
        names = [normalize_team_name(n.strip()) for n in name.split("-")]
        return f"{names[0]}-{names[1]}"
        
    return TEAM_NAME_MAP.get(name.lower().strip(), name)

if __name__ == "__main__":
    refresh_matches_json()