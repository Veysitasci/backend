import json
import os
import socket
import subprocess
import threading
import time
from datetime import datetime

import psutil
import requests
import telebot
from telebot import types
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("TELEGRAM_ADMIN_BOT_TOKEN")
ADMIN_ID_RAW = os.getenv("TELEGRAM_ADMIN_ID")

if not BOT_TOKEN:
    print("[ERROR] TELEGRAM_ADMIN_BOT_TOKEN ortam değişkeni eksik!")
    raise SystemExit(1)

try:
    ADMIN_ID = int(ADMIN_ID_RAW) if ADMIN_ID_RAW else 0
except ValueError:
    ADMIN_ID = 0

if not ADMIN_ID:
    print("[ERROR] TELEGRAM_ADMIN_ID ortam değişkeni eksik veya geçersiz!")
    raise SystemExit(1)

MONITOR_INTERVAL = int(os.getenv("TELEGRAM_BOT_MONITOR_INTERVAL", "30"))
ALERT_COOLDOWN = int(os.getenv("TELEGRAM_BOT_ALERT_COOLDOWN", "180"))
RESTART_GRACE_SECONDS = int(os.getenv("TELEGRAM_BOT_RESTART_GRACE_SECONDS", "90"))
SYSTEM_PRESSURE_CONSECUTIVE_LIMIT = int(os.getenv("TELEGRAM_BOT_PRESSURE_CONSECUTIVE_LIMIT", "3"))
STATE_FILE = os.path.join(os.path.dirname(__file__), "data", "telegram_admin_bot_state.json")

PROJECTS = {
    "backend": {
        "type": "local",
        "dir": "/root/backend",
        "service": "fikir-backend",
        "port": 5000,
        "log": "/root/backend/logs/app.log",
        "gunicorn_error_log": "/root/backend/logs/gunicorn-error.log",
        "health_url": "http://127.0.0.1:5000/health",
        "timeout": 5,
    },
    "quran": {
        "type": "remote",
        "url": "https://quran.fikirogrencitoplulugu.org.tr/",
        "timeout": 5,
    },
    "web": {
        "type": "remote",
        "url": "https://fikirogrencitoplulugu.org.tr/",
        "timeout": 5,
    },
}

ERROR_PATTERNS = (
    " error ",
    "exception",
    "traceback",
    "critical",
    "worker timeout",
    "gunicorn timeout",
    "connection refused",
    "502",
    "503",
    "504",
)

bot = telebot.TeleBot(BOT_TOKEN, parse_mode="Markdown")
state_lock = threading.Lock()
state = {
    "alerts": {},
    "last_error_line": None,
    "last_heartbeat": None,
    "last_restart_at": None,
    "system_pressure_streak": 0,
}


def now_text():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def now_ts():
    return time.time()


def ensure_state_dir():
    os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)


def load_state():
    ensure_state_dir()
    if not os.path.exists(STATE_FILE):
        return
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        with state_lock:
            state.update(data)
    except Exception:
        pass


def save_state():
    ensure_state_dir()
    with state_lock:
        snapshot = dict(state)
    with open(STATE_FILE, "w", encoding="utf-8") as handle:
        json.dump(snapshot, handle, ensure_ascii=False, indent=2)


def is_admin(message):
    return message.from_user.id == ADMIN_ID


def md(text):
    value = str(text or "")
    for char in ("_", "*", "`", "["):
        value = value.replace(char, f"\\{char}")
    return value


def build_main_menu():
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("Durum", callback_data="menu_status"),
        types.InlineKeyboardButton("Backend Health", callback_data="menu_backendhealth"),
    )
    markup.add(
        types.InlineKeyboardButton("Watchdog", callback_data="menu_watchdog"),
        types.InlineKeyboardButton("Restart Backend", callback_data="menu_restart_backend"),
    )
    markup.add(
        types.InlineKeyboardButton("Errors", callback_data="menu_errors"),
        types.InlineKeyboardButton("Logs", callback_data="menu_logs"),
    )
    markup.add(
        types.InlineKeyboardButton("Ports", callback_data="menu_ports"),
        types.InlineKeyboardButton("Syscheck", callback_data="menu_syscheck"),
    )
    markup.add(
        types.InlineKeyboardButton("DNS Test", callback_data="menu_dnstest"),
        types.InlineKeyboardButton("Stats", callback_data="menu_stats"),
    )
    markup.add(
        types.InlineKeyboardButton("Clients", callback_data="menu_clients"),
        types.InlineKeyboardButton("Blocked IPs", callback_data="menu_blocked"),
    )
    return markup


