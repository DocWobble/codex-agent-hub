import json
import os
import sqlite3
from pathlib import Path

STATE = Path(os.environ.get('CODEX_HUB_HOME', str(Path.home()/'.local/share/codex-hub')))

def connect():
    STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(STATE, 0o700)
    c = sqlite3.connect(STATE/'history.sqlite', timeout=60)
    c.row_factory = sqlite3.Row
    c.executescript('''
    PRAGMA journal_mode=WAL;
    PRAGMA busy_timeout=60000;
    CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY,value TEXT);
    CREATE TABLE IF NOT EXISTS sources(path TEXT PRIMARY KEY,kind TEXT,size INTEGER,mtime INTEGER,offset INTEGER DEFAULT 0,context TEXT DEFAULT '{}',status TEXT,error TEXT,last_seen TEXT);
    CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY,profile TEXT,session TEXT,turn TEXT,ts TEXT,kind TEXT,model TEXT,effort TEXT,cwd TEXT,tool TEXT,action TEXT,outcome TEXT,duration REAL,raw TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS project_roots(root TEXT PRIMARY KEY,repository TEXT,origin TEXT);
    CREATE TABLE IF NOT EXISTS command_classifications(event TEXT,version INTEGER,source TEXT,parse_status TEXT,details TEXT,PRIMARY KEY(event,version));
    CREATE TABLE IF NOT EXISTS classification_history(event TEXT,version INTEGER,action TEXT,outcome TEXT,PRIMARY KEY(event,version));
    CREATE INDEX IF NOT EXISTS classification_history_action ON classification_history(version,action,event);
    CREATE TABLE IF NOT EXISTS command_projection_turns(profile TEXT,session TEXT,turn TEXT,PRIMARY KEY(profile,session,turn));
    CREATE TABLE IF NOT EXISTS identities(event TEXT PRIMARY KEY,operation TEXT);
    CREATE INDEX IF NOT EXISTS identities_operation ON identities(operation);
    CREATE TABLE IF NOT EXISTS refs(event TEXT,path TEXT,offset INTEGER,line INTEGER,PRIMARY KEY(path,offset));
    CREATE TABLE IF NOT EXISTS paths(event TEXT,path TEXT,operation TEXT,PRIMARY KEY(event,path,operation));
    CREATE TABLE IF NOT EXISTS requests(id TEXT PRIMARY KEY,event TEXT,profile TEXT,session TEXT,turn TEXT,ts TEXT,model TEXT,effort TEXT,cwd TEXT,input INTEGER,cached INTEGER,output INTEGER,reasoning INTEGER,basis TEXT);
    CREATE TABLE IF NOT EXISTS sessions(id TEXT,profile TEXT,cwd TEXT,parent TEXT,role TEXT,title TEXT,raw TEXT,PRIMARY KEY(profile,id));
    CREATE TABLE IF NOT EXISTS digests(profile TEXT DEFAULT 'local',workspace TEXT,session TEXT,turn TEXT,ts TEXT,summary TEXT,tags TEXT,vocabulary INTEGER,source TEXT,PRIMARY KEY(workspace,session,turn));
    CREATE TABLE IF NOT EXISTS digest_versions(id TEXT PRIMARY KEY,workspace TEXT,session TEXT,turn TEXT,ts TEXT,raw TEXT);
    CREATE TABLE IF NOT EXISTS quotas(event TEXT PRIMARY KEY,profile TEXT,account TEXT,ts TEXT,limit_id TEXT,raw TEXT);
    CREATE TABLE IF NOT EXISTS projections(id TEXT PRIMARY KEY,source TEXT,table_name TEXT,raw TEXT);
    CREATE INDEX IF NOT EXISTS events_scope ON events(session,turn,ts);
    CREATE INDEX IF NOT EXISTS events_action ON events(action,session,ts);
    CREATE INDEX IF NOT EXISTS events_time ON events(ts);
    CREATE INDEX IF NOT EXISTS paths_path ON paths(path);
    CREATE INDEX IF NOT EXISTS requests_scope ON requests(session,turn,ts);
    CREATE INDEX IF NOT EXISTS requests_time ON requests(ts);
    CREATE VIRTUAL TABLE IF NOT EXISTS search USING fts5(event UNINDEXED, text, tokenize='unicode61');
    ''')
    c.execute("INSERT OR IGNORE INTO meta VALUES('schema','1')")
    c.commit()
    return c

def dumps(x):
    return json.dumps(x, ensure_ascii=False, separators=(',', ':'), default=lambda b: {'bytes_hex':b.hex()} if isinstance(b,bytes) else str(b))
