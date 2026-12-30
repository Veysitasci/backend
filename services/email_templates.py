# -*- coding: utf-8 -*-
"""
email_templates.py - E-postaların ortak Bauhaus tasarımı.

Her e-posta siyah, beyaz ve tek bir vurgu rengi kullanır. Vurgu, anlam taşıyan bir
şekille birlikte gelir (DESIGN.md):

    mavi daire    bilgi, onay, doğrulama
    sarı üçgen    hatırlatma, değişiklik, dikkat
    kırmızı kare  iptal, engelleme, güvenlik

Görsel dosyası kullanılmaz; şekiller tablo hücresi ve CSS ile, Outlook masaüstünde VML
ile çizilir. Böylece görselleri kapalı olan istemcilerde de aynı görünür.
"""

import os
import re
from datetime import datetime
from html import escape as _html_escape
from typing import Iterable, Optional, Sequence, Tuple

from backend.services.mail_brand import current_brand


# ── Renkler ────────────────────────────────────────────────────────────────────
COLOR_INK = "#141414"
COLOR_PAPER = "#FFFFFF"
COLOR_CANVAS = "#EFEFED"
COLOR_PANEL = "#F5F5F3"
COLOR_RULE = "#DCDCD8"
COLOR_TEXT = "#3A3A38"
COLOR_MUTED = "#666663"

COLOR_BLUE = "#1D4FC4"
COLOR_YELLOW = "#F7B600"
COLOR_RED = "#D4261C"

# ton: (karo rengi, şekil, şekil rengi)
TONES = {
    "brand": (COLOR_BLUE, "circle", COLOR_PAPER),
    "neutral": (COLOR_BLUE, "circle", COLOR_PAPER),
    "warning": (COLOR_YELLOW, "triangle", COLOR_INK),
    "danger": (COLOR_RED, "square", COLOR_PAPER),
}

FONT_HEAD = (
    "'Avenir Next', Avenir, 'Century Gothic', 'Segoe UI', Roboto, "
    "Helvetica, Arial, sans-serif"
)
FONT_SANS = (
    "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, "
    "Helvetica, Arial, sans-serif"
)
FONT_MONO = "ui-monospace, 'SFMono-Regular', Menlo, Consolas, 'Liberation Mono', monospace"

_TABLE = 'role="presentation" cellpadding="0" cellspacing="0" border="0"'


def esc(value: object) -> str:
    """Değeri HTML içine güvenle yazılacak hale getirir."""
    if value is None:
        return ""
    return _html_escape(str(value), quote=True)


def esc_multiline(value: object) -> str:
    """HTML'i kaçırır, satır sonlarını <br> yapar."""
    if value is None:
        return ""
    return esc(value).replace("\r\n", "\n").replace("\n", "<br>")


# ── İçerik blokları ────────────────────────────────────────────────────────────

def _block_title(text: Optional[str], margin_bottom: int = 8) -> str:
    if not text:
        return ""
    return (
        f'<div class="ink" style="margin:0 0 {margin_bottom}px 0;font-family:{FONT_HEAD};font-size:15px;'
        f'font-weight:700;line-height:1.4;color:{COLOR_INK};">{esc(text)}</div>'
    )


def email_paragraph(
    text: str,
    *,
    muted: bool = False,
    small: bool = False,
    raw_html: bool = False,
    margin_bottom: int = 14,
) -> str:
    """Sola hizalı gövde paragrafı."""
    color, css = (COLOR_MUTED, "muted") if muted else (COLOR_TEXT, "text")
    size = "14px" if small else "16px"
    content = text if raw_html else esc_multiline(text)
    return (
        f'<p class="{css}" style="margin:0 0 {margin_bottom}px 0;font-family:{FONT_SANS};'
        f'font-size:{size};line-height:1.6;color:{color};">{content}</p>'
    )


