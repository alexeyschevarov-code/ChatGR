"""Storage module for ChatGR - SQLite backend with JSON migration."""
import sqlite3
from pathlib import Path
import json
import os

DB_PATH = Path("storage/chatgr.db")

def get_db():
    return sqlite3.connect(DB_PATH)

def migrate_json_to_sqlite():
    """Migration from JSON files to SQLite."""
    json_dir = Path(".")
    profile = None
    leaderboard = None
    history = []
    try:
        with open("user_profile.json") as f:
            profile = json.load(f)
        with open("leaderboard.json") as f:
            leaderboard = json.load(f)
        with open("chat_history.json") as f:
            history = json.load(f)
    except Exception as e:
        print(f"Migration skipped or failed: {e}")
        return

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    # Insert profile
    c.execute('INSERT OR REPLACE INTO users (id, profile, coins, xp, achievements, inventory, active_booster) VALUES (?, ?, ?, ?, ?, ?, ?)',
              ( "user1", json.dumps(profile), profile.get("coins", 0), profile.get("xp", 0), json.dumps(profile.get("achievements", [])), json.dumps(profile.get("inventory", [])), profile.get("active_booster")))
    # Insert messages
    for msg in history:
        c.execute('INSERT OR REPLACE INTO messages (id, user, bot, topic, timestamp) VALUES (?, ?, ?, ?, ?)',
                  (msg["id"], msg["user"], msg["bot"], msg.get("topic"), msg.get("timestamp")))
    conn.commit()
    conn.close()
    print("Migration completed successfully")