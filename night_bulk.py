"""Resumable offline decision review; derived data go in a separate SQLite file."""
from contextlib import closing, contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3

import database_manager as db
from night_math import MODEL
from night_review import review
from night_stats import selection
import store

FORMAT = 3  # Earlier jobs lost posted blinds and research before hashing.
BATCH = 32
PAGE = 50
SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs(
 job TEXT PRIMARY KEY, db_key TEXT NOT NULL, revision TEXT NOT NULL,
 config TEXT NOT NULL, cursor TEXT NOT NULL DEFAULT '',
 scanned INTEGER NOT NULL DEFAULT 0, candidates INTEGER NOT NULL DEFAULT 0,
 scored INTEGER NOT NULL DEFAULT 0, rejected INTEGER NOT NULL DEFAULT 0,
 unsupported INTEGER NOT NULL DEFAULT 0, done INTEGER NOT NULL DEFAULT 0,
 updated TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE TABLE IF NOT EXISTS results(
 job TEXT NOT NULL REFERENCES jobs(job) ON DELETE CASCADE,
 hand TEXT NOT NULL, moment INTEGER NOT NULL, scored INTEGER NOT NULL,
 loss REAL, data TEXT NOT NULL, PRIMARY KEY(job,hand,moment)
);
CREATE INDEX IF NOT EXISTS global_rank ON results(job,scored DESC,loss DESC,hand,moment);
CREATE INDEX IF NOT EXISTS jobs_archive ON jobs(db_key,updated DESC);
"""


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return sha256(canonical(value).encode()).hexdigest()


def scope(archive_id=None):
    with db.session(lease_timeout=.35) as manager:
        selected=manager.get(archive_id)
        return selected["id"], Path(selected["path"]).absolute()


def identity(archive_id, path):
    return digest([archive_id,os.path.normcase(str(path.resolve()))])


def file_state(path):
    wal=Path(str(path)+"-wal")
    try:
        extra=db.stamp(wal)
    except FileNotFoundError:
        extra=None
    return (db.stamp(path), extra if extra and extra[2]>0 else None)


@contextmanager
def sidecar():
    path=store.db_path().with_name("review-results-v1.sqlite3")
    with closing(sqlite3.connect(path,timeout=3)) as connection:
        connection.row_factory=sqlite3.Row
        if connection.execute("PRAGMA journal_mode=WAL").fetchone()[0]!="wal":
            raise RuntimeError("Review results store is unavailable")
        connection.execute("PRAGMA foreign_keys=ON")
        connection.executescript(SCHEMA)
        yield connection


def options(payload):
    options={k:payload[k] for k in ("filters","observed_action","range","assumed","complete","profile","seed","samples","odd_clockwise") if k in payload}
    filters=options.get("filters",{})
    if not isinstance(filters,dict):
        raise ValueError("Invalid archive filters")
    fields = ("date_from", "date_to", "buyin", "position", "min_bb", "max_bb",
              "level", "seats", "chosen", "bb_from", "bb_to", "research")
    options["filters"] = {k: filters[k] for k in fields if k in filters and filters[k] not in ("", None, [], {})}
    truth=options.get("complete") is True and options.get("assumed") is True
    scoring=bool(truth and options.get("range") and options.get("profile"))
    if not scoring:
        options={k:v for k,v in options.items() if k in ("filters","observed_action")}
    options["scope_version"] = FORMAT
    if len(canonical(options))>32768:
        raise ValueError("Review configuration is too large")
    return options


def revision(c,cancelled):
    hash=sha256()
    for i,rec in enumerate(c.execute("SELECT id,digest,stage,played,buyin FROM hands ORDER BY id")):
        if i%1024==0 and cancelled():
            raise ValueError("Cancelled")
        hash.update(canonical(tuple(rec)).encode()+b"\n")
    return hash.hexdigest()


def new_page(c, config, cursor, archive_id):
    filters=dict(config["filters"],stage="final")
    filters.pop("min_bb",None)
    filters.pop("max_bb",None)
    sql,args=selection(filters)
    # Keyset streaming: visit the ordered hand primary key, not a freshly
    # sorted Final scan on every batch.
    sql=sql.replace("FROM hands h JOIN players p","FROM hands h INDEXED BY sqlite_autoindex_hands_1 CROSS JOIN players p",1)
    rows=c.execute("SELECT h.id,h.raw,h.tournament,h.buyin,h.played"+sql+
        " AND h.id>? ORDER BY h.id LIMIT ?",[*args,cursor,BATCH]).fetchall()
    return dict(database_id=archive_id,rows=list(map(dict,rows)))


def total_hands(c,config):
    filters=dict(config["filters"],stage="final")
    filters.pop("min_bb",None)
    filters.pop("max_bb",None)
    sql,args=selection(filters)
    return c.execute("SELECT COUNT(*)"+sql,args).fetchone()[0]


def projected(result):
    score=result["analysis"]
    if score is None:
        result["classification"]="unscored"
        return result
    model=score["models"][0]
    sampling=model.get("sampling")
    result["classification"]=("statistically indistinguishable"
        if sampling and sampling.get("distinguishable") is False else "scored")
    # Keep reproducible model data once in job config and store compact conclusions per row.
    result["analysis"]=dict(model=score["model"],sampling=sampling,fold=model["fold"],call=model["call"],delta=model["delta"])
    return result


def metadata(row):
    return {k:row[k] for k in ("job","revision","scanned","candidates","scored","rejected","unsupported","done")}


def scan(payload, *, cancelled, report):
    archive_id,path=scope()
    db_key=identity(archive_id,path)
    config=options(payload)
    begin=file_state(path)
    if cancelled():
        raise ValueError("Cancelled")
    with closing(sqlite3.connect(db.uri(path),uri=True)) as primary, sidecar() as saved:
        from line_filters import register
        register(primary)  # Same holding, action tree and relative position functions as store.connect.
        primary.row_factory=sqlite3.Row
        primary.execute("BEGIN")
        db.inspect_db(primary)
        rev=revision(primary,cancelled)
        total=total_hands(primary,config)
        report(dict(bulk_scanned=0,bulk_total=total,bulk_candidates=0,bulk_scored=0))
        job=digest([FORMAT,MODEL,db_key,rev,config])
        with saved:
            saved.execute("INSERT OR IGNORE INTO jobs(job,db_key,revision,config) VALUES(?,?,?,?)",(job,db_key,rev,canonical(config)))
        while True:
            if cancelled():
                raise ValueError("Cancelled")
            state=saved.execute("SELECT * FROM jobs WHERE job=?",(job,)).fetchone()
            if state["done"]:
                break
            page=new_page(primary,config,state["cursor"],archive_id)
            output=review(page,config,cancelled=cancelled,score_limit=None)
            rows=page["rows"]
            if cancelled():
                raise ValueError("Cancelled")
            with saved:
                edited=saved.execute("""
                    UPDATE jobs SET cursor=?, scanned=scanned+?, candidates=candidates+?, scored=scored+?,
                       rejected=rejected+?,unsupported=unsupported+?,done=?,
                       updated=strftime('%Y-%m-%dT%H:%M:%fZ','now')
                    WHERE job=? AND cursor=? AND done=0
                    """,(rows[-1]["id"] if rows else state["cursor"],output["scanned"],
                         len(output["items"]),output["scored"],output["rejected"],output["unsupported"],
                         int(len(rows)<BATCH),job,state["cursor"]))
                if edited.rowcount!=1:
                    raise RuntimeError("Review changed in another process; reopen it")
                saved.executemany("INSERT INTO results VALUES(?,?,?,?,?,?)",((
                    job,r["id"],r["index"],int(r["loss_usd"] is not None),r["loss_usd"],canonical(projected(r)))
                    for r in output["items"]))
            state=saved.execute("SELECT * FROM jobs WHERE job=?",(job,)).fetchone()
            report(dict(bulk_scanned=state["scanned"],bulk_total=total,bulk_candidates=state["candidates"],bulk_scored=state["scored"]))
        result=dict(metadata(state),total=total)
    now_id,now_path=scope()
    now_stamp=file_state(now_path)
    if (archive_id,path)!=(now_id,now_path) or begin!=now_stamp:
        raise ValueError("Active archive changed during review; resume against the current revision")
    return dict(result,receipt=digest([job,db_key,now_stamp]))


def list_saved():
    archive_id,path=scope()
    with sidecar() as saved:
        # Do not silently resume an ambiguous old scope or delete historical work.
        records=saved.execute("""SELECT * FROM jobs WHERE db_key=?
            AND json_extract(config,'$.scope_version')=? ORDER BY updated DESC LIMIT 20""",
                              (identity(archive_id,path),FORMAT))
        return [dict(metadata(r),config=json.loads(r["config"])) for r in records]


def result_page(payload, *, archive_id=None):
    archive_id,path=scope(archive_id)
    db_key=identity(archive_id,path)
    offset=payload.get("offset",0)
    if type(offset) is not int or not 0<=offset<=10000000:
        raise ValueError("Invalid review page")
    job=payload.get("job")
    with sidecar() as saved:
        row=saved.execute("SELECT * FROM jobs WHERE job=? AND db_key=?",(job,db_key)).fetchone()
        if row is None or json.loads(row["config"]).get("scope_version") != FORMAT or payload.get("receipt")!=digest([job,db_key,file_state(path)]):
            raise ValueError("Active archive or revision changed; resume the review")
        rows=saved.execute("""SELECT data FROM results WHERE job=?
            ORDER BY scored DESC,loss DESC,hand,moment LIMIT ? OFFSET ?""",(job,PAGE+1,offset)).fetchall()
        return dict(metadata(row),items=[json.loads(r[0]) for r in rows[:PAGE]],
                    next_offset=offset+PAGE if len(rows)>PAGE else None,offset=offset)
