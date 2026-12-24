# Run pipeline
import argparse,json,os,time
from pathlib import Path
import requests
from dotenv import load_dotenv
from sqlalchemy import create_engine,text
from src.model import poisson_probs,update,brier
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
RAW=ROOT/'data/raw'

def fetch(mode,offline=False):
    RAW.mkdir(parents=True,exist_ok=True)
    for league in ('bl1','bl2'):
        for season in range(2010,2026):
            file=RAW/f'{league}_{season}.json'
            if offline: 
                if not file.exists(): raise FileNotFoundError(file)
                continue
            if mode=='incremental' and file.exists() and season<2025: continue
            try:
                r=requests.get(f'https://api.openligadb.de/getmatchdata/{league}/{season}',timeout=35);r.raise_for_status()
                data=r.json()
                if not isinstance(data,list): raise ValueError('Expected match list')
                file.write_text(json.dumps(data));time.sleep(1)
            except Exception:
                if not file.exists(): raise
                print('Using cached data for',file)

def final_score(m):
    results=m.get('matchResults') or []
    # OpenLigaDB final resultTypeID=2; do not confuse halftime with final.
    finals=[r for r in results if r.get('resultTypeID')==2]
    if not finals:return None,None
    r=finals[-1];return r.get('pointsTeam1'),r.get('pointsTeam2')

def parse():
    teams={}; matches=[]
    for file in sorted(RAW.glob('bl*_*.json')):
        league,season=file.stem.split('_');season=int(season)
        for m in json.loads(file.read_text()):
            if not m.get('team1') or not m.get('team2') or not m.get('group'):continue
            h,a=m['team1'],m['team2']
            for t in (h,a):teams[t['teamId']]=t.get('teamName') or str(t['teamId'])
            hg,ag=final_score(m)
            matches.append(dict(match_id=m['matchID'],league=league,season=season,matchday=m['group'].get('groupOrderID') or 0,kickoff=m.get('matchDateTimeUTC') or None,home_id=h['teamId'],away_id=a['teamId'],home_goals=hg,away_goals=ag,finished=bool(m.get('matchIsFinished')) and hg is not None and ag is not None,attendance=m.get('numberOfViewers')))
    return teams,matches

def load(engine,teams,matches):
    with engine.begin() as c:
        for tid,name in teams.items():c.execute(text('INSERT INTO dim_team VALUES (:id,:name) ON CONFLICT(team_id) DO UPDATE SET team_name=excluded.team_name'),dict(id=tid,name=name))
        for m in matches:
            c.execute(text("""INSERT INTO fact_match(match_id,league,season,matchday,kickoff,home_id,away_id,home_goals,away_goals,finished,attendance) VALUES (:match_id,:league,:season,:matchday,:kickoff,:home_id,:away_id,:home_goals,:away_goals,:finished,:attendance) ON CONFLICT(match_id) DO UPDATE SET league=excluded.league,season=excluded.season,matchday=excluded.matchday,kickoff=excluded.kickoff,home_id=excluded.home_id,away_id=excluded.away_id,home_goals=excluded.home_goals,away_goals=excluded.away_goals,finished=excluded.finished,attendance=excluded.attendance"""),m)

def model(engine,matches):
    ratings={};rows=[];pred=[]
    for m in sorted(matches,key=lambda x:(x['kickoff'] or '9999',x['match_id'])):
        if not m['finished'] or m['home_goals'] is None:continue
        h,a=m['home_id'],m['away_id'];rh=ratings.get(h,1500.);ra=ratings.get(a,1500.)
        ph,pd,pa,lh,la,_=poisson_probs(rh,ra)
        split='train' if m['season']<=2018 else 'test'
        pred.append(dict(match_id=m['match_id'],p_home=ph,p_draw=pd,p_away=pa,lambda_home=lh,lambda_away=la,split=split))
        nh,na=update(rh,ra,m['home_goals'],m['away_goals'])
        rows.extend([dict(match_id=m['match_id'],team_id=h,rating_before=rh,rating_after=nh,k_factor=20),dict(match_id=m['match_id'],team_id=a,rating_before=ra,rating_after=na,k_factor=20)])
        ratings[h]=nh;ratings[a]=na
    with engine.begin() as c:
        for r in rows:c.execute(text('INSERT INTO elo_rating VALUES (:match_id,:team_id,:rating_before,:rating_after,:k_factor) ON CONFLICT(match_id,team_id) DO UPDATE SET rating_before=excluded.rating_before,rating_after=excluded.rating_after'),r)
        for r in pred:c.execute(text('INSERT INTO model_predictions VALUES (:match_id,:p_home,:p_draw,:p_away,:lambda_home,:lambda_away,:split) ON CONFLICT(match_id) DO UPDATE SET p_home=excluded.p_home,p_draw=excluded.p_draw,p_away=excluded.p_away,lambda_home=excluded.lambda_home,lambda_away=excluded.lambda_away,split=excluded.split'),r)
    return ratings

