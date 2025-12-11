import psycopg2
import src.functions as functions
from dotenv import load_dotenv
from pprint import pprint
import os
import csv
import json
import glob
import re
from src.auto_scraper import load_week_db
load_dotenv()

TEAM_MAP = functions.load_map()
NAME_MAP = functions.get_name_map()

def seed_players():

    conn = conn = get_db_connection()
    cur = conn.cursor()

    with open(f"data/name_map.json", "r") as file:
        data: dict[str, list[str]] = json.load(file)
    for canon, alias in data.items():
        print(f"Saving {canon}")
        cur.execute("INSERT INTO players (name, total_score) VALUES (%s, %s)",(canon, 0))

    conn.commit()
    cur.close()
    conn.close()

def match_seeding():
    conn = conn = get_db_connection()
    cur = conn.cursor()

    with open(f"data/sper/matches.json", "r") as file:
        weeks: list[list[dict[str, str]]] = json.load(file)
    for week_num, week in enumerate(weeks):
        for game in week:
            cur.execute("INSERT INTO matches (week_num, home_team, away_team, home_score, away_score) VALUES (%s, %s, %s, %s, %s)",
                        (week_num+1, TEAM_MAP.get(game["home"]), TEAM_MAP.get(game["away"]), game.get("home_score", None), game.get("away_score", None)))
            
    conn.commit()
    cur.close()
    conn.close()

def prediction_seeding():
    conn = conn = get_db_connection()
    cur = conn.cursor()

    cur.execute("SELECT name, id FROM players")
    player_map = {row[0]: row[1] for row in cur.fetchall()}

    cur.execute("SELECT home_team, away_team, id FROM matches")
    match_map = {(row[0],row[1]): row[2] for row in cur.fetchall()}

    files = glob.glob(f"data/sper/*.csv")

    for filepath in files:
        with open(filepath, "r") as file:
            reader = csv.DictReader(file)
            for row in reader:
                player_id = player_map.get(functions.clean_name(NAME_MAP, row.get("İsim:")))
                if player_id == None:
                    raise ValueError(f"id not found for player with name {row.get('İsim:')}, with normalized name {functions.clean_name(NAME_MAP, row.get('İsim:'))}")
                
                all_headers = list(row.keys())
                match_headers = all_headers[2:]

                for match_name in match_headers:
                    prediction = row[match_name]
                    match_id = match_map.get(tuple([TEAM_MAP.get(i.strip()) for i in match_name.split("-")]))
                    if match_id == None:
                        raise ValueError(f"if not found for match {tuple(match_name.split('-'))}")
                
                    home_pred, away_pred = map(str.strip, prediction.split("-"))
                    cur.execute("INSERT INTO predictions (player_id, match_id, pred_home, pred_away, points_earned) VALUES (%s, %s, %s, %s, %s)",
                                (player_id, match_id, home_pred, away_pred, None))
                    
    conn.commit()
    cur.close()
    conn.close()

# database.py

def sync_predictions():
    """
    Scans ALL CSV files and inserts any missing predictions.
    Safe to run repeatedly (Idempotent).
    """
    conn = get_db_connection()
    cur = conn.cursor()

    # 1. Load Maps (Optimization: Cache these if this runs every 5 mins)
    cur.execute("SELECT name, id FROM players")
    player_map = {row[0]: row[1] for row in cur.fetchall()}

    cur.execute("SELECT home_team, away_team, id FROM matches")
    # Store keys as Canonical names to match your cleaning logic
    match_map = {(row[0], row[1]): row[2] for row in cur.fetchall()}

    files = glob.glob(f"data/sper/*.csv")
    new_preds_count = 0

    for filepath in files:
        with open(filepath, "r") as file:
            reader = csv.DictReader(file)
            for row in reader:
                # 1. Find Player
                raw_name = row.get("İsim:")
                player_id = player_map.get(functions.clean_name(NAME_MAP, raw_name))
                
                # If a new player joins mid-season, you might want to auto-create them here
                # For now, skipping unknown players is safer
                if not player_id:
                    print(f"Unknown player: {raw_name}, skipping.")
                    continue
                
                # 2. Loop Matches
                all_headers = list(row.keys())
                match_headers = all_headers[2:] # Risk: Magic Number 2

                for match_name in match_headers:
                    # Parse Match Header: "Galatasaray - Fenerbahçe"
                    # Clean names using TEAM_MAP to match DB keys
                    parts = match_name.split("-")
                    if len(parts) != 2: continue # Skip "Total Score" cols

                    home_team = TEAM_MAP.get(parts[0].strip())
                    away_team = TEAM_MAP.get(parts[1].strip())
                    
                    match_id = match_map.get((home_team, away_team))
                    
                    if not match_id:
                        # This happens if Scheduler hasn't added the match yet.
                        # It will catch it on the next loop.
                        continue

                    # 3. Parse Prediction
                    prediction_val = row[match_name]
                    if not prediction_val or "-" not in prediction_val:
                        continue # Skip empty predictions

                    pred_home, pred_away = map(str.strip, prediction_val.split("-"))

                    # 4. The Upsert (Insert if new)
                    # We use ON CONFLICT to make this safe to run forever
                    cur.execute("""
                        INSERT INTO predictions (player_id, match_id, pred_home, pred_away, points_earned) 
                        VALUES (%s, %s, %s, %s, %s)
                        ON CONFLICT (player_id, match_id) DO NOTHING
                    """, (player_id, match_id, pred_home, pred_away, None))
                    
                    # Check if we actually inserted (rowcount will be 1)
                    if cur.rowcount > 0:
                        new_preds_count += 1
                    
    conn.commit()
    cur.close()
    conn.close()
    
    if new_preds_count > 0:
        print(f"Synced {new_preds_count} new predictions.")

