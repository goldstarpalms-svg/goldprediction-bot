import logging
from datetime import datetime
from functools import wraps
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ParseMode
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters, ContextTypes
from config import Config
from database import init_db, register_user, get_user, get_today_predictions, get_all_today_predictions, get_recent_results, get_stats, add_alert, get_user_alerts, remove_alert, get_subscription, save_feedback, save_user_bet, get_user_bet_history, get_all_users
from predictions import run_daily_predictions, get_best_value_bets
from scheduler import start_scheduler

logging.basicConfig(format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO)
logger = logging.getLogger(__name__)

def admin(func):
    @wraps(func)
    async def w(u, c, *a, **kw):
        if u.effective_user.id != Config.ADMIN_ID:
            await u.message.reply_text("⛔ Admin only"); return
        return await func(u, c, *a, **kw)
    return w

async def start(u, c):
    user = u.effective_user
    register_user(user.id, user.username or "", user.first_name)
    msg = (f"🎯 *Welcome to GoldPrediction, {user.first_name}!*\n\n"
           f"AI-powered sports prediction bot running 24/7.\n\n"
           f"📊 /tips — Today's predictions\n"
           f"⚽ /matches — Fixtures & odds\n"
           f"💰 /odds — Value bets\n"
           f"📈 /results — Last 10 results\n"
           f"📋 /stats — Win rate\n"
           f"👤 /profile — Your history\n"
           f"🔔 /alert [team] — Team alerts\n"
           f"💎 /subscribe — Premium\n"
           f"❓ /help — All commands")
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("📊 Tips", callback_data="t"), InlineKeyboardButton("💰 Value", callback_data="o")],
        [InlineKeyboardButton("📈 Results", callback_data="r"), InlineKeyboardButton("📋 Stats", callback_data="s")],
        [InlineKeyboardButton("💎 Premium", callback_data="sub"), InlineKeyboardButton("❓ Help", callback_data="h")]])
    await u.message.reply_text(msg, parse_mode=ParseMode.MARKDOWN, reply_markup=kb)

async def tips(u, c):
    uid = u.effective_user.id; ps = get_all_today_predictions()
    if not ps:
        await u.message.reply_text("📊 No predictions yet. Check back soon!", parse_mode=ParseMode.MARKDOWN); return
    lines = ["📊 *Today's Predictions*\n"]
    free = [p for p in ps if not p["is_vip"]]; vip = [p for p in ps if p["is_vip"]]
    if free:
        lines.append("━━━ FREE ━━━\n")
        for p in free[:5]: lines.append(f"⚽ *{p['home_team']} vs {p['away_team']}*\n📌 {p['prediction']}\n💰 {p['odds']} | {p['confidence']}%\n")
    if vip and get_user(uid) and get_user(uid)["is_premium"]:
        lines.append("━━━ 💎 VIP ━━━\n")
        for p in vip[:3]: lines.append(f"⭐ *{p['home_team']} vs {p['away_team']}*\n📌 {p['prediction']}\n💰 {p['odds']} | {p['confidence']}%\n")
    elif vip: lines.append("━━━ 💎 VIP ━━━\n🔒 Use /subscribe to unlock\n")
    kb = InlineKeyboardMarkup([[InlineKeyboardButton(f"📌 {p['home_team']} vs {p['away_team']}", callback_data=f"lb_{p['id']}")] for p in ps[:5]])
    await u.message.reply_text("\n".join(lines), parse_mode=ParseMode.MARKDOWN, reply_markup=kb)

async def matches(u, c):
    ps = get_all_today_predictions()
    if not ps: await u.message.reply_text("⚽ No fixtures.", parse_mode=ParseMode.MARKDOWN); return
    lines = ["⚽ *Fixtures & Odds*\n"]
    for p in ps[:10]: lines.append(f"{'💎 ' if p['is_vip'] else ''}*{p['home_team']}* vs *{p['away_team']}*\n📊 {p['prediction']} | 💰 {p['odds']} | 📈 {p['confidence']}%\n")
    await u.message.reply_text("\n".join(lines), parse_mode=ParseMode.MARKDOWN)

async def odds(u, c):
    vb = get_best_value_bets(55.0)
    if not vb: await u.message.reply_text("💰 No value bets now.", parse_mode=ParseMode.MARKDOWN); return
    lines = ["💰 *Value Bets*\n"]
    for v in vb[:5]: lines.append(f"{'⭐'*min(5,max(1,int(v['confidence']/20)))} *{v['home_team']} vs {v['away_team']}*\n📊 {v['prediction']}\n💰 {v['odds']} | {v['confidence']}%\n")
    await u.message.reply_text("\n".join(lines), parse_mode=ParseMode.MARKDOWN)

