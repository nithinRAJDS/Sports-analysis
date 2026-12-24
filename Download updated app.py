import os
import pandas as pd
import streamlit as st
import plotly.express as px
from sqlalchemy import create_engine,text
from dotenv import load_dotenv
from src.model import poisson_probs,brier
load_dotenv()
st.set_page_config(page_title='Bundesliga Intelligence',page_icon='⚽',layout='wide')
st.title('⚽ Bundesliga Match Intelligence')
@st.cache_resource
def engine():
    """Read the connection from local .env or Streamlit Cloud Secrets."""
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        try:
            database_url = st.secrets.get("https://api.openligadb.de/getmatchdata/bl1/2024")
        except (FileNotFoundError, KeyError):
            database_url = None
    if not database_url:
        st.error("Database configuration missing: DATABASE_URL")
        st.info("In Streamlit Cloud, open App settings > Secrets and add: "
                'DATABASE_URL = "https://api.openligadb.de/getmatchdata/bl1/2024"')
        st.stop()
    if "localhost" in database_url or "127.0.0.1" in database_url:
        st.warning("This database URL uses localhost. Streamlit Cloud needs "
                   "a remotely reachable PostgreSQL database, not your laptop's localhost.")
    return create_engine(database_url, pool_pre_ping=True)

@st.cache_data(ttl=300)
def query(sql,params=None):return pd.read_sql(text(sql),engine(),params=params or {})
try:
    opts=query('SELECT DISTINCT league,season FROM fact_match ORDER BY league,season DESC')
except Exception as exc:
    st.error("Could not connect to PostgreSQL or read the required tables.")
    st.caption(f"Technical details: {type(exc).__name__}: {exc}")
    st.info("Check Streamlit Cloud Secrets, the remote database connection, and "
            "whether you ran the pipeline against that same database.")
    st.stop()
if opts.empty:st.warning('No matches loaded');st.stop()
league=st.sidebar.selectbox('League',sorted(opts.league.unique()))
seasons=sorted(opts.loc[opts.league==league,'season'].unique(),reverse=True)
season=int(st.sidebar.selectbox('Season start year',seasons))
page=st.sidebar.radio('Page',['Overview','Time Machine','Team Profile','Match Predictor','Title Race','Home Advantage','Model Report','Data Health'])
base=query("""SELECT m.*,h.team_name home_name,a.team_name away_name FROM fact_match m JOIN dim_team h ON h.team_id=m.home_id JOIN dim_team a ON a.team_id=m.away_id WHERE league=:l AND season=:s ORDER BY matchday,kickoff""",{'l':league,'s':season})
finished=base[base.finished & base.home_goals.notna() & base.away_goals.notna()].copy()
if page=='Overview':
    c1,c2,c3=st.columns(3);c1.metric('Fixtures',len(base));c2.metric('Finished',len(finished));c3.metric('Goals',int((finished.home_goals+finished.away_goals).sum()))
    st.dataframe(base[['matchday','home_name','away_name','home_goals','away_goals','finished']],use_container_width=True)
elif page=='Time Machine':
    day=st.slider('Through matchday',1,34,34)
    games=finished[finished.matchday<=day];records={}
    for m in games.itertuples():
        for tid,name,gf,ga in [(m.home_id,m.home_name,m.home_goals,m.away_goals),(m.away_id,m.away_name,m.away_goals,m.home_goals)]:
            r=records.setdefault(tid,{'Team':name,'P':0,'W':0,'D':0,'L':0,'GF':0,'GA':0,'Pts':0})
            r['P']+=1;r['GF']+=gf;r['GA']+=ga;r['W']+=int(gf>ga);r['D']+=int(gf==ga);r['L']+=int(gf<ga);r['Pts']+=3 if gf>ga else 1 if gf==ga else 0
    table=pd.DataFrame(records.values())
    if not table.empty:
        table['GD']=table.GF-table.GA;st.dataframe(table.sort_values(['Pts','GD','GF'],ascending=False).reset_index(drop=True),use_container_width=True)
