import streamlit as st
import json
import pandas as pd
import numpy as np
from pathlib import Path
import plotly.express as px
import plotly.graph_objects as go

# Configure page
st.set_page_config(
    page_title="Bundesliga Match Intelligence",
    page_icon="⚽",
    layout="wide"
)

RAW_DIR = Path("data/raw")

# 1. LOAD AND PREPROCESS DATA
@st.cache_data
def load_data():
    all_matches = []
    for filepath in RAW_DIR.glob("*.json"):
        if "table_" in filepath.name:
            continue
        try:
            league = "1. Bundesliga" if "bl1" in filepath.name else "2. Bundesliga"
            season = int(filepath.name.split("_")[1].split(".")[0])
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
                for match in data:
                    # Extract match info
                    match_id = match.get("matchID")
                    team1 = match.get("team1", {}).get("teamName")
                    team2 = match.get("team2", {}).get("teamName")
                    is_finished = match.get("matchIsFinished", False)
                    
                    # Result
                    goals_t1, goals_t2 = None, None
                    for result in match.get("matchResults", []):
                        if result.get("resultName") == "Endergebnis":
                            goals_t1 = result.get("pointsTeam1")
                            goals_t2 = result.get("pointsTeam2")
                    
                    all_matches.append({
                        "match_id": match_id,
                        "league": league,
                        "season": season,
                        "team1": team1,
                        "team2": team2,
                        "goals_t1": goals_t1,
                        "goals_t2": goals_t2,
                        "is_finished": is_finished,
                        "matchday": match.get("group", {}).get("groupOrderID", 1)
                    })
        except Exception as e:
            pass
    return pd.DataFrame(all_matches)

df_matches = load_data()

# Helper to compute standings
def compute_standings(df):
    teams = {} 
    for _, r in df.iterrows():
        if not r["is_finished"] or pd.isna(r["goals_t1"]):
            continue
        for t in [r["team1"], r["team2"]]:
            if t not in teams:
                teams[t] = {"W":0, "D":0, "L":0, "GF":0, "GA":0, "PTS":0, "MP":0}
        t1, t2 = r["team1"], r["team2"]
        g1, g2 = int(r["goals_t1"]), int(r["goals_t2"])
        
        teams[t1]["MP"] += 1
        teams[t2]["MP"] += 1
        teams[t1]["GF"] += g1
        teams[t1]["GA"] += g2
        teams[t2]["GF"] += g2
        teams[t2]["GA"] += g1
        
        if g1 > g2:
            teams[t1]["W"] += 1
            teams[t1]["PTS"] += 3
            teams[t2]["L"] += 1
        elif g2 > g1:
            teams[t2]["W"] += 1
            teams[t2]["PTS"] += 3
            teams[t1]["L"] += 1
        else:
            teams[t1]["D"] += 1
            teams[t1]["PTS"] += 1
            teams[t2]["D"] += 1
            teams[t2]["PTS"] += 1
            
    res = pd.DataFrame.from_dict(teams, orient="index").reset_index().rename(columns={"index": "Team"})
    res["GD"] = res["GF"] - res["GA"]
    return res.sort_values(by=["PTS", "GD", "GF"], ascending=False).reset_index(drop=True)

# Elo Rating Computation
def compute_elo(df, k_factor=20, base_elo=1500, home_adv=100):
    ratings = {}
    history = []
    sorted_df = df.sort_values(["season", "matchday"])
    for _, r in sorted_df.iterrows():
        if not r["is_finished"] or pd.isna(r["goals_t1"]):
            continue
        t1, t2 = r["team1"], r["team2"]
        r1 = ratings.get(t1, base_elo)
        r2 = ratings.get(t2, base_elo)
        
        # Expected scores
        exp1 = 1 / (1 + 10 ** ((r2 - (r1 + home_adv)) / 400))
        exp2 = 1 - exp1
        
        # Actual scores
        g1, g2 = int(r["goals_t1"]), int(r["goals_t2"])
        s1 = 1 if g1 > g2 else (0.5 if g1 == g2 else 0)
        s2 = 1 - s1
        
        # Update
        new_r1 = r1 + k_factor * (s1 - exp1)
        new_r2 = r2 + k_factor * (s2 - exp2)
        
        ratings[t1] = new_r1
        ratings[t2] = new_r2
        history.append({"match_id": r["match_id"], "t1_elo": r1, "t2_elo": r2})
    return ratings, pd.DataFrame(history)

# Sidebar Navigation
st.sidebar.title("⚽ Bundesliga Match Intelligence")
app_mode = st.sidebar.radio("Go to:", ["Overview & Standings", "Home Advantage Analysis", "Elo Ratings", "Season Simulator"])

if app_mode == "Overview & Standings":
    st.title("📊 League Overview & Standings")
    col1, col2 = st.columns(2)
    with col1:
        sel_league = st.selectbox("League", ["1. Bundesliga", "2. Bundesliga"])
    with col2:
        sel_season = st.selectbox("Season", sorted(df_matches["season"].unique(), reverse=True))
    
    filtered_matches = df_matches[(df_matches["league"] == sel_league) & (df_matches["season"] == sel_season)]
    
    # Display current reconstructed standing table
    standings = compute_standings(filtered_matches)
    st.subheader(f"Reconstructed Standings: {sel_league} ({sel_season}/{sel_season+1})")
    st.dataframe(standings.style.background_gradient(subset=["PTS", "GD"], cmap="Greens"), use_container_width=True)