def email_code_box(
    code: str,
    *,
    label: str = "Doğrulama kodu",
    expiry_text: Optional[str] = None,
) -> str:
    """Tek dokunuşla seçilip kopyalanabilen büyük doğrulama kodu."""
    expiry_html = ""
    if expiry_text:
        expiry_html = (
            f'<div class="muted" style="margin-top:10px;font-family:{FONT_SANS};font-size:14px;'
            f'line-height:1.5;color:{COLOR_MUTED};">{esc(expiry_text)}</div>'
        )
    return f"""
    <table {_TABLE} width="100%" style="margin:24px 0;">
      <tr>
        <td class="frame" style="border:2px solid {COLOR_INK};padding:22px 24px;">
          <div class="muted" style="font-family:{FONT_SANS};font-size:14px;line-height:1.5;color:{COLOR_MUTED};">{esc(label)}</div>
          <div class="ink code" style="margin-top:6px;font-family:{FONT_HEAD};font-size:44px;font-weight:700;letter-spacing:6px;line-height:1.15;color:{COLOR_INK};">{esc(code)}</div>
          {expiry_html}
        </td>
      </tr>
    </table>
    """


def email_key_value_table(
    rows: Sequence[Tuple[str, object]],
    *,
    section_title: Optional[str] = None,
    mono_keys: Optional[Iterable[str]] = None,
    strike_values: bool = False,
    tone: str = "neutral",
) -> str:
    """Kalın üst çizgili, ince ayraçlı bilgi tablosu. `tone` geriye dönük uyumluluk içindir."""
    filtered = [(k, v) for k, v in rows if v is not None and str(v).strip() != ""]
    if not filtered:
        return ""

    mono_set = set(mono_keys or ())
    value_color, value_class = (COLOR_MUTED, "muted") if strike_values else (COLOR_INK, "ink")
    strike_css = "text-decoration:line-through;" if strike_values else ""
    tr_list = []
    for idx, (label, value) in enumerate(filtered):
        border = f"border-top:2px solid {COLOR_INK};" if idx == 0 else f"border-top:1px solid {COLOR_RULE};"
        rule = "frame" if idx == 0 else "rule"
        font = FONT_MONO if label in mono_set else FONT_SANS
        tr_list.append(
            f'<tr>'
            f'<td class="muted {rule}" width="38%" valign="top" style="{border}padding:11px 12px 11px 0;'
            f'font-family:{FONT_SANS};font-size:14px;line-height:1.5;color:{COLOR_MUTED};">{esc(label)}</td>'
            f'<td class="{value_class} {rule}" valign="top" style="{border}padding:11px 0;font-family:{font};'
            f'font-size:14px;font-weight:600;line-height:1.5;color:{value_color};{strike_css}'
            f'word-break:break-word;overflow-wrap:anywhere;">{esc(value)}</td>'
            f'</tr>'
        )
    return (
        f'<div style="margin:24px 0;">{_block_title(section_title)}'
        f'<table {_TABLE} width="100%">{"".join(tr_list)}</table></div>'
    )


def email_callout(
    text: str,
    *,
    title: Optional[str] = None,
    tone: str = "neutral",
    raw_html: bool = False,
) -> str:
    """Not kutusu. Dikkat isteyen tonlar siyah çerçeve, diğerleri açık gri zemin alır."""
    body = text if raw_html else esc_multiline(text)
    if tone in ("warning", "danger"):
        css, look = "frame", f"border:2px solid {COLOR_INK};"
    else:
        css, look = "panel", f"background-color:{COLOR_PANEL};"
    return f"""
    <table {_TABLE} width="100%" style="margin:24px 0;">
      <tr>
        <td class="{css}" style="{look}padding:16px 18px;">
          {_block_title(title, 4)}
          <div class="text" style="font-family:{FONT_SANS};font-size:15px;line-height:1.6;color:{COLOR_TEXT};">{body}</div>
        </td>
      </tr>
    </table>
    """


def email_quote_box(text: str, *, label: Optional[str] = None) -> str:
    """Yanıt, gerekçe ve alıntılar için blok."""
    return f"""
    <table {_TABLE} width="100%" style="margin:24px 0;">
      <tr>
        <td class="panel" style="background-color:{COLOR_PANEL};padding:18px 20px;">
          {_block_title(label, 6)}
          <div class="ink" style="font-family:{FONT_SANS};font-size:16px;line-height:1.6;color:{COLOR_INK};">{esc_multiline(text)}</div>
        </td>
      </tr>
    </table>
    """