async def results(u, c):
    r = get_recent_results(10)
    if not r: await u.message.reply_text("📈 No results yet.", parse_mode=ParseMode.MARKDOWN); return
    w=sum(1 for x in r if x["result"]=="win"); l=sum(1 for x in r if x["result"]=="loss"); p=sum(1 for x in r if x["result"]=="push")
    lines=[f"📈 *Results*\n✅ {w} | ❌ {l} | ➖ {p}\n"]
    for x in r: lines.append(f"{'✅' if x['result']=='win' else '❌' if x['result']=='loss' else '➖'} *{x['home_team']}* vs *{x['away_team']}* → {x['result'].upper()}\n")
    await u.message.reply_text("\n".join(lines), parse_mode=ParseMode.MARKDOWN)

async def statz(u, c):
    s = get_stats()
    if s["total"]==0: await u.message.reply_text("📋 No data yet.", parse_mode=ParseMode.MARKDOWN); return
    await u.message.reply_text(f"📋 *Stats*\n\n🎯 Win Rate: {s['win_rate']}%\n📊 Total: {s['total']}\n✅ Wins: {s['wins']}\n❌ Losses: {s['losses']}\n➖ Pushes: {s['pushes']}", parse_mode=ParseMode.MARKDOWN)

async def profile(u, c):
    uid=u.effective_user.id; user=get_user(uid); h=get_user_bet_history(uid,10)
    if not user: await u.message.reply_text("Use /start first."); return
    prem="💎 Premium" if user["is_premium"] else "🆓 Free"
    lines=[f"👤 *Profile*\nUser: {user['first_name'] or user['username']}\nPlan: {prem}\nJoined: {user['joined_at']}\n"]
    if h:
        lines.append("━━━ Activity ━━━\n")
        for x in h[:5]:
            em="✅" if x["result"]=="win" else "❌" if x["result"]=="loss" else "➖" if x["result"]=="push" else "⏳"
            lines.append(f"{em} *{x['home_team']} vs {x['away_team']}*\n{x['prediction']} → *{(x['result'] or 'PENDING').upper()}*\n")
    else: lines.append("📌 No history yet.")
    await u.message.reply_text("\n".join(lines), parse_mode=ParseMode.MARKDOWN)

async def alert(u, c):
    tn=" ".join(c.args)
    if not tn: await u.message.reply_text("🔔 Usage: `/alert [team]`\nExample: `/alert Man United`", parse_mode=ParseMode.MARKDOWN); return
    ok=add_alert(u.effective_user.id, tn)
    if ok: await u.message.reply_text(f"🔔 Alert set for *{tn}*!", parse_mode=ParseMode.MARKDOWN)
    else: await u.message.reply_text(f"⚠️ Max {Config.MAX_ALERTS_PER_USER} alerts.")

async def myalerts(u, c):
    a=get_user_alerts(u.effective_user.id)
    if not a: await u.message.reply_text("🔔 No alerts. Use `/alert [team]`", parse_mode=ParseMode.MARKDOWN); return
    await u.message.reply_text("🔔 *Alerts*\n"+"\n".join([f"• {x['team_name']}" for x in a]), parse_mode=ParseMode.MARKDOWN)

async def rmalert(u, c):
    tn=" ".join(c.args)
    if not tn: await u.message.reply_text("🔔 Usage: `/removealert [team]`", parse_mode=ParseMode.MARKDOWN); return
    ok=remove_alert(u.effective_user.id, tn)
    await u.message.reply_text(f"{'✅' if ok else '❌'} *{tn}* {'removed' if ok else 'not found'}.", parse_mode=ParseMode.MARKDOWN)

async def subscribe(u, c):
    kb=InlineKeyboardMarkup([[InlineKeyboardButton("📅 Monthly $9.99", callback_data="sm")],[InlineKeyboardButton("📅 Yearly $79.99", callback_data="sy")],[InlineKeyboardButton("❓ My Status", callback_data="ss")]])
    await u.message.reply_text("💎 *Premium*\n✅ VIP picks\n✅ Early access\n✅ Priority support\n\n📅 Monthly: $9.99\n📅 Yearly: $79.99 (save 33%)", parse_mode=ParseMode.MARKDOWN, reply_markup=kb)

async def mystatus(u, c):
    sub=get_subscription(u.effective_user.id)
    if not sub: await u.message.reply_text("💎 *Free Plan*", parse_mode=ParseMode.MARKDOWN); return
    d=(datetime.strptime(sub["expires_at"],"%Y-%m-%d")-datetime.utcnow()).days
    await u.message.reply_text(f"💎 *{sub['plan'].title()}*\n{d} days left", parse_mode=ParseMode.MARKDOWN)

async def about(u, c):
    await u.message.reply_text("🎯 *GoldPrediction*\n\nAI sports prediction bot.\n📊 Form analysis • H2H stats • Daily tips\n💎 Premium tiers available\n\n⚠️ Gamble responsibly.", parse_mode=ParseMode.MARKDOWN)

async def support(u, c):
    await u.message.reply_text("📬 Use /feedback [message]", parse_mode=ParseMode.MARKDOWN)

