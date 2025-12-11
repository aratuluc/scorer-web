import numpy as np
import json
import requests
import csv
from bs4 import BeautifulSoup
import glob

PATH = "data/sper/team_map.json"

def main():
    save_map(load_map())

def save_map(obj: dict):
   with open(PATH, "w", encoding="utf-8") as file:
      json.dump(obj, file, indent=4, ensure_ascii=False)

def load_map() -> dict:
   with open(PATH, "r", encoding="utf-8") as file:
      return json.load(file)

def team_name_normalizer():
    files = glob.glob(f"data/sper/*.csv")

    team_names = []

    for filepath in files:
        with open(filepath, "r", encoding="utf-8") as f:
            reader = csv.reader(f)
            headers = next(reader)
            for tt in headers[2:]:
               team_names += tt.split("-")

    team_map = load_map()
    for team_name in team_names:
       team_name = team_name.strip()
       if team_name in team_map:
          continue
       normalized = input(f"What is {team_name}: ").strip()
       team_map[team_name] = normalized
    save_map(team_map)

def evaluate_score(true_home:int, true_away:int, prediction_home:int, prediction_away:int):
  if true_home>true_away:
     result = "home"
  elif true_away>true_home:
     result = "away"
  else:
     result = "draw"

  if prediction_home>prediction_away:
     prediction_result = "home"
  elif prediction_away>prediction_home:
     prediction_result = "away"
  else:
     prediction_result = "draw"


  total = 0
  if true_home==prediction_home and true_away==prediction_away:
    if true_home+true_away >= 5:
          total += 5
    match abs(true_home-true_away):
      case 0:
        total += 7
      case 1:
          total += 5
      case _ if abs(true_home-true_away) >= 2:
          total += 7
    return total
  elif result == prediction_result:
    total += 2
    if abs(true_home-true_away) == abs(prediction_home-prediction_away):
      total += 1
  if true_home == prediction_home:
    total += 1
  if true_away == prediction_away:
    total += 1
  return total

def scrape():
   link = "https://optaplayerstats.statsperform.com/en_GB/soccer/s%C3%BCper-lig-2025-2026/97zghcaoec1isvvdkh9ud50d0/results"

   response = requests.get(link)
   html = response.text

   soup = BeautifulSoup(html, "html.parser")

   elements = soup.find_all("ul", class_="Opta-TabbedContent")


   for i in elements:
      print(i.get_text(strip=True))

def get_name_map(json_file = "name_map.json") -> dict[str, str]:
    with open(f"data/{json_file}", "r") as file:
      data: dict[str, list[str]] = json.load(file)
    map: dict[str, str] = {}
    for canon, potentials in data.items():
        for potential in potentials:
          map[potential.replace("I", "ı").replace("İ", "i").lower()] = canon
        map[canon.replace("I", "ı").replace("İ", "i").lower()] = canon

    return map

def clean_name(name_map: dict[str, str], name: str) -> str:
    under_name = name
    under_name = under_name.replace("I", "ı").replace("İ", "i")
    under_name = under_name.lower().strip()
    return name_map.get(under_name, name)


if __name__ == "__main__":
   main()