def email_bullet_list(
    items: Sequence[str],
    *,
    title: Optional[str] = None,
    ordered: bool = False,
) -> str:
    """Madde listesi."""
    filtered = [item for item in items if item and str(item).strip()]
    if not filtered:
        return ""
    tag = "ol" if ordered else "ul"
    li_html = "".join(
        f'<li class="text" style="margin:0 0 6px 0;font-family:{FONT_SANS};font-size:15px;'
        f'line-height:1.6;color:{COLOR_TEXT};">{esc(item)}</li>'
        for item in filtered
    )
    return (
        f'<div style="margin:24px 0;">{_block_title(title)}'
        f'<{tag} style="margin:0;padding:0 0 0 20px;">{li_html}</{tag}></div>'
    )


def email_feature_list(items: Sequence[Tuple[str, str]]) -> str:
    """Başlık ve açıklamadan oluşan liste."""
    if not items:
        return ""
    rows = []
    for idx, (heading, desc) in enumerate(items):
        border = f"border-top:2px solid {COLOR_INK};" if idx == 0 else f"border-top:1px solid {COLOR_RULE};"
        rows.append(
            f'<tr><td class="{"frame" if idx == 0 else "rule"}" style="{border}padding:14px 0;">'
            f'{_block_title(heading, 2)}'
            f'<div class="text" style="font-family:{FONT_SANS};font-size:15px;line-height:1.55;color:{COLOR_TEXT};">{esc(desc)}</div>'
            f'</td></tr>'
        )
    return f'<table {_TABLE} width="100%" style="margin:24px 0;">{"".join(rows)}</table>'


def email_link_fallback(url: str, label: str = "Düğme çalışmıyorsa bu bağlantıyı tarayıcınıza yapıştırın:") -> str:
    """Düğmenin açılmadığı istemciler için kopyalanabilir bağlantı."""
    safe_url = esc(url)
    return (
        f'<div class="muted" style="margin:20px 0 0 0;font-family:{FONT_SANS};font-size:13px;line-height:1.6;color:{COLOR_MUTED};">'
        f'{esc(label)}<br>'
        f'<a class="ink" href="{safe_url}" style="color:{COLOR_INK};text-decoration:underline;word-break:break-all;">{safe_url}</a>'
        f'</div>'
    )


def email_profile_banner(name: str, handle: str, avatar_html: str) -> str:
    """Kişisel veri raporundaki kimlik satırı."""
    return f"""
    <table {_TABLE} style="margin:0 0 24px 0;">
      <tr>
        <td valign="middle" style="padding-right:14px;">{avatar_html}</td>
        <td valign="middle">
          <div class="ink" style="font-family:{FONT_HEAD};font-size:18px;font-weight:700;line-height:1.3;color:{COLOR_INK};">{esc(name)}</div>
          <div class="muted" style="font-family:{FONT_SANS};font-size:14px;line-height:1.5;color:{COLOR_MUTED};">@{esc(handle)}</div>
        </td>
      </tr>
    </table>
    """


def email_divider() -> str:
    """İnce yatay çizgi."""
    return (
        f'<table {_TABLE} width="100%" style="margin:24px 0;"><tr>'
        f'<td class="rule" height="1" style="border-top:1px solid {COLOR_RULE};font-size:1px;line-height:1px;">&nbsp;</td>'
        f'</tr></table>'
    )


def email_markdown(text: str) -> str:
    """Yapay zekâ raporlarındaki basit Markdown'ı (başlık, liste, kalın) e-posta HTML'ine çevirir."""
    def inline(raw: str) -> str:
        return re.sub(
            r"\*\*(.+?)\*\*",
            rf'<strong class="ink" style="color:{COLOR_INK};">\1</strong>',
            esc(raw),
        )

    html, items, list_tag = [], [], "ul"

    def flush():
        if items:
            html.append(f'<{list_tag} style="margin:0 0 16px 0;padding:0 0 0 20px;">{"".join(items)}</{list_tag}>')
            items.clear()

    for line in (raw.strip() for raw in str(text or "").splitlines()):
        heading = re.match(r"^(#{1,6})\s+(.*)$", line)
        bullet = re.match(r"^(?:([-*•])|\d+[.)])\s+(.*)$", line)
        if bullet:
            tag = "ul" if bullet.group(1) else "ol"
            if tag != list_tag:
                flush()
                list_tag = tag
            items.append(
                f'<li class="text" style="margin:0 0 6px 0;font-family:{FONT_SANS};font-size:15px;'
                f'line-height:1.6;color:{COLOR_TEXT};">{inline(bullet.group(2))}</li>'
            )
            continue
        flush()
        if not line or re.match(r"^([-*_])\1{2,}$", line):
            continue
        if heading:
            tag, size = ("h2", "19px") if len(heading.group(1)) <= 2 else ("h3", "16px")
            html.append(
                f'<{tag} class="ink" style="margin:26px 0 8px 0;font-family:{FONT_HEAD};font-size:{size};'
                f'font-weight:700;line-height:1.35;color:{COLOR_INK};">{inline(heading.group(2))}</{tag}>'
            )
        else:
            html.append(email_paragraph(inline(line), raw_html=True))
    flush()
    return "".join(html)


