"""Corpus black-box oracle tests: rotate numbered seats, rename actors, relabel suits, scale chip unit."""
import re,sys
from itertools import groupby
from rawhh import parse
from pokerstats import calc
def scale_line(l):
    n=lambda s:str(3*int(s.replace(',','')))
    if l.startswith('Poker Hand'):
        return re.sub(r'(Level\w*\()([\d,]+)/([\d,]+)\(([\d,]+)\)',lambda m:m[1]+n(m[2])+'/'+n(m[3])+'('+n(m[4])+')',l)
    if l.startswith("Uncalled bet "):return re.sub(r'\(([\d,]+)\)',lambda m:'('+n(m[1])+')',l)
    if ' collected ' in l:return re.sub(r'( collected )([\d,]+)',lambda m:m[1]+n(m[2]),l)
    if re.search(r': (?:posts |raises |bets |calls )',l):
        leader,v=l.split(': ',1);return leader+': '+re.sub(r'[\d,]+',lambda m:n(m[0]),v)
    if re.match(r'^Seat \d+: .+? \([\d,]+ in chips\)$',l):return re.sub(r'\(([\d,]+) in chips\)',lambda m:'('+n(m[1])+' in chips)',l)
    if l.startswith('Total pot '):return re.sub(r'\b[\d,]+\b',lambda m:n(m[0]),l)
    return l

def verify(raw):
    a=parse(raw);m={p:'Alias'+chr(65+i) for i,p in enumerate(a.start)}
    names=re.compile(r'(?<!\w)(?:'+'|'.join(map(re.escape,sorted(m,key=len,reverse=True)))+r')(?!\w)')
    trans=str.maketrans('cdhs','dshc');pm=lambda mt:mt[1]+mt[2].translate(trans)
    shift=lambda n: str(1+(int(n)-1+3)%a.nmax)
    ll=[]
    for l in raw.splitlines():
        l=scale_line(l)
        l=names.sub(lambda z:m[z[0]],l)
        l=re.sub(r'\b([2-9TJQKA])([cdhs])\b',pm,l)
        l=re.sub(r'(Seat #?)(\d+)',lambda z:z[1]+shift(z[2]),l)
        ll.append(l)
    b=parse('\n'.join(ll))
    assert {m[p]:pos for p,pos in a.pos.items()}==b.pos,(a.id,'rotated seats')
    assert {(m[p],k):v for (p,k),v in calc(a).items()}==calc(b),(a.id,'event metamorphism')
    for s,xx in a.actions.items():
        yy=b.actions[s];assert len(xx)==len(yy)
        for x,y in zip(xx,yy):
            assert m[x.who]==y.who and x.cost*3==y.cost and x.pot*3==y.pot and x.raisable==y.raisable,(a.id,s,'decision')
def main(path,step=1):
    raw=open(path,encoding='utf-8-sig').read();ii=0
    for i,hand in enumerate(re.split(r'(?m)(?=^Poker Hand #)',raw)[1:]):
        if i%step==0:verify(hand);ii+=1
    print(f'{ii} independent HH transformations passed; stride {step}')
if __name__=='__main__':main(sys.argv[1],int(sys.argv[2]) if len(sys.argv)>2 else 1)
