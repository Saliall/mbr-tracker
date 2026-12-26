"""Local NLHE mixed policy. Each physical combo has integer action frequencies.
One unit is 0.000001 percentage point; no implicit normalization."""
from decimal import Decimal, InvalidOperation
import json,re
from functools import lru_cache
from night_ranges import DEALS,DECK,IDS,BY_CLASS,label
from range_lab import expand,combo_name
import range_library

UNIT=100_000_000
KEYS=frozenset(combo_name(p) for p in DEALS)
ID=re.compile(r'[A-Za-z0-9_-]{1,64}\Z')
COLOR=re.compile(r'#[0-9a-fA-F]{6}\Z')
NUMBER=re.compile(r'\d+(?:\.\d+)?%?\Z')
@lru_cache(maxsize=1)
def model():
    return {c:[combo_name(p) for p in ps] for c,ps in BY_CLASS.items()}

def blank():
    return {'version':1,'actions':[{'id':'fold','name':'Fold','color':'#515d70'}, {'id':'call','name':'Call','color':'#43a478'}, {'id':'raise','name':'Raise 2 BB','color':'#d25a62'}, {'id':'allin','name':'All-in','color':'#e0a149'}], 'combos':{},'notes':'','context':{}}

def validate(d):
    if not isinstance(d,dict) or set(d)!={'version','actions','combos','notes','context'} or type(d['version']) is not int or d['version']!=1:raise ValueError('Invalid strategy schema')
    if not isinstance(d['actions'],list) or not 1<=len(d['actions'])<=32:raise ValueError('Invalid strategy actions')
    ids=set()
    for a in d['actions']:
        if not isinstance(a,dict) or set(a)!={'id','name','color'} or not isinstance(a['id'],str) or not ID.fullmatch(a['id']) or a['id'] in ids or not isinstance(a['name'],str) or not a['name'].strip() or len(a['name'])>80 or not isinstance(a['color'],str) or not COLOR.fullmatch(a['color']):raise ValueError('Invalid strategy action')
        ids.add(a['id'])
    if not isinstance(d['combos'],dict) or len(d['combos'])>1326:raise ValueError('Invalid strategy combinations')
    for k,row in d['combos'].items():
        if k not in KEYS or not isinstance(row,dict) or not row or any(a not in ids or type(v) is not int or not 0<v<=UNIT for a,v in row.items()) or sum(row.values())>UNIT:raise ValueError('Invalid or overfilled combo: '+str(k)[:12])
    if not isinstance(d['notes'],str) or len(d['notes'])>50000 or not isinstance(d['context'],dict) or len(d['context'])>32 or any(not isinstance(k,str) or len(k)>80 or not isinstance(v,str) or len(v)>2000 for k,v in d['context'].items()):raise ValueError('Invalid strategy metadata')
    return d

def validate_text(text):
    if not isinstance(text,str) or len(text)>2_000_000:raise ValueError('Invalid strategy text')
    def strict(pairs):
        out={}
        for k,v in pairs:
            if k in out:raise ValueError('Duplicate strategy field')
            out[k]=v
        return out
    d=json.loads(text,object_pairs_hook=strict)
    validate(d)
    return json.dumps(d,ensure_ascii=False,separators=(',',':'))

def exact_frequency(raw,mode):
    if not NUMBER.fullmatch(raw) or len(raw)>40:raise ValueError('Invalid frequency')
    if mode=='fraction' and raw.endswith('%'):raise ValueError('Fraction format does not accept percent suffix')
    try:
        # Decimal exact conversion via tuple, independent of context rounding.
        value=Decimal(raw.rstrip('%'))
        n,den=value.as_integer_ratio()
        scaled=n*(UNIT if mode=='fraction' else UNIT//100)
        if scaled%den:raise ValueError('Frequency exceeds supported precision (6 decimal places in percent)')
        u=scaled//den
    except (InvalidOperation,OverflowError):raise ValueError('Invalid frequency') from None
    if not 0<=u<=UNIT:raise ValueError('Frequency must be within 0–100%')
    return u

def parse_action(text,mode='percent'):
    if mode not in ('percent','fraction') or not isinstance(text,str) or len(text)>100000:raise ValueError('Invalid range format')
    classes={};specific={}
    for token in re.split(r'[,;\s]+',text.strip()):
        if not token:continue
        key,sep,raw=token.partition(':');u=exact_frequency(raw,mode) if sep else UNIT
        if len(key)==4:
            cards=[key[i].upper()+key[i+1].lower() for i in (0,2)]
            if all(c in IDS for c in cards):
                if cards[0]==cards[1]:raise ValueError('Duplicate card')
                specific[combo_name(tuple(sorted(map(IDS.__getitem__,cards))))]=u;continue
        if key.lower()=='random':classes.update(dict.fromkeys(BY_CLASS,u))
        else:
            for c in expand(key):classes[c]=u
    return {k:u for p in DEALS if (u:=specific.get(k:=combo_name(p),classes.get(label(p),0)))>0}

def command(db,payload):
    # Reuse physical model and transactional range archive infrastructure;
    # strategy documents use their own codec and isolated SQLite DB.
    action=payload.get('action')
    if isinstance(action,str) and action.startswith('study_'):
        import training_store
        return training_store.command(db,payload)
    if action=='model':return model()
    if action=='parse':return parse_action(payload.get('text'),payload.get('mode','percent'))
    if action=='new':
        payload={**payload,'action':'range_save','text':json.dumps(blank())}
    return range_library.command(db,payload,validator=validate_text,format_id='mbr-strategy',allow_txt=False,max_bytes=256*1024*1024,max_depth=64)
