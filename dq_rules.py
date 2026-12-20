# dq_rules.py
import pandas as pd

def run_data_quality_checks(df: pd.DataFrame) -> dict:
    """Basic DQ validations on matches dataframe"""
    results = {}
    results['missing_match_ids'] = df['match_id'].isnull().sum() == 0
    results['valid_goals'] = df[df['is_finished']][['goals_t1', 'goals_t2']].isnull().sum().sum() == 0
    results['unique_matches'] = df['match_id'].is_unique
    return results
