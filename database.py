import sqlite3
from datetime import datetime
from typing import Optional
from config import Config

def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(Config.DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn

def init_db():
    conn = get_connection()
    cur = conn.cursor()
    cur.executescript("""
        CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, username TEXT, first_name TEXT, language TEXT DEFAULT 'en', joined_at TEXT DEFAULT (datetime('now')), is_premium INTEGER DEFAULT 0, premium_until TEXT, notify INTEGER DEFAULT 1);
        CREATE TABLE IF NOT EXISTS predictions (id INTEGER PRIMARY KEY AUTOINCREMENT, sport TEXT NOT NULL, league TEXT, home_team TEXT NOT NULL, away_team TEXT NOT NULL, prediction TEXT NOT NULL, odds REAL, confidence REAL, status TEXT DEFAULT 'pending', result TEXT, match_date TEXT, created_at TEXT DEFAULT (datetime('now')), is_vip INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS user_bets (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, prediction_id INTEGER NOT NULL, placed_at TEXT DEFAULT (datetime('now')), FOREIGN KEY (user_id) REFERENCES users(user_id), FOREIGN KEY (prediction_id) REFERENCES predictions(id));
        CREATE TABLE IF NOT EXISTS alerts (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, team_name TEXT NOT NULL, created_at TEXT DEFAULT (datetime('now')), FOREIGN KEY (user_id) REFERENCES users(user_id));
        CREATE TABLE IF NOT EXISTS subscriptions (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL UNIQUE, plan TEXT NOT NULL, started_at TEXT DEFAULT (datetime('now')), expires_at TEXT NOT NULL, FOREIGN KEY (user_id) REFERENCES users(user_id));
        CREATE TABLE IF NOT EXISTS feedback (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, message TEXT NOT NULL, created_at TEXT DEFAULT (datetime('now')), FOREIGN KEY (user_id) REFERENCES users(user_id));
    """)
    conn.commit(); conn.close()

def register_user(user_id, username="", first_name=""):
    conn=get_connection(); conn.execute("INSERT OR IGNORE INTO users (user_id, username, first_name) VALUES (?,?,?)", (user_id,username,first_name)); conn.commit(); conn.close()
def get_user(user_id):
    conn=get_connection(); r=conn.execute("SELECT * FROM users WHERE user_id=?", (user_id,)).fetchone(); conn.close(); return r
def get_all_users():
    conn=get_connection(); r=conn.execute("SELECT * FROM users").fetchall(); conn.close(); return r
def save_prediction(sport,league,home,away,pred,odds,conf,date,vip=False):
    conn=get_connection(); c=conn.execute("INSERT INTO predictions (sport,league,home_team,away_team,prediction,odds,confidence,match_date,is_vip) VALUES (?,?,?,?,?,?,?,?,?)", (sport,league,home,away,pred,odds,conf,date,int(vip))); conn.commit(); i=c.lastrowid; conn.close(); return i
def get_today_predictions(vip=False):
    t=datetime.utcnow().strftime("%Y-%m-%d"); conn=get_connection(); r=conn.execute("SELECT * FROM predictions WHERE date(match_date)=? AND is_vip=? AND status='pending' ORDER BY confidence DESC", (t,int(vip))).fetchall(); conn.close(); return r
def get_all_today_predictions():
    t=datetime.utcnow().strftime("%Y-%m-%d"); conn=get_connection(); r=conn.execute("SELECT * FROM predictions WHERE date(match_date)=? AND status='pending' ORDER BY confidence DESC", (t,)).fetchall(); conn.close(); return r
def get_recent_results(limit=10):
    conn=get_connection(); r=conn.execute("SELECT * FROM predictions WHERE status='resolved' ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall(); conn.close(); return r
def update_prediction_result(pid,res):
    conn=get_connection(); conn.execute("UPDATE predictions SET result=?, status='resolved' WHERE id=?", (res,pid)); conn.commit(); conn.close()
def get_stats():
    conn=get_connection(); t=conn.execute("SELECT COUNT(*) FROM predictions WHERE status='resolved'").fetchone()[0]; w=conn.execute("SELECT COUNT(*) FROM predictions WHERE status='resolved' AND result='win'").fetchone()[0]; l=conn.execute("SELECT COUNT(*) FROM predictions WHERE status='resolved' AND result='loss'").fetchone()[0]; p=conn.execute("SELECT COUNT(*) FROM predictions WHERE status='resolved' AND result='push'").fetchone()[0]; conn.close(); wr=round((w/t*100),1) if t else 0.0; return {"total":t,"wins":w,"losses":l,"pushes":p,"win_rate":wr}
def add_alert(uid,team):
    conn=get_connection(); c=conn.execute("SELECT COUNT(*) FROM alerts WHERE user_id=?", (uid,)).fetchone()[0]
    if c>=Config.MAX_ALERTS_PER_USER: conn.close(); return False
    conn.execute("INSERT OR IGNORE INTO alerts (user_id,team_name) VALUES (?,?)", (uid,team)); conn.commit(); conn.close(); return True
def get_user_alerts(uid):
    conn=get_connection(); r=conn.execute("SELECT * FROM alerts WHERE user_id=?", (uid,)).fetchall(); conn.close(); return r
def remove_alert(uid,team):
    conn=get_connection(); c=conn.execute("DELETE FROM alerts WHERE user_id=? AND team_name=?", (uid,team)); conn.commit(); d=c.rowcount>0; conn.close(); return d
def add_subscription(uid,plan,exp):
    conn=get_connection(); conn.execute("INSERT OR REPLACE INTO subscriptions (user_id,plan,expires_at) VALUES (?,?,?)", (uid,plan,exp)); conn.commit(); conn.close()
def get_subscription(uid):
    conn=get_connection(); r=conn.execute("SELECT * FROM subscriptions WHERE user_id=?", (uid,)).fetchone(); conn.close(); return r
def save_feedback(uid,msg):
    conn=get_connection(); conn.execute("INSERT INTO feedback (user_id,message) VALUES (?,?)", (uid,msg)); conn.commit(); conn.close()
def save_user_bet(uid,pid):
    conn=get_connection(); conn.execute("INSERT INTO user_bets (user_id,prediction_id) VALUES (?,?)", (uid,pid)); conn.commit(); conn.close()
def get_user_bet_history(uid,limit=10):
    conn=get_connection(); r=conn.execute("SELECT p.*, ub.placed_at FROM user_bets ub JOIN predictions p ON ub.prediction_id=p.id WHERE ub.user_id=? ORDER BY ub.placed_at DESC LIMIT ?", (uid,limit)).fetchall(); conn.close(); return r