# ── Düğmeler ve başlık ─────────────────────────────────────────────────────────

def _render_buttons(
    primary_action: Optional[Tuple[str, str]] = None,
    secondary_action: Optional[Tuple[str, str]] = None,
) -> str:
    cells = []
    for action, bg, fg, css in (
        (primary_action, COLOR_INK, COLOR_PAPER, "btn"),
        (secondary_action, COLOR_PAPER, COLOR_INK, "btn2"),
    ):
        if not action:
            continue
        label, url = action
        cells.append(
            f'<td class="btn-cell" style="padding:0 10px 10px 0;">'
            f'<table {_TABLE} class="btn-table"><tr>'
            f'<td class="{css}" align="center" bgcolor="{bg}" style="background-color:{bg};border:2px solid {COLOR_INK};mso-padding-alt:13px 24px;">'
            f'<a class="{css}-link" href="{esc(url)}" style="display:block;padding:13px 24px;font-family:{FONT_HEAD};'
            f'font-size:16px;font-weight:700;line-height:20px;color:{fg};text-decoration:none;">{esc(label)}</a>'
            f'</td></tr></table></td>'
        )
    if not cells:
        return ""
    return f'<table {_TABLE} class="btn-row" style="margin:26px 0 0 0;"><tr>{"".join(cells)}</tr></table>'


def _shape(kind: str, color: str) -> str:
    """Vurgu şekli: CSS bilen istemcilere CSS, Outlook masaüstüne VML."""
    if kind == "triangle":
        vml = (
            f'<v:shape style="width:42px;height:37px;" coordsize="100,100" path="m50,0 l100,100,0,100 x e" '
            f'fillcolor="{color}" stroked="f"></v:shape>'
        )
        css = (
            "width:0;height:0;margin:0 auto;border-left:24px solid transparent;"
            f"border-right:24px solid transparent;border-bottom:42px solid {color};"
        )
    else:
        tag, extra = ("oval", "border-radius:50%;") if kind == "circle" else ("rect", "")
        size = 44 if kind == "circle" else 38
        vml = f'<v:{tag} style="width:{size * 3 // 4}pt;height:{size * 3 // 4}pt;" fillcolor="{color}" stroked="f"></v:{tag}>'
        css = f"width:{size}px;height:{size}px;margin:0 auto;background-color:{color};{extra}"
    return (
        f'<!--[if mso]>{vml}<![endif]-->'
        f'<!--[if !mso]><!--><div style="{css}font-size:0;line-height:0;"></div><!--<![endif]-->'
    )


def _contact_line(support_email: Optional[str]) -> str:
    """
    MAIL_SUPPORT_ADDRESS tanımlıysa o adresi gösterir. Değilse yanıta yönlendirir:
    yanıtlar gönderen hesaba ulaşır ve kapalı bir adres yüzünden kaybolmaz.
    """
    address = (os.environ.get("MAIL_SUPPORT_ADDRESS") or "").strip()
    if address:
        safe = esc(address)
        return f'Sorunuz mu var? <a class="muted" href="mailto:{safe}" style="color:{COLOR_MUTED};text-decoration:underline;">{safe}</a>'
    return "Sorunuz varsa bu e-postayı yanıtlayabilirsiniz." if support_email else ""