def simulate(engine,matches,ratings,n=10000):
    rng=np.random.default_rng(42)
    for league in ('bl1','bl2'):
        for season in range(2010,2026):
            subset=[m for m in matches if m['league']==league and m['season']==season]
            if not subset:continue
            days=[m['matchday'] for m in subset if m['finished']]
            day=max(days,default=0)
            teams=sorted({t for m in subset for t in (m['home_id'],m['away_id'])});idx={t:i for i,t in enumerate(teams)}
            pts=np.zeros((n,len(teams)));gd=np.zeros_like(pts)
            for m in subset:
                hi,ai=idx[m['home_id']],idx[m['away_id']]
                if m['finished'] and m['home_goals'] is not None:
                    hg=np.full(n,m['home_goals']);ag=np.full(n,m['away_goals'])
                else:
                    _,_,_,lh,la,_=poisson_probs(ratings.get(m['home_id'],1500),ratings.get(m['away_id'],1500))
                    hg=rng.poisson(lh,n);ag=rng.poisson(la,n)
                pts[:,hi]+=np.where(hg>ag,3,np.where(hg==ag,1,0));pts[:,ai]+=np.where(ag>hg,3,np.where(hg==ag,1,0))
                gd[:,hi]+=hg-ag;gd[:,ai]+=ag-hg
            order=np.argsort(-(pts*1000+gd),axis=1,kind='stable')
            ranks=np.empty_like(order);ranks[np.arange(n)[:,None],order]=np.arange(len(teams))[None,:]
            with engine.begin() as c:
                for t,i in idx.items():
                    c.execute(text("""INSERT INTO sim_results VALUES (:league,:season,:day,:team,:ep,:title,:top4,:rel,:n) ON CONFLICT(league,season,matchday,team_id) DO UPDATE SET expected_points=excluded.expected_points,p_title=excluded.p_title,p_top4=excluded.p_top4,p_relegation=excluded.p_relegation,n_sims=excluded.n_sims"""),dict(league=league,season=season,day=day,team=t,ep=float(pts[:,i].mean()),title=float(np.mean(ranks[:,i]==0)),top4=float(np.mean(ranks[:,i]<4)),rel=float(np.mean(ranks[:,i]>=len(teams)-3)),n=n))

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--mode',choices=['full','incremental'],default='incremental');ap.add_argument('--offline',action='store_true');args=ap.parse_args()
    load_dotenv(ROOT/'.env');url=os.getenv('DATABASE_URL');
    if not url:raise RuntimeError('Copy .env.example to .env and set DATABASE_URL')
    engine=create_engine(url)
    with engine.begin() as c:c.execute(text((ROOT/'sql/01_schema.sql').read_text()))
    with engine.begin() as c:run=c.execute(text("INSERT INTO etl_run_log(step,status) VALUES ('pipeline','RUNNING') RETURNING run_id")).scalar()
    try:
        fetch(args.mode,args.offline);teams,matches=parse();load(engine,teams,matches)
        ratings=model(engine,matches);simulate(engine,matches,ratings)
        with engine.begin() as c:
            checks={'has_matches':len(matches)>0,'no_self_matches':all(m['home_id']!=m['away_id'] for m in matches),'unique_ids':len({m['match_id'] for m in matches})==len(matches),'nonnegative_goals':all(m['home_goals'] is None or m['home_goals']>=0 for m in matches),'nonnegative_away':all(m['away_goals'] is None or m['away_goals']>=0 for m in matches),'valid_leagues':all(m['league'] in ('bl1','bl2') for m in matches),'valid_seasons':all(2010<=m['season']<=2025 for m in matches),'valid_matchday':all(1<=m['matchday']<=34 for m in matches),'teams_present':all(m['home_id'] in teams and m['away_id'] in teams for m in matches),'finished_has_scores':all(not m['finished'] or m['home_goals'] is not None for m in matches),'nonnegative_attendance':all(m['attendance'] is None or m['attendance']>=0 for m in matches),'has_teams':len(teams)>0}
            for name,passed in checks.items():c.execute(text('INSERT INTO dq_results(run_id,rule_name,severity,passed,failed_rows) VALUES (:run,:name,'ERROR',:passed,:failed)'),dict(run=run,name=name,passed=passed,failed=int(not passed)))
            if not all(checks.values()):raise ValueError('Data quality failure')
            c.execute(text("UPDATE etl_run_log SET finished_at=now(),status='SUCCESS',rows_loaded=:n WHERE run_id=:run"),dict(n=len(matches),run=run))
    except Exception as e:
        with engine.begin() as c:c.execute(text("UPDATE etl_run_log SET finished_at=now(),status='FAILED',error_message=:err WHERE run_id=:run"),dict(err=str(e),run=run))
        raise
if __name__=='__main__':main()