def existing_map():
    conn = conn = get_db_connection()
    cur = conn.cursor()

    cur.execute("SELECT id, week_num, home_team, away_team FROM matches;")

    existing_matches = {
    (row[1], row[2], row[3]): row[0]
    for row in cur.fetchall()
    }

    cur.close()
    conn.close()
    return existing_matches

def get_keys() -> list[tuple[int, str, str]]:
    files = glob.glob(f"data/sper/*.csv")
    keys = []

    for filepath in files:
        with open(filepath, "r") as file:
                reader = csv.reader(file)

                week_num = filepath_to_weeknum(filepath)
                match_names = next(reader)[2:]
                
                for match_name in match_names:
                    raw_home, raw_away = match_name.split("-", 1)

                    clean_home = TEAM_MAP.get(raw_home.strip())
                    clean_away = TEAM_MAP.get(raw_away.strip())
                    
                    keys.append((week_num, clean_home, clean_away))
    return keys

def add(key: tuple[int, str, str]) -> int:
    query = """
    INSERT INTO matches (week_num, home_team, away_team, status)
    VALUES (%s, %s, %s, 'NS')
    RETURNING id
    """

    conn = conn = get_db_connection()
    cur = conn.cursor()

    cur.execute(query, key)
    new_id = cur.fetchone()[0]

    conn.commit()
    cur.close()
    conn.close()

    return new_id


def filepath_to_weeknum(fp: str) -> int:
    a = re.match(r".*?week(\d+)\.csv", fp)
    return int(a.group(1))

def refresh_database():
    target_matches = get_matches_to_fill()

    if not target_matches:
        print("No missing matches found. Exiting")
        return ({}, False)
    
    f_results = {}
    f_live_results = {}
    f_live_flag = False

    latest_week = get_last_week()

    for n in range(latest_week, 0, -1):
        final, live, is_live = load_week_db(n)
        f_results.update(final)
        f_live_results.update(live)
        if f_live_flag or is_live:
            f_live_flag = True

    for match_key, match_id in target_matches.items():
        print(f"Looking for {match_key}")

        score = f_results.get(match_key)
        if score != None:
            update(match_id, score, status="FT")
        score = f_live_results.get(match_key)
        if score != None:
            update(match_id, score, status="LV")

    return f_live_results, f_live_flag

def get_matches_to_fill():
    missings = {}
    conn = conn = get_db_connection()
    cur = conn.cursor()

    cur.execute("SELECT DISTINCT week_num, home_team, away_team, id FROM matches WHERE status = 'NS' OR status = 'LV'")

    for a in cur.fetchall():
        missings[(a[0], a[1], a[2])] = a[3]

    cur.close()
    conn.close()
    return missings

def get_last_week():
    conn = conn = get_db_connection()
    cur = conn.cursor()

    cur.execute("SELECT DISTINCT week_num FROM matches")

    all_weeks = [tpl[0] for tpl in cur.fetchall()]

    cur.close()
    conn.close()
    return max(all_weeks)

def update(match_id: int, score: tuple[int, int], status:str):
    conn = conn = get_db_connection()
    cur = conn.cursor()

    cur.execute("UPDATE matches SET home_score = %s, away_score = %s, status = %s WHERE id = %s", (score[0], score[1], status, match_id))

    conn.commit()
    cur.close()
    conn.close()