def _head_css() -> str:
    dark = {
        ".canvas": "background-color:#0C0C0C!important",
        ".card": "background-color:#1B1B1B!important",
        ".panel": "background-color:#282828!important",
        ".head": "background-color:#F2F2F0!important",
        ".head-text": "color:#141414!important",
        ".ink": "color:#FFFFFF!important",
        ".text": "color:#D6D6D3!important",
        ".muted": "color:#A6A6A2!important",
        ".frame": "border-color:#F2F2F0!important",
        ".rule": "border-color:#3C3C3A!important",
        ".btn": "background-color:#F2F2F0!important;border-color:#F2F2F0!important",
        ".btn-link": "color:#141414!important",
        ".btn2": "background-color:#1B1B1B!important;border-color:#F2F2F0!important",
        ".btn2-link": "color:#FFFFFF!important",
    }
    media = "".join(f"{sel}{{{css}}}" for sel, css in dark.items())
    # Outlook.com ve Outlook mobil koyu temada medya sorgusu yerine bu nitelikleri ekler
    outlook = "".join(
        f"[data-ogsc] {sel},[data-ogsb] {sel}{{{css}}}" for sel, css in dark.items()
    )
    return f"""
    :root{{color-scheme:light dark;supported-color-schemes:light dark}}
    body{{margin:0;padding:0;width:100%;-webkit-text-size-adjust:100%;-ms-text-size-adjust:100%}}
    table{{border-collapse:separate;border-spacing:0;mso-table-lspace:0pt;mso-table-rspace:0pt}}
    img{{border:0;outline:none;text-decoration:none}}
    a[x-apple-data-detectors]{{color:inherit!important;text-decoration:none!important}}
    @media only screen and (max-width:600px){{
      .shell{{padding:0!important}}
      .pad{{padding:28px 22px 30px 22px!important}}
      .head{{padding-left:22px!important}}
      .foot{{padding:20px 22px 32px 22px!important}}
      .title{{font-size:27px!important}}
      .code{{font-size:36px!important;letter-spacing:4px!important}}
      .btn-row,.btn-table{{width:100%!important}}
      .btn-cell{{display:block!important;padding-right:0!important}}
    }}
    @media (prefers-color-scheme:dark){{{media}}}
    {outlook}"""


# ── Ana şablon ─────────────────────────────────────────────────────────────────