def build_back_menu():
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("Ana Menu", callback_data="menu_home"))
    return markup


def send_or_edit(chat_id, text, message_id=None, reply_markup=None):
    if message_id:
        try:
            return bot.edit_message_text(text, chat_id=chat_id, message_id=message_id, reply_markup=reply_markup)
        except Exception:
            return bot.send_message(chat_id, text, reply_markup=reply_markup)
    return bot.send_message(chat_id, text, reply_markup=reply_markup)


def run_shell(command, timeout=15):
    return subprocess.check_output(
        ["bash", "-lc", command],
        stderr=subprocess.STDOUT,
        timeout=timeout,
    ).decode("utf-8", errors="ignore").strip()


def send_admin_message(text):
    try:
        bot.send_message(ADMIN_ID, text, disable_web_page_preview=True)
    except Exception as exc:
        print(f"[telegram_admin_bot] Telegram send failed: {exc}")


def is_port_open(port):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=1.5):
            return True
    except OSError:
        return False


def tail_text(path, lines=30):
    if not path or not os.path.exists(path):
        return ""
    try:
        return run_shell(f"tail -n {int(lines)} {path}")
    except Exception:
        return ""


def systemctl_text(service_name, command, timeout=15):
    try:
        return run_shell(f"systemctl {command} {service_name}", timeout=timeout)
    except subprocess.CalledProcessError as exc:
        return exc.output.decode("utf-8", errors="ignore").strip()


