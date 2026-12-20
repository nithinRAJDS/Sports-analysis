-- 01_schema.sql
CREATE TABLE IF NOT EXISTS matches (
    match_id INT PRIMARY KEY,
    league VARCHAR(50) NOT NULL,
    season INT NOT NULL,
    matchday INT NOT NULL,
    team1 VARCHAR(100) NOT NULL,
    team2 VARCHAR(100) NOT NULL,
    goals_t1 INT,
    goals_t2 INT,
    is_finished BOOLEAN NOT NULL,
    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS elo_ratings (
    team VARCHAR(100) PRIMARY KEY,
    rating DOUBLE PRECISION NOT NULL,
    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