elif app_mode == "Home Advantage Analysis":
    st.title("🏠 Home Advantage vs. Empty Stadiums (2020/21)")
    st.markdown("Answering the crucial question: *How much is home advantage worth, and what happened during Covid (2020/21)?*")
    
    # Calculate home win/draw/away rates per season
    ha_list = []
    for (league, season), group in df_matches.groupby(["league", "season"]):
        finished = group[group["is_finished"] & group["goals_t1"].notna()]
        total = len(finished)
        if total == 0:
            continue
        hw = sum(finished["goals_t1"] > finished["goals_t2"])
        draws = sum(finished["goals_t1"] == finished["goals_t2"])
        aw = sum(finished["goals_t1"] < finished["goals_t2"])
        avg_hg = finished["goals_t1"].mean()
        avg_ag = finished["goals_t2"].mean()
        ha_list.append({
            "League": league, "Season": f"{season}/{season+1}", "Home Win %": hw/total * 100,
            "Draw %": draws/total * 100, "Away Win %": aw/total * 100,
            "Avg Home Goals": avg_hg, "Avg Away Goals": avg_ag
        })
    df_ha = pd.DataFrame(ha_list)
    
    fig = px.bar(df_ha, x="Season", y=["Home Win %", "Draw %", "Away Win %"], 
                 title="Match Outcomes Over Seasons (Notice drop in 2020/21)", barmode="group")
    st.plotly_chart(fig, use_container_width=True)
    
    # Metric Callouts
    covid_season = df_ha[df_ha["Season"] == "2020/2021"]
    normal_seasons = df_ha[df_ha["Season"] != "2020/2021"]
    
    st.subheader("Key Insights:")
    col1, col2 = st.columns(2)
    col1.metric("Historical Avg Home Win Rate", f"{normal_seasons['Home Win %'].mean():.2f}%")
    col2.metric("Empty Stadiums (2020/21) Home Win Rate", f"{covid_season['Home Win %'].mean():.2f}%", 
                delta=f"{(covid_season['Home Win %'].mean() - normal_seasons['Home Win %'].mean()):.2f}%")

elif app_mode == "Elo Ratings":
    st.title("📈 Team Strength (Elo Ratings)")
    ratings, hist = compute_elo(df_matches)
    df_elo = pd.DataFrame(list(ratings.items()), columns=["Team", "Elo Rating"]).sort_values(by="Elo Rating", ascending=False)
    
    st.subheader("Top 15 Strongest Teams (Latest Calculated Elo)")
    st.dataframe(df_elo.head(15), use_container_width=True)
    
    fig = px.bar(df_elo.head(20), x="Elo Rating", y="Team", orientation='h', color='Elo Rating',
                 title="Top 20 Teams Ranked by Current Elo")
    st.plotly_chart(fig, use_container_width=True)

elif app_mode == "Season Simulator":
    st.title("🎲 Season Monte Carlo Simulator")
    st.markdown("Simulates remaining/upcoming matchday outcomes using probabilities derived from current team Elo ratings.")
    
    sel_league = st.selectbox("League to Simulate", ["1. Bundesliga", "2. Bundesliga"])
    sim_runs = st.slider("Number of Monte Carlo Simulations", 10, 200, 50)
    
    # Run simulation button
    if st.button("Run Simulation"):
        ratings, _ = compute_elo(df_matches)
        league_matches = df_matches[df_matches["league"] == sel_league]
        latest_season = league_matches["season"].max()
        season_matches = league_matches[league_matches["season"] == latest_season]
        
        # Prepare tables
        sim_results = []
        for sim in range(sim_runs):
            simulated_games = []
            for _, r in season_matches.iterrows():
                if r["is_finished"] and not pd.isna(r["goals_t1"]):
                    simulated_games.append(r)
                else:
                    # Predict based on Elo
                    e1 = ratings.get(r["team1"], 1500)
                    e2 = ratings.get(r["team2"], 1500)
                    p1 = 1 / (1 + 10 ** ((e2 - (e1 + 100)) / 400)) # Simple win probability
                    p2 = 1 - p1
                    
                    outcome = np.random.choice(["H", "A"], p=[p1, p2])
                    g1, g2 = (2, 1) if outcome == "H" else (1, 2)
                    
                    sim_row = r.copy()
                    sim_row["goals_t1"] = g1
                    sim_row["goals_t2"] = g2
                    sim_row["is_finished"] = True
                    simulated_games.append(sim_row)
                    
            df_sim = pd.DataFrame(simulated_games)
            stand = compute_standings(df_sim)
            for rank, row in stand.iterrows():
                sim_results.append({"Team": row["Team"], "Rank": rank + 1, "PTS": row["PTS"]})
                
        df_sim_results = pd.DataFrame(sim_results)
        prob_table = df_sim_results.groupby("Team")["Rank"].value_counts(normalize=True).unstack(fill_value=0) * 100
        st.subheader("Simulation Outcome Probabilities (% Chance of finishing in each position)")
        st.dataframe(prob_table.style.background_gradient(cmap="Oranges"), use_container_width=True)