def service_is_active(service_name):
    try:
        subprocess.check_call(
            ["systemctl", "is-active", "--quiet", service_name],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return True
    except subprocess.CalledProcessError:
        return False


def recent_error_lines(path, lines=250, limit=10):
    output = tail_text(path, lines=lines)
    if not output:
        return []
    matches = []
    for line in output.splitlines():
        lowered = line.lower()
        if any(pattern in lowered for pattern in ERROR_PATTERNS):
            matches.append(line.strip())
    return matches[-limit:]


def backend_processes():
    processes = []
    try:
        for conn in psutil.net_connections(kind="inet"):
            if conn.status == psutil.CONN_LISTEN and conn.laddr.port == PROJECTS["backend"]["port"] and conn.pid:
                try:
                    proc = psutil.Process(conn.pid)
                    processes.append(
                        {
                            "pid": proc.pid,
                            "name": proc.name(),
                            "status": proc.status(),
                            "started": datetime.fromtimestamp(proc.create_time()).strftime("%Y-%m-%d %H:%M:%S"),
                        }
                    )
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
    except Exception:
        return []
    return processes


def remote_status(name, config):
    try:
        response = requests.get(config["url"], timeout=config.get("timeout", 5))
        return {"ok": response.status_code == 200, "status_code": response.status_code, "summary": f"{name}: {response.status_code}"}
    except Exception as exc:
        return {"ok": False, "status_code": None, "summary": f"{name}: {exc}"}


def backend_status():
    config = PROJECTS["backend"]
    port_ok = is_port_open(config["port"])
    processes = backend_processes()
    service_ok = service_is_active(config["service"])
    service_text = systemctl_text(config["service"], "is-active", timeout=5)
    health_ok = None
    health_text = "not_checked"
    try:
        response = requests.get(config["health_url"], timeout=config["timeout"])
        health_ok = response.status_code == 200
        health_text = f"http {response.status_code}"
    except Exception as exc:
        health_ok = False
        health_text = str(exc)
    errors = recent_error_lines(config["gunicorn_error_log"]) or recent_error_lines(config["log"])
    return {
        "service_ok": service_ok,
        "service_text": service_text,
        "port_ok": port_ok,
        "health_ok": health_ok,
        "health_text": health_text,
        "processes": processes,
        "errors": errors,
        "ok": service_ok and port_ok and health_ok is not False,
    }


def system_summary():
    backend = backend_status()
    quran = remote_status("quran", PROJECTS["quran"])
    web = remote_status("web", PROJECTS["web"])
    cpu = psutil.cpu_percent(interval=0.4)
    ram = psutil.virtual_memory()
    disk = psutil.disk_usage("/")
    lines = [
        "*System & Services*",
        "---------------",
        f"- CPU: {cpu}%",
        f"- RAM: {ram.percent}% ({ram.used // (1024 ** 2)}MB / {ram.total // (1024 ** 2)}MB)",
        f"- Disk: {disk.percent}% ({disk.used // (1024 ** 3)}GB / {disk.total // (1024 ** 3)}GB)",
        f"- Backend service: {'OK' if backend['service_ok'] else 'DOWN'} `{md(backend['service_text'])}`",
        f"- Backend port 5000: {'OK' if backend['port_ok'] else 'DOWN'}",
        f"- Backend /health: {'OK' if backend['health_ok'] is not False else 'DOWN'} `{md(backend['health_text'])}`",
        f"- Backend process: {len(backend['processes'])}",
        f"- Quran: {'OK' if quran['ok'] else 'DOWN'} `{md(quran['summary'])}`",
        f"- Web: {'OK' if web['ok'] else 'DOWN'} `{md(web['summary'])}`",
        f"- Time: `{now_text()}`",
    ]
    return "\n".join(lines)


def should_alert(key, fingerprint):
    with state_lock:
        alert = state["alerts"].get(key, {})
    if alert.get("fingerprint") != fingerprint:
        return True
    return time.time() - alert.get("sent_at", 0) >= ALERT_COOLDOWN


def mark_alert(key, fingerprint, active=True):
    with state_lock:
        state["alerts"][key] = {
            "active": active,
            "fingerprint": fingerprint,
            "sent_at": time.time(),
            "updated_at": now_text(),
        }
    save_state()


def resolve_alert(key):
    with state_lock:
        alert = state["alerts"].get(key)
        if not alert or not alert.get("active"):
            return False
        alert["active"] = False
        alert["updated_at"] = now_text()
        state["alerts"][key] = alert
    save_state()
    return True


def restart_backend():
    with state_lock:
        state["last_restart_at"] = now_ts()
    save_state()
    subprocess.check_call(["systemctl", "restart", PROJECTS["backend"]["service"]])


def in_restart_grace_period():
    with state_lock:
        last_restart_at = state.get("last_restart_at")
    if not last_restart_at:
        return False
    return (now_ts() - last_restart_at) < RESTART_GRACE_SECONDS


def monitor_loop():
    send_admin_message(f"*FIKIR watchdog aktif*\nIzleme basladi. Interval: `{MONITOR_INTERVAL}s`")
    while True:
        try:
            backend = backend_status()
            in_grace = in_restart_grace_period()

            if backend["service_ok"] is False and backend["service_text"] != "deactivating" and not in_grace:
                fingerprint = f"service:{backend['service_text']}"
                if should_alert("backend_service", fingerprint):
                    send_admin_message(
                        f"*Backend Service Warning*\nService down.\nState: `{md(backend['service_text'])}`\nTime: `{now_text()}`"
                    )
                    mark_alert("backend_service", fingerprint)
            elif backend["service_ok"] and resolve_alert("backend_service"):
                send_admin_message("*Backend Service Duzeldi*\n`fikir-backend` tekrar aktif.")

            if not backend["port_ok"] and not in_grace:
                fingerprint = "port5000_down"
                if should_alert("backend_port", fingerprint):
                    send_admin_message(
                        f"*Backend Port Warning*\nPort `5000` dinlemiyor.\nHealth: `{md(backend['health_text'])}`\nTime: `{now_text()}`"
                    )
                    mark_alert("backend_port", fingerprint)
            elif backend["port_ok"] and resolve_alert("backend_port"):
                send_admin_message("*Backend Port Duzeldi*\nPort `5000` tekrar dinliyor.")

            if backend["health_ok"] is False and not in_grace:
                fingerprint = f"health:{backend['health_text']}"
                if should_alert("backend_health", fingerprint):
                    send_admin_message(
                        f"*Backend Health Warning*\n`/health` basarisiz.\nDetay: `{md(backend['health_text'])}`\nTime: `{now_text()}`"
                    )
                    mark_alert("backend_health", fingerprint)
            elif backend["health_ok"] is not False and resolve_alert("backend_health"):
                send_admin_message("*Backend Health Duzeldi*\n`/health` tekrar normal donuyor.")

            if backend["errors"]:
                latest_error = backend["errors"][-1]
                with state_lock:
                    previous = state.get("last_error_line")
                if latest_error != previous and should_alert("backend_log_error", latest_error):
                    send_admin_message(f"*Backend Log Error*\nYeni hata paterni:\n`{md(latest_error[:800])}`")
                    mark_alert("backend_log_error", latest_error)
                with state_lock:
                    state["last_error_line"] = latest_error
                save_state()

            cpu = psutil.cpu_percent(interval=0.1)
            ram = psutil.virtual_memory().percent
            disk = psutil.disk_usage("/").percent
            if cpu >= 92 or ram >= 92 or disk >= 95:
                with state_lock:
                    state["system_pressure_streak"] = int(state.get("system_pressure_streak", 0)) + 1
                    streak = state["system_pressure_streak"]
                save_state()
                fingerprint = f"{int(cpu)}:{int(ram)}:{int(disk)}:{streak}"
                if streak >= SYSTEM_PRESSURE_CONSECUTIVE_LIMIT and should_alert("system_pressure", fingerprint):
                    send_admin_message(f"*System Pressure Warning*\nCPU: `{cpu}%`\nRAM: `{ram}%`\nDisk: `{disk}%`")
                    mark_alert("system_pressure", fingerprint)
            else:
                with state_lock:
                    state["system_pressure_streak"] = 0
                save_state()
                resolve_alert("system_pressure")

            with state_lock:
                state["last_heartbeat"] = now_text()
            save_state()
        except Exception as exc:
            fingerprint = f"{type(exc).__name__}:{exc}"
            if should_alert("monitor_loop_error", fingerprint):
                send_admin_message(f"*Monitor Loop Error*\n`{md(exc)}`")
                mark_alert("monitor_loop_error", fingerprint)
        time.sleep(MONITOR_INTERVAL)


@bot.message_handler(commands=["start", "help"])
def help_command(message):
    if not is_admin(message):
        bot.reply_to(message, "Unauthorized.")
        return
    bot.reply_to(
        message,
        "*FIKIR Admin Watchdog*\n"
        "Asagidaki butonlarla sistemi yonetebilirsiniz.\n\n"
        "Not: `block/unblock` gibi IP bazli islemler icin komut kullanimi devam ediyor.",
        reply_markup=build_main_menu(),
    )


@bot.message_handler(commands=["status"])
def status_command(message):
    if not is_admin(message):
        return
    send_or_edit(message.chat.id, system_summary(), reply_markup=build_main_menu())


@bot.message_handler(commands=["backendhealth"])
def backend_health_command(message):
    if not is_admin(message):
        return
    backend = backend_status()
    process_lines = [f"- PID `{proc['pid']}` {md(proc['name'])} {md(proc['status'])} `{proc['started']}`" for proc in backend["processes"][:4]]
    if not process_lines:
        process_lines = ["- Dinleyen proses bulunamadi"]
    error_lines = [f"`{md(line[:180])}`" for line in backend["errors"][-5:]] or ["_Son taramada hata yok_"]
    text = (
        "*Backend Health*\n"
        "---------------\n"
        f"- Service: {'OK' if backend['service_ok'] else 'DOWN'} `{md(backend['service_text'])}`\n"
        f"- Port 5000: {'OK' if backend['port_ok'] else 'DOWN'}\n"
        f"- /health: {'OK' if backend['health_ok'] is not False else 'DOWN'} `{md(backend['health_text'])}`\n"
        f"- Process: {len(backend['processes'])}\n\n"
        "*Processes*\n" + "\n".join(process_lines) + "\n\n"
        "*Recent error hits*\n" + "\n".join(error_lines)
    )
    send_or_edit(message.chat.id, text, reply_markup=build_back_menu())


@bot.message_handler(commands=["watchdog"])
def watchdog_command(message):
    if not is_admin(message):
        return
    with state_lock:
        heartbeat = state.get("last_heartbeat")
        active_alerts = {key: value for key, value in state["alerts"].items() if value.get("active")}
    lines = [
        "*Watchdog Status*",
        "---------------",
        f"- Interval: `{MONITOR_INTERVAL}s`",
        f"- Last heartbeat: `{md(heartbeat or 'never')}`",
    ]
    if active_alerts:
        lines.append("\n*Active alerts*")
        for key, value in active_alerts.items():
            lines.append(f"- `{md(key)}` at `{md(value.get('updated_at'))}`")
    else:
        lines.append("\nAktif alarm yok.")
    send_or_edit(message.chat.id, "\n".join(lines), reply_markup=build_back_menu())


@bot.message_handler(commands=["errors"])
def errors_command(message):
    if not is_admin(message):
        return
    errors = recent_error_lines(PROJECTS["backend"]["gunicorn_error_log"], limit=20) or recent_error_lines(PROJECTS["backend"]["log"], limit=20)
    if not errors:
        send_or_edit(message.chat.id, "Son log taramasinda hata paterni yok.", reply_markup=build_back_menu())
        return
    send_or_edit(message.chat.id, "*Recent Errors*\n```\n" + "\n".join(errors)[:3500] + "\n```", reply_markup=build_back_menu())


@bot.message_handler(commands=["logs"])
def logs_command(message):
    if not is_admin(message):
        return
    args = message.text.split()
    if len(args) < 2 or args[1].lower() != "backend":
        bot.reply_to(message, "Usage: /logs backend [n]")
        return
    line_count = 30
    if len(args) >= 3:
        try:
            line_count = max(1, min(300, int(args[2])))
        except ValueError:
            bot.reply_to(message, "Satir sayisi sayi olmali.")
            return
    output = systemctl_text(PROJECTS["backend"]["service"], f"status --no-pager -n {line_count}", timeout=20)
    if not output:
        output = tail_text(PROJECTS["backend"]["gunicorn_error_log"], lines=line_count) or tail_text(PROJECTS["backend"]["log"], lines=line_count)
    send_or_edit(message.chat.id, "*Backend Logs*\n```\n" + (output[:3500] or "Log bulunamadi.") + "\n```", reply_markup=build_back_menu())


@bot.message_handler(commands=["ports"])
def ports_command(message):
    if not is_admin(message):
        return
    listeners = []
    for conn in psutil.net_connections(kind="inet"):
        if conn.status == "LISTEN":
            proto = "TCP" if conn.type == socket.SOCK_STREAM else "UDP"
            listeners.append(f"{conn.laddr.port} ({proto})")
    send_or_edit(message.chat.id, "*Active Listening Ports*\n---------------\n" + ("\n".join(sorted(set(listeners))) if listeners else "Port bulunamadi."), reply_markup=build_back_menu())


@bot.message_handler(commands=["syscheck", "sys_check"])
def syscheck_command(message):
    if not is_admin(message):
        return
    disk = psutil.disk_usage("/")
    ram = psutil.virtual_memory()
    swap = psutil.swap_memory()
    text = (
        "*Detailed Diagnostics*\n"
        "---------------\n"
        f"- Host: `{md(socket.gethostname())}`\n"
        f"- Python: `{md(subprocess.check_output(['python3', '--version']).decode().strip())}`\n"
        f"- Disk free: `{disk.free // (1024 ** 3)}GB / {disk.total // (1024 ** 3)}GB`\n"
        f"- RAM available: `{ram.available // (1024 ** 2)}MB`\n"
        f"- Swap used: `{swap.percent}%`\n"
        f"- Load Avg: `{md(os.getloadavg())}`"
    )
    send_or_edit(message.chat.id, text, reply_markup=build_back_menu())


@bot.message_handler(commands=["dnstest", "dns_test"])
def dnstest_command(message):
    if not is_admin(message):
        return
    domains = ["google.com", "mail.fikirogrencitoplulugu.org.tr", "api.fikirogrencitoplulugu.org.tr"]
    results = []
    for domain in domains:
        try:
            subprocess.check_output(["host", domain], timeout=5)
            subprocess.check_output(["ping", "-c", "1", "-W", "2", domain], timeout=5)
            results.append(f"OK `{domain}` reachable")
        except subprocess.TimeoutExpired:
            results.append(f"TIMEOUT `{domain}`")
        except Exception as exc:
            results.append(f"FAIL `{domain}` {md(str(exc).split(':')[-1].strip())}")
    send_or_edit(message.chat.id, "*DNS & Connectivity*\n---------------\n" + "\n".join(results), reply_markup=build_back_menu())


@bot.message_handler(commands=["clients"])
def clients_command(message):
    if not is_admin(message):
        return
    path = os.path.join(PROJECTS["backend"]["dir"], "allowed_clients.json")
    if not os.path.exists(path):
        send_or_edit(message.chat.id, "`allowed_clients.json` bulunamadi.", reply_markup=build_back_menu())
        return
    with open(path, "r", encoding="utf-8") as handle:
        data = json.load(handle)
    clients = data.get("clients", [])
    if not clients:
        send_or_edit(message.chat.id, "Kayitli client yok.", reply_markup=build_back_menu())
        return
    lines = ["*Authorized Clients*", "---------------"]
    for index, client in enumerate(clients, start=1):
        status = "OK" if client.get("enabled", True) else "OFF"
        lines.append(f"{index}. {status} *{md(client.get('name'))}* `{md(client.get('header'))}`")
    send_or_edit(message.chat.id, "\n".join(lines), reply_markup=build_back_menu())


def update_blocked_ip(message, should_block):
    if not is_admin(message):
        return
    args = message.text.split()
    if len(args) < 2:
        bot.reply_to(message, f"Usage: {'/block' if should_block else '/unblock'} <ip>")
        return
    path = os.path.join(PROJECTS["backend"]["dir"], "blocked_ips.json")
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as handle:
            json.dump({"blocked": [], "whitelist": []}, handle, ensure_ascii=False, indent=2)
    with open(path, "r", encoding="utf-8") as handle:
        data = json.load(handle)
    blocked = data.setdefault("blocked", [])
    ip = args[1]
    if should_block and ip not in blocked:
        blocked.append(ip)
    if not should_block and ip in blocked:
        blocked.remove(ip)
    data["blocked"] = blocked
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)
    bot.reply_to(message, f"{'Engellendi' if should_block else 'Engel kaldirildi'}: `{md(ip)}`")


