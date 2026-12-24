import numpy as np
from src.model import expected,poisson_probs,update,brier

def test_equal_expected():assert expected(1500,1500,0)==.5
def test_home_bonus():assert expected(1500,1500,65)>.5
def test_stronger():assert expected(1600,1500)>expected(1500,1600)
def test_prob_sum():assert abs(sum(poisson_probs(1500,1500)[:3])-1)<1e-9
def test_positive_goals():assert min(poisson_probs(1500,1500)[3:5])>0
def test_grid_sum():assert abs(poisson_probs(1500,1500)[5].sum()-1)<1e-9
def test_winner_rises():assert update(1500,1500,2,0)[0]>1500
def test_loser_falls():assert update(1500,1500,2,0)[1]<1500
def test_zero_brier():assert brier([[1,0,0]],[0])==0
def test_bad_brier():assert brier([[0,1,0]],[0])==2
def test_no_leakage_update():
    before=poisson_probs(1500,1500)[:3]
    update(1500,1500,4,0)
    assert before==poisson_probs(1500,1500)[:3]