def fill_scores():
    conn = conn = get_db_connection()
    cur = conn.cursor()

    cur.execute("""
    SELECT p.id, p.pred_home, p.pred_away, m.home_score, m.away_score
    FROM predictions p
    JOIN matches m ON p.match_id = m.id
    WHERE m.status = 'FT' AND (p.points_earned IS NULL)
    """)

    rows = cur.fetchall()

    for row in rows:
        pred_id = row[0]
        pred_home = row[1]
        pred_away = row[2]
        real_home = row[3]
        real_away = row[4]
        
        points = functions.evaluate_score(real_home, real_away, pred_home, pred_away)

        cur.execute(
        "UPDATE predictions SET points_earned = %s WHERE id = %s", 
        (points, pred_id))


    print(f"Updated {len(rows)} predictions.")
    conn.commit()
    cur.close()
    conn.close()


def get_db_connection():
    return psycopg2.connect(
        dbname="match_scorer", 
        user="postgres", 
        password=os.getenv("DATABASE"),
        host="127.0.0.1"  # <--- This forces Password Authentication
    )

def get_leaderboard():
    """
    Returns a sorted list of players and their total scores.
    """
    conn = get_db_connection()
    cur = conn.cursor()
    
    query = """
        SELECT pl.name, SUM(COALESCE(pr.points_earned, 0)) as total_score
        FROM players pl
        LEFT JOIN predictions pr ON pl.id = pr.player_id
        GROUP BY pl.id
        ORDER BY total_score DESC;
    """
    
    cur.execute(query)
    results = cur.fetchall()
    
    cur.close()
    conn.close()
    
    return results

def get_names():
    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute("SELECT name FROM players;")
    allnames = [tpl[0] for tpl in cur.fetchall()]

    cur.close()
    conn.close()
    return allnames

def get_weekly_score(week_num):
    conn = get_db_connection()
    cur = conn.cursor()

    week_num = int(week_num)

    query = """ SELECT p.name, SUM(COALESCE(pr.points_earned, 0)) AS total FROM players AS p
                JOIN predictions AS pr ON p.id = pr.player_id
                JOIN matches AS m ON pr.match_id = m.id
                WHERE m.week_num = %s
                GROUP BY p.name
                ORDER BY total desc;
            """
    
    cur.execute(query, (week_num,))

    results = cur.fetchall()

    cur.close()
    conn.close()
    
    if results:
        return results
    else:
        all_names = get_names()
        return [(i,0) for i in all_names]

def get_total_weeks():
    conn = conn = get_db_connection()
    cur = conn.cursor()

    cur.execute("SELECT DISTINCT week_num FROM matches")

    all_weeks = [tpl[0] for tpl in cur.fetchall()]

    cur.close()
    conn.close()
    return all_weeks

def add_live_points(ft_points):
    conn = conn = get_db_connection()
    cur = conn.cursor()

    cur.execute("""
    SELECT pl.name, p.pred_home, p.pred_away, m.home_score, m.away_score
    FROM predictions p
    JOIN matches m ON p.match_id = m.id
    JOIN players pl ON p.player_id = pl.id
    WHERE m.status = 'LV';
    """)

    for row in cur.fetchall():
        name = row[0]
        pred_home = row[1]
        pred_away = row[2]
        real_home = row[3]
        real_away = row[4]

        ft_points[name] += functions.evaluate_score(real_home, real_away, pred_home, pred_away)

    cur.close()
    conn.close()

    return ft_points

def add_live_points_weekly(ft_points, weeknum):
    conn = conn = get_db_connection()
    cur = conn.cursor()

    weeknum = int(weeknum)

    cur.execute("""
    SELECT pl.name, p.pred_home, p.pred_away, m.home_score, m.away_score
    FROM predictions p
    JOIN matches m ON p.match_id = m.id
    JOIN players pl ON p.player_id = pl.id
    WHERE m.status = 'LV' AND m.week_num = %s;
    """, (weeknum,))

    for row in cur.fetchall():
        name = row[0]
        pred_home = row[1]
        pred_away = row[2]
        real_home = row[3]
        real_away = row[4]

        ft_points[name] += functions.evaluate_score(real_home, real_away, pred_home, pred_away)

    cur.close()
    conn.close()

    return ft_points


def main():
    ...

if __name__ == "__main__":
    main()