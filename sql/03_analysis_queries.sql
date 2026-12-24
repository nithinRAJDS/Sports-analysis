-- Finished matches by season
SELECT league,season,COUNT(*) AS finished_matches,AVG(home_goals+away_goals) AS goals_per_match FROM fact_match WHERE finished GROUP BY league,season ORDER BY league,season;
-- Home/draw/away percentages
SELECT league,season,AVG((home_goals>away_goals)::int) AS home_rate,AVG((home_goals=away_goals)::int) AS draw_rate,AVG((home_goals<away_goals)::int) AS away_rate FROM fact_match WHERE finished GROUP BY league,season;
-- Top Elo peaks
SELECT t.team_name,MAX(e.rating_after) AS peak FROM elo_rating e JOIN dim_team t USING(team_id) GROUP BY t.team_name ORDER BY peak DESC LIMIT 10;
-- Index evidence: run EXPLAIN ANALYZE manually before and after changes
EXPLAIN ANALYZE SELECT * FROM fact_match WHERE league='bl1' AND season=2024 ORDER BY matchday;