async def feedback(u, c):
    m=" ".join(c.args)
    if not m: await u.message.reply_text("💬 Usage: `/feedback [message]`", parse_mode=ParseMode.MARKDOWN); return
    save_feedback(u.effective_user.id, m)
    await u.message.reply_text("✅ Feedback received!", parse_mode=ParseMode.MARKDOWN)
    try: await c.bot.send_message(Config.ADMIN_ID, f"📬 *Feedback*\nFrom: {u.effective_user.first_name}\n\n{m}", parse_mode=ParseMode.MARKDOWN)
    except: pass

async def helpcmd(u, c):
    await u.message.reply_text("❓ *Commands*\n\n"
        "━━━ PREDICTIONS ━━━\n/tips /matches /odds /results /stats\n\n"
        "━━━ PROFILE ━━━\n/profile /mystatus\n\n"
        "━━━ ALERTS ━━━\n/alert /myalerts /removealert\n\n"
        "━━━ PREMIUM ━━━\n/subscribe\n\n"
        "━━━ INFO ━━━\n/about /support /feedback /help\n\n"
        "📡 08:00🌅 12:00☀️ 18:00💎 22:00🌙",
        parse_mode=ParseMode.MARKDOWN)

@admin
async def abcast(u, c):
    m=" ".join(c.args)
    if not m: await u.message.reply_text("Usage: /broadcast [msg]"); return
    users=get_all_users(); s=0
    for usr in users:
        try: await c.bot.send_message(usr["user_id"], f"📢 *Announcement*\n\n{m}", parse_mode=ParseMode.MARKDOWN); s+=1
        except: pass
    await u.message.reply_text(f"✅ Sent to {s}/{len(users)}")

@admin
async def agen(u, c):
    await u.message.reply_text("🔄 Generating...")
    cnt=run_daily_predictions()
    await u.message.reply_text(f"✅ {cnt} predictions generated")

@admin
async def astats(u, c):
    users=get_all_users(); s=get_stats(); prem=sum(1 for x in users if x["is_premium"])
    await u.message.reply_text(f"📊 *Admin*\n👥 Users: {len(users)} (💎{prem})\n📈 Tips: {s['total']} | Win: {s['win_rate']}%", parse_mode=ParseMode.MARKDOWN)

async def cb(u, c):
    q=u.callback_query; await q.answer(); d=q.data
    if d=="t": await tips(u,c)
    elif d=="o": await odds(u,c)
    elif d=="r": await results(u,c)
    elif d=="s": await statz(u,c)
    elif d=="sub": await subscribe(u,c)
    elif d=="h": await helpcmd(u,c)
    elif d=="sm": await q.edit_message_text("💎 *Monthly $9.99*\nContact admin for payment.", parse_mode=ParseMode.MARKDOWN)
    elif d=="sy": await q.edit_message_text("💎 *Yearly $79.99*\nContact admin for payment.", parse_mode=ParseMode.MARKDOWN)
    elif d=="ss": await mystatus(u,c)
    elif d.startswith("lb_"):
        pid=int(d.split("_")[1]); save_user_bet(u.effective_user.id, pid); await q.edit_message_text("✅ Logged! /profile to view.")

async def msg(u, c):
    t=u.message.text.strip().lower()
    if t in ["hi","hello","hey"]: await u.message.reply_text(f"Hey {u.effective_user.first_name}! 👋 Use /start")
    elif t in ["thanks","thank you","thx"]: await u.message.reply_text("Welcome! 🎯")
    else: await u.message.reply_text("🤔 Use /help")

async def err(u, c):
    logger.error(f"Error: {c.error}")

def main():
    m=Config.validate()
    if m: print(f"❌ Missing: {', '.join(m)}"); return
    init_db(); print("✅ DB ready")
    c=run_daily_predictions(); print(f"✅ {c} predictions")
    app=Application.builder().token(Config.BOT_TOKEN).build()
    app.add_handler(CommandHandler("start",start))
    app.add_handler(CommandHandler("tips",tips)); app.add_handler(CommandHandler("matches",matches)); app.add_handler(CommandHandler("odds",odds)); app.add_handler(CommandHandler("results",results)); app.add_handler(CommandHandler("stats",statz)); app.add_handler(CommandHandler("profile",profile))
    app.add_handler(CommandHandler("alert",alert)); app.add_handler(CommandHandler("myalerts",myalerts)); app.add_handler(CommandHandler("removealert",rmalert))
    app.add_handler(CommandHandler("subscribe",subscribe)); app.add_handler(CommandHandler("mystatus",mystatus))
    app.add_handler(CommandHandler("about",about)); app.add_handler(CommandHandler("support",support)); app.add_handler(CommandHandler("feedback",feedback)); app.add_handler(CommandHandler("help",helpcmd))
    app.add_handler(CommandHandler("broadcast",abcast)); app.add_handler(CommandHandler("generate",agen)); app.add_handler(CommandHandler("adminstats",astats))
    app.add_handler(CallbackQueryHandler(cb)); app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, msg))
    app.add_error_handler(err)
    start_scheduler(app.bot); print("✅ Scheduler started"); print("🚀 Running...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__=="__main__": main()