elif page=='Team Profile':
    names=pd.concat([base[['home_id','home_name']].rename(columns={'home_id':'id','home_name':'name'}),base[['away_id','away_name']].rename(columns={'away_id':'id','away_name':'name'})]).drop_duplicates()
    if not names.empty:
        name=st.selectbox('Team',names.name.tolist());tid=int(names.loc[names.name==name,'id'].iloc[0]);history=query("""SELECT m.kickoff,e.rating_after,m.season FROM elo_rating e JOIN fact_match m ON m.match_id=e.match_id WHERE e.team_id=:id ORDER BY m.kickoff""",{'id':tid})
        if not history.empty:st.plotly_chart(px.line(history,x='kickoff',y='rating_after',title='Historical Elo rating'),use_container_width=True)
        st.dataframe(base[(base.home_id==tid)|(base.away_id==tid)].tail(10),use_container_width=True)
elif page=='Match Predictor':
    teams=pd.concat([base[['home_id','home_name']].rename(columns={'home_id':'id','home_name':'name'}),base[['away_id','away_name']].rename(columns={'away_id':'id','away_name':'name'})]).drop_duplicates()
    if len(teams)<2:st.info('Not enough teams')
    else:
        h=st.selectbox('Home team',teams.name.tolist());a=st.selectbox('Away team',[x for x in teams.name if x!=h]);hid=int(teams.loc[teams.name==h,'id'].iloc[0]);aid=int(teams.loc[teams.name==a,'id'].iloc[0])
        r=query('SELECT team_id,rating_after FROM elo_rating ORDER BY match_id')
        latest=r.drop_duplicates('team_id',keep='last').set_index('team_id').rating_after if not r.empty else pd.Series(dtype=float)
        ph,pd,pa,lh,la,grid=poisson_probs(float(latest.get(hid,1500)),float(latest.get(aid,1500)))
        c1,c2,c3=st.columns(3);c1.metric('Home win',f'{ph:.1%}');c2.metric('Draw',f'{pd:.1%}');c3.metric('Away win',f'{pa:.1%}')
        st.caption(f'Expected goals: {lh:.2f} vs {la:.2f}. Heuristic Poisson model, not calibrated.')
        st.plotly_chart(px.imshow(grid[:7,:7],labels={'x':'Away goals','y':'Home goals','color':'Probability'},title='Scoreline probability'),use_container_width=True)
elif page=='Title Race':
    sim=query("""SELECT t.team_name,s.* FROM sim_results s JOIN dim_team t ON t.team_id=s.team_id WHERE league=:l AND season=:s ORDER BY p_title DESC""",{'l':league,'s':season})
    if sim.empty:st.info('Run pipeline to generate simulations')
    else:
        st.caption('Simulation uses available results and approximate Poisson parameters. Historical snapshots are not stored.')
        st.dataframe(sim[['team_name','expected_points','p_title','p_top4','p_relegation','n_sims']],use_container_width=True)
        st.plotly_chart(px.bar(sim.head(12),x='team_name',y='p_title',title='Title probabilities'),use_container_width=True)
elif page=='Home Advantage':
    hist=query("""SELECT season,AVG(CASE WHEN home_goals>away_goals THEN 1.0 ELSE 0 END) home_win_rate,COUNT(*) matches FROM fact_match WHERE league=:l AND finished AND home_goals IS NOT NULL GROUP BY season ORDER BY season""",{'l':league})
    st.plotly_chart(px.line(hist,x='season',y='home_win_rate',markers=True,title='Home win rate by season'),use_container_width=True)
    st.caption('Attendance NULL means unknown, not necessarily an empty stadium.')
elif page=='Model Report':
    test=query("""SELECT p.*,m.home_goals,m.away_goals FROM model_predictions p JOIN fact_match m ON m.match_id=p.match_id WHERE p.split='test' AND m.finished""")
    if test.empty:st.info('No test predictions yet')
    else:
        outcome=test.apply(lambda x:0 if x.home_goals>x.away_goals else 1 if x.home_goals==x.away_goals else 2,axis=1)
        st.metric('Test multiclass Brier score',f'{brier(test[["p_home","p_draw","p_away"]].to_numpy(),outcome.to_numpy()):.4f}')
        st.caption('2019 onward held out chronologically; model parameters are illustrative defaults, not optimized.')
elif page=='Data Health':
    st.subheader('Recent pipeline runs');st.dataframe(query('SELECT * FROM etl_run_log ORDER BY run_id DESC LIMIT 20'),use_container_width=True)
    st.subheader('Data quality checks');st.dataframe(query('SELECT * FROM dq_results ORDER BY check_id DESC LIMIT 50'),use_container_width=True)
