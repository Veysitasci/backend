# -*- coding: utf-8 -*-
"""
backend/utils/logger.py
=======================
FİKİR Backend Merkezi ve Renkli Loglama Sistemi
- ANSI renk kodları ile seviye ve HTTP method/status renklendirme
- Gereksiz dış kütüphane loglarını bastırma
- Detaylı ve sade hata formatlayıcı (format_error_box)
"""

import logging
import os
import sys
import traceback
from typing import Optional

# ANSI Renk Kodları
class Colors:
    RESET = "[0m"
    BOLD = "[1m"
    DIM = "[2m"
    ITALIC = "[3m"
    UNDERLINE = "[4m"

    # Metin Renkleri
    BLACK = "[30m"
    RED = "[91m"
    GREEN = "[92m"
    YELLOW = "[93m"
    BLUE = "[94m"
    MAGENTA = "[95m"
    CYAN = "[96m"
    WHITE = "[97m"
    GRAY = "[90m"

    # Arka Plan
    BG_RED = "[41m"
    BG_GREEN = "[42m"
    BG_YELLOW = "[43m"
    BG_BLUE = "[44m"


class ColoredConsoleFormatter(logging.Formatter):
    """Konsol için renkli, sade ve anlaşılır log biçimlendirici"""

    LEVEL_LABELS = {
        logging.DEBUG: f"{Colors.GRAY}[DEBUG]{Colors.RESET}",
        logging.INFO: f"{Colors.CYAN}[INFO]{Colors.RESET} ",
        logging.WARNING: f"{Colors.YELLOW}[WARN]{Colors.RESET} ",
        logging.ERROR: f"{Colors.RED}{Colors.BOLD}[ERROR]{Colors.RESET}",
        logging.CRITICAL: f"{Colors.BG_RED}{Colors.WHITE}{Colors.BOLD}[CRIT]{Colors.RESET} ",
    }

    def format(self, record: logging.LogRecord) -> str:
        time_str = f"{Colors.GRAY}{self.formatTime(record, '%H:%M:%S')}{Colors.RESET}"
        level_tag = self.LEVEL_LABELS.get(record.levelno, f"[{record.levelname}]")
        msg = record.getMessage()

        # [REQ] veya [RES] ile başlayan HTTP loglarını özel renklendir
        if msg.startswith("[REQ]"):
            return f"{time_str} {self._colorize_req(msg)}"
        elif msg.startswith("[RES]"):
            return f"{time_str} {self._colorize_res(msg)}"

        # Error / Warn seviyesindeki mesajları renklendir
        if record.levelno in (logging.ERROR, logging.CRITICAL):
            formatted_msg = f"{Colors.RED}{msg}{Colors.RESET}"
        elif record.levelno == logging.WARNING:
            formatted_msg = f"{Colors.YELLOW}{msg}{Colors.RESET}"
        else:
            formatted_msg = msg

        formatted = f"{time_str} {level_tag} {formatted_msg}"

        if record.exc_info:
            formatted += f"\n{self.formatException(record.exc_info)}"

        return formatted

    def _colorize_req(self, msg: str) -> str:
        req_tag = f"{Colors.BLUE}{Colors.BOLD}[REQ]{Colors.RESET}"
        colored = msg.replace("[REQ]", req_tag)
        for method, color in [
            ("GET   ", Colors.CYAN),
            ("POST  ", Colors.GREEN),
            ("PUT   ", Colors.YELLOW),
            ("PATCH ", Colors.YELLOW),
            ("DELETE", Colors.RED),
        ]:
            if method in colored:
                colored = colored.replace(method, f"{color}{Colors.BOLD}{method}{Colors.RESET}")
        return colored

    def _colorize_res(self, msg: str) -> str:
        res_tag = f"{Colors.MAGENTA}{Colors.BOLD}[RES]{Colors.RESET}"
        colored = msg.replace("[RES]", res_tag)

        # Status kodlarını ve ikonları renklendir
        colored = colored.replace("✓ ", f"{Colors.GREEN}✓ {Colors.RESET}")
        colored = colored.replace("→ ", f"{Colors.CYAN}→ {Colors.RESET}")
        colored = colored.replace("⚠ ", f"{Colors.YELLOW}⚠ {Colors.RESET}")
        colored = colored.replace("✗ ", f"{Colors.RED}{Colors.BOLD}✗ {Colors.RESET}")

        return colored


