"""Model-neutral local context, isolated by profile; no executable model output."""
import sqlite3
import json
from pathlib import Path

class ContextStore:
    def __init__(self, path):
        self.db = sqlite3.connect(Path(path))
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS profiles (
          id TEXT PRIMARY KEY, settings TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS records (
          profile TEXT NOT NULL, identity TEXT NOT NULL,
          signature TEXT NOT NULL, label TEXT NOT NULL, provider TEXT NOT NULL,
          PRIMARY KEY(profile, identity));
        CREATE TABLE IF NOT EXISTS aliases (
          profile TEXT NOT NULL, phrase TEXT NOT NULL, target TEXT NOT NULL,
          PRIMARY KEY(profile, phrase));
        """)
    def save_profile(self, profile, settings):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO profiles VALUES (?,?)",
                            (profile,json.dumps(settings)))
    def load_profile(self, profile):
        row=self.db.execute("SELECT settings FROM profiles WHERE id=?",(profile,)).fetchone()
        return json.loads(row[0]) if row else None
    def replace_records(self, profile, rows):
        with self.db:
            self.db.execute("DELETE FROM records WHERE profile=?",(profile,))
            self.db.executemany("INSERT INTO records VALUES (?,?,?,?,?)",
                                ((profile,*row) for row in rows))
    def remember_alias(self, profile, phrase, target):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO aliases VALUES (?,?,?)",
                            (profile,phrase.strip().casefold(),target))
    def context(self, profile, query, limit=20):
        limit=max(1,min(int(limit),100))
        phrase=query.strip().casefold()
        alias=self.db.execute("SELECT target FROM aliases WHERE profile=? AND phrase=?",
                              (profile,phrase)).fetchone()
        term=alias[0] if alias else query.strip()
        rows=self.db.execute("""SELECT identity,signature,label,provider FROM records
          WHERE profile=? AND (instr(lower(label),lower(?))>0 OR
          instr(lower(identity),lower(?))>0 OR lower(signature)=lower(?))
          ORDER BY label,identity LIMIT ?""",(profile,term,term,term,limit))
        return [dict(zip(("identity","signature","label","provider"),row)) for row in rows]
    def close(self):
        self.db.close()
