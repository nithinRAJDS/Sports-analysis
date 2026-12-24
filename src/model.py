import numpy as np
from math import factorial

def expected(rh, ra, bonus=65):
    return 1/(1+10**((ra-rh-bonus)/400))

def poisson_probs(rh, ra, bonus=65, max_goals=10):
    strength=np.clip((rh-ra+bonus)/400,-2,2)
    lh=float(np.clip(1.4*np.exp(strength*.45),.2,4.5))
    la=float(np.clip(1.1*np.exp(-strength*.45),.2,4.5))
    a=np.arange(max_goals+1)
    hp=np.exp(-lh)*lh**a/np.array([factorial(int(x)) for x in a])
    ap=np.exp(-la)*la**a/np.array([factorial(int(x)) for x in a])
    grid=np.outer(hp,ap);grid/=grid.sum()
    return float(np.tril(grid,-1).sum()),float(np.trace(grid)),float(np.triu(grid,1).sum()),lh,la,grid

def brier(probs, outcomes):
    probs=np.asarray(probs); outcomes=np.asarray(outcomes)
    return float(np.mean(np.sum((probs-np.eye(3)[outcomes])**2,axis=1)))

def update(rh,ra,hg,ag,k=20,bonus=65):
    actual=1 if hg>ag else .5 if hg==ag else 0
    delta=k*np.log1p(abs(hg-ag))*(actual-expected(rh,ra,bonus))
    return rh+delta,ra-delta
