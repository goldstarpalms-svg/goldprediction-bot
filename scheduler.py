from datetime import datetime
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
sched = BackgroundScheduler()

def _broadcast(users, msg, bot):
    if not users: return
    s=0
    for u in users:
        try: bot.send_message(chat_id=u["user_id"], text=msg, parse_mode="Markdown"); s+=1
        except: pass
    print(f"[Broadcast] Sent to {s}/{len(users)}")

def morning(bot):
    from database import get_all_users; from predictions import get_all_today_predictions
    u=get_all_users(); p=get_all_today_predictions()
    if not p: msg="🌅 *Good morning!*\n\nNo predictions yet!"
    else: msg="🌅 *Morning Tips*\n\n"+("\n".join([f"⚽ *{x['home_team']} vs {x['away_team']}*\n📊 *Tip:* {x['prediction']}\n💰 Odds: {x['odds']} | {x['confidence']}%" for x in p[:5]]))
    _broadcast(u,msg,bot)

def midday(bot):
    from database import get_all_users; from predictions import get_best_value_bets
    u=get_all_users(); v=get_best_value_bets(60.0)
    if not v: msg="☀️ *Midday Update*\n\nNo value bets."
    else: msg="☀️ *Value Bets*\n\n"+("\n".join([f"💎 *{x['home_team']} vs {x['away_team']}*\n📊 {x['prediction']}\n💰 {x['odds']} | {x['confidence']}%" for x in v[:3]]))
    _broadcast(u,msg,bot)

def evening(bot):
    from database import get_all_users; from predictions import get_today_predictions
    pu=[u for u in get_all_users() if u["is_premium"]]; v=get_today_predictions(True)
    if not v: msg="💎 *VIP Picks*\n\nNone today."
    else: msg="💎 *VIP Picks*\n\n"+("\n".join([f"⭐ *{x['home_team']} vs {x['away_team']}*\n📊 {x['prediction']}\n💰 {x['odds']} | {x['confidence']}%" for x in v]))
    _broadcast(pu,msg,bot)

def recap(bot):
    from database import get_all_users, get_recent_results
    u=get_all_users(); r=get_recent_results(10)
    if not r: msg="🌙 *Recap*\n\nNo results."
    else:
        w=sum(1 for x in r if x["result"]=="win"); l=sum(1 for x in r if x["result"]=="loss"); pu=sum(1 for x in r if x["result"]=="push")
        msg=f"🌙 *Results*\n✅ {w} | ❌ {l} | ➖ {pu}\n\n"+("\n".join([f"{'✅' if x['result']=='win' else '❌' if x['result']=='loss' else '➖'} *{x['home_team']}* vs *{x['away_team']}* → {x['result'].upper()}" for x in r[:5]]))
    _broadcast(u,msg,bot)

def hourly(bot):
    from predictions import resolve_predictions; resolve_predictions()

def start_scheduler(bot):
    sched.add_job(morning, CronTrigger(hour=8, minute=0, timezone="UTC"), args=[bot], id="m", replace_existing=True)
    sched.add_job(midday, CronTrigger(hour=12, minute=0, timezone="UTC"), args=[bot], id="d", replace_existing=True)
    sched.add_job(evening, CronTrigger(hour=18, minute=0, timezone="UTC"), args=[bot], id="e", replace_existing=True)
    sched.add_job(recap, CronTrigger(hour=22, minute=0, timezone="UTC"), args=[bot], id="n", replace_existing=True)
    sched.add_job(hourly, CronTrigger(hour="*", minute=5, timezone="UTC"), args=[bot], id="h", replace_existing=True)
    sched.start()
    print("[Scheduler] Started")

def stop_scheduler():
    if sched.running: sched.shutdown(wait=False); print("[Scheduler] Stopped")