def format_error_box(
    title: str,
    error: Exception,
    request_obj=None,
    tb_str: Optional[str] = None
) -> str:
    """
    Sunucu hatalarını sade, okunaklı ve detayları net gösteren
    renkli bir kutu formatında döner.
    """
    err_type = type(error).__name__
    err_msg = str(error) or "Detay verilmedi"

    extracted_tb = traceback.extract_tb(error.__traceback__) if getattr(error, '__traceback__', None) else []
    app_frame = None
    for frame in reversed(extracted_tb):
        if any(folder in frame.filename for folder in ["routes", "services", "models", "utils", "backend"]):
            app_frame = frame
            break
    if not app_frame and extracted_tb:
        app_frame = extracted_tb[-1]

    location = "Bilinmiyor"
    code_line = ""
    if app_frame:
        parts = app_frame.filename.split(os.sep)
        rel_file = f"{parts[-2]}/{parts[-1]}" if len(parts) >= 2 else os.path.basename(app_frame.filename)
        location = f"{rel_file}:{app_frame.lineno} in {app_frame.name}()"
        code_line = f" -> {app_frame.line.strip()}" if app_frame.line else ""

    lines = [
        f"{Colors.RED}{Colors.BOLD}┌─ 💥 {title.upper()} ──────────────────────────────────────────────────────────{Colors.RESET}",
    ]

    if request_obj:
        path = getattr(request_obj, "path", "-")
        method = getattr(request_obj, "method", "-")
        remote = getattr(request_obj, "remote_addr", "-")
        client = getattr(request_obj, "headers", {}).get("X-App-Client", getattr(request_obj, "headers", {}).get("User-Agent", "Bilinmiyor"))
        lines.append(f"{Colors.RED}│{Colors.RESET}  {Colors.WHITE}{Colors.BOLD}{method} {path}{Colors.RESET} {Colors.GRAY}| IP: {remote} | İstemci: {client[:40]}{Colors.RESET}")

    lines.append(f"{Colors.RED}│{Colors.RESET}  {Colors.YELLOW}Hata:{Colors.RESET} {err_type}: {err_msg}")
    lines.append(f"{Colors.RED}│{Colors.RESET}  {Colors.CYAN}Konum:{Colors.RESET} {location}{Colors.GRAY}{code_line}{Colors.RESET}")

    if tb_str:
        tb_lines = [l for l in tb_str.strip().split("\n") if l.strip()]
        last_lines = tb_lines[-4:] if len(tb_lines) >= 4 else tb_lines
        lines.append(f"{Colors.RED}│{Colors.RESET}  {Colors.GRAY}İzleme Özeti:{Colors.RESET}")
        for l in last_lines:
            lines.append(f"{Colors.RED}│{Colors.RESET}  {Colors.GRAY}  {l[:74]}{Colors.RESET}")

    lines.append(f"{Colors.RED}{Colors.BOLD}└──────────────────────────────────────────────────────────────────────────────{Colors.RESET}")
    return "\n".join(lines)


def setup_backend_logging():
    """Tüm harici ve dahili log seviyelerini sadeleştirir ve yapılandırır"""
    noisy_modules = [
        ("urllib3", logging.WARNING),
        ("urllib3.connectionpool", logging.WARNING),
        ("requests", logging.WARNING),
        ("werkzeug", logging.ERROR),
        ("apscheduler", logging.WARNING),
        ("apscheduler.scheduler", logging.WARNING),
        ("apscheduler.executors.default", logging.WARNING),
        ("google", logging.WARNING),
        ("googleapiclient", logging.WARNING),
        ("google.generativeai", logging.ERROR),
        ("PIL", logging.WARNING),
        ("engineio", logging.WARNING),
        ("socketio", logging.WARNING),
    ]
    for mod_name, level in noisy_modules:
        logging.getLogger(mod_name).setLevel(level)

    import warnings
    warnings.filterwarnings("ignore", category=FutureWarning)
    warnings.filterwarnings("ignore", category=UserWarning, module="google.*")

    root_logger = logging.getLogger()
    for h in root_logger.handlers:
        if isinstance(h, logging.StreamHandler) and not isinstance(h, logging.FileHandler):
            h.setFormatter(ColoredConsoleFormatter())


logger = logging.getLogger("backend")
