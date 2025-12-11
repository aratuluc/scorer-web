from flask import Flask, render_template, request
import src.database as database 
import json

app = Flask(__name__)

@app.route("/", methods=["POST", "GET"])
def index():

    status_text = ""

    tot=database.get_total_weeks()
    user_choice = request.args.get('week') 
    if user_choice=="total" or user_choice == None:
        data = database.get_leaderboard()
        dict_data = {a[0]:a[1] for a in data}
        live_data = database.add_live_points(dict_data)

    elif 0<int(user_choice)<= int(database.get_last_week()):
        data = database.get_weekly_score(user_choice)
        dict_data = {a[0]:a[1] for a in data}
        live_data = database.add_live_points_weekly(dict_data, user_choice)
    else:
        data = []
        live_data = {}

    if live_data == {}:
        all_names = database.get_names()
        live_data = {i:0 for i in all_names}
        live_data["Arat"] = 1
        
        status_text = "Bu hafta daha başlamadı..."

    tot.sort()

    site_data = sorted(live_data.items(), key=lambda x: (-x[1], x[0]))

    return render_template("index.html", players=site_data, current_week=user_choice, total_weeks=tot, st=status_text)

@app.context_processor
def inject_last_time():
    try:
        with open("static/timestamp.json") as file:
            timedict = json.load(file)
    except json.JSONDecodeError:
        return {"last":"--:--"}
    return timedict

if __name__ == "__main__":  
    app.run(debug=True, port=5001)