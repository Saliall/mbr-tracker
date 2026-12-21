"""Posted big-blind bounds, in chips, shared by archive-facing read queries."""
import re


def posted_bounds(low=None,high=None):
    def value(x):
        if x is None or x=='':return None
        if type(x) is int and x>0:return x
        if isinstance(x,str) and re.fullmatch(r'[0-9]{1,9}',x) and int(x)>0:return int(x)
        raise ValueError('Invalid big blind bound')
    lo,hi=value(low),value(high)
    if lo is not None and hi is not None and lo>hi:
        raise ValueError('Invalid big blind range')
    terms=[]
    for op,n in (('>=',lo),('<=',hi)):
        if n is not None:terms.append(('h.bb'+op+'?',n))
    return terms
