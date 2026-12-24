CREATE TABLE IF NOT EXISTS dim_team(team_id INTEGER PRIMARY KEY, team_name TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS fact_match(match_id INTEGER PRIMARY KEY,league TEXT NOT NULL,season INTEGER NOT NULL,matchday INTEGER NOT NULL,kickoff TIMESTAMPTZ,home_id INTEGER REFERENCES dim_team,away_id INTEGER REFERENCES dim_team,home_goals INTEGER,away_goals INTEGER,finished BOOLEAN NOT NULL,attendance INTEGER, CHECK(home_id<>away_id),CHECK(home_goals>=0 AND away_goals>=0));
CREATE TABLE IF NOT EXISTS elo_rating(match_id INTEGER REFERENCES fact_match,team_id INTEGER REFERENCES dim_team,rating_before DOUBLE PRECISION NOT NULL,rating_after DOUBLE PRECISION NOT NULL,k_factor DOUBLE PRECISION NOT NULL,PRIMARY KEY(match_id,team_id));
CREATE TABLE IF NOT EXISTS model_predictions(match_id INTEGER PRIMARY KEY REFERENCES fact_match,p_home DOUBLE PRECISION,p_draw DOUBLE PRECISION,p_away DOUBLE PRECISION,lambda_home DOUBLE PRECISION,lambda_away DOUBLE PRECISION,split TEXT);
CREATE TABLE IF NOT EXISTS sim_results(league TEXT,season INTEGER,matchday INTEGER,team_id INTEGER REFERENCES dim_team,expected_points DOUBLE PRECISION,p_title DOUBLE PRECISION,p_top4 DOUBLE PRECISION,p_relegation DOUBLE PRECISION,n_sims INTEGER,PRIMARY KEY(league,season,matchday,team_id));
CREATE TABLE IF NOT EXISTS etl_run_log(run_id BIGSERIAL PRIMARY KEY,step TEXT,started_at TIMESTAMPTZ DEFAULT now(),finished_at TIMESTAMPTZ,status TEXT,rows_loaded INTEGER,error_message TEXT);
CREATE TABLE IF NOT EXISTS dq_results(check_id BIGSERIAL PRIMARY KEY,run_id BIGINT REFERENCES etl_run_log,rule_name TEXT,severity TEXT,passed BOOLEAN,failed_rows INTEGER DEFAULT 0);
CREATE INDEX IF NOT EXISTS idx_match_filter ON fact_match(league,season,matchday);
CREATE INDEX IF NOT EXISTS idx_match_kickoff ON fact_match(kickoff);
