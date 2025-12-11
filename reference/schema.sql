CREATE TABLE players (
    id SERIAL PRIMARY KEY,
    name VARCHAR(50) UNIQUE NOT NULL,
    total_score INT DEFAULT 0
);

CREATE TABLE matches (
    id SERIAL PRIMARY KEY,
    week_num INT NOT NULL,
    home_team VARCHAR(50) NOT NULL,
    away_team VARCHAR(50) NOT NULL,
    home_score INT,
    away_score INT,
    status VARCHAR(10) DEFAULT 'NS'
);

CREATE TABLE predictions (
    id SERIAL PRIMARY KEY,
    player_id INT REFERENCES players(id) ON DELETE CASCADE,
    match_id INT REFERENCES matches(id) ON DELETE CASCADE,
    pred_home INT,
    pred_away INT,
    points_earned INT DEFAULT 0,
    UNIQUE(player_id, match_id)
);