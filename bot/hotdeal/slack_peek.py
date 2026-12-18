import datetime
from .config import cfg
from . import slack
r = slack._call("conversations.history", {"channel": cfg.slack_channel, "limit": 6}, post=False)
for m in r.get("messages", []):
    t = datetime.datetime.fromtimestamp(float(m["ts"])).strftime("%H:%M:%S")
    print(t, "|", m.get("username") or m.get("user") or m.get("bot_id"), "|", m.get("text", "")[:200].replace("\n", " / "), "| replies:", m.get("reply_count", 0))