@bot.message_handler(commands=["block"])
def block_command(message):
    update_blocked_ip(message, True)


@bot.message_handler(commands=["unblock"])
def unblock_command(message):
    update_blocked_ip(message, False)


@bot.message_handler(commands=["blocked"])
def blocked_command(message):
    if not is_admin(message):
        return
    path = os.path.join(PROJECTS["backend"]["dir"], "blocked_ips.json")
    if not os.path.exists(path):
        send_or_edit(message.chat.id, "Blocked IP dosyasi yok.", reply_markup=build_back_menu())
        return
    with open(path, "r", encoding="utf-8") as handle:
        data = json.load(handle)
    blocked = data.get("blocked", [])
    if not blocked:
        send_or_edit(message.chat.id, "Su anda bloklu IP yok.", reply_markup=build_back_menu())
        return
    send_or_edit(message.chat.id, f"*Blocked IPs ({len(blocked)})*\n```\n" + "\n".join(blocked[:150]) + "\n```", reply_markup=build_back_menu())


@bot.message_handler(commands=["restart"])
def restart_command(message):
    if not is_admin(message):
        return
    args = message.text.split()
    if len(args) < 2 or args[1].lower() != "backend":
        bot.reply_to(message, "Usage: /restart backend")
        return
    try:
        restart_backend()
        time.sleep(4)
        backend = backend_status()
        send_or_edit(
            message.chat.id,
            f"*Backend restart tamamlandi*\n- Service: {'OK' if backend['service_ok'] else 'DOWN'} `{md(backend['service_text'])}`\n- Port: {'OK' if backend['port_ok'] else 'DOWN'}\n- Health: `{md(backend['health_text'])}`\n- Process: {len(backend['processes'])}",
            reply_markup=build_main_menu(),
        )
    except Exception as exc:
        send_or_edit(message.chat.id, f"Restart basarisiz: `{md(exc)}`", reply_markup=build_back_menu())