def render_email_layout(
    *,
    title: str,
    body_blocks: Sequence[str],
    preheader: Optional[str] = None,
    subtitle: Optional[str] = None,
    badge: Optional[str] = None,
    badge_tone: str = "neutral",
    primary_action: Optional[Tuple[str, str]] = None,
    secondary_action: Optional[Tuple[str, str]] = None,
    fallback_url: Optional[str] = None,
    footer_note: Optional[str] = None,
    unsubscribe_url: Optional[str] = None,
    unsubscribe_label: str = "Bildirimlerden çık",
    support_email: Optional[str] = None,
) -> str:
    """
    Eksiksiz bir e-posta belgesi üretir.

    Args:
        title: Ana başlık.
        body_blocks: email_* yardımcılarının ürettiği bloklar.
        preheader: Gelen kutusu listesinde konu satırının yanında görünen metin.
        subtitle: Başlığın altındaki tek satırlık bağlam.
        badge: Üst bantta logonun altında görünen e-posta türü.
        badge_tone: 'brand' / 'neutral' mavi daire, 'warning' sarı üçgen, 'danger' kırmızı kare.
        primary_action, secondary_action: (etiket, adres) düğmeleri.
        fallback_url: Düğmenin altında düz metin olarak da gösterilecek adres.
        footer_note: Gövdenin sonundaki küçük not.
        unsubscribe_url, unsubscribe_label: Alt bilgideki çıkış bağlantısı.
        support_email: Verilirse alt bilgide iletişim satırı görünür (bkz. _contact_line).
    """
    brand = current_brand()
    accent, shape, shape_color = TONES.get(badge_tone, TONES["neutral"])
    preview = esc(preheader or subtitle or title)

    badge_html = ""
    if badge:
        badge_html = (
            f'<div class="head-text" style="margin-top:2px;font-family:{FONT_SANS};font-size:14px;'
            f'line-height:1.4;color:{COLOR_PAPER};">{esc(badge)}</div>'
        )
    subtitle_html = ""
    if subtitle:
        subtitle_html = (
            f'<p class="muted" style="margin:8px 0 0 0;font-family:{FONT_SANS};font-size:16px;'
            f'line-height:1.5;color:{COLOR_MUTED};">{esc(subtitle)}</p>'
        )
    note_html = ""
    if footer_note:
        note_html = (
            f'<p class="muted" style="margin:26px 0 0 0;font-family:{FONT_SANS};font-size:13px;'
            f'line-height:1.6;color:{COLOR_MUTED};">{esc_multiline(footer_note)}</p>'
        )

    footer_lines = [
        f'<strong>{esc(brand.name)}</strong>',
        f'{esc(brand.tagline)}, {datetime.now().year}',
    ]
    contact = _contact_line(support_email)
    if contact:
        footer_lines.append(contact)
    if unsubscribe_url:
        footer_lines.append(
            f'<a class="muted" href="{esc(unsubscribe_url)}" style="color:{COLOR_MUTED};text-decoration:underline;">{esc(unsubscribe_label)}</a>'
        )

    return f"""<!DOCTYPE html>
<html lang="tr" xmlns="http://www.w3.org/1999/xhtml" xmlns:v="urn:schemas-microsoft-com:vml" xmlns:o="urn:schemas-microsoft-com:office:office">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="X-UA-Compatible" content="IE=edge">
  <meta name="color-scheme" content="light dark">
  <meta name="supported-color-schemes" content="light dark">
  <meta name="format-detection" content="telephone=no,date=no,address=no,email=no,url=no">
  <title>{esc(title)}</title>
  <!--[if mso]>
  <xml><o:OfficeDocumentSettings><o:AllowPNG/><o:PixelsPerInch>96</o:PixelsPerInch></o:OfficeDocumentSettings></xml>
  <style>v\\:* {{behavior:url(#default#VML);}} table {{border-collapse:collapse;}} td, a, p, div, h1, h2, h3, li {{font-family:Arial, sans-serif !important;}}</style>
  <![endif]-->
  <style type="text/css">{_head_css()}
  </style>
</head>
<body class="canvas" style="margin:0;padding:0;background-color:{COLOR_CANVAS};">
  <div data-preheader="true" style="display:none;max-height:0;overflow:hidden;opacity:0;mso-hide:all;font-size:1px;line-height:1px;color:{COLOR_CANVAS};">{preview}{"&nbsp;&zwnj;" * 40}</div>
  <table {_TABLE} width="100%" class="canvas" bgcolor="{COLOR_CANVAS}" style="background-color:{COLOR_CANVAS};">
    <tr>
      <td align="center" class="shell" style="padding:32px 16px;">
        <!--[if mso]><table {_TABLE} width="560" align="center"><tr><td><![endif]-->
        <table {_TABLE} width="100%" style="max-width:560px;margin:0 auto;text-align:left;">
          <tr>
            <td>
              <table {_TABLE} width="100%">
                <tr>
                  <td class="head" height="88" valign="middle" bgcolor="{COLOR_INK}" style="height:88px;background-color:{COLOR_INK};padding:0 16px 0 36px;">
                    <div class="head-text" style="font-family:{FONT_HEAD};font-size:24px;font-weight:700;line-height:1.2;color:{COLOR_PAPER};">{esc(brand.name)}</div>
                    {badge_html}
                  </td>
                  <td data-plain-ignore="true" aria-hidden="true" width="88" height="88" align="center" valign="middle" bgcolor="{accent}" style="width:88px;height:88px;background-color:{accent};">{_shape(shape, shape_color)}</td>
                </tr>
              </table>
            </td>
          </tr>
          <tr>
            <td class="card pad" bgcolor="{COLOR_PAPER}" style="background-color:{COLOR_PAPER};padding:36px 36px 38px 36px;">
              <h1 class="ink title" style="margin:0;font-family:{FONT_HEAD};font-size:32px;font-weight:700;letter-spacing:-0.5px;line-height:1.18;color:{COLOR_INK};word-break:break-word;">{esc(title)}</h1>
              {subtitle_html}
              <div style="margin-top:22px;">{"".join(b for b in body_blocks if b)}</div>
              {_render_buttons(primary_action, secondary_action)}
              {email_link_fallback(fallback_url) if fallback_url else ""}
              {note_html}
            </td>
          </tr>
          <tr>
            <td class="foot muted" style="padding:20px 36px 8px 36px;font-family:{FONT_SANS};font-size:13px;line-height:1.7;color:{COLOR_MUTED};">{"<br>".join(footer_lines)}</td>
          </tr>
        </table>
        <!--[if mso]></td></tr></table><![endif]-->
      </td>
    </tr>
  </table>
</body>
</html>"""