@bot.message_handler(commands=["stats"])
def stats_command(message):
    if not is_admin(message):
        return
    output = run_shell(f"grep -oP 'IP: \\K[\\d.]+' {PROJECTS['backend']['log']} | sort | uniq -c | sort -rn | head -15")
    send_or_edit(message.chat.id, "*Top 15 IPs by Request*\n```\n" + (output[:3500] or "Veri yok.") + "\n```", reply_markup=build_back_menu())


@bot.callback_query_handler(func=lambda call: call.data.startswith("menu_"))
def menu_callback(call):
    if call.from_user.id != ADMIN_ID:
        bot.answer_callback_query(call.id, "Unauthorized.", show_alert=True)
        return

    action = call.data.replace("menu_", "")
    bot.answer_callback_query(call.id)

    if action == "home":
        send_or_edit(call.message.chat.id, "*FIKIR Admin Watchdog*\nAsagidaki butonlarla sistemi yonetebilirsiniz.", message_id=call.message.message_id, reply_markup=build_main_menu())
        return

    class CallbackMessage:
        def __init__(self, chat_id, from_user):
            self.chat = type("Chat", (), {"id": chat_id})()
            self.from_user = from_user

    callback_message = CallbackMessage(call.message.chat.id, call.from_user)

    if action == "status":
        send_or_edit(call.message.chat.id, system_summary(), message_id=call.message.message_id, reply_markup=build_main_menu())
    elif action == "backendhealth":
        backend = backend_status()
        process_lines = [f"- PID `{proc['pid']}` {md(proc['name'])} {md(proc['status'])} `{proc['started']}`" for proc in backend["processes"][:4]]
        if not process_lines:
            process_lines = ["- Dinleyen proses bulunamadi"]
        error_lines = [f"`{md(line[:180])}`" for line in backend["errors"][-5:]] or ["_Son taramada hata yok_"]
        text = (
            "*Backend Health*\n"
            "---------------\n"
            f"- Service: {'OK' if backend['service_ok'] else 'DOWN'} `{md(backend['service_text'])}`\n"
            f"- Port 5000: {'OK' if backend['port_ok'] else 'DOWN'}\n"
            f"- /health: {'OK' if backend['health_ok'] is not False else 'DOWN'} `{md(backend['health_text'])}`\n"
            f"- Process: {len(backend['processes'])}\n\n"
            "*Processes*\n" + "\n".join(process_lines) + "\n\n"
            "*Recent error hits*\n" + "\n".join(error_lines)
        )
        send_or_edit(call.message.chat.id, text, message_id=call.message.message_id, reply_markup=build_back_menu())
    elif action == "watchdog":
        with state_lock:
            heartbeat = state.get("last_heartbeat")
            active_alerts = {key: value for key, value in state["alerts"].items() if value.get("active")}
        lines = [
            "*Watchdog Status*",
            "---------------",
            f"- Interval: `{MONITOR_INTERVAL}s`",
            f"- Last heartbeat: `{md(heartbeat or 'never')}`",
        ]
        if active_alerts:
            lines.append("\n*Active alerts*")
            for key, value in active_alerts.items():
                lines.append(f"- `{md(key)}` at `{md(value.get('updated_at'))}`")
        else:
            lines.append("\nAktif alarm yok.")
        send_or_edit(call.message.chat.id, "\n".join(lines), message_id=call.message.message_id, reply_markup=build_back_menu())
    elif action == "errors":
        errors = recent_error_lines(PROJECTS["backend"]["gunicorn_error_log"], limit=20) or recent_error_lines(PROJECTS["backend"]["log"], limit=20)
        text = "Son log taramasinda hata paterni yok." if not errors else "*Recent Errors*\n```\n" + "\n".join(errors)[:3500] + "\n```"
        send_or_edit(call.message.chat.id, text, message_id=call.message.message_id, reply_markup=build_back_menu())
    elif action == "logs":
        output = systemctl_text(PROJECTS["backend"]["service"], "status --no-pager -n 40", timeout=20)
        if not output:
            output = tail_text(PROJECTS["backend"]["gunicorn_error_log"], lines=40) or tail_text(PROJECTS["backend"]["log"], lines=40)
        send_or_edit(call.message.chat.id, "*Backend Logs*\n```\n" + (output[:3500] or "Log bulunamadi.") + "\n```", message_id=call.message.message_id, reply_markup=build_back_menu())
    elif action == "ports":
        listeners = []
        for conn in psutil.net_connections(kind="inet"):
            if conn.status == "LISTEN":
                proto = "TCP" if conn.type == socket.SOCK_STREAM else "UDP"
                listeners.append(f"{conn.laddr.port} ({proto})")
        send_or_edit(call.message.chat.id, "*Active Listening Ports*\n---------------\n" + ("\n".join(sorted(set(listeners))) if listeners else "Port bulunamadi."), message_id=call.message.message_id, reply_markup=build_back_menu())
    elif action == "syscheck":
        disk = psutil.disk_usage("/")
        ram = psutil.virtual_memory()
        swap = psutil.swap_memory()
        text = (
            "*Detailed Diagnostics*\n"
            "---------------\n"
            f"- Host: `{md(socket.gethostname())}`\n"
            f"- Python: `{md(subprocess.check_output(['python3', '--version']).decode().strip())}`\n"
            f"- Disk free: `{disk.free // (1024 ** 3)}GB / {disk.total // (1024 ** 3)}GB`\n"
            f"- RAM available: `{ram.available // (1024 ** 2)}MB`\n"
            f"- Swap used: `{swap.percent}%`\n"
            f"- Load Avg: `{md(os.getloadavg())}`"
        )
        send_or_edit(call.message.chat.id, text, message_id=call.message.message_id, reply_markup=build_back_menu())
    elif action == "dnstest":
        dnstest_command(callback_message)
    elif action == "stats":
        stats_command(callback_message)
    elif action == "clients":
        clients_command(callback_message)
    elif action == "blocked":
        blocked_command(callback_message)
    elif action == "restart_backend":
        try:
            send_or_edit(call.message.chat.id, "Backend restart ediliyor...", message_id=call.message.message_id, reply_markup=build_back_menu())
            restart_backend()
            time.sleep(4)
            backend = backend_status()
            send_or_edit(call.message.chat.id, f"*Backend restart tamamlandi*\n- Service: {'OK' if backend['service_ok'] else 'DOWN'} `{md(backend['service_text'])}`\n- Port: {'OK' if backend['port_ok'] else 'DOWN'}\n- Health: `{md(backend['health_text'])}`\n- Process: {len(backend['processes'])}", message_id=call.message.message_id, reply_markup=build_main_menu())
        except Exception as exc:
            send_or_edit(call.message.chat.id, f"Restart basarisiz: `{md(exc)}`", message_id=call.message.message_id, reply_markup=build_back_menu())


if __name__ == "__main__":
    load_state()
    threading.Thread(target=monitor_loop, daemon=True).start()
    print("Telegram admin bot started...")
    bot.infinity_polling(timeout=30, long_polling_timeout=30)
