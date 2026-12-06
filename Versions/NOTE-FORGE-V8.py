#!/usr/bin/env python3
"""
RT-NOTES  V7  —  single-file notes editor (CPENT-style HTML output)
================================================================
Everything lives in this one file: GUI, HTML/CSS/JS template, parser.

Install:   pip install PyQt6
Optional:  pip install beautifulsoup4     (only needed to open OLD-format files)
Run:       python3 NOTES-CREATOR.py [notes.html]

How it keeps your notes safe
  * The generated HTML embeds the full data as JSON  -> lossless re-open.
  * Old files (made by the previous tool) are imported with formatting intact.
  * Saves are atomic (temp file + fsync + replace). Before overwriting, the
    on-disk file is copied into  .rt-notes-backups/  (timestamped, last 10 kept,
    at most one snapshot every 5 min, always one on the first save of a session).
  * Autosave only runs when something actually changed.
  * Edits commit live (no "Save Changes" button to forget) and you are asked
    before closing / opening / creating over unsaved work.

Variables
  * Define NAME = value pairs (top bar -> Variables). Use  $NAME  or  ${NAME}
    inside any command. The exported page gets a VARS bar: change a value and
    every command updates live; COPY copies the substituted command. Values you
    type there are remembered by the browser; "reset" restores the defaults.

Formatted editing
  * The Content editor shows text the way it will LOOK (headings, bold, colours):
    the <span class="..."> tags are never displayed. They are generated when the
    entry is saved, so the exported HTML is the same as before.
  * Buttons toggle a format on the selection (or on what you type next):
    H1/H2/H3, B, I, sm, LG, kw.   Shortcuts: Ctrl+B, Ctrl+I, Ctrl+1/2/3, Ctrl+0
    (clear).  Pasting text that already contains the tags formats it too.
  * "</> raw" switches to the underlying markup (with line numbers) any time.

Lists and sizes (like Word)
  * Bullets / numbering: buttons or Ctrl+Shift+L (bullets) / Ctrl+Shift+O
    (numbers). Enter continues the list, Enter on an empty item ends it,
    Tab / Shift+Tab change the level (1. -> a. -> i.), numbers renumber
    themselves automatically.
  * Font size by number: type any size (6-120) in the Size box and press
    Enter, or use A- / A+ (Ctrl+[ and Ctrl+]). Normal text is 12.
"""
from __future__ import annotations

import datetime
import html
import json
import os
import re
import shutil
import sys
import tempfile
import uuid
import time
import webbrowser
from functools import lru_cache
from html.entities import name2codepoint
from html.parser import HTMLParser
from pathlib import Path

# (beautifulsoup4 is imported lazily inside _parse_legacy: only old files need it)

from PyQt6.QtCore import QMimeData, QRect, QSettings, QSize, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import (QColor, QFont, QKeySequence, QPainter, QPalette,
                         QShortcut, QTextBlockFormat, QTextCharFormat, QTextCursor,
                         QTextListFormat, QIntValidator)
from PyQt6.QtWidgets import (
    QApplication, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QFrame,
    QGroupBox, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QMainWindow,
    QMenu, QMessageBox, QPlainTextEdit, QPushButton, QStackedLayout, QStackedWidget,
    QTextEdit,
    QTabWidget, QTableWidget, QTableWidgetItem, QTreeWidget, QTreeWidgetItem,
    QVBoxLayout, QWidget, QFileDialog,
)

# ═════════════════════════════════════════════════════════════════════
#  CONSTANTS
# ═════════════════════════════════════════════════════════════════════
G = {
    "bg": "#0d0f14", "bg2": "#13161e", "bg3": "#1a1e2a",
    "border": "#252a38", "border2": "#2e3548",
    "text": "#e2e8f0", "muted": "#8892a4", "dim": "#4a5568",
    "accent": "#7c6af7", "teal": "#5eead4", "orange": "#f97316",
    "green": "#34d399", "red": "#fb7185", "yellow": "#fbbf24",
}

MODULE_COLORS = {
    "teal":   {"bg": "rgba(94,234,212,.15)",  "color": "#5eead4", "hbg": "rgba(94,234,212,.04)"},
    "purple": {"bg": "rgba(124,106,247,.2)",  "color": "#a89cf7", "hbg": "rgba(124,106,247,.04)"},
    "yellow": {"bg": "rgba(251,191,36,.15)",  "color": "#fbbf24", "hbg": "rgba(251,191,36,.04)"},
    "orange": {"bg": "rgba(249,115,22,.15)",  "color": "#fb923c", "hbg": "rgba(249,115,22,.04)"},
    "green":  {"bg": "rgba(52,211,153,.15)",  "color": "#34d399", "hbg": "rgba(52,211,153,.04)"},
    "red":    {"bg": "rgba(251,113,133,.2)",  "color": "#fb7185", "hbg": "rgba(251,113,133,.06)"},
}
COLOR_CYCLE = list(MODULE_COLORS)
TIP_TYPES = ("info", "warn", "ok")
TAG_TYPES = ("when", "why", "tool", "risk")
DATA_VERSION = 2
# ids already used by the generated page -> generated ids must never collide
RESERVED_IDS = frozenset({"sidebar", "mainContent", "searchInput", "searchCount", "rt-data"})
VAR_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
TAG_SEP = " | "            # several tags of one type are typed as  a | b | c
BACKUP_KEEP = 10           # timestamped backups kept per file
BACKUP_EVERY = 300         # seconds between snapshots (first save always snapshots)


# ═════════════════════════════════════════════════════════════════════
#  DATA MODEL  (plain dicts:  doc -> modules -> sections -> entries)
# ═════════════════════════════════════════════════════════════════════
def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def make_entry(purpose="New entry") -> dict:
    return {"id": "", "purpose": purpose, "code": "", "tags": [],
            "note": "", "note_type": "info"}


def make_section(name: str) -> dict:
    return {"id": "", "name": name, "entries": []}


def make_module(name: str, desc="", color="teal", overview="") -> dict:
    return {"id": "", "name": name, "desc": desc, "color": color,
            "overview": overview, "sections": []}


def make_doc(title="RT-NOTES", subtitle="", modules=None) -> dict:
    return normalize({"v": DATA_VERSION, "title": title, "subtitle": subtitle,
                      "modules": modules or []})


def normalize(doc: dict) -> dict:
    """Fill defaults and guarantee globally-unique, HTML-safe ids."""
    used: set[str] = set(RESERVED_IDS)

    def uid(base: str, fallback: str) -> str:
        base = re.sub(r"[^\w-]+", "-", str(base or "")).strip("-") or fallback
        cand, n = base, 2
        while cand in used:
            cand, n = f"{base}-{n}", n + 1
        used.add(cand)
        return cand

    doc["v"] = DATA_VERSION
    doc["title"] = str(doc.get("title") or "RT-NOTES")
    doc["subtitle"] = str(doc.get("subtitle") or "")
    raw_vars = doc.get("vars") or []
    if isinstance(raw_vars, dict):                      # tolerate {"NAME": "value"}
        raw_vars = [{"name": k, "value": v} for k, v in raw_vars.items()]
    clean_vars, seen_vars = [], set()
    for v in raw_vars:
        if not isinstance(v, dict):
            continue
        n = str(v.get("name", "")).strip().lstrip("$")
        if VAR_NAME.fullmatch(n) and n not in seen_vars:
            seen_vars.add(n)
            clean_vars.append({"name": n, "value": str(v.get("value", ""))})
    doc["vars"] = clean_vars
    mods = doc.setdefault("modules", [])
    for mi, m in enumerate(mods):
        m["name"] = str(m.get("name") or "Module")
        m["desc"] = str(m.get("desc") or "")
        m["overview"] = str(m.get("overview") or "")
        if m.get("color") not in MODULE_COLORS:
            m["color"] = COLOR_CYCLE[mi % len(COLOR_CYCLE)]
        m["id"] = uid(m.get("id") or slug(m["name"]), "module")
        for s in m.setdefault("sections", []):
            s["name"] = str(s.get("name") or "Section")
            s["id"] = uid(s.get("id") or slug(s["name"]), "section")
            for e in s.setdefault("entries", []):
                e["purpose"] = str(e.get("purpose") or "Entry")
                e["code"] = str(e.get("code") or "")
                e["note"] = str(e.get("note") or "")
                if e.get("note_type") not in TIP_TYPES:
                    e["note_type"] = "info"
                e["tags"] = [{"type": t["type"] if t.get("type") in TAG_TYPES else "when",
                              "text": str(t.get("text", ""))}
                             for t in e.get("tags", []) if t.get("text")]
                e["id"] = uid(e.get("id"), "e-" + uuid.uuid4().hex[:8])
    return doc


def unique_id_for(doc: dict, base: str, fallback: str) -> str:
    used = set(RESERVED_IDS)
    for m in doc["modules"]:
        used.add(m["id"])
        for s in m["sections"]:
            used.add(s["id"])
            used.update(e["id"] for e in s["entries"])
    base = slug(base) or fallback
    cand, n = base, 2
    while cand in used:
        cand, n = f"{base}-{n}", n + 1
    return cand


# ═════════════════════════════════════════════════════════════════════
#  SYNTAX HIGHLIGHTING  (compiled once, set lookup for tool names)
# ═════════════════════════════════════════════════════════════════════
TOOLS = frozenset("""
nmap gobuster ffuf nikto sqlmap hydra hashcat john msfconsole msfvenom
burpsuite curl wget python python3 bash nc ncat netcat socat ssh scp rsync
sftp ftp git docker kubectl aws az gcloud crackmapexec netexec impacket
bloodhound mimikatz rubeus kerbrute enum4linux smbclient rpcclient smbmap
ldapsearch evil-winrm wpscan dirb dirsearch feroxbuster amass subfinder
assetfinder httpx nuclei masscan responder bettercap ettercap tcpdump tshark
chisel ligolo proxychains sudo chmod chown grep awk sed nslookup dig whois
openssl ssh-keygen xxd strings gdb ltrace strace nessus openvas theharvester
recon-ng wfuzz whatweb searchsploit
""".split())

_TOKEN = re.compile(
    r'(?P<comment>(?:(?<=\s)|^)#[^\n]*)'
    r'|(?P<str>"[^"\n]*"|\'[^\'\n]*\')'
    r'|(?P<ip>\b\d{1,3}(?:\.\d{1,3}){3}(?::\d+)?(?:/\d{1,2})?\b)'
    r'|(?P<flag>(?<![\w-])--?[A-Za-z][\w-]*)'
    r'|(?P<val>\b[\w-]+\.(?:com|net|org|io|local|txt|py|sh|php|html|xml|json|log|conf|cfg|exe|dll|zip|tar|gz|sql)\b)'
    r'|(?P<word>[A-Za-z_][\w.+-]*)'
)
_CLS = {"comment": "c", "str": "s", "ip": "p", "flag": "f", "val": "v", "word": "k"}
_FMT_TAG = re.compile(r'(<span class="(?:h1|h2|h3|b|it|sm|lg|kw|fs\d{1,3}|[uo]l[1-3])">|</span>)')
_FS_USED = re.compile(r'<span class="fs(\d{1,3})">')


def _e(s: str) -> str:
    return html.escape(s, quote=False)


def highlight_line(line: str) -> str:
    out, last = [], 0
    for m in _TOKEN.finditer(line):
        kind = m.lastgroup
        if kind == "word" and m.group().lower() not in TOOLS:
            continue
        s, e = m.span()
        if s > last:
            out.append(_e(line[last:s]))
        out.append(f'<i class={_CLS[kind]}>{_e(m.group())}</i>')
        last = e
    if last < len(line):
        out.append(_e(line[last:]))
    return "".join(out)


@lru_cache(maxsize=16)
def _var_regex(names: tuple):
    """$NAME or ${NAME} for the DEFINED names only (longest first; $TARGET2 is
    never mistaken for $TARGET)."""
    if not names:
        return None
    alt = "|".join(re.escape(n) for n in names)
    return re.compile(rf"\$(?:\{{({alt})\}}|({alt})(?![A-Za-z0-9_]))")


# Private-Use-Area sentinels: guaranteed not to match \w in any _TOKEN
# alternative, so a masked variable passes through highlighting untouched
# (plain text branch) no matter what it's named -- including names that
# collide with a known tool, e.g. $SSH, $NC, $GIT, $JOHN, $DIG, $AZ.
_VAR_OPEN, _VAR_CLOSE = "\uE000", "\uE001"


def _mask_vars(line: str, rx) -> tuple[str, dict]:
    varmap: dict[str, tuple[str, str]] = {}

    def repl(mo):
        name = mo.group(1) or mo.group(2)
        key = f"{_VAR_OPEN}{len(varmap)}{_VAR_CLOSE}"
        varmap[key] = (mo.group(0), name)
        return key

    return rx.sub(repl, line), varmap


def _unmask_vars(text: str, varmap: dict) -> str:
    for key, (orig, name) in varmap.items():
        text = text.replace(key, f'<mark class=x data-v="{esc(name)}">{_e(orig)}</mark>')
    return text


@lru_cache(maxsize=8192)
def render_code(code: str, names: tuple = ()) -> str:
    """GUI-toolbar spans are kept (and always balanced, so a deleted </span>
    can't leak formatting into the rest of the page); everything else is
    escaped and syntax-highlighted. Cached: unchanged entries cost nothing.
    $NAME / ${NAME} variables are masked out BEFORE syntax highlighting (not
    pattern-matched against the finished HTML afterwards), so a variable
    whose name happens to match a known tool (e.g. $SSH, $NC, $JOHN) still
    gets its live-substitution chip instead of silently staying dead text."""
    rx = _var_regex(names)
    out, depth = [], 0
    for line in code.split("\n"):
        varmap = {}
        if rx:
            line, varmap = _mask_vars(line, rx)
        if not _FMT_TAG.search(line):
            seg = highlight_line(line)
        else:
            buf = []
            for i, p in enumerate(_FMT_TAG.split(line)):
                if i % 2 == 0:
                    buf.append(highlight_line(p) if p else "")
                elif p == "</span>":
                    if depth > 0:            # stray closers are dropped
                        depth -= 1
                        buf.append(p)
                else:
                    depth += 1
                    buf.append(p)
            seg = "".join(buf)
        out.append(_unmask_vars(seg, varmap) if varmap else seg)
    if depth:                                # auto-close anything left open
        out[-1] += "</span>" * depth
    return "\n".join(out)


# ═════════════════════════════════════════════════════════════════════
#  HTML SANITIZER  (notes / overviews allow HTML, but only a safe subset)
# ═════════════════════════════════════════════════════════════════════
_SAFE_TAGS = frozenset("a b br code div em h3 h4 hr i kbd li ol p pre small span "
                       "strong sub sup table tbody td th thead tr u ul".split())
_VOID_TAGS = frozenset({"br", "hr"})
_DROP_WITH_CONTENT = frozenset({"script", "style", "iframe", "object", "noscript",
                                "textarea", "title"})
_SAFE_CLASS = re.compile(r"^[\w\- ]{1,80}$")
_SAFE_HREF = re.compile(r"^(?:https?://|mailto:|#)", re.I)


class _Sanitizer(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.out: list[str] = []
        self.stack: list[str] = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in _DROP_WITH_CONTENT:
            self.skip += 1
            return
        if self.skip or tag not in _SAFE_TAGS:
            return
        keep = []
        for k, v in attrs:
            v = (v or "").strip()
            if k == "class" and _SAFE_CLASS.match(v):
                keep.append((k, v))
            elif k == "title":
                keep.append((k, v))
            elif k == "href" and tag == "a" and _SAFE_HREF.match(v):
                keep.append((k, v))
            elif k in ("colspan", "rowspan") and tag in ("td", "th") and v.isdigit():
                keep.append((k, v))
        if tag == "a":
            keep.append(("rel", "noopener noreferrer"))
        attr = "".join(f' {k}="{html.escape(v, quote=True)}"' for k, v in keep)
        self.out.append(f"<{tag}{attr}>")
        if tag not in _VOID_TAGS:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag in _DROP_WITH_CONTENT:
            self.skip = max(0, self.skip - 1)
            return
        if self.skip or tag in _VOID_TAGS or tag not in self.stack:
            return
        while self.stack:                   # closes any unclosed inner tags too
            t = self.stack.pop()
            self.out.append(f"</{t}>")
            if t == tag:
                break

    def handle_data(self, data):
        if not self.skip:
            self.out.append(html.escape(data, quote=False))

    def handle_entityref(self, name):
        if self.skip:
            return
        # known entity -> keep; unknown ("AT&T") -> literal ampersand
        self.out.append(f"&{name};" if name in name2codepoint else f"&amp;{name}")

    def handle_charref(self, name):
        if not self.skip and re.fullmatch(r"x[0-9a-fA-F]+|\d+", name):
            self.out.append(f"&#{name};")

    def result(self) -> str:
        self.close()
        while self.stack:
            self.out.append(f"</{self.stack.pop()}>")
        return "".join(self.out)


@lru_cache(maxsize=8192)
def sanitize_html(s: str) -> str:
    try:
        p = _Sanitizer()
        p.feed(s)
        return p.result()
    except Exception:                       # never let a weird note kill a save
        return html.escape(s, quote=False)


# ═════════════════════════════════════════════════════════════════════
#  HTML TEMPLATE  (CSS + JS embedded; raw strings, no escaping pitfalls)
# ═════════════════════════════════════════════════════════════════════
_MONO = "'JetBrains Mono',ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"
_SANS = "'Inter',system-ui,-apple-system,'Segoe UI',Roboto,sans-serif"

BASE_CSS = r"""
:root{--bg:#0d0f14;--bg2:#13161e;--bg3:#1a1e2a;--border:#252a38;--border2:#2e3548;
--text:#e2e8f0;--muted:#8892a4;--accent:#7c6af7;--teal:#5eead4;--orange:#f97316;
--green:#34d399;--yellow:#fbbf24;--red:#fb7185;--code-bg:#040608;--top-h:120px;
--mono:__MONO__;--sans:__SANS__;color-scheme:dark}
*{box-sizing:border-box;margin:0;padding:0}
html{scroll-behavior:smooth}
body{font-family:var(--sans);background:var(--bg);color:var(--text);font-size:14px;line-height:1.6}
[hidden]{display:none!important}
:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.skip-link{position:fixed;top:-60px;left:8px;z-index:1000;background:var(--accent);color:#0d0f14;font-size:12px;
font-weight:600;padding:8px 14px;border-radius:0 0 6px 6px;text-decoration:none;transition:top .15s}
.skip-link:focus{top:0}
button{font:inherit;cursor:pointer}
summary{list-style:none}
summary::marker{display:none;content:""}
summary::-webkit-details-marker{display:none}
.top{position:sticky;top:0;z-index:100;background:var(--bg2)}
.topbar{padding:12px 32px;border-bottom:1px solid var(--border);display:flex;align-items:center;gap:16px;flex-wrap:wrap}
.hamburger{display:none;align-items:center;justify-content:center;width:30px;height:30px;background:var(--bg3);
color:var(--text);border:1px solid var(--border2);border-radius:5px;font-size:15px;flex-shrink:0}
.brand h1{font-size:17px;font-weight:600;letter-spacing:-.3px;line-height:1.2}
.brand p{font-size:11px;color:var(--muted);margin-top:1px}
.search-bar{display:flex;align-items:center;gap:8px;flex:1;min-width:180px}
.search-bar input{flex:1;max-width:320px;background:var(--bg3);border:1px solid var(--border2);color:var(--text);
font-family:var(--mono);font-size:12px;padding:5px 12px;border-radius:4px;outline:none;transition:border-color .15s}
.search-bar input:focus{border-color:var(--accent)}
.search-bar kbd{font-family:var(--mono);font-size:10px;color:var(--muted);border:1px solid var(--border2);border-radius:3px;padding:0 5px}
.search-count{font-size:11px;color:var(--muted);font-family:var(--mono);white-space:nowrap}
.top-controls{display:flex;gap:6px;flex-shrink:0}
.ctrl-btn{font-family:var(--mono);font-size:10px;padding:5px 10px;border-radius:4px;background:var(--bg3);
border:1px solid var(--border2);color:var(--muted);transition:all .15s;white-space:nowrap}
.ctrl-btn:hover{color:var(--text);border-color:var(--accent)}
.nav{display:flex;gap:6px;flex-wrap:nowrap;overflow-x:auto;padding:10px 32px;border-bottom:1px solid var(--border);scrollbar-width:thin}
.nav a{font-size:11px;padding:4px 10px;border-radius:4px;background:var(--bg3);color:var(--muted);text-decoration:none;
border:1px solid var(--border);transition:all .15s;white-space:nowrap;font-family:var(--mono);flex-shrink:0}
.nav a:hover{color:var(--text);border-color:var(--border2)}
.nav a.nav-active{color:var(--text);border-color:var(--border2);background:var(--bg)}
.nav a .mod-count-pill{color:var(--dim,var(--muted));margin-left:4px;font-size:9px}
.page-layout{display:flex;align-items:flex-start}
.sidebar{width:260px;min-width:220px;max-width:280px;flex-shrink:0;position:sticky;top:var(--top-h);
height:calc(100vh - var(--top-h));overflow-y:auto;background:var(--bg2);border-right:1px solid var(--border)}
.sidebar-header{padding:10px 14px 8px;font-size:10px;font-weight:600;text-transform:uppercase;letter-spacing:.1em;
color:var(--muted);font-family:var(--mono);border-bottom:1px solid var(--border);background:var(--bg3);position:sticky;top:0;z-index:2}
.sidebar-module-title{padding:10px 14px 6px;font-size:11px;font-weight:600;border-bottom:1px solid var(--border);
display:flex;align-items:center;gap:8px}
.sidebar-dot{width:8px;height:8px;border-radius:50%;flex-shrink:0}
.sidebar-empty{padding:20px 14px;font-size:11px;color:var(--muted);font-family:var(--mono);text-align:center;line-height:1.8}
.sidebar-sub{padding:8px 14px 2px}
.sidebar-sub-title{font-size:10px;font-weight:600;text-transform:uppercase;letter-spacing:.08em;color:var(--muted);
padding:6px 0 4px;border-bottom:1px solid var(--border);margin-bottom:4px;font-family:var(--mono)}
.sidebar-entry{display:block;padding:5px 8px;margin:2px 0;font-size:11px;color:var(--muted);border-radius:4px;
border-left:2px solid transparent;line-height:1.4;text-decoration:none;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.sidebar-entry:hover{background:rgba(124,106,247,.08);color:var(--text);border-left-color:var(--accent)}
.sidebar-entry.active{background:rgba(124,106,247,.12);color:var(--accent);border-left-color:var(--accent)}
.main-content{flex:1;min-width:0}
.container{max-width:1100px;margin:0 auto;padding:32px}
.module,.entry{scroll-margin-top:calc(var(--top-h) + 12px)}
.module{display:block;margin-bottom:48px;border:1px solid var(--border);border-radius:10px;overflow:hidden}
.module-header{padding:18px 24px;display:flex;align-items:center;gap:14px;border-bottom:1px solid var(--border);
background:var(--chbg);list-style:none;cursor:pointer}
.module-header::-webkit-details-marker{display:none}
.mod-toggle{flex-shrink:0;width:20px;height:20px;display:flex;align-items:center;justify-content:center;
color:var(--muted);background:transparent;border:none;font-size:11px;transition:transform .15s}
.module:not([open]) .mod-toggle{transform:rotate(-90deg)}
.mod-num{width:36px;height:36px;border-radius:8px;display:flex;align-items:center;justify-content:center;font-size:12px;
font-weight:600;font-family:var(--mono);flex-shrink:0;background:var(--cbg);color:var(--c)}
.module-header h2{font-size:16px;font-weight:600;display:inline}
.mod-count{font-size:10px;color:var(--muted);font-family:var(--mono);margin-left:8px;font-weight:400}
.mod-badge{margin-left:auto;font-size:11px;padding:3px 10px;border-radius:20px;font-weight:500;white-space:nowrap;
font-family:var(--mono);background:var(--cbg);color:var(--c);border:1px solid var(--c)}
.module-body{padding:24px;background:var(--bg)}
.section{display:block}
.section-title{font-size:15px;font-weight:700;letter-spacing:.08em;margin:28px 0 12px;text-align:left;
padding:8px 14px;border-left:3px solid var(--accent);background:var(--bg3);border-radius:0 6px 6px 0;
list-style:none;cursor:pointer;display:flex;align-items:center;gap:8px}
.section-title::-webkit-details-marker{display:none}
.section-title h3{font-size:inherit;font-weight:inherit;letter-spacing:inherit;text-transform:uppercase;display:inline}
.sec-toggle{flex-shrink:0;width:14px;display:inline-flex;color:var(--muted);font-size:10px;transition:transform .15s}
.section:not([open]) .sec-toggle{transform:rotate(-90deg)}
.section:first-of-type .section-title,.overview+.section .section-title{margin-top:0}
.overview{font-size:13px;color:var(--muted);line-height:1.7;margin-bottom:16px;padding:12px 16px;background:var(--bg3);
border-radius:6px;border-left:3px solid var(--accent)}
.entry{margin-bottom:12px}
.cmd-block{border:1px solid var(--border);border-radius:8px;overflow:hidden;transition:border-color .15s}
.cmd-block:hover{border-color:var(--border2)}
.cmd-block.has-risk{border-left:3px solid var(--red)}
.cmd-block.has-risk .cmd-meta{background:rgba(251,113,133,.06)}
.cmd-meta{padding:9px 14px;background:var(--bg3);display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px}
.cmd-purpose{font-size:12px;font-weight:500}
.cmd-tags{display:flex;gap:4px;flex-wrap:wrap}
.tag{font-size:10px;padding:2px 8px;border-radius:3px;font-family:var(--mono);letter-spacing:.02em;border:none;transition:filter .15s}
.tag:hover{filter:brightness(1.3)}
.tag-when{background:rgba(124,106,247,.15);color:#a89cf7}
.tag-why{background:rgba(94,234,212,.1);color:#5eead4}
.tag-tool{background:rgba(249,115,22,.12);color:#fb923c}
.tag-risk{background:rgba(251,113,133,.12);color:#fb7185}
.pre-wrapper{border-top:1px solid var(--border)}
.entry-content{font-family:var(--mono);font-size:12px;line-height:1.7;padding:10px 14px;background:var(--code-bg);
color:#a8d8a8;white-space:pre-wrap;overflow-wrap:anywhere;tab-size:4}
.entry-content.nowrap{white-space:pre;overflow-x:auto}
.entry-content .h1{font-size:18px;font-weight:700;color:var(--text);display:block;margin:6px 0 2px}
.entry-content .h2{font-size:15px;font-weight:600;color:#a89cf7;display:block;margin:5px 0 2px}
.entry-content .h3{font-size:13px;font-weight:600;color:#5eead4;display:block;margin:4px 0 2px}
.entry-content .b{font-weight:700;color:var(--text)}
.entry-content .it{font-style:italic;color:#fbbf24}
.entry-content .sm{font-size:10px}
.entry-content .lg{font-size:15px}
.entry-content .ul1,.entry-content .ul2,.entry-content .ul3{display:block;padding-left:2ch;text-indent:-2ch}
.entry-content .ol1,.entry-content .ol2,.entry-content .ol3{display:block;padding-left:4ch;text-indent:-4ch}
.entry-content .ul2,.entry-content .ol2{margin-left:3ch}
.entry-content .ul3,.entry-content .ol3{margin-left:6ch}
.pre-tools{display:flex;justify-content:flex-end;gap:4px;padding:5px 8px;background:var(--bg3);border-bottom:1px solid var(--border)}
.tool-btn{font-family:var(--mono);font-size:9px;padding:3px 8px;border-radius:3px;
background:var(--bg);border:1px solid var(--border2);color:var(--muted);transition:all .15s;letter-spacing:.04em}
.tool-btn:hover{color:var(--teal);border-color:var(--teal)}
.copy-btn.copied{color:var(--green);border-color:var(--green)}
.copy-btn.warn{color:var(--yellow);border-color:var(--yellow)}
.wrap-btn[aria-pressed="true"]{color:var(--accent);border-color:var(--accent)}
.entry-content i{font-style:normal}.entry-content i.c{color:#8fae9d;font-style:italic}
.entry-content i.f{color:#7ec8e3}.entry-content i.v{color:#f0a05a}.entry-content i.s{color:#98d482}
.entry-content i.p{color:#ff9966}.entry-content i.k,.kw{color:#c792ea}
.tip-box{padding:10px 14px;border-radius:6px;margin:8px 0 0;font-size:12px;line-height:1.6}
.tip-warn{background:rgba(249,115,22,.08);border-left:3px solid var(--orange);color:#f5a97f}
.tip-info{background:rgba(124,106,247,.08);border-left:3px solid var(--accent);color:#c4bbf7}
.tip-ok{background:rgba(52,211,153,.08);border-left:3px solid var(--green);color:#6ee7b7}
.tip-box strong{font-weight:600;margin-right:4px}
table{width:100%;border-collapse:collapse;font-size:12px;margin:10px 0}
th{text-align:left;padding:7px 12px;background:var(--bg3);color:var(--muted);font-weight:500;font-size:11px;border-bottom:1px solid var(--border)}
td{padding:7px 12px;border-bottom:1px solid var(--border);vertical-align:top}
code{font-family:var(--mono);font-size:11px;background:var(--bg3);border:1px solid var(--border2);color:#a8d9ff;padding:1px 5px;border-radius:3px}
.var-bar{padding:7px 32px;border-bottom:1px solid var(--border);display:flex;flex-wrap:wrap;align-items:center;gap:6px 16px}
.var-title{font-size:10px;font-weight:600;letter-spacing:.1em;color:var(--muted);font-family:var(--mono)}
.var-item{display:flex;align-items:center;gap:6px;font-size:11px;color:var(--yellow);font-family:var(--mono)}
.var-item input{width:150px;background:var(--bg3);border:1px solid var(--border2);color:var(--text);font-family:var(--mono);
font-size:11px;padding:3px 8px;border-radius:4px;outline:none;transition:border-color .15s}
.var-item input:focus{border-color:var(--accent)}
.var-reset{font-family:var(--mono);font-size:10px;padding:3px 9px;border-radius:3px;background:var(--bg3);border:1px solid var(--border2);
color:var(--muted);cursor:pointer;margin-left:auto}
.var-reset:hover{color:var(--teal);border-color:var(--teal)}
mark.x{background:rgba(251,191,36,.12);color:#fbbf24;border-radius:3px;padding:0 2px;border-bottom:1px dashed rgba(251,191,36,.55)}
mark.x.set{background:rgba(94,234,212,.12);color:#5eead4;border-bottom-color:rgba(94,234,212,.55)}
::highlight(search){background:rgba(251,191,36,.35);color:#fff}
@keyframes flash{0%{box-shadow:0 0 0 3px rgba(124,106,247,.6)}100%{box-shadow:0 0 0 0 rgba(124,106,247,0)}}
.flash{animation:flash 1s ease-out;border-radius:8px}
::-webkit-scrollbar{width:6px;height:6px}::-webkit-scrollbar-track{background:var(--bg)}
::-webkit-scrollbar-thumb{background:var(--border2);border-radius:3px}::-webkit-scrollbar-thumb:hover{background:var(--accent)}
.footer{text-align:center;padding:28px;color:var(--muted);font-size:11px;border-top:1px solid var(--border);font-family:var(--mono)}
/* command palette */
.palette-overlay{position:fixed;inset:0;z-index:500;background:rgba(5,6,10,.6);display:flex;align-items:flex-start;
justify-content:center;padding-top:12vh}
.palette{width:min(560px,92vw);max-height:70vh;background:var(--bg2);border:1px solid var(--border2);border-radius:10px;
box-shadow:0 20px 60px rgba(0,0,0,.5);display:flex;flex-direction:column;overflow:hidden}
.palette input{border:none;border-bottom:1px solid var(--border);background:var(--bg3);color:var(--text);
font-family:var(--mono);font-size:13px;padding:13px 16px;outline:none}
.palette-results{overflow-y:auto;flex:1}
.palette-item{padding:9px 16px;cursor:pointer;border-bottom:1px solid var(--bg3);display:flex;flex-direction:column;gap:1px}
.palette-item .pi-label{font-size:12px;color:var(--text)}
.palette-item .pi-sub{font-size:10px;color:var(--muted);font-family:var(--mono)}
.palette-item.active{background:rgba(124,106,247,.14)}
.palette-item.active .pi-label{color:var(--accent)}
.palette-empty{padding:16px;font-size:12px;color:var(--muted);text-align:center}
.palette-hint{padding:7px 16px;font-size:10px;color:var(--dim,var(--muted));border-top:1px solid var(--border);
font-family:var(--mono);background:var(--bg3)}
/* ── typography & spacing polish (colors untouched) ── */
html{-webkit-text-size-adjust:100%;text-size-adjust:100%}
body{-webkit-font-smoothing:antialiased;-moz-osx-font-smoothing:grayscale;text-rendering:optimizeLegibility;
font-feature-settings:"cv11","ss01","calt";font-kerning:normal;line-height:1.65;letter-spacing:.005em;word-spacing:0;hyphens:none}
.brand h1{font-size:18px;letter-spacing:-.01em;line-height:1.25;text-wrap:balance}
.brand p{font-size:11.5px;margin-top:3px;letter-spacing:.02em}
.topbar{gap:14px 18px}
.search-bar input{font-size:12.5px;padding:6px 12px;line-height:1.4}
.search-bar kbd{line-height:1.5;padding:0 6px}
.ctrl-btn{font-size:10.5px;padding:6px 11px;line-height:1.3;letter-spacing:.02em}
.nav{gap:6px;padding:10px 32px}
.nav a{font-size:11.5px;padding:5px 11px;line-height:1.4;letter-spacing:.01em}
.nav a .mod-count-pill{margin-left:6px;font-size:9.5px;font-variant-numeric:tabular-nums}
.sidebar-header{padding:11px 16px 9px;letter-spacing:.12em}
.sidebar-module-title{padding:11px 16px 8px;font-size:11.5px;line-height:1.4;letter-spacing:.01em}
.sidebar-sub{padding:9px 14px 4px}
.sidebar-sub-title{padding:6px 0 5px;margin-bottom:5px;letter-spacing:.1em;line-height:1.4}
.sidebar-entry{padding:6px 10px;margin:1px 0;font-size:11.5px;line-height:1.45;letter-spacing:.005em}
.container{padding:32px 36px 40px}
.module{margin-bottom:40px}
.module-header{padding:18px 24px;gap:14px}
.mod-num{font-variant-numeric:tabular-nums;letter-spacing:.02em}
.module-header h2{font-size:16.5px;line-height:1.35;letter-spacing:-.005em;text-wrap:balance}
.mod-count{margin-left:10px;letter-spacing:.03em;font-variant-numeric:tabular-nums;vertical-align:1px}
.mod-badge{padding:3px 11px;font-size:11px;line-height:1.5;letter-spacing:.02em}
.module-body{padding:24px 26px 20px}
.section-title{font-size:14px;letter-spacing:.09em;line-height:1.4;margin:30px 0 14px;padding:9px 16px}
.section-title h3{line-height:1.4}
.overview{font-size:13px;line-height:1.75;padding:13px 18px;margin-bottom:18px;text-wrap:pretty}
.overview p+p,.tip-box p+p{margin-top:.6em}
.overview ul,.overview ol,.tip-box ul,.tip-box ol{margin:.45em 0 .2em;padding-left:1.4em}
.overview li,.tip-box li{margin:.2em 0;padding-left:.15em}
.overview a,.tip-box a{color:inherit;text-decoration:underline;text-decoration-thickness:1px;text-underline-offset:3px}
.overview strong,.tip-box strong{font-weight:600}
.entry{margin-bottom:14px}
.entry:last-child{margin-bottom:4px}
.cmd-block{border-radius:8px}
.cmd-meta{padding:10px 16px;gap:8px 12px}
.cmd-purpose{font-size:13px;font-weight:500;line-height:1.45;letter-spacing:.005em;text-wrap:pretty}
.cmd-tags{gap:5px}
.tag{font-size:10.5px;padding:2px 9px;line-height:1.55;letter-spacing:.03em}
.pre-tools{gap:5px;padding:6px 10px}
.tool-btn{font-size:9.5px;padding:3px 9px;line-height:1.5;letter-spacing:.06em}
.entry-content{font-size:12.5px;line-height:1.75;padding:14px 18px;letter-spacing:0;word-spacing:0;
font-variant-ligatures:none;font-feature-settings:"liga" 0,"calt" 0;font-kerning:none;tab-size:4;-moz-tab-size:4;
overflow-wrap:break-word;word-break:normal;hyphens:none;text-rendering:auto}
.entry-content.nowrap{overflow-wrap:normal}
.entry-content .h1,.entry-content .h2,.entry-content .h3,
.entry-content .ul1,.entry-content .ul2,.entry-content .ul3,
.entry-content .ol1,.entry-content .ol2,.entry-content .ol3{display:inline-block;width:100%;vertical-align:top;box-sizing:border-box}
.entry-content .h1,.entry-content .h2,.entry-content .h3{line-height:1.35;text-wrap:balance;font-feature-settings:"cv11","ss01"}
.entry-content .h1{margin:12px 0 5px;letter-spacing:-.01em}
.entry-content .h2{margin:10px 0 4px;letter-spacing:-.005em}
.entry-content .h3{margin:8px 0 3px}
.entry-content>.h1:first-child,.entry-content>.h2:first-child,.entry-content>.h3:first-child{margin-top:0}
.entry-content .ul1,.entry-content .ul2,.entry-content .ul3{padding-left:2.2ch;text-indent:-2.2ch;margin-top:0;margin-bottom:2px}
.entry-content .ol1,.entry-content .ol2,.entry-content .ol3{padding-left:3.4ch;text-indent:-3.4ch;margin-top:0;margin-bottom:2px}
.entry-content .ul2,.entry-content .ol2{margin-left:3ch;width:calc(100% - 3ch)}
.entry-content .ul3,.entry-content .ol3{margin-left:6ch;width:calc(100% - 6ch)}
.entry-content .sm,.entry-content .lg{line-height:1.5}
.tip-box{padding:11px 16px;margin:10px 0 0;font-size:12.5px;line-height:1.7;text-wrap:pretty}
.tip-box strong{margin-right:0;letter-spacing:.01em}
.tip-box>:first-child,.overview>:first-child{margin-top:0}
.tip-box>:last-child,.overview>:last-child{margin-bottom:0}
.tip-box table,.overview table{margin:4px 0}
table{font-size:12.5px;margin:12px 0;line-height:1.55}
th{padding:8px 14px;font-size:11px;letter-spacing:.06em;text-transform:uppercase;line-height:1.4}
td{padding:8px 14px;line-height:1.6}
tbody tr:last-child td{border-bottom:none}
code{font-size:11.5px;padding:1px 6px;line-height:1.5;font-variant-ligatures:none;font-feature-settings:"liga" 0,"calt" 0;word-spacing:0}
kbd{line-height:1.5}
.var-bar{padding:9px 32px;gap:8px 18px}
.var-title{letter-spacing:.12em}
.var-item{gap:7px;line-height:1.4}
.var-item input{padding:4px 9px;line-height:1.4}
.var-reset{padding:4px 10px;line-height:1.4}
mark.x{padding:0 3px}
.footer{padding:30px 28px;line-height:1.7;letter-spacing:.04em}
.palette input{font-size:13.5px;padding:14px 18px}
.palette-item{padding:10px 18px;gap:3px}
.palette-item .pi-label{line-height:1.4}
.palette-hint{padding:8px 18px;letter-spacing:.02em}
@media (max-width:900px){
  .hamburger{display:inline-flex}
  .brand p{display:none}
  .brand{flex:1;min-width:0}
  .search-bar{order:3;flex-basis:100%;min-width:0}
  .search-bar input{max-width:none}
  .sidebar{position:fixed;top:0;left:0;height:100%;width:280px;max-width:85vw;transform:translateX(-100%);
    transition:transform .2s ease;z-index:220;box-shadow:2px 0 18px rgba(0,0,0,.5)}
  body.sidebar-open .sidebar{transform:translateX(0)}
  body.sidebar-open::after{content:'';position:fixed;inset:0;background:rgba(0,0,0,.5);z-index:210}
  .container{padding:16px 14px 28px}
  .module-body{padding:18px 16px 14px}
  .entry-content{padding:12px 14px}
  .topbar,.nav,.var-bar{padding-left:16px;padding-right:16px}
  .ctrl-btn span{display:none}
  #collapseAllBtn::before{content:"\2212  "}
  #expandAllBtn::before{content:"+  "}
}
@media (prefers-reduced-motion:reduce){
  html{scroll-behavior:auto}
  .flash{animation:none;outline:3px solid var(--accent)}
  .mod-toggle,.sec-toggle,.sidebar{transition:none}
}
@media print{.top,.sidebar,.pre-tools,.hamburger{display:none!important}body{background:#fff;color:#000}
.module,.module-body{background:#fff;border-color:#999}.module{display:block!important}
.section{display:block!important}.cmd-block{border-color:#999}
.cmd-meta,.section-title,.overview{background:#eee;color:#000}.entry-content{background:#f5f5f5!important;color:#111!important}
.entry-content *{color:#111!important}.tip-box{background:#f5f5f5!important;color:#111!important}
.entry{break-inside:avoid}mark.x{background:none!important;border:0}}
""".replace("__MONO__", _MONO).replace("__SANS__", _SANS) + "\n".join(
    f".c-{k}{{--c:{v['color']};--cbg:{v['bg']};--chbg:{v['hbg']}}}"
    for k, v in MODULE_COLORS.items())

BASE_JS = r"""
(function () {
  'use strict';
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  var ACCENT = {teal:'#5eead4', purple:'#a89cf7', yellow:'#fbbf24', orange:'#fb923c', green:'#34d399', red:'#fb7185'};
  var REDUCE = !!(window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches);
  function scrollTo(node) { if (node) node.scrollIntoView({behavior: REDUCE ? 'auto' : 'smooth', block: 'start'}); }

  /* keep --top-h in sync with the sticky header height */
  var top = $('.top');
  function setTop() { document.documentElement.style.setProperty('--top-h', top.offsetHeight + 'px'); }
  setTop(); window.addEventListener('resize', setTop);
  if (window.ResizeObserver) new ResizeObserver(setTop).observe(top);

  /* ── collapse state (modules & sections are native <details>) ───────── */
  var COLKEY = 'rt-collapse:' + location.pathname + '|' + document.title;
  var collapsibles = $$('details.module, details.section');
  var searchSnapshot = null;   /* open-state saved while a search query forces everything open */
  function loadCollapse() {
    try { return JSON.parse(localStorage.getItem(COLKEY) || '{}') || {}; } catch (_) { return {}; }
  }
  function saveCollapse() {
    if (searchSnapshot) return;           /* never persist the forced-open state while searching */
    var state = {};
    collapsibles.forEach(function (d) { state[d.id] = d.open; });
    try { localStorage.setItem(COLKEY, JSON.stringify(state)); } catch (_) {}
  }
  (function () {
    var saved = loadCollapse();
    collapsibles.forEach(function (d) {
      if (Object.prototype.hasOwnProperty.call(saved, d.id)) d.open = saved[d.id];
      d.addEventListener('toggle', saveCollapse);
    });
  })();
  function openAncestors(el) {
    var sec = el.closest ? el.closest('details.section') : null;
    var mod = el.closest ? el.closest('details.module') : null;
    var changed = false;
    if (sec && !sec.open) { sec.open = true; changed = true; }
    if (mod && !mod.open) { mod.open = true; changed = true; }
    if (changed) saveCollapse();
  }
  var collapseAllBtn = $('#collapseAllBtn'), expandAllBtn = $('#expandAllBtn');
  if (collapseAllBtn) collapseAllBtn.addEventListener('click', function () {
    collapsibles.forEach(function (d) { d.open = false; }); saveCollapse();
  });
  if (expandAllBtn) expandAllBtn.addEventListener('click', function () {
    collapsibles.forEach(function (d) { d.open = true; }); saveCollapse();
  });

  /* ── copy / permalink / wrap tools on each code block ────────────────── */
  document.addEventListener('click', function (e) {
    var btn = e.target.closest ? e.target.closest('.tool-btn') : null;
    if (!btn) return;
    var wrapper = btn.closest('.pre-wrapper');
    var contentEl = wrapper ? wrapper.querySelector('.entry-content') : null;

    function plainText(el) {          /* textContent + a line break after every list item */
      var c = el.cloneNode(true);
      var items = c.querySelectorAll('.ul1,.ul2,.ul3,.ol1,.ol2,.ol3');
      items.forEach(function (n) { n.appendChild(document.createTextNode('\n')); });
      items.forEach(function (n) {      /* text sitting directly before a list item needs its own line too */
        var p = n.previousSibling;
        if (p && p.textContent && !/\n$/.test(p.textContent)) n.parentNode.insertBefore(document.createTextNode('\n'), n);
      });
      return c.textContent;
    }

    function copyText(text, onOk) {
      function fallback() {
        var ta = document.createElement('textarea');
        ta.value = text; ta.style.cssText = 'position:fixed;opacity:0';
        document.body.appendChild(ta); ta.select();
        try { document.execCommand('copy'); onOk(); } catch (_) {}
        document.body.removeChild(ta);
      }
      if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(onOk, fallback);
      else fallback();
    }

    if (btn.classList.contains('copy-btn')) {
      var text = contentEl ? plainText(contentEl).replace(/\s+$/, '') : '';
      var unset = contentEl ? contentEl.querySelectorAll('mark.x:not(.set)').length : 0;
      copyText(text, function () {
        btn.classList.remove('copied', 'warn');
        if (unset > 0) {
          btn.textContent = 'COPIED · ' + unset + ' UNSET'; btn.classList.add('warn');
        } else {
          btn.textContent = 'COPIED'; btn.classList.add('copied');
        }
        setTimeout(function () { btn.textContent = 'COPY'; btn.classList.remove('copied', 'warn'); }, 2200);
      });
    } else if (btn.classList.contains('perma-btn')) {
      var id = btn.getAttribute('data-id');
      var url = location.origin + location.pathname + '#' + encodeURIComponent(id);
      copyText(url, function () {
        var old = btn.textContent; btn.textContent = 'LINKED'; btn.classList.add('copied');
        setTimeout(function () { btn.textContent = old; btn.classList.remove('copied'); }, 1600);
      });
    } else if (btn.classList.contains('wrap-btn')) {
      if (contentEl) {
        var on = contentEl.classList.toggle('nowrap');
        btn.setAttribute('aria-pressed', on ? 'true' : 'false');
        btn.textContent = on ? 'UNWRAP' : 'WRAP';
      }
    }
  });

  /* ── tag chips: click to filter the page by that tag's text ─────────── */
  document.addEventListener('click', function (e) {
    var tag = e.target.closest ? e.target.closest('.tag') : null;
    if (!tag) return;
    input.value = tag.textContent.trim();
    runSearch();
    input.focus();
  });

  /* ── search: debounced, index built once, no DOM rewriting ──────────── */
  var input = $('#searchInput'), counter = $('#searchCount'), main = $('#mainContent');
  /* search index is built lazily on the first query (keeps page open fast) and
     is made from the real content parts, so the COPY button label never matches */
  var index = null;
  function entryText(node) {
    var out = [];
    ['.cmd-purpose', '.cmd-tags', '.entry-content', '.tip-box'].forEach(function (s) {
      var x = node.querySelector(s); if (x) out.push(x.textContent);
    });
    return out.join('\n').toLowerCase();
  }
  function buildIndex() {
    index = $$('.entry').map(function (node) { return {el: node, text: entryText(node)}; });
  }
  var hasHL = !!(window.CSS && CSS.highlights && typeof Highlight !== 'undefined');
  var timer;
  function runSearch() {
    var q = input.value.trim().toLowerCase(), n = 0;
    if (q && !index) buildIndex();
    if (q && !searchSnapshot) {
      searchSnapshot = collapsibles.map(function (d) { return {el: d, open: d.open}; });
      collapsibles.forEach(function (d) { d.open = true; });
    } else if (!q && searchSnapshot) {
      searchSnapshot.forEach(function (s) { s.el.open = s.open; });
      searchSnapshot = null;
    }
    (index || []).forEach(function (it) {
      var m = !q || it.text.indexOf(q) !== -1;
      it.el.hidden = !m; if (m && q) n++;
    });
    $$('.section').forEach(function (s) { s.hidden = !!q && !s.querySelector('.entry:not([hidden])'); });
    $$('.module').forEach(function (m) { m.hidden = !!q && !m.querySelector('.entry:not([hidden])'); });
    counter.textContent = q ? (n ? n + (n === 1 ? ' match' : ' matches') : 'no results') : '';
    syncSidebar();
    if (hasHL) {
      CSS.highlights.delete('search');
      if (q) {
        var ranges = [], w = document.createTreeWalker(main, NodeFilter.SHOW_TEXT, null), node;
        while ((node = w.nextNode()) && ranges.length < 3000) {
          var p = node.parentElement;
          if (!p || p.closest('[hidden]') || p.closest('.tool-btn')) continue;
          var t = node.nodeValue.toLowerCase(), i = t.indexOf(q);
          while (i !== -1 && ranges.length < 3000) {
            var r = new Range(); r.setStart(node, i); r.setEnd(node, i + q.length); ranges.push(r);
            i = t.indexOf(q, i + q.length);
          }
        }
        if (ranges.length) CSS.highlights.set('search', new Highlight(...ranges));
      }
    }
  }
  input.addEventListener('input', function () { clearTimeout(timer); timer = setTimeout(runSearch, 120); });
  document.addEventListener('keydown', function (e) {
    var tag = (e.target.tagName || '').toLowerCase();
    if (e.key === '/' && tag !== 'input' && tag !== 'textarea' && !paletteOpen()) {
      e.preventDefault(); input.focus(); input.select();
    } else if (e.key === 'Escape' && e.target === input) { input.value = ''; runSearch(); input.blur(); }
  });

  /* ── sidebar navigator ───────────────────────────────────────────────── */
  var sidebar = $('#sidebar'), curModule = null, lock = 0, entryIO = null;
  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls; if (text != null) n.textContent = text; return n;
  }
  function trackEntries(mod) {
    if (entryIO) entryIO.disconnect();
    if (!window.IntersectionObserver) return;
    entryIO = new IntersectionObserver(function (list) {
      list.forEach(function (en) {
        if (!en.isIntersecting) return;
        $$('.sidebar-entry', sidebar).forEach(function (a) { a.classList.remove('active'); });
        var a = $('.sidebar-entry[href="#' + en.target.id + '"]', sidebar);
        if (a) a.classList.add('active');
      });
    }, {rootMargin: '-15% 0px -75% 0px'});
    $$('.entry', mod).forEach(function (en) { entryIO.observe(en); });
  }
  function buildSidebar(modId) {
    var mod = document.getElementById(modId);
    sidebar.textContent = '';
    sidebar.appendChild(el('div', 'sidebar-header', 'Navigator'));
    if (!mod) { sidebar.appendChild(el('div', 'sidebar-empty', 'Module not found.')); return; }
    curModule = modId;
    var title = el('div', 'sidebar-module-title');
    var dot = el('span', 'sidebar-dot');
    dot.style.background = ACCENT[mod.getAttribute('data-color')] || '#7c6af7';
    title.appendChild(dot); title.appendChild(el('span', null, mod.dataset.name || ''));
    sidebar.appendChild(title);
    var secs = $$('.section', mod);
    if (!secs.length) { sidebar.appendChild(el('div', 'sidebar-empty', 'No sections yet.')); return; }
    secs.forEach(function (s) {
      var box = el('div', 'sidebar-sub');
      box.appendChild(el('div', 'sidebar-sub-title', s.dataset.name || ''));
      var ents = $$('.entry', s);
      if (!ents.length) box.appendChild(el('div', 'sidebar-empty', '— empty —'));
      ents.forEach(function (en) {
        var a = el('a', 'sidebar-entry', $('.cmd-purpose', en).textContent.trim());
        a.href = '#' + en.id; a.title = a.textContent; box.appendChild(a);
      });
      sidebar.appendChild(box);
    });
    trackEntries(mod);
  }
  /* hide sidebar links whose entry is currently hidden by the search */
  function syncSidebar() {
    $$('.sidebar-entry', sidebar).forEach(function (a) {
      var t = document.getElementById(a.getAttribute('href').slice(1));
      a.hidden = !!(t && t.hidden);
    });
    $$('.sidebar-sub', sidebar).forEach(function (b) {
      var ents = $$('.sidebar-entry', b);
      b.hidden = ents.length > 0 && ents.every(function (a) { return a.hidden; });
    });
  }
  function closeDrawer() {
    document.body.classList.remove('sidebar-open');
    if (hamburger) hamburger.setAttribute('aria-expanded', 'false');
  }
  function openModule(id, link, scroll) {
    $$('.nav a').forEach(function (a) { a.classList.remove('nav-active'); });
    if (link) link.classList.add('nav-active');
    buildSidebar(id);
    syncSidebar();
    if (scroll) {
      lock = Date.now() + 900;
      var m = document.getElementById(id);
      if (m) { if (m.tagName === 'DETAILS' && !m.open) { m.open = true; saveCollapse(); } scrollTo(m); }
    }
  }
  $('.nav').addEventListener('click', function (e) {
    var a = e.target.closest('a'); if (!a) return;
    e.preventDefault(); openModule(a.getAttribute('href').slice(1), a, true); closeDrawer();
  });
  sidebar.addEventListener('click', function (e) {
    var a = e.target.closest('.sidebar-entry'); if (!a) return;
    $$('.sidebar-entry', sidebar).forEach(function (x) { x.classList.remove('active'); });
    a.classList.add('active');
    gotoId(a.getAttribute('href').slice(1), false);
    closeDrawer();
  });
  /* follow the module being read */
  if (window.IntersectionObserver) {
    var io = new IntersectionObserver(function (list) {
      if (Date.now() < lock) return;
      list.forEach(function (en) {
        if (en.isIntersecting && en.target.id !== curModule) {
          var link = $('.nav a[href="#' + en.target.id + '"]');
          openModule(en.target.id, link, false);
        }
      });
    }, {rootMargin: '-25% 0px -65% 0px'});
    $$('.module').forEach(function (m) { io.observe(m); });
  }
  var first = $('.module');
  if (first) openModule(first.id, $('.nav a'), false);

  /* unified "jump to id" used by sidebar clicks, the palette and deep links:
     opens whatever <details> contain the target, scrolls to it, flashes it */
  function gotoId(id, openModuleNav) {
    var tgt = document.getElementById(id);
    if (!tgt) return;
    if (history.replaceState) { try { history.replaceState(null, '', '#' + encodeURIComponent(id)); } catch (_) {} }
    openAncestors(tgt);
    var pm = tgt.closest('.module');
    if (openModuleNav !== false && pm && pm.id !== curModule) {
      openModule(pm.id, $('.nav a[href="#' + pm.id + '"]'), false);
    }
    scrollTo(tgt);
    tgt.classList.remove('flash'); void tgt.offsetWidth; tgt.classList.add('flash');
  }

  /* ── mobile drawer ────────────────────────────────────────────────────── */
  var hamburger = $('#hamburgerBtn');
  if (hamburger) {
    hamburger.addEventListener('click', function () {
      var open = document.body.classList.toggle('sidebar-open');
      hamburger.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
    document.addEventListener('click', function (e) {
      if (!document.body.classList.contains('sidebar-open')) return;
      if (sidebar.contains(e.target) || e.target === hamburger || hamburger.contains(e.target)) return;
      closeDrawer();
    });
  }

  /* ── variables: $NAME / ${NAME} in commands follow the inputs of the VARS bar ── */
  var varBar = $('.var-bar');
  if (varBar) {
    var VARKEY = 'rt-vars:' + location.pathname + '|' + document.title;
    var vInputs = $$('input[data-var]', varBar), vMarks = null, vTimer, defaults = {}, saved = {};
    vInputs.forEach(function (i) { defaults[i.getAttribute('data-var')] = i.value; });
    try { saved = JSON.parse(localStorage.getItem(VARKEY) || '{}') || {}; } catch (_) { saved = {}; }
    vInputs.forEach(function (i) {
      var n = i.getAttribute('data-var'); if (typeof saved[n] === 'string') i.value = saved[n];
    });
    var applyVars = function () {
      if (!vMarks) vMarks = $$('mark.x').map(function (m) { return {el: m, o: m.textContent, n: m.getAttribute('data-v')}; });
      var vals = {};
      vInputs.forEach(function (i) { vals[i.getAttribute('data-var')] = i.value; });
      vMarks.forEach(function (m) {
        var v = vals[m.n];
        if (v) { m.el.textContent = v; m.el.className = 'x set'; }
        else { m.el.textContent = m.o; m.el.className = 'x'; }
      });
      index = null;                     /* search index must see the new text */
      paletteIndex = null;              /* palette index must see the new text too */
    };
    var saveVars = function () {
      var o = {};
      vInputs.forEach(function (i) { var n = i.getAttribute('data-var'); if (i.value !== defaults[n]) o[n] = i.value; });
      try {
        if (Object.keys(o).length) localStorage.setItem(VARKEY, JSON.stringify(o)); else localStorage.removeItem(VARKEY);
      } catch (_) {}
    };
    varBar.addEventListener('input', function () {
      clearTimeout(vTimer); vTimer = setTimeout(function () { applyVars(); saveVars(); }, 80);
    });
    var vReset = $('.var-reset', varBar);
    if (vReset) vReset.addEventListener('click', function () {
      vInputs.forEach(function (i) { i.value = defaults[i.getAttribute('data-var')]; });
      applyVars(); saveVars();
    });
    applyVars();
  }

  /* ── command palette (Ctrl/Cmd+K): fuzzy jump to any module/section/entry ── */
  var overlay = $('#paletteOverlay'), pInput = $('#paletteInput'), pResults = $('#paletteResults');
  var paletteIndex = null, pSelected = 0, pLastFocus = null;
  function paletteOpen() { return overlay && !overlay.hidden; }
  function buildPaletteIndex() {
    var items = [];
    $$('.module').forEach(function (m) {
      items.push({type: 'module', id: m.id, label: m.dataset.name || '', sub: 'Module', text: ''});
    });
    $$('.section').forEach(function (s) {
      var mod = s.closest('.module');
      items.push({
        type: 'section', id: s.id, label: s.dataset.name || '',
        sub: (mod ? mod.dataset.name || '' : ''), text: ''
      });
    });
    $$('.entry').forEach(function (en) {
      var mod = en.closest('.module'), sec = en.closest('.section');
      var purpose = $('.cmd-purpose', en);
      items.push({
        type: 'entry', id: en.id, label: purpose ? purpose.textContent.trim() : '(entry)',
        sub: (mod ? mod.dataset.name || '' : '') + (sec ? '  ›  ' + (sec.dataset.name || '') : ''),
        text: entryText(en)
      });
    });
    return items;
  }
  function paletteRender(list) {
    pResults.textContent = '';
    if (!list.length) { pResults.appendChild(el('div', 'palette-empty', 'No matches')); return; }
    pSelected = Math.min(pSelected, list.length - 1);
    list.forEach(function (it, i) {
      var row = el('div', 'palette-item' + (i === pSelected ? ' active' : ''));
      row.setAttribute('role', 'option'); row.id = 'pi-' + i; row.dataset.idx = i;
      row.appendChild(el('span', 'pi-label', (it.type === 'module' ? '▣ ' : it.type === 'section' ? '▸ ' : '› ') + it.label));
      if (it.sub) row.appendChild(el('span', 'pi-sub', it.sub));
      pResults.appendChild(row);
    });
  }
  function paletteFilter(q) {
    if (!paletteIndex) paletteIndex = buildPaletteIndex();
    q = q.trim().toLowerCase();
    if (!q) return paletteIndex.slice(0, 40);
    var scored = [];
    paletteIndex.forEach(function (it) {
      var label = it.label.toLowerCase();
      var hay = label + ' ' + it.sub.toLowerCase() + ' ' + it.text;
      var score = label.indexOf(q) === 0 ? 0 : label.indexOf(q) !== -1 ? 1 : hay.indexOf(q) !== -1 ? 2 : -1;
      if (score !== -1) scored.push({it: it, score: score});
    });
    scored.sort(function (a, b) { return a.score - b.score; });
    return scored.slice(0, 40).map(function (s) { return s.it; });
  }
  var pCurrent = [];
  function paletteRun() { pCurrent = paletteFilter(pInput.value); pSelected = 0; paletteRender(pCurrent); }
  function openPalette() {
    if (!overlay) return;
    pLastFocus = document.activeElement;
    overlay.hidden = false;
    pInput.value = ''; paletteRun();
    pInput.focus();
  }
  function closePalette() {
    if (!overlay) return;
    overlay.hidden = true;
    if (pLastFocus && pLastFocus.focus) pLastFocus.focus();
  }
  function paletteActivate(idx, copyInstead) {
    var it = pCurrent[idx]; if (!it) return;
    closePalette();
    if (copyInstead && it.type === 'entry') {
      var node = document.getElementById(it.id);
      var ce = node ? node.querySelector('.entry-content') : null;
      if (ce && navigator.clipboard) navigator.clipboard.writeText(ce.textContent.replace(/\s+$/, '')).catch(function () {});
      gotoId(it.id, true);
    } else {
      gotoId(it.id, true);
    }
    closeDrawer();
  }
  if (overlay) {
    var paletteBtn = $('#paletteBtn');
    if (paletteBtn) paletteBtn.addEventListener('click', openPalette);
    document.addEventListener('keydown', function (e) {
      if ((e.ctrlKey || e.metaKey) && (e.key === 'k' || e.key === 'K')) { e.preventDefault(); paletteOpen() ? closePalette() : openPalette(); }
      else if (e.key === 'Escape' && paletteOpen()) { e.preventDefault(); closePalette(); }
    });
    pInput.addEventListener('input', paletteRun);
    pInput.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowDown') { e.preventDefault(); pSelected = Math.min(pSelected + 1, pCurrent.length - 1); paletteRender(pCurrent); }
      else if (e.key === 'ArrowUp') { e.preventDefault(); pSelected = Math.max(pSelected - 1, 0); paletteRender(pCurrent); }
      else if (e.key === 'Enter') { e.preventDefault(); paletteActivate(pSelected, e.shiftKey); }
    });
    pResults.addEventListener('click', function (e) {
      var row = e.target.closest('.palette-item'); if (!row) return;
      paletteActivate(parseInt(row.dataset.idx, 10), false);
    });
    overlay.addEventListener('click', function (e) { if (e.target === overlay) closePalette(); });
  }

  /* ── deep link (#entry-id): open its ancestors and flash the target ─── */
  if (location.hash.length > 1) {
    try { gotoId(decodeURIComponent(location.hash.slice(1)), true); } catch (_) {}
  }
})();
"""

PAGE_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>__TITLE__</title>
<style>__CSS__</style>
</head>
<body>
<a href="#mainContent" class="skip-link">Skip to notes</a>
<div class="top">
  <div class="topbar">
    <button class="hamburger" id="hamburgerBtn" type="button" aria-label="Toggle navigator" aria-expanded="false" aria-controls="sidebar">☰</button>
    <div class="brand"><h1>__TITLE__</h1><p>__SUBTITLE__ · __DATE__</p></div>
    <div class="search-bar" role="search">
      <input type="text" id="searchInput" placeholder="Search notes…" autocomplete="off" spellcheck="false" aria-label="Search notes">
      <kbd>/</kbd><span class="search-count" id="searchCount" aria-live="polite"></span>
    </div>
    <div class="top-controls">
      <button type="button" class="ctrl-btn" id="paletteBtn" title="Command palette (Ctrl/Cmd+K)">⌘K<span> Jump to…</span></button>
      <button type="button" class="ctrl-btn" id="collapseAllBtn"><span>Collapse </span>all</button>
      <button type="button" class="ctrl-btn" id="expandAllBtn"><span>Expand </span>all</button>
    </div>
  </div>
__VARS__
  <nav class="nav" aria-label="Modules">__NAV__</nav>
</div>
<div class="page-layout">
  <aside class="sidebar" id="sidebar" aria-label="Navigator"></aside>
  <div class="main-content">
    <main class="container" id="mainContent">
__MODULES__
    </main>
    <div class="footer">__TITLE__ · For authorized testing only · __DATE__</div>
  </div>
</div>
<div class="palette-overlay" id="paletteOverlay" hidden>
  <div class="palette" role="dialog" aria-modal="true" aria-label="Command palette">
    <input type="text" id="paletteInput" placeholder="Jump to a module, section, or entry…" autocomplete="off" spellcheck="false" aria-label="Jump to">
    <div class="palette-results" id="paletteResults" role="listbox"></div>
    <div class="palette-hint">↑↓ navigate · Enter jump · Shift+Enter copy · Esc close</div>
  </div>
</div>
<script type="application/json" id="rt-data">__DATA__</script>
<script>__JS__</script>
</body>
</html>
"""
_PAGE_RE = re.compile(r"__(TITLE|SUBTITLE|DATE|NAV|MODULES|DATA|CSS|JS|VARS)__")


def esc(s) -> str:
    return html.escape(str(s), quote=True)


def _entry_html(e: dict, names: tuple = ()) -> str:
    return _entry_html_cached(e["id"], e["purpose"], e["code"], e["note"], e["note_type"],
                              tuple((t["type"], t["text"]) for t in e["tags"]), names)


@lru_cache(maxsize=20000)
def _entry_html_cached(eid, purpose, code, note, note_type, tag_pairs, names) -> str:
    tags = "".join(
        f'<button type="button" class="tag tag-{ty}" data-tag-type="{ty}" '
        f'title="Filter by: {esc(tx)}">{esc(tx)}</button>' for ty, tx in tag_pairs)
    has_risk = any(ty == "risk" for ty, _ in tag_pairs)
    meta = (f'<div class="cmd-meta"><h4 class="cmd-purpose">{esc(purpose)}</h4>'
            + (f'<div class="cmd-tags">{tags}</div>' if tags else "") + "</div>")
    body = ""
    if code:
        body = ('<div class="pre-wrapper"><div class="pre-tools">'
                '<button class="tool-btn wrap-btn" type="button" aria-pressed="false" '
                'title="Toggle line wrap">WRAP</button>'
                f'<button class="tool-btn perma-btn" type="button" data-id="{esc(eid)}" '
                'title="Copy link to this entry">LINK</button>'
                '<button class="tool-btn copy-btn" type="button" '
                'title="Copy command">COPY</button></div>'
                f'<div class="entry-content">{render_code(code, names)}</div></div>')
    tip = f'<div class="tip-box tip-{note_type}">{sanitize_html(note)}</div>' if note else ""
    cls = "cmd-block has-risk" if has_risk else "cmd-block"
    return f'<div class="entry" id="{esc(eid)}"><div class="{cls}">{meta}{body}</div>{tip}</div>'


def _module_html(m: dict, num: int, names: tuple = ()) -> str:
    badge = f'<span class="mod-badge">{esc(m["desc"])}</span>' if m["desc"] else ""
    overview = f'<div class="overview">{sanitize_html(m["overview"])}</div>' if m["overview"] else ""
    entry_count = sum(len(s["entries"]) for s in m["sections"])
    secs = []
    for s in m["sections"]:
        ents = "\n".join(_entry_html(e, names) for e in s["entries"])
        secs.append(
            f'<details class="section" id="{esc(s["id"])}" data-name="{esc(s["name"])}" open>'
            f'<summary class="section-title"><span class="sec-toggle">▾</span>'
            f'<h3>{esc(s["name"])}</h3></summary>{ents}</details>')
    body = "\n".join(secs) or ('<div class="tip-box tip-info"><strong>Empty:</strong> '
                               'add sections and entries in the editor.</div>')
    return (f'<details class="module c-{m["color"]}" id="{esc(m["id"])}" '
            f'data-color="{m["color"]}" data-name="{esc(m["name"])}" open>'
            f'<summary class="module-header"><span class="mod-toggle">▾</span>'
            f'<div class="mod-num">{num:02d}</div>'
            f'<h2>{esc(m["name"])}<span class="mod-count">{entry_count} '
            f'{"entry" if entry_count == 1 else "entries"}</span></h2>{badge}</summary>'
            f'<div class="module-body">{overview}{body}</div></details>')


def _vars_html(variables: list) -> str:
    if not variables:
        return ""
    items = "".join(
        f'<label class="var-item"><span>${esc(v["name"])}</span>'
        f'<input type="text" data-var="{esc(v["name"])}" value="{esc(v["value"])}" '
        f'spellcheck="false" autocomplete="off"></label>' for v in variables)
    return ('<div class="var-bar"><span class="var-title">VARS</span>' + items +
            '<button type="button" class="var-reset" title="Restore default values">reset</button></div>')


def build_page(doc: dict) -> str:
    variables = doc.get("vars") or []
    sizes = sorted({int(n) for mo in doc["modules"] for s in mo["sections"] for e in s["entries"]
                    if "fs" in e["code"] for n in _FS_USED.findall(e["code"])})
    size_css = "".join(f".entry-content .fs{n}{{font-size:{n}px}}\n" for n in sizes)   # only sizes in use
    names = tuple(sorted((v["name"] for v in variables), key=lambda s: (-len(s), s)))
    data = json.dumps(doc, ensure_ascii=False, separators=(",", ":"))
    data = data.replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")

    def nav_label(m):
        n = sum(len(s["entries"]) for s in m["sections"])
        return f'{esc(m["name"])} <span class="mod-count-pill">{n}</span>'

    parts = {
        "TITLE": esc(doc["title"]), "SUBTITLE": esc(doc["subtitle"]),
        "DATE": datetime.date.today().isoformat(),
        "NAV": "".join(f'<a href="#{esc(m["id"])}">{nav_label(m)}</a>' for m in doc["modules"]),
        "MODULES": "\n".join(_module_html(m, i + 1, names) for i, m in enumerate(doc["modules"])),
        "DATA": data, "CSS": BASE_CSS + size_css, "JS": BASE_JS, "VARS": _vars_html(variables),
    }
    return _PAGE_RE.sub(lambda mo: parts[mo.group(1)], PAGE_TEMPLATE)


# ═════════════════════════════════════════════════════════════════════
#  LOADING  (new JSON format first, legacy HTML scrape as fallback)
# ═════════════════════════════════════════════════════════════════════
_JSON_OPEN = '<script type="application/json" id="rt-data">'
_JSON_RE = re.compile(r'<script type="application/json" id="rt-data">(.*?)</script>', re.S)


def _parse_legacy(text: str) -> dict:
    try:
        from bs4 import BeautifulSoup
    except ImportError:
        raise RuntimeError("This is an old-format file. Install beautifulsoup4 "
                           "(pip install beautifulsoup4) to import it.") from None
    soup = BeautifulSoup(text, "html.parser")
    h1 = soup.find("h1")
    title = h1.get_text(strip=True) if h1 else "RT-NOTES"
    subtitle = ""
    hdr = soup.find(class_="header")
    if hdr and hdr.find("p"):
        subtitle = hdr.find("p").get_text(strip=True).rsplit("·", 1)[0].strip()

    modules = []
    for md in soup.find_all(attrs={"data-section-id": True}):
        badge = md.find(class_="mod-badge")
        ov = md.find(attrs={"data-field": "overview"})
        mod = {"id": md.get("data-section-id", ""),
               "name": md.get("data-section-name", ""),
               "color": md.get("data-section-color", "teal"),
               "desc": badge.get_text(strip=True) if badge else "",
               "overview": ov.decode_contents() if ov else "",     # keeps HTML
               "sections": []}
        for sd in md.find_all(attrs={"data-subsection-id": True}):
            sec = {"id": sd.get("data-subsection-id", ""),
                   "name": sd.get("data-subsection-name", ""), "entries": []}
            for ed in sd.find_all(attrs={"data-entry-id": True}):
                pe = ed.find(class_="cmd-purpose")
                code = ""
                ce = ed.find(class_="entry-content")
                if ce is not None:
                    raw = ce.get("data-raw")
                    code = raw if raw is not None else ce.get_text()
                elif ed.find("pre"):
                    pre = ed.find("pre")
                    for b in pre.find_all("button"):
                        b.decompose()
                    code = pre.get_text()
                tags = []
                for te in ed.find_all(class_=re.compile(r"^tag tag-")):
                    cls = [c[4:] for c in te.get("class", []) if c.startswith("tag-")]
                    tags.append({"type": cls[0] if cls else "when", "text": te.get_text(strip=True)})
                note, ntype = "", "info"
                sib = ed.find_next_sibling()
                if sib is not None and "tip-box" in (sib.get("class") or []):
                    note = sib.decode_contents()                    # keeps <strong>, <code>…
                    ntype = next((t for t in TIP_TYPES if f"tip-{t}" in sib.get("class", [])), "info")
                sec["entries"].append({"id": ed.get("data-entry-id", ""),
                                       "purpose": pe.get_text(strip=True) if pe else "",
                                       "code": code, "tags": tags, "note": note, "note_type": ntype})
            mod["sections"].append(sec)
        modules.append(mod)
    if not modules:
        raise ValueError("No RT-Notes content found in this file.")
    return {"title": title, "subtitle": subtitle, "modules": modules}


def load_doc(path: str) -> tuple[dict, bool]:
    """Returns (doc, was_legacy). Never returns an empty doc for foreign HTML."""
    try:
        text = Path(path).read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError("This file is not valid UTF-8. Opening it could corrupt "
                         "characters when saved, so it was not loaded.") from None
    raw = None
    i = text.rfind(_JSON_OPEN)                      # JSON block is written after the modules
    if i != -1:
        j = text.find("</script>", i)
        if j != -1:
            raw = text[i + len(_JSON_OPEN):j]
    if raw is None:                                 # tolerate hand-edited markup
        m = _JSON_RE.search(text)
        raw = m.group(1) if m else None
    if raw is not None:
        doc = json.loads(raw)
        if not isinstance(doc.get("modules"), list):
            raise ValueError("Embedded data is damaged.")
        return normalize(doc), False
    return normalize(_parse_legacy(text)), True


def atomic_write(path: str, text: str) -> None:
    p = Path(path)
    tmp = p.with_name(p.name + ".tmp")
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())            # data really on disk before the swap
        os.replace(tmp, p)
    except BaseException:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def make_backup(path: str) -> None:
    """Copy the current on-disk file to  .rt-notes-backups/<name>.<timestamp>.html
    and prune to the newest BACKUP_KEEP copies of THIS file."""
    p = Path(path)
    if not p.is_file():
        return
    bdir = p.parent / ".rt-notes-backups"
    bdir.mkdir(exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    shutil.copy2(p, bdir / f"{p.stem}.{stamp}{p.suffix}")
    pat = re.compile(rf"^{re.escape(p.stem)}\.\d{{8}}-\d{{6}}{re.escape(p.suffix)}$")
    mine = sorted(f for f in bdir.iterdir() if pat.match(f.name))
    for old in mine[:-BACKUP_KEEP]:
        try:
            old.unlink()
        except OSError:
            pass


# ═════════════════════════════════════════════════════════════════════
#  GUI STYLESHEET
# ═════════════════════════════════════════════════════════════════════
STYLESHEET = f"""
QWidget {{ background-color:{G['bg']}; color:{G['text']}; font-family:'Inter','Segoe UI',sans-serif; font-size:13px; }}
QLabel {{ background:transparent; }}
QPushButton {{ background-color:{G['bg3']}; color:{G['muted']}; border:1px solid {G['border2']};
    border-radius:5px; padding:6px 14px; font-size:12px; }}
QPushButton:hover {{ background-color:{G['border']}; color:{G['text']}; border-color:{G['muted']}; }}
QPushButton:pressed {{ background-color:{G['bg']}; }}
QPushButton:disabled {{ color:{G['dim']}; border-color:{G['border']}; }}
QPushButton#btnPrimary {{ color:{G['accent']}; border-color:{G['accent']}; background-color:rgba(124,106,247,0.08); }}
QPushButton#btnPrimary:hover {{ background-color:rgba(124,106,247,0.15); }}
QPushButton#btnGreen {{ color:{G['green']}; border-color:{G['green']}; background-color:rgba(52,211,153,0.08); }}
QPushButton#btnGreen:hover {{ background-color:rgba(52,211,153,0.15); }}
QPushButton#btnGreen:disabled, QPushButton#btnPrimary:disabled {{ color:{G['dim']}; border-color:{G['border']}; background:{G['bg3']}; }}
QPushButton#btnDanger {{ color:{G['red']}; border-color:{G['red']}; background-color:rgba(251,113,133,0.08); }}
QPushButton#btnDanger:hover {{ background-color:rgba(251,113,133,0.15); }}
QPushButton#btnDanger:disabled {{ color:{G['dim']}; border-color:{G['border']}; background:{G['bg3']}; }}
QTreeWidget {{ background-color:{G['bg2']}; border:1px solid {G['border']}; border-radius:4px; outline:none; }}
QTreeWidget::item {{ padding:5px 8px; border-bottom:1px solid {G['bg3']}; }}
QTreeWidget::item:selected {{ background-color:rgba(124,106,247,0.16); color:{G['accent']}; }}
QTreeWidget::item:hover {{ background-color:rgba(255,255,255,0.03); }}
QLineEdit, QPlainTextEdit {{ background-color:{G['bg3']}; border:1px solid {G['border2']}; border-radius:4px;
    padding:7px 11px; selection-background-color:rgba(124,106,247,0.35); }}
QLineEdit {{ min-height:20px; }}
QLineEdit:focus, QPlainTextEdit:focus {{ border-color:{G['accent']}; }}
QComboBox {{ background-color:{G['bg3']}; border:1px solid {G['border2']}; border-radius:4px; padding:5px 10px; min-width:120px; }}
QComboBox:focus {{ border-color:{G['accent']}; }}
QComboBox::drop-down {{ border:none; width:20px; }}
QComboBox QAbstractItemView {{ background-color:{G['bg3']}; border:1px solid {G['border2']}; selection-background-color:rgba(124,106,247,0.25); }}
QTabWidget::pane {{ border:1px solid {G['border']}; background-color:{G['bg2']}; }}
QTabBar::tab {{ background-color:{G['bg3']}; color:{G['muted']}; padding:6px 16px; border:1px solid {G['border']}; border-bottom:none; font-size:11px; }}
QTabBar::tab:selected {{ color:{G['accent']}; background-color:{G['bg2']}; border-top:2px solid {G['accent']}; }}
QTabBar::tab:hover {{ color:{G['text']}; }}
QScrollBar:vertical {{ background:{G['bg']}; width:8px; border-radius:4px; }}
QScrollBar::handle:vertical {{ background:{G['border2']}; border-radius:4px; min-height:20px; }}
QScrollBar::handle:vertical:hover {{ background:{G['accent']}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height:0px; }}
QScrollBar:horizontal {{ background:{G['bg']}; height:8px; }}
QScrollBar::handle:horizontal {{ background:{G['border2']}; border-radius:4px; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width:0px; }}
QGroupBox {{ border:1px solid {G['border']}; border-radius:6px; margin-top:14px; font-size:11px; color:{G['muted']}; padding:8px; }}
QGroupBox::title {{ subcontrol-origin:margin; left:12px; padding:0 6px; background-color:{G['bg2']}; }}
QDialog {{ background-color:{G['bg2']}; }}
QMenu {{ background-color:{G['bg3']}; border:1px solid {G['border2']}; padding:4px; }}
QMenu::item {{ padding:6px 18px; border-radius:3px; }}
QMenu::item:selected {{ background-color:rgba(124,106,247,0.16); color:{G['accent']}; }}
QMenu::separator {{ height:1px; background:{G['border']}; margin:4px 0; }}
QTableWidget {{ background-color:{G['bg2']}; border:1px solid {G['border']}; gridline-color:{G['border']}; }}
QTableWidget::item {{ padding:4px 6px; }}
QTableWidget::item:selected {{ background-color:rgba(124,106,247,0.16); color:{G['accent']}; }}
QHeaderView::section {{ background-color:{G['bg3']}; color:{G['muted']}; border:none; border-bottom:1px solid {G['border']}; padding:5px 8px; }}
QToolTip {{ background:{G['bg3']}; color:{G['text']}; border:1px solid {G['border2']}; }}
"""


# ═════════════════════════════════════════════════════════════════════
#  CODE EDITOR WITH LINE NUMBERS
# ═════════════════════════════════════════════════════════════════════
class _LineNumberArea(QWidget):
    def __init__(self, editor):
        super().__init__(editor)
        self.editor = editor

    def sizeHint(self):
        return QSize(self.editor.line_number_area_width(), 0)

    def paintEvent(self, event):
        self.editor.line_number_area_paint_event(event)


def _mono(size: int) -> QFont:
    f = QFont("JetBrains Mono", size)
    f.setStyleHint(QFont.StyleHint.Monospace)
    return f


class CodeEditor(QPlainTextEdit):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._ln_font = _mono(9)                       # cached, not rebuilt per paint
        self._ln_area = _LineNumberArea(self)
        self.setFont(_mono(11))
        self.setTabStopDistance(28)
        self.blockCountChanged.connect(self._update_width)
        self.updateRequest.connect(self._update_area)
        self._update_width(0)
        self.setStyleSheet(
            f"QPlainTextEdit{{background-color:{G['bg']};color:#a8d9ff;border:1px solid {G['border2']};"
            f"border-left:none;border-radius:0 4px 4px 0;padding:8px 10px;}}"
            f"QPlainTextEdit:focus{{border-color:{G['accent']};}}")

    def line_number_area_width(self):
        digits = max(3, len(str(max(1, self.blockCount()))))
        return 10 + self.fontMetrics().horizontalAdvance("9") * digits

    def _update_width(self, _):
        self.setViewportMargins(self.line_number_area_width(), 0, 0, 0)

    def _update_area(self, rect, dy):
        if dy:
            self._ln_area.scroll(0, dy)
        else:
            self._ln_area.update(0, rect.y(), self._ln_area.width(), rect.height())
        if rect.contains(self.viewport().rect()):
            self._update_width(0)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        cr = self.contentsRect()
        self._ln_area.setGeometry(QRect(cr.left(), cr.top(), self.line_number_area_width(), cr.height()))

    def line_number_area_paint_event(self, event):
        p = QPainter(self._ln_area)
        p.fillRect(event.rect(), QColor(G["bg3"]))
        p.setPen(QColor(G["border2"]))
        p.drawLine(self._ln_area.width() - 1, event.rect().top(), self._ln_area.width() - 1, event.rect().bottom())
        p.setPen(QColor(G["dim"]))
        p.setFont(self._ln_font)
        block = self.firstVisibleBlock()
        n = block.blockNumber()
        top = round(self.blockBoundingGeometry(block).translated(self.contentOffset()).top())
        bottom = top + round(self.blockBoundingRect(block).height())
        h = self.fontMetrics().height()
        w = self._ln_area.width() - 6
        while block.isValid() and top <= event.rect().bottom():
            if block.isVisible() and bottom >= event.rect().top():
                p.drawText(0, top, w, h, Qt.AlignmentFlag.AlignRight, str(n + 1))
            block = block.next()
            top = bottom
            bottom = top + round(self.blockBoundingRect(block).height())
            n += 1


# ═════════════════════════════════════════════════════════════════════
#  FORMATTED (WYSIWYG) EDITOR
#  The stored text is ordinary markup (<span class="h1">…</span>,
#  <span class="fs18">…</span>, list items <span class="ol1">1.  …</span>) but
#  while editing the tags are never shown: text simply LOOKS like a heading /
#  bold / a bullet / a number, and the tags are generated from the formatting
#  whenever the entry is read back for saving.
# ═════════════════════════════════════════════════════════════════════
_CLS_PROP = 0x100001                         # QTextFormat user property: ordered class list
_NL_PROP = 0x100002                          # block property: spans a newline sat inside (kept from load)
_BLOCK_CLS = ("h1", "h2", "h3")              # display:block in the page -> never swallow a new line
_LI_CLS = ("ul1", "ul2", "ul3", "ol1", "ol2", "ol3")
_GROUPS_H = ("h1", "h2", "h3")
_BASE_PT = 11.0                              # editor size of normal text ...
_BASE_PX = 12                                # ... = this size (px) in the exported page
_PX = {"h1": 18, "h2": 15, "h3": 13, "sm": 10, "lg": 15}
_SIZE_MIN, _SIZE_MAX = 6, 120
_SIZE_STEPS = (6, 7, 8, 9, 10, 11, 12, 14, 16, 18, 20, 22, 24, 26, 28, 32, 36, 40, 48, 60, 72, 96, 120)
_CLS_STYLE = {                               # mirrors  .entry-content .h1 …  of the page
    "h1": dict(weight=700, color=G["text"]),
    "h2": dict(weight=600, color="#a89cf7"),
    "h3": dict(weight=600, color="#5eead4"),
    "b": dict(weight=700, color=G["text"]),
    "it": dict(italic=True, color="#fbbf24"),
    "kw": dict(color="#c792ea"),
}
_CLS_RE = re.compile(r'class="(\w+)"')
_FS_RE = re.compile(r"fs(\d{1,3})$")
_BULLETS = ("•", "◦", "▪")


def _is_li(c: str) -> bool:
    return c in _LI_CLS


def _is_size(c: str) -> bool:
    return c in ("sm", "lg") or bool(_FS_RE.match(c))


def _px_of(c: str):
    if c in _PX:
        return _PX[c]
    m = _FS_RE.match(c)
    return int(m.group(1)) if m else None


def _effective_px(classes) -> int:
    px = _BASE_PX
    for c in classes:                        # inner (later) wins, like nested CSS
        p = _px_of(c)
        if p:
            px = p
    return px


def _classes_of(fmt) -> list:
    s = fmt.property(_CLS_PROP)
    return s.split() if isinstance(s, str) and s else []


def _fmt_for(classes) -> QTextCharFormat:
    """Visual format for an OUTER→INNER list of span classes (inner wins, exactly
    like nested spans in the page's CSS)."""
    f = QTextCharFormat()
    if not classes:
        return f
    for c in classes:
        st = _CLS_STYLE.get(c, {})
        px = _px_of(c)
        if px:
            f.setFontPointSize(px * _BASE_PT / _BASE_PX)
        if "weight" in st:
            f.setFontWeight(st["weight"])
        if st.get("italic"):
            f.setFontItalic(True)
        if "color" in st:
            f.setForeground(QColor(st["color"]))
    f.setProperty(_CLS_PROP, " ".join(classes))
    return f


def _toggled(classes, cls: str, add: bool) -> list:
    out = list(classes)
    if add:
        if cls in _GROUPS_H:
            out = [c for c in out if c not in _GROUPS_H or c == cls]
        if _is_size(cls):
            out = [c for c in out if not _is_size(c) or c == cls]
        if cls not in out:
            out.append(cls)                  # newest format becomes the innermost span
    else:
        out = [c for c in out if c != cls]
    return out


def _with_size(classes, px: int) -> list:
    out = [c for c in classes if not _is_size(c)]
    if px == _BASE_PX and not any(c in _BLOCK_CLS for c in out):
        return out                           # normal size -> no span needed
    out.append(f"fs{px}")
    return out


def _before_block(classes) -> list:
    for i, c in enumerate(classes):
        if c in _BLOCK_CLS:
            return list(classes[:i])
    return list(classes)


def _common_prefix(a, b) -> list:
    k = 0
    while k < len(a) and k < len(b) and a[k] == b[k]:
        k += 1
    return list(a[:k])


def _u16slice(text: str, a: int, b: int) -> str:
    """Qt positions count UTF-16 units, Python counts code points (emoji!)."""
    raw = text.encode("utf-16-le", "surrogatepass")
    return raw[2 * a:2 * b].decode("utf-16-le", "surrogatepass")


# ── list helpers: marker text written into the file ────────────────────
def _alpha(n: int) -> str:
    s = ""
    while n > 0:
        n, r = divmod(n - 1, 26)
        s = chr(97 + r) + s
    return s


def _roman(n: int) -> str:
    out = ""
    for v, sym in ((1000, "m"), (900, "cm"), (500, "d"), (400, "cd"), (100, "c"), (90, "xc"),
                   (50, "l"), (40, "xl"), (10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i")):
        while n >= v:
            out += sym
            n -= v
    return out


def _marker(kind: str, level: int, number: int) -> str:
    """Text written in front of a list item: '• ' or '1.  ' (padded to 4 columns so
    wrapped lines in the monospace page line up under the text)."""
    if kind == "ul":
        return _BULLETS[level - 1] + " "
    label = (str(number), _alpha(number), _roman(number))[level - 1] + "."
    return label + " " * max(1, 4 - len(label))


def _strip_marker(kind: str, text: str) -> str:
    if kind == "ul":
        if text[:1] in _BULLETS:
            return text[2:] if text[1:2] == " " else text[1:]
        return text
    m = re.match(r"([0-9A-Za-z]{1,6}\.)", text)
    if not m:
        return text
    n = len(m.group(1))
    rest, k = text[n:], 0
    while k < max(1, 4 - n) and rest[k:k + 1] == " ":
        k += 1
    return rest[k:]


def _marker_number(kind: str, level: int, text: str) -> int:
    """First number of a list as written in the file ('3.' / 'c.' / 'iii.') -> 3."""
    if kind != "ol":
        return 1
    m = re.match(r"([0-9A-Za-z]{1,6})\.", text)
    if not m:
        return 1
    s = m.group(1).lower()
    if level == 1 and s.isdigit():
        return max(1, int(s))
    if level == 2 and s.isalpha():
        n = 0
        for ch in s:
            n = n * 26 + (ord(ch) - 96)
        return max(1, n)
    if level == 3 and all(c in "ivxlcdm" for c in s):
        vals = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100, "d": 500, "m": 1000}
        n = 0
        for i, c in enumerate(s):
            n += -vals[c] if i + 1 < len(s) and vals[c] < vals[s[i + 1]] else vals[c]
        return max(1, n)
    return 1


def _list_style(kind: str, level: int):
    S = QTextListFormat.Style
    return {("ul", 1): S.ListDisc, ("ul", 2): S.ListCircle, ("ul", 3): S.ListSquare,
            ("ol", 1): S.ListDecimal, ("ol", 2): S.ListLowerAlpha, ("ol", 3): S.ListLowerRoman}[(kind, level)]


def _list_format(kind: str, level: int) -> QTextListFormat:
    f = QTextListFormat()
    f.setStyle(_list_style(kind, level))
    f.setIndent(level)
    return f


class RichEditor(QTextEdit):
    formatsChanged = pyqtSignal()
    MIME = "application/x-rtnotes-markup"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptRichText(False)
        self.setFont(_mono(int(_BASE_PT)))
        self.setTabStopDistance(28)
        self.document().setIndentWidth(26)
        self.setStyleSheet(
            f"QTextEdit{{background-color:{G['bg']};color:#a8d9ff;border:1px solid {G['border2']};"
            f"border-radius:4px;padding:8px 10px;}}"
            f"QTextEdit:focus{{border-color:{G['accent']};}}")
        self.cursorPositionChanged.connect(self.formatsChanged)
        self.selectionChanged.connect(self.formatsChanged)
        self.currentCharFormatChanged.connect(lambda _f: self.formatsChanged.emit())

    # ── list introspection ─────────────────────────────────────────
    @staticmethod
    def _list_info(block):
        """(kind, level, QTextList) for a list item block, else None."""
        lst = block.textList()
        if lst is None:
            return None
        fmt = lst.format()
        S = QTextListFormat.Style
        kind = "ul" if fmt.style() in (S.ListDisc, S.ListCircle, S.ListSquare) else "ol"
        return kind, max(1, min(3, fmt.indent())), lst

    @staticmethod
    def _item_number(lst, block) -> int:
        return lst.itemNumber(block) + max(1, lst.format().start())

    # ── markup  →  formatted document ──────────────────────────────
    def _make_list(self, cur: QTextCursor, kind: str, level: int, lists: dict, start: int = 1):
        """Put the cursor's block into the list object that continues numbering the
        way Word does: same level+type continues, deeper levels restart."""
        for k in [k for k in lists if k > level]:
            del lists[k]
        lst = lists.get(level)
        if lst is not None and lst.format().style() == _list_style(kind, level):
            lst.add(cur.block())
        else:
            fmt = _list_format(kind, level)
            if start > 1:                          # a list that RESUMES after a gap keeps its number
                fmt.setStart(start)
            lists[level] = cur.createList(fmt)

    def _insert_markup(self, cur: QTextCursor, markup: str):
        markup = markup.replace("\r\n", "\n").replace("\r", "\n")
        stack: list = []
        lists: dict = {}
        at_start = cur.block().length() <= 1         # current block empty -> a list item may take it
        after_li, strip = False, None

        def chars():
            return [c for c in stack if not _is_li(c)]

        def plain_block(nl=None):
            bf = QTextBlockFormat()
            if nl is not None:
                bf.setProperty(_NL_PROP, nl)
            cur.insertBlock(bf, _fmt_for(chars()))
            lists.clear()

        parts = _FMT_TAG.split(markup)
        for i, part in enumerate(parts):
            if i % 2:                                   # a tag
                if part == "</span>":
                    if stack:                           # stray closers are ignored
                        c = stack.pop()
                        if _is_li(c):
                            after_li, strip = True, None
                else:
                    c = _CLS_RE.search(part).group(1)
                    if _is_li(c):
                        if not at_start:
                            cur.insertBlock(QTextBlockFormat(), QTextCharFormat())
                        first = parts[i + 1] if i + 1 < len(parts) else ""
                        self._make_list(cur, c[:2], int(c[2]), lists, _marker_number(c[:2], int(c[2]), first))
                        at_start, after_li, strip = False, False, c[:2]
                    else:
                        strip = None                    # a span before any text: no marker present
                    stack.append(c)
                continue
            for k, line in enumerate(part.split("\n")):
                if k:
                    if after_li:                        # the (empty) block that follows a list item
                        plain_block()
                        after_li = False
                    plain_block(" ".join(chars()))
                    at_start = True
                if line:
                    if after_li:
                        plain_block()
                        after_li = False
                    if strip:
                        line, strip = _strip_marker(strip, line), None
                    if line:
                        cur.insertText(line, _fmt_for(chars()))
                        at_start = False

    def set_markup(self, markup: str):
        self.blockSignals(True)
        try:
            self.document().setUndoRedoEnabled(False)
            self.clear()
            self._insert_markup(QTextCursor(self.document()), markup)
            self.document().setUndoRedoEnabled(True)        # also resets undo history
            self.moveCursor(QTextCursor.MoveOperation.Start)
            self.setCurrentCharFormat(QTextCharFormat())
        finally:
            self.blockSignals(False)
        self.formatsChanged.emit()

    # ── formatted document  →  markup ──────────────────────────────
    def _collect(self, start: int, end: int) -> list:
        """One dict per block in [start, end]: list info, text runs, newline memory."""
        doc = self.document()
        lines = []
        block = doc.findBlock(start)
        while block.isValid() and block.position() <= end:
            items = []
            it = block.begin()
            while not it.atEnd():
                fr = it.fragment()
                fs = fr.position()
                fe = fs + fr.length()
                s, e = max(fs, start), min(fe, end)
                if s < e:
                    txt = fr.text() if (s == fs and e == fe) else _u16slice(fr.text(), s - fs, e - fs)
                    items.append((_classes_of(fr.charFormat()), txt.replace("\u2028", "\n")))
                it += 1
            li = None
            info = self._list_info(block)
            # an empty LAST item (cursor parked on a fresh bullet) is not worth saving
            if info and block.position() >= start and (block.position() < end or items):
                kind, level, lst = info
                li = (kind, level, _marker(kind, level, self._item_number(lst, block)))
            stored = block.blockFormat().property(_NL_PROP)
            lines.append(dict(li=li, items=items, nl=stored if isinstance(stored, str) else None))
            block = block.next()
        return lines

    def _emit_markup(self, lines: list) -> str:
        toks: list = []              # ("T", classes, text, free) | ("N", stored, outside) | ("LO", cls) | ("LC",)
        for idx, ln in enumerate(lines):
            if idx:
                p = lines[idx - 1]
                if p["li"]:
                    pass                                   # a list item ends its own line
                elif ln["li"] and p["items"]:
                    pass                                   # text directly followed by a list item
                else:
                    toks.append(("N", ln["nl"], bool(ln["li"])))
            if ln["li"]:
                kind, level, marker = ln["li"]
                toks.append(("LO", f"{kind}{level}"))
                toks.append(("T", [], marker, False))
                for cl, tx in ln["items"]:
                    toks.append(("T", cl, tx, False))
                toks.append(("LC",))
            else:
                for cl, tx in ln["items"]:
                    toks.append(("T", cl, tx, True))
        # a newline stays inside the spans it was in when loaded, as far as the text
        # around it still shares them -> unedited notes export exactly as before
        prev, nxt = [None] * len(toks), [None] * len(toks)
        last = None
        for i, tk in enumerate(toks):
            if tk[0] == "T" and tk[3]:
                last = tk[1]
            prev[i] = last
        last = None
        for i in range(len(toks) - 1, -1, -1):
            if toks[i][0] == "T" and toks[i][3]:
                last = toks[i][1]
            nxt[i] = last
        out, stack = [], []
        for i, tk in enumerate(toks):
            kind = tk[0]
            if kind in ("LO", "LC"):
                out.append("</span>" * len(stack))
                stack = []
                out.append(f'<span class="{tk[1]}">' if kind == "LO" else "</span>")
                continue
            if kind == "T":
                classes, text = tk[1], tk[2]
            else:
                if tk[2] or prev[i] is None or nxt[i] is None:
                    allowed = []
                else:
                    allowed = _common_prefix(prev[i], nxt[i])
                if tk[1] is None:                           # a line the user just created
                    classes = _before_block(allowed)
                else:                                       # a line that came from the file
                    classes = _common_prefix(tk[1].split(), allowed)
                text = "\n"
            if not text:
                continue
            k = len(_common_prefix(stack, classes))
            out.append("</span>" * (len(stack) - k))
            out.extend(f'<span class="{c}">' for c in classes[k:])
            stack = list(classes)
            out.append(text)
        out.append("</span>" * len(stack))
        return "".join(out)

    @staticmethod
    def _emit_plain(lines: list) -> str:
        """Clean text for other applications: list items carry their marker."""
        rows = []
        for ln in lines:
            text = "".join(tx for _, tx in ln["items"])
            if ln["li"]:
                kind, level, marker = ln["li"]
                text = "   " * (level - 1) + marker.rstrip() + " " + text
            rows.append(text)
        return "\n".join(rows)

    def markup(self) -> str:
        return self._emit_markup(self._collect(0, self.document().characterCount() - 1))

    # ── formatting commands ────────────────────────────────────────
    def _runs(self, a: int, b: int) -> list:
        """[(start, end, classes)] of every text fragment inside [a, b)."""
        runs = []
        block = self.document().findBlock(a)
        while block.isValid() and block.position() < b:
            it = block.begin()
            while not it.atEnd():
                fr = it.fragment()
                s, e = max(fr.position(), a), min(fr.position() + fr.length(), b)
                if s < e:
                    runs.append((s, e, _classes_of(fr.charFormat())))
                it += 1
            block = block.next()
        return runs

    def _apply_runs(self, runs, make):
        cur = self.textCursor()
        cur.beginEditBlock()
        for s, e, cl in runs:
            c2 = QTextCursor(self.document())
            c2.setPosition(s)
            c2.setPosition(e, QTextCursor.MoveMode.KeepAnchor)
            c2.setCharFormat(_fmt_for(make(cl)))
        cur.endEditBlock()

    def toggle_format(self, cls: str):
        cur = self.textCursor()
        if not cur.hasSelection():                       # affects what you type next
            cl = _classes_of(self.currentCharFormat())
            self.setCurrentCharFormat(_fmt_for(_toggled(cl, cls, cls not in cl)))
            return
        runs = self._runs(cur.selectionStart(), cur.selectionEnd())
        add = any(cls not in r[2] for r in runs)         # partly formatted -> apply to all
        self._apply_runs(runs, lambda cl: _toggled(cl, cls, add))

    def clear_format(self):
        cur = self.textCursor()
        if not cur.hasSelection():
            self.setCurrentCharFormat(QTextCharFormat())
            return
        self._apply_runs(self._runs(cur.selectionStart(), cur.selectionEnd()), lambda cl: [])

    def active_classes(self) -> set:
        cur = self.textCursor()
        if cur.hasSelection():
            runs = self._runs(cur.selectionStart(), cur.selectionEnd())
            return set.intersection(*[set(r[2]) for r in runs]) if runs else set()
        return set(_classes_of(self.currentCharFormat()))

    # ── font size by number ────────────────────────────────────────
    def apply_size(self, px: int):
        px = max(_SIZE_MIN, min(_SIZE_MAX, int(px)))
        cur = self.textCursor()
        if not cur.hasSelection():
            self.setCurrentCharFormat(_fmt_for(_with_size(_classes_of(self.currentCharFormat()), px)))
            return
        self._apply_runs(self._runs(cur.selectionStart(), cur.selectionEnd()), lambda cl: _with_size(cl, px))

    @staticmethod
    def _step(px: int, delta: int) -> int:
        if delta > 0:
            return next((s for s in _SIZE_STEPS if s > px), _SIZE_STEPS[-1])
        return next((s for s in reversed(_SIZE_STEPS) if s < px), _SIZE_STEPS[0])

    def step_size(self, delta: int):
        cur = self.textCursor()
        if not cur.hasSelection():
            cl = _classes_of(self.currentCharFormat())
            self.setCurrentCharFormat(_fmt_for(_with_size(cl, self._step(_effective_px(cl), delta))))
            return
        self._apply_runs(self._runs(cur.selectionStart(), cur.selectionEnd()),
                         lambda cl: _with_size(cl, self._step(_effective_px(cl), delta)))

    def active_size(self):
        """Size in px of the selection / caret, or None when the selection mixes sizes."""
        cur = self.textCursor()
        if cur.hasSelection():
            sizes = {_effective_px(r[2]) for r in self._runs(cur.selectionStart(), cur.selectionEnd())}
            return sizes.pop() if len(sizes) == 1 else None
        return _effective_px(_classes_of(self.currentCharFormat()))

    # ── bullets and numbering ──────────────────────────────────────
    def _sel_blocks(self) -> list:
        cur = self.textCursor()
        if not cur.hasSelection():
            return [cur.block()]
        a, b = cur.selectionStart(), cur.selectionEnd()
        blk, out = self.document().findBlock(a), []
        while blk.isValid() and blk.position() < b:
            out.append(blk)
            blk = blk.next()
        return out or [self.document().findBlock(a)]

    def _remove_list(self, block):
        lst = block.textList()
        if lst is not None:
            lst.remove(block)
        c = QTextCursor(block)
        bf = c.blockFormat()
        bf.setIndent(0)
        c.setBlockFormat(bf)

    def _set_list(self, block, kind: str, level: int):
        """Make `block` a list item of (kind, level), joining the list above it the
        way Word numbers things (same level continues, deeper items are skipped)."""
        self._remove_list(block)
        target = None
        p = block.previous()
        while p.isValid():
            info = self._list_info(p)
            if info is None:
                break
            pk, pl, plst = info
            if pl == level and pk == kind:
                target = plst
                break
            if pl > level:
                p = p.previous()
                continue
            break
        if target is not None:
            target.add(block)
        else:
            QTextCursor(block).createList(_list_format(kind, level))

    def toggle_list(self, kind: str):
        blocks = self._sel_blocks()
        infos = [self._list_info(b) for b in blocks]
        all_same = all(i is not None and i[0] == kind for i in infos)
        cur = self.textCursor()
        cur.beginEditBlock()
        for b, info in zip(blocks, infos):
            if all_same:
                self._remove_list(b)
            else:
                self._set_list(b, kind, info[1] if info else 1)
        cur.endEditBlock()
        self.formatsChanged.emit()

    def indent_list(self, delta: int):
        cur = self.textCursor()
        cur.beginEditBlock()
        for b in self._sel_blocks():
            info = self._list_info(b)
            if info is None:
                continue
            kind, level, _ = info
            new = level + delta
            if new < 1:
                self._remove_list(b)                     # Shift+Tab on level 1 leaves the list
            elif new <= 3 and new != level:
                self._set_list(b, kind, new)
        cur.endEditBlock()
        self.formatsChanged.emit()

    def active_list(self):
        kinds = set()
        for b in self._sel_blocks():
            info = self._list_info(b)
            kinds.add(info[0] if info else None)
        return kinds.pop() if len(kinds) == 1 else None

    def keyPressEvent(self, ev):
        key, mods = ev.key(), ev.modifiers()
        plain = not (mods & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier
                             | Qt.KeyboardModifier.MetaModifier))
        cur = self.textCursor()
        if plain and self._list_info(cur.block()) is not None:
            shift = bool(mods & Qt.KeyboardModifier.ShiftModifier)
            if key == Qt.Key.Key_Tab and not shift:
                self.indent_list(+1)
                return
            if key == Qt.Key.Key_Backtab or (key == Qt.Key.Key_Tab and shift):
                self.indent_list(-1)
                return
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and not cur.hasSelection() and not cur.block().text():
                self.indent_list(-1)                     # Enter on an empty item ends the list
                return
            if key == Qt.Key.Key_Backspace and not cur.hasSelection() and cur.atBlockStart():
                cur.beginEditBlock()
                self._remove_list(cur.block())           # first Backspace removes the bullet
                cur.endEditBlock()
                self.formatsChanged.emit()
                return
        super().keyPressEvent(ev)

    # ── clipboard: plain text outside, formatting preserved inside ─
    def createMimeDataFromSelection(self):
        cur = self.textCursor()
        lines = self._collect(cur.selectionStart(), cur.selectionEnd())
        md = QMimeData()
        md.setText(self._emit_plain(lines))
        md.setData(self.MIME, self._emit_markup(lines).encode("utf-8"))
        return md

    def canInsertFromMimeData(self, source):
        return source.hasText() or source.hasFormat(self.MIME)

    def _paste_markup(self, markup: str):
        cur = self.textCursor()
        cur.beginEditBlock()
        cur.removeSelectedText()
        self._insert_markup(cur, markup)
        cur.endEditBlock()
        self.setTextCursor(cur)

    def insertFromMimeData(self, source):
        if source.hasFormat(self.MIME):
            self._paste_markup(bytes(source.data(self.MIME)).decode("utf-8", "replace"))
        elif source.hasText():
            txt = source.text()
            if _FMT_TAG.search(txt):                     # text that carries tags -> formatted
                self._paste_markup(txt)
            else:
                self.insertPlainText(txt.replace("\r\n", "\n").replace("\r", "\n"))


class CodePane(QWidget):
    """The Content editor: formatted view by default, raw markup on request.
    Both views read/write the very same markup string."""
    changed = pyqtSignal()
    formatsChanged = pyqtSignal()
    modeChanged = pyqtSignal(bool)

    def __init__(self, raw: bool = False, parent=None):
        super().__init__(parent)
        self.raw, self.rich = CodeEditor(), RichEditor()
        self._stack = QStackedLayout(self)
        self._stack.setContentsMargins(0, 0, 0, 0)
        self._stack.addWidget(self.rich)
        self._stack.addWidget(self.raw)
        self._raw_mode, self._syncing = False, False
        self.raw.textChanged.connect(self._emit_changed)
        self.rich.textChanged.connect(self._emit_changed)
        self.rich.formatsChanged.connect(self.formatsChanged)

        def shortcut(key, fn):
            sc = QShortcut(QKeySequence(key), self)
            sc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            sc.activated.connect(fn)

        for key, cls in (("Ctrl+B", "b"), ("Ctrl+I", "it"), ("Ctrl+1", "h1"),
                         ("Ctrl+2", "h2"), ("Ctrl+3", "h3")):
            shortcut(key, lambda c=cls: self.apply_format(c))
        shortcut("Ctrl+0", self.clear_format)
        shortcut("Ctrl+Shift+L", lambda: self.toggle_list("ul"))
        shortcut("Ctrl+Shift+O", lambda: self.toggle_list("ol"))
        shortcut("Ctrl+]", lambda: self.step_size(+1))
        shortcut("Ctrl+[", lambda: self.step_size(-1))
        if raw:
            self.set_raw_mode(True)

    def _emit_changed(self):
        if not self._syncing:
            self.changed.emit()

    def _active(self):
        return self.raw if self._raw_mode else self.rich

    def focus_editor(self):
        self._active().setFocus()

    def setPlaceholderText(self, text: str):
        self.raw.setPlaceholderText(text)
        self.rich.setPlaceholderText(text)

    def set_markup(self, markup: str):
        self._syncing = True
        try:
            if self._raw_mode:
                self.raw.setPlainText(markup)
            else:
                self.rich.set_markup(markup)
        finally:
            self._syncing = False

    def markup(self) -> str:
        return self.raw.toPlainText() if self._raw_mode else self.rich.markup()

    def is_raw(self) -> bool:
        return self._raw_mode

    def set_raw_mode(self, raw: bool):
        if raw == self._raw_mode:
            return
        m = self.markup()
        self._raw_mode = raw
        self._stack.setCurrentWidget(self.raw if raw else self.rich)
        self.set_markup(m)
        self._active().setFocus()
        self.modeChanged.emit(raw)
        self.formatsChanged.emit()

    def insert_plain(self, s: str):
        ed = self._active()
        ed.insertPlainText(s)
        ed.setFocus()

    def apply_format(self, cls: str):
        if self._raw_mode:                               # raw: wrap the selection in tags
            ed = self.raw
            cur = ed.textCursor()
            o, c = f'<span class="{cls}">', "</span>"
            if cur.hasSelection():
                cur.insertText(o + cur.selectedText().replace("\u2029", "\n") + c)
            else:
                cur.insertText(o + c)
                cur.setPosition(cur.position() - len(c))
                ed.setTextCursor(cur)
        else:
            self.rich.toggle_format(cls)
        self._active().setFocus()

    def clear_format(self):
        if self._raw_mode:
            cur = self.raw.textCursor()
            if cur.hasSelection():
                sel = cur.selectedText().replace("\u2029", "\n")
                cur.insertText(_FMT_TAG.sub("", sel))
        else:
            self.rich.clear_format()
        self._active().setFocus()

    def apply_size(self, px: int):
        px = max(_SIZE_MIN, min(_SIZE_MAX, int(px)))
        if self._raw_mode:
            self.apply_format(f"fs{px}")
        else:
            self.rich.apply_size(px)
            self._active().setFocus()

    def step_size(self, delta: int):
        if not self._raw_mode:
            self.rich.step_size(delta)

    def toggle_list(self, kind: str):
        if not self._raw_mode:
            self.rich.toggle_list(kind)
            self._active().setFocus()

    def indent_list(self, delta: int):
        if not self._raw_mode:
            self.rich.indent_list(delta)
            self._active().setFocus()

    def active_classes(self) -> set:
        return set() if self._raw_mode else self.rich.active_classes()

    def active_size(self):
        return None if self._raw_mode else self.rich.active_size()

    def active_list(self):
        return None if self._raw_mode else self.rich.active_list()


# ═════════════════════════════════════════════════════════════════════
#  DIALOG  (only the multi-module "new file" dialog needs one;
#           everything else is edited live in the right-hand panel)
# ═════════════════════════════════════════════════════════════════════
def _fld(text):
    l = QLabel(text)
    l.setStyleSheet(f"color:{G['muted']};font-size:11px;min-width:90px;")
    return l


class NewFileDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("New Notes File")
        self.setMinimumSize(500, 400)
        lay = QVBoxLayout(self)
        lay.setSpacing(12)
        lay.setContentsMargins(20, 20, 20, 20)
        hdr = QLabel("Create New Notes File")
        hdr.setStyleSheet(f"font-size:15px;font-weight:600;")
        lay.addWidget(hdr)
        form = QFormLayout()
        self.title_edit = QLineEdit("RT-NOTES")
        self.subtitle_edit = QLineEdit("Red Team Field Notes")
        form.addRow(_fld("Title"), self.title_edit)
        form.addRow(_fld("Subtitle"), self.subtitle_edit)
        lay.addLayout(form)
        grp = QGroupBox("Modules  (one per line:  Name | Badge text | Color)")
        gl = QVBoxLayout(grp)
        self.modules_text = QPlainTextEdit()
        self.modules_text.setPlaceholderText(
            "OSINT | Open source intelligence | teal\n"
            "Web App | OWASP Top 10 & beyond | orange\n"
            "Active Directory | AD exploitation | purple\n")
        gl.addWidget(self.modules_text)
        avail = QLabel("Colors: " + ", ".join(MODULE_COLORS))
        avail.setStyleSheet(f"color:{G['dim']};font-size:10px;")
        gl.addWidget(avail)
        lay.addWidget(grp)
        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        btns.button(QDialogButtonBox.StandardButton.Ok).setText("Create")
        lay.addWidget(btns)

    def get_doc(self) -> dict:
        mods = []
        for line in self.modules_text.toPlainText().splitlines():
            parts = [p.strip() for p in line.split("|")]
            if not parts[0]:
                continue
            color = parts[2] if len(parts) > 2 and parts[2] in MODULE_COLORS else COLOR_CYCLE[len(mods) % 6]
            mods.append(make_module(parts[0], parts[1] if len(parts) > 1 else "", color))
        return make_doc(self.title_edit.text().strip() or "RT-NOTES",
                        self.subtitle_edit.text().strip(), mods)


class VariablesDialog(QDialog):
    """Edit the document's NAME = value variables."""

    def __init__(self, variables, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Variables")
        self.setMinimumSize(560, 400)
        self.result_vars: list = []
        lay = QVBoxLayout(self)
        lay.setSpacing(12)
        lay.setContentsMargins(20, 20, 20, 20)
        hdr = QLabel("Variables")
        hdr.setStyleSheet("font-size:15px;font-weight:600;")
        lay.addWidget(hdr)
        hint = QLabel("Use  $NAME  or  ${NAME}  inside commands (letters, digits, _ ; not starting with a digit). "
                      "The exported page gets a bar where you can change these live — every command updates and "
                      "COPY gives the substituted text. Values here are the defaults.")
        hint.setWordWrap(True)
        hint.setStyleSheet(f"color:{G['muted']};font-size:11px;")
        lay.addWidget(hint)
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["Name", "Default value"])
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setColumnWidth(0, 190)
        for v in variables:
            self._add_row(v["name"], v["value"])
        lay.addWidget(self.table, 1)
        row = QHBoxLayout()
        b_add, b_del = QPushButton("＋  Add variable"), QPushButton("✕  Remove selected")
        b_add.setObjectName("btnGreen")
        b_del.setObjectName("btnDanger")
        b_add.clicked.connect(lambda _=False: self._add_row("", "", edit=True))
        b_del.clicked.connect(self._remove_rows)
        row.addWidget(b_add)
        row.addWidget(b_del)
        row.addStretch()
        lay.addLayout(row)
        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        lay.addWidget(btns)
        if not variables:
            self._add_row("TARGET", "", edit=False)
            self._add_row("LHOST", "", edit=False)

    def _add_row(self, name="", value="", edit=False):
        r = self.table.rowCount()
        self.table.insertRow(r)
        self.table.setItem(r, 0, QTableWidgetItem(name))
        self.table.setItem(r, 1, QTableWidgetItem(value))
        if edit:
            self.table.setCurrentCell(r, 0)
            self.table.editItem(self.table.item(r, 0))

    def _remove_rows(self):
        for r in sorted({i.row() for i in self.table.selectedIndexes()}, reverse=True):
            self.table.removeRow(r)

    def _cell(self, r, c) -> str:
        it = self.table.item(r, c)
        return it.text() if it else ""

    def accept(self):
        out, seen = [], set()
        for r in range(self.table.rowCount()):
            name, value = self._cell(r, 0).strip().lstrip("$"), self._cell(r, 1)
            if not name and not value:
                continue
            if not VAR_NAME.fullmatch(name):
                QMessageBox.warning(self, "Invalid name",
                                    f"Row {r + 1}: “{name}” is not a valid variable name.\n"
                                    "Use letters, digits and _ (not starting with a digit).")
                return
            if name in seen:
                QMessageBox.warning(self, "Duplicate", f"Variable “{name}” is defined twice.")
                return
            seen.add(name)
            out.append({"name": name, "value": value})
        self.result_vars = out
        super().accept()


# ═════════════════════════════════════════════════════════════════════
#  MAIN WINDOW
# ═════════════════════════════════════════════════════════════════════
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(1080, 700)
        self.doc: dict | None = None
        self.path: str | None = None
        self.dirty = False
        self._loading = False
        self._cur = None                   # (kind, obj)
        self._cur_item = None
        self._index: dict[str, tuple] = {}  # id -> (kind, obj, container_list, owner)
        self._items: dict[str, QTreeWidgetItem] = {}
        self._last_backup: dict[str, float] = {}
        # single-shot timers created BEFORE the UI (signals may use them)
        self._flash_timer = QTimer(self)
        self._flash_timer.setSingleShot(True)
        self._flash_timer.timeout.connect(self._update_title)
        self._filter_timer = QTimer(self)
        self._filter_timer.setSingleShot(True)
        self._filter_timer.timeout.connect(lambda: self._apply_filter(self.filter_edit.text()))
        self._build_ui()
        self._show_home()
        self._update_title()

        for seq, fn in (("Ctrl+S", self._action_save), ("Ctrl+O", self._action_open),
                        ("Ctrl+N", self._action_new)):
            QShortcut(QKeySequence(seq), self).activated.connect(fn)

        self._autosave_timer = QTimer(self)
        self._autosave_timer.setInterval(30_000)
        self._autosave_timer.timeout.connect(self._autosave)
        self._autosave_timer.start()

    # ── UI construction ─────────────────────────────────────────────
    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        topbar = QFrame()
        topbar.setFixedHeight(52)
        topbar.setStyleSheet(f"QFrame{{background:{G['bg2']};border-bottom:1px solid {G['border']};}}")
        tb = QHBoxLayout(topbar)
        tb.setContentsMargins(20, 0, 20, 0)
        tb.setSpacing(10)
        brand = QLabel("RT-Notes")
        brand.setStyleSheet(f"font-size:17px;font-weight:700;letter-spacing:-.3px;")
        tb.addWidget(brand)
        self.status_lbl = QLabel("")
        self.status_lbl.setStyleSheet(f"color:{G['muted']};font-size:11px;")
        tb.addWidget(self.status_lbl)
        tb.addStretch()

        self.btn_new = QPushButton("New File")
        self.btn_open = QPushButton("Open File")
        self.btn_save = QPushButton("Save")
        self.btn_save_as = QPushButton("Save As")
        self.btn_vars = QPushButton("Variables")
        self.btn_preview = QPushButton("Preview ↗")
        self.btn_new.setObjectName("btnPrimary")
        self.btn_save.setObjectName("btnGreen")
        for b in (self.btn_new, self.btn_open, self.btn_save, self.btn_save_as, self.btn_vars, self.btn_preview):
            tb.addWidget(b)
        self.btn_new.clicked.connect(self._action_new)
        self.btn_open.clicked.connect(self._action_open)
        self.btn_save.clicked.connect(self._action_save)
        self.btn_save_as.clicked.connect(self._action_save_as)
        self.btn_vars.clicked.connect(self._action_vars)
        self.btn_preview.clicked.connect(self._action_preview)
        root.addWidget(topbar)

        self.stack = QStackedWidget()
        root.addWidget(self.stack)
        self.stack.addWidget(self._build_home_page())     # 0
        self.stack.addWidget(self._build_editor_page())   # 1

    def _build_home_page(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.setSpacing(14)
        title = QLabel("RT-Notes")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size:38px;font-weight:700;letter-spacing:-1.5px;")
        sub = QLabel("Red Team Notes Editor  ·  CPENT-style output")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub.setStyleSheet(f"color:{G['muted']};font-size:12px;")
        cards = QHBoxLayout()
        cards.setSpacing(18)
        cards.setAlignment(Qt.AlignmentFlag.AlignCenter)
        cards.addWidget(self._home_card("New File", "Start fresh. Define modules,\nthen add sections and entries.",
                                        G["accent"], self._action_new))
        cards.addWidget(self._home_card("Open File", "Load an existing notes HTML file\n(old and new formats).",
                                        G["teal"], self._action_open))
        hint = QLabel("Ctrl+N  new   ·   Ctrl+O  open   ·   Ctrl+S  save")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hint.setStyleSheet(f"color:{G['dim']};font-size:10px;margin-top:6px;")
        lay.addWidget(title)
        lay.addWidget(sub)
        lay.addSpacing(10)
        lay.addLayout(cards)
        lay.addWidget(hint)
        return page

    def _home_card(self, title, desc, color, cb):
        card = QPushButton()
        card.setFixedSize(260, 160)
        card.setCursor(Qt.CursorShape.PointingHandCursor)
        card.setStyleSheet(
            f"QPushButton{{background-color:{G['bg2']};border:1px solid {G['border2']};border-radius:8px;}}"
            f"QPushButton:hover{{background-color:{G['bg3']};border-color:{color};}}")
        inner = QVBoxLayout(card)
        inner.setAlignment(Qt.AlignmentFlag.AlignCenter)
        t = QLabel(title)
        t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        t.setStyleSheet(f"font-size:14px;font-weight:600;color:{color};")
        d = QLabel(desc)
        d.setAlignment(Qt.AlignmentFlag.AlignCenter)
        d.setStyleSheet(f"font-size:11px;color:{G['muted']};")
        for w in (t, d):
            w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            inner.addWidget(w)
        card.clicked.connect(cb)
        return card

    def _build_editor_page(self):
        page = QWidget()
        lay = QHBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        left = QWidget()
        left.setFixedWidth(300)
        left.setStyleSheet(f"QWidget#leftPanel{{background:{G['bg2']};border-right:1px solid {G['border']};}}")
        left.setObjectName("leftPanel")
        ll = QVBoxLayout(left)
        ll.setContentsMargins(12, 12, 12, 12)
        ll.setSpacing(8)
        self.filter_edit = QLineEdit()
        self.filter_edit.setPlaceholderText("Filter tree…  (names, commands, tags)")
        self.filter_edit.setClearButtonEnabled(True)
        self.filter_edit.textChanged.connect(lambda _=None: self._filter_timer.start(150))
        ll.addWidget(self.filter_edit)

        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setIndentation(14)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._tree_context_menu)
        self.tree.itemSelectionChanged.connect(self._on_tree_select)
        ll.addWidget(self.tree)

        self.btn_add_mod = QPushButton("＋  Add Module")
        self.btn_add_mod.setObjectName("btnPrimary")
        self.btn_add_sub = QPushButton("＋  Add Section")
        self.btn_add_sub.setObjectName("btnGreen")
        self.btn_add_entry = QPushButton("＋  Add Entry")
        self.btn_add_entry.setObjectName("btnGreen")
        self.btn_delete = QPushButton("✕  Delete Selected")
        self.btn_delete.setObjectName("btnDanger")
        self.btn_up = QPushButton("▲")
        self.btn_down = QPushButton("▼")
        for b in (self.btn_up, self.btn_down):
            b.setToolTip("Move selected item up / down")
        self.btn_add_mod.clicked.connect(self._add_module)
        self.btn_add_sub.clicked.connect(self._add_section)
        self.btn_add_entry.clicked.connect(self._add_entry)
        self.btn_delete.clicked.connect(self._delete_selected)
        self.btn_up.clicked.connect(lambda: self._move(-1))
        self.btn_down.clicked.connect(lambda: self._move(1))
        ll.addWidget(self.btn_add_mod)
        ll.addWidget(self.btn_add_sub)
        ll.addWidget(self.btn_add_entry)
        mv = QHBoxLayout()
        mv.addWidget(self.btn_up)
        mv.addWidget(self.btn_down)
        mv.addWidget(self.btn_delete, 3)
        ll.addLayout(mv)
        lay.addWidget(left)

        self.detail_stack = QStackedWidget()
        empty = QWidget()
        el = QVBoxLayout(empty)
        el.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hint = QLabel("← Select an item, or add one")
        hint.setStyleSheet(f"color:{G['dim']};font-size:13px;")
        el.addWidget(hint)
        self.detail_stack.addWidget(empty)                          # 0
        self.detail_stack.addWidget(self._build_module_panel())     # 1
        self.detail_stack.addWidget(self._build_section_panel())    # 2
        self.detail_stack.addWidget(self._build_entry_panel())      # 3
        lay.addWidget(self.detail_stack, 1)
        self._set_buttons(None)
        return page

    @staticmethod
    def _hdr(text):
        l = QLabel(text)
        l.setStyleSheet("font-size:13px;font-weight:600;")
        return l

    @staticmethod
    def _list_hdr(text):
        l = QLabel(text.upper())
        l.setStyleSheet(f"color:{G['muted']};font-size:10px;margin-top:10px;")
        return l

    def _build_module_panel(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.setSpacing(12)
        lay.addWidget(self._hdr("Module"))
        form = QFormLayout()
        form.setSpacing(10)
        self.mod_name = QLineEdit()
        self.mod_desc = QLineEdit()
        self.mod_color = QComboBox()
        for c in MODULE_COLORS:
            self.mod_color.addItem(c.capitalize(), c)
        self.mod_overview = QPlainTextEdit()
        self.mod_overview.setFixedHeight(100)
        self.mod_overview.setPlaceholderText("Overview (HTML allowed)…")
        form.addRow(_fld("Name"), self.mod_name)
        form.addRow(_fld("Badge"), self.mod_desc)
        form.addRow(_fld("Color"), self.mod_color)
        form.addRow(_fld("Overview"), self.mod_overview)
        lay.addLayout(form)
        lay.addWidget(self._list_hdr("Sections in this module"))
        self.mod_list = QTreeWidget()
        self.mod_list.setHeaderHidden(True)
        lay.addWidget(self.mod_list)
        for sig in (self.mod_name.textChanged, self.mod_desc.textChanged,
                    self.mod_color.currentIndexChanged, self.mod_overview.textChanged):
            sig.connect(self._on_module_edit)
        return w

    def _build_section_panel(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.setSpacing(12)
        lay.addWidget(self._hdr("Section"))
        form = QFormLayout()
        self.sec_name = QLineEdit()
        form.addRow(_fld("Name"), self.sec_name)
        lay.addLayout(form)
        lay.addWidget(self._list_hdr("Entries"))
        self.sec_list = QTreeWidget()
        self.sec_list.setHeaderHidden(True)
        lay.addWidget(self.sec_list)
        self.sec_name.textChanged.connect(self._on_section_edit)
        return w

    def _build_entry_panel(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.setSpacing(12)
        lay.addWidget(self._hdr("Entry"))
        tabs = QTabWidget()

        t1 = QWidget()
        f1 = QVBoxLayout(t1)
        f1.setContentsMargins(8, 8, 8, 8)
        f1.setSpacing(8)
        pr = QHBoxLayout()
        pr.addWidget(_fld("Purpose"))
        self.ent_purpose = QLineEdit()
        pr.addWidget(self.ent_purpose)
        f1.addLayout(pr)
        self._settings = QSettings("RT-Notes", "notes-creator")
        self.ent_code = CodePane(raw=self._settings.value("raw_mode", False, type=bool))
        self.ent_code.setPlaceholderText("# Paste commands here\nnmap -sV -sC -p- target.com")
        f1.addWidget(self._build_fmt_toolbar())
        f1.addWidget(self.ent_code, 1)
        self.ent_code.formatsChanged.connect(self._sync_fmt_buttons)
        self.ent_code.modeChanged.connect(self._on_code_mode)
        self._on_code_mode(self.ent_code.is_raw())
        tabs.addTab(t1, "Content")

        t2 = QWidget()
        f2 = QVBoxLayout(t2)
        f2.setSpacing(8)
        f2.addWidget(QLabel("Tags (optional) — separate several of one type with  |"))
        self.ent_tag_rows = []
        for label, ttype in (("When", "when"), ("Why", "why"), ("Tool", "tool"), ("Risk", "risk")):
            row = QHBoxLayout()
            lb = QLabel(label)
            lb.setFixedWidth(50)
            lb.setStyleSheet(f"color:{G['muted']};font-size:11px;")
            edt = QLineEdit()
            edt.setPlaceholderText("tag 1 | tag 2 …")
            edt.textChanged.connect(self._on_tag_edit)
            row.addWidget(lb)
            row.addWidget(edt)
            self.ent_tag_rows.append((ttype, edt))
            f2.addLayout(row)
        f2.addStretch()
        tabs.addTab(t2, "Tags")

        t3 = QWidget()
        f3 = QVBoxLayout(t3)
        f3.setContentsMargins(10, 10, 10, 10)
        f3.setSpacing(8)
        tr = QHBoxLayout()
        tl = QLabel("Box type:")
        tl.setStyleSheet(f"color:{G['muted']};font-size:11px;")
        self.ent_note_type = QComboBox()
        labels = {"info": "ℹ  Info (blue)", "warn": "⚠  Warning (orange)", "ok": "✓  Success (green)"}
        for nt in TIP_TYPES:
            self.ent_note_type.addItem(labels[nt], nt)
        tr.addWidget(tl)
        tr.addWidget(self.ent_note_type)
        tr.addStretch()
        f3.addLayout(tr)
        nl = QLabel("Note text (HTML supported, e.g. <strong>Tip:</strong> …).  Leave empty for no note box.")
        nl.setStyleSheet(f"color:{G['muted']};font-size:10px;")
        f3.addWidget(nl)
        self.ent_note = QPlainTextEdit()
        self.ent_note.setFont(_mono(10))
        f3.addWidget(self.ent_note, 1)
        tabs.addTab(t3, "Note Box")
        lay.addWidget(tabs, 1)

        for sig in (self.ent_purpose.textChanged, self.ent_code.changed,
                    self.ent_note.textChanged, self.ent_note_type.currentIndexChanged):
            sig.connect(self._on_entry_edit)
        return w

    def _build_fmt_toolbar(self) -> QWidget:
        bar = QWidget()
        bar.setStyleSheet(
            f"QWidget{{background:{G['bg3']};border:1px solid {G['border2']};border-radius:5px;}}"
            f"QPushButton{{background:{G['bg']};color:{G['muted']};border:1px solid {G['border']};border-radius:3px;"
            f"padding:2px 8px;font-size:11px;min-width:26px;min-height:22px;}}"
            f"QPushButton:hover{{color:{G['text']};border-color:{G['accent']};}}"
            f"QPushButton:disabled{{color:{G['dim']};border-color:{G['border']};}}"
            f"QPushButton:checked{{background:rgba(124,106,247,0.28);border-color:{G['accent']};color:{G['text']};}}"
            f"QComboBox{{background:{G['bg']};color:{G['text']};border:1px solid {G['border']};border-radius:3px;"
            f"padding:1px 4px;min-width:0;min-height:22px;font-size:11px;}}"
            f"QComboBox:focus{{border-color:{G['accent']};}}"
            f"QComboBox::drop-down{{border:none;width:16px;}}")
        col = QVBoxLayout(bar)
        col.setContentsMargins(6, 4, 6, 4)
        col.setSpacing(3)
        row, row2 = QHBoxLayout(), QHBoxLayout()
        row.setSpacing(3)
        row2.setSpacing(3)
        col.addLayout(row)
        col.addLayout(row2)

        def label(text, r):
            lb = QLabel(text)
            lb.setStyleSheet(f"color:{G['dim']};font-size:10px;background:transparent;border:none;")
            r.addWidget(lb)

        label("Format:", row)
        self._fmt_btns: dict[str, QPushButton] = {}
        self._list_btns: dict[str, QPushButton] = {}
        self._list_only: list[QPushButton] = []         # buttons that need the formatted view

        def btn(text, tip, cls, style=""):
            b = QPushButton(text)
            b.setToolTip(tip)
            b.setCheckable(True)
            if style:
                b.setStyleSheet(style)
            b.clicked.connect(lambda _=False, c=cls: self._fmt_clicked(c))
            row.addWidget(b)
            self._fmt_btns[cls] = b

        btn("H1", "Heading 1   (Ctrl+1)", "h1", f"color:{G['text']};font-weight:700;")
        btn("H2", "Heading 2   (Ctrl+2)", "h2", "color:#a89cf7;font-weight:600;")
        btn("H3", "Heading 3   (Ctrl+3)", "h3", "color:#5eead4;font-weight:600;")
        btn("B", "Bold   (Ctrl+B)", "b", f"color:{G['text']};font-weight:700;")
        btn("I", "Italic   (Ctrl+I)", "it", f"color:{G['yellow']};font-style:italic;")
        btn("sm", "Small text", "sm")
        btn("LG", "Large text", "lg")
        btn("` `", "Highlight as keyword", "kw", "color:#c792ea;")
        b_clear = QPushButton("✕")
        b_clear.setToolTip("Clear formatting of the selection   (Ctrl+0)")
        b_clear.clicked.connect(lambda _=False: self.ent_code.clear_format())
        row.addWidget(b_clear)
        row.addStretch()
        self._fmt_hint = QLabel("")
        self._fmt_hint.setStyleSheet(f"color:{G['dim']};font-size:9px;background:transparent;border:none;")
        row.addWidget(self._fmt_hint)

        # ── row 2: size, lists, variables, raw ──
        label("Size:", row2)
        self._size_box = QComboBox()
        self._size_box.setEditable(True)
        self._size_box.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self._size_box.addItems([str(n) for n in _SIZE_STEPS])
        self._size_box.setFixedWidth(64)
        self._size_box.setToolTip(f"Font size, {_SIZE_MIN}–{_SIZE_MAX}. Type a number and press Enter. Normal text = {_BASE_PX}")
        self._size_box.lineEdit().setValidator(QIntValidator(_SIZE_MIN, _SIZE_MAX, self._size_box))
        self._size_box.setEditText(str(_BASE_PX))
        self._size_box.activated.connect(lambda _i: self._size_chosen())
        self._size_box.lineEdit().returnPressed.connect(self._size_chosen)
        row2.addWidget(self._size_box)
        for text, tip, d in (("A−", "Smaller   (Ctrl+[)", -1), ("A+", "Bigger   (Ctrl+])", +1)):
            b = QPushButton(text)
            b.setToolTip(tip)
            b.clicked.connect(lambda _=False, dd=d: self._size_step(dd))
            row2.addWidget(b)
            self._list_only.append(b)
        row2.addSpacing(8)
        label("List:", row2)
        for kind, text, tip in (("ul", "•  List", "Bullet list   (Ctrl+Shift+L)"),
                                ("ol", "1.  List", "Numbered list   (Ctrl+Shift+O)")):
            b = QPushButton(text)
            b.setToolTip(tip)
            b.setCheckable(True)
            b.clicked.connect(lambda _=False, k=kind: self._list_clicked(k))
            row2.addWidget(b)
            self._list_btns[kind] = b
            self._list_only.append(b)
        for text, tip, d in (("⇤", "Decrease level   (Shift+Tab)", -1), ("⇥", "Increase level   (Tab)", +1)):
            b = QPushButton(text)
            b.setToolTip(tip)
            b.clicked.connect(lambda _=False, dd=d: self._indent_clicked(dd))
            row2.addWidget(b)
            self._list_only.append(b)
        row2.addSpacing(8)
        self._btn_var = QPushButton("$ var")
        self._btn_var.setToolTip("Insert a variable ($NAME) at the cursor")
        self._btn_var.setStyleSheet("color:#fbbf24;")
        self._btn_var.clicked.connect(lambda _=False: self._insert_var_menu())
        row2.addWidget(self._btn_var)
        row2.addStretch()
        self._btn_raw = QPushButton("</> raw")
        self._btn_raw.setCheckable(True)
        self._btn_raw.setChecked(self.ent_code.is_raw())
        self._btn_raw.setToolTip("Show / hide the underlying <span …> tags")
        self._btn_raw.clicked.connect(lambda checked=False: self.ent_code.set_raw_mode(bool(checked)))
        row2.addWidget(self._btn_raw)
        return bar

    def _fmt_clicked(self, cls: str):
        self.ent_code.apply_format(cls)
        self._sync_fmt_buttons()

    def _list_clicked(self, kind: str):
        self.ent_code.toggle_list(kind)
        self._sync_fmt_buttons()

    def _indent_clicked(self, delta: int):
        self.ent_code.indent_list(delta)
        self._sync_fmt_buttons()

    def _size_step(self, delta: int):
        self.ent_code.step_size(delta)
        self.ent_code.focus_editor()
        self._sync_fmt_buttons()

    def _size_chosen(self):
        txt = self._size_box.currentText().strip()
        if txt.isdigit():
            self.ent_code.apply_size(int(txt))
        self.ent_code.focus_editor()
        self._sync_fmt_buttons()

    def _sync_fmt_buttons(self, *_):
        if not hasattr(self, "_fmt_btns"):
            return
        act = self.ent_code.active_classes()
        for c, b in self._fmt_btns.items():
            b.blockSignals(True)
            b.setChecked(c in act)
            b.blockSignals(False)
        kind = self.ent_code.active_list()
        for k, b in self._list_btns.items():
            b.blockSignals(True)
            b.setChecked(k == kind)
            b.blockSignals(False)
        if not self._size_box.lineEdit().hasFocus():
            sz = self.ent_code.active_size()
            self._size_box.blockSignals(True)
            self._size_box.setEditText(str(sz) if sz else "")
            self._size_box.blockSignals(False)

    def _on_code_mode(self, raw: bool):
        self._btn_raw.blockSignals(True)
        self._btn_raw.setChecked(raw)
        self._btn_raw.blockSignals(False)
        self._fmt_hint.setText("raw markup — tags are shown (lists need the formatted view)" if raw else
                               "select text, then click  ·  Ctrl+B / I / 1-3  ·  Ctrl+Shift+L / O lists  ·  Tab indents")
        for b in self._list_only:
            b.setEnabled(not raw)
        self._settings.setValue("raw_mode", raw)
        self._sync_fmt_buttons()

    # ── title / dirty / status ──────────────────────────────────────
    def _touch(self):
        if not self.dirty:
            self.dirty = True
            self._update_title()

    def _update_title(self):
        if not self.doc:
            self.setWindowTitle("RT-Notes")
            self.status_lbl.setText("No file open")
            return
        name = os.path.basename(self.path) if self.path else "untitled"
        star = " *" if self.dirty else ""
        self.setWindowTitle(f"RT-Notes — {name}{star}")
        self.status_lbl.setText(f"{'Editing' if self.path else 'New file'}  [{name}]{'  • unsaved' if self.dirty else ''}")

    def _flash(self, msg: str, ms=2500):
        self.status_lbl.setText(msg)
        self._flash_timer.start(ms)

    # ── pages ───────────────────────────────────────────────────────
    def _show_home(self):
        self.stack.setCurrentIndex(0)
        for b in (self.btn_save, self.btn_save_as, self.btn_vars, self.btn_preview):
            b.setEnabled(False)

    def _show_editor(self):
        self.stack.setCurrentIndex(1)
        for b in (self.btn_save, self.btn_save_as, self.btn_vars, self.btn_preview):
            b.setEnabled(True)
        self.filter_edit.clear()
        self._rebuild_tree()
        self._update_title()

    # ── file actions ────────────────────────────────────────────────
    def _confirm_discard(self) -> bool:
        if not (self.doc and self.dirty):
            return True
        B = QMessageBox.StandardButton
        r = QMessageBox.question(self, "Unsaved changes", "Save your changes first?",
                                 B.Save | B.Discard | B.Cancel, B.Save)
        if r == B.Save:
            return self._action_save()
        return r == B.Discard

    def _action_new(self):
        if not self._confirm_discard():
            return
        dlg = NewFileDialog(self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        doc = dlg.get_doc()
        if not doc["modules"]:
            QMessageBox.warning(self, "No modules", "Add at least one module (one per line).")
            return
        self.doc, self.path, self.dirty = doc, None, True
        self._show_editor()

    def _action_open(self):
        if not self._confirm_discard():
            return
        path, _ = QFileDialog.getOpenFileName(self, "Open notes file", "", "HTML Files (*.html *.htm)")
        if path:
            self.open_path(path)

    def open_path(self, path: str):
        try:
            doc, legacy = load_doc(path)
        except Exception as e:
            QMessageBox.critical(self, "Cannot open file", str(e))
            return
        self.doc, self.path, self.dirty = doc, path, False
        self._show_editor()
        if legacy:
            self._flash("Imported old-format file — a backup copy is kept on first save", 6000)

    def _action_save(self) -> bool:
        if not self.doc:
            return False
        return self._write(self.path) if self.path else self._action_save_as()

    def _action_save_as(self) -> bool:
        if not self.doc:
            return False
        path, _ = QFileDialog.getSaveFileName(self, "Save As", self.path or "notes.html", "HTML Files (*.html)")
        if not path:
            return False
        if not path.lower().endswith((".html", ".htm")):
            path += ".html"
        return self._write(path)

    def _write(self, path: str, auto=False) -> bool:
        try:
            now = time.monotonic()
            if os.path.exists(path) and now - self._last_backup.get(path, -1e9) >= BACKUP_EVERY:
                make_backup(path)                           # timestamped, pruned
                self._last_backup[path] = now
            atomic_write(path, build_page(self.doc))
        except Exception as e:
            if not auto:
                QMessageBox.critical(self, "Save error", str(e))
            return False
        self.path, self.dirty = path, False
        self._update_title()
        self._flash(("Autosaved" if auto else "Saved") + f"  [{os.path.basename(path)}]")
        return True

    def _autosave(self):
        if self.doc and self.path and self.dirty:
            self._write(self.path, auto=True)

    def _action_preview(self):
        if not self.doc:
            return
        p = Path(tempfile.gettempdir()) / "rt-notes-preview.html"
        p.write_text(build_page(self.doc), encoding="utf-8")
        webbrowser.open(p.as_uri())

    def _action_vars(self):
        if not self.doc:
            return
        current = self.doc.get("vars", [])
        dlg = VariablesDialog(current, self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.result_vars != current:
            self.doc["vars"] = dlg.result_vars
            self._touch()
            self._flash(f"{len(dlg.result_vars)} variable(s) saved")

    def _insert_text(self, s: str):
        self.ent_code.insert_plain(s)

    def _insert_var_menu(self):
        menu = QMenu(self)
        vs = (self.doc or {}).get("vars", [])
        for v in vs:
            label = f"${v['name']}" + (f"    = {v['value'][:28]}" if v["value"] else "")
            menu.addAction(label, lambda _c=False, n=v["name"]: self._insert_text("$" + n))
        if vs:
            menu.addSeparator()
        menu.addAction("Manage variables…", self._action_vars)
        menu.exec(self._btn_var.mapToGlobal(self._btn_var.rect().bottomLeft()))

    def closeEvent(self, ev):
        if self._confirm_discard():
            ev.accept()
        else:
            ev.ignore()

    # ── tree ────────────────────────────────────────────────────────
    @staticmethod
    def _label(kind, obj) -> str:
        if kind == "module":
            return "▣  " + obj["name"]
        if kind == "section":
            return "▸  " + obj["name"]
        return "›  " + (obj["purpose"][:60] or "(untitled)")

    def _style_item(self, item, kind, obj):
        item.setText(0, self._label(kind, obj))
        col = MODULE_COLORS[obj["color"]]["color"] if kind == "module" else (G["text"] if kind == "section" else G["muted"])
        item.setForeground(0, QColor(col))

    def _rebuild_tree(self, select: str | None = None):
        collapsed = {k for k, it in self._items.items() if it.childCount() and not it.isExpanded()}
        self.tree.setUpdatesEnabled(False)
        self.tree.blockSignals(True)
        self.tree.clear()
        self._index, self._items = {}, {}
        self._cur = self._cur_item = None

        def add(parent, kind, obj, container, owner):
            it = QTreeWidgetItem()
            it.setData(0, Qt.ItemDataRole.UserRole, obj["id"])
            self._style_item(it, kind, obj)
            (self.tree.addTopLevelItem if parent is None else parent.addChild)(it)
            self._index[obj["id"]] = (kind, obj, container, owner)
            self._items[obj["id"]] = it
            return it

        if self.doc:
            mods = self.doc["modules"]
            for m in mods:
                mi = add(None, "module", m, mods, None)
                for s in m["sections"]:
                    si = add(mi, "section", s, m["sections"], m)
                    for e in s["entries"]:
                        add(si, "entry", e, s["entries"], s)
        for k, it in self._items.items():
            it.setExpanded(k not in collapsed)
        self.tree.blockSignals(False)
        self.tree.setUpdatesEnabled(True)
        if self.filter_edit.text():
            self._apply_filter(self.filter_edit.text())
        if select and select in self._items:
            self.tree.setCurrentItem(self._items[select])     # emits selection change
        else:
            self._on_tree_select()

    def _haystack(self, kind, obj) -> str:
        if kind == "entry":
            return " ".join([obj["purpose"], obj["code"], obj["note"]] + [t["text"] for t in obj["tags"]]).lower()
        return obj["name"].lower()

    def _apply_filter(self, text: str):
        q = text.strip().lower()

        def visit(item) -> bool:
            any_child = False
            for i in range(item.childCount()):
                r = visit(item.child(i))
                any_child = any_child or r
            kind, obj, _, _ = self._index[item.data(0, Qt.ItemDataRole.UserRole)]
            vis = (not q) or any_child or q in self._haystack(kind, obj)
            item.setHidden(not vis)
            if q and any_child:
                item.setExpanded(True)
            return vis

        for i in range(self.tree.topLevelItemCount()):
            visit(self.tree.topLevelItem(i))

    def _set_buttons(self, kind):
        self.btn_add_sub.setEnabled(kind in ("module", "section", "entry"))
        self.btn_add_entry.setEnabled(kind in ("section", "entry"))
        self.btn_delete.setEnabled(kind is not None)
        self.btn_up.setEnabled(kind is not None)
        self.btn_down.setEnabled(kind is not None)

    def _on_tree_select(self):
        items = self.tree.selectedItems()
        info = self._index.get(items[0].data(0, Qt.ItemDataRole.UserRole)) if items else None
        if not info:
            self._cur = self._cur_item = None
            self._set_buttons(None)
            self.detail_stack.setCurrentIndex(0)
            return
        kind, obj = info[0], info[1]
        self._cur, self._cur_item = (kind, obj), items[0]
        self._set_buttons(kind)
        self._loading = True
        try:
            if kind == "module":
                self.mod_name.setText(obj["name"])
                self.mod_desc.setText(obj["desc"])
                self.mod_color.setCurrentIndex(max(0, self.mod_color.findData(obj["color"])))
                self.mod_overview.setPlainText(obj["overview"])
                self.mod_list.clear()
                for s in obj["sections"]:
                    QTreeWidgetItem(self.mod_list, [f"▸  {s['name']}   [{len(s['entries'])} entries]"])
                self.detail_stack.setCurrentIndex(1)
            elif kind == "section":
                self.sec_name.setText(obj["name"])
                self.sec_list.clear()
                for e in obj["entries"]:
                    QTreeWidgetItem(self.sec_list, ["›  " + e["purpose"][:70]])
                self.detail_stack.setCurrentIndex(2)
            else:
                self.ent_purpose.setText(obj["purpose"])
                self.ent_code.set_markup(obj["code"])
                self.ent_note.setPlainText(obj["note"])
                self.ent_note_type.setCurrentIndex(max(0, self.ent_note_type.findData(obj["note_type"])))
                tm: dict[str, list[str]] = {}
                for tg in obj["tags"]:
                    tm.setdefault(tg["type"], []).append(tg["text"])
                for ttype, edt in self.ent_tag_rows:
                    edt.setText(TAG_SEP.join(tm.get(ttype, [])))
                self.detail_stack.setCurrentIndex(3)
        finally:
            self._loading = False

    def _tree_context_menu(self, pos):
        item = self.tree.itemAt(pos)
        if not item:
            return
        self.tree.setCurrentItem(item)
        kind = self._cur[0] if self._cur else None
        menu = QMenu()
        if kind in ("module", "section"):
            menu.addAction("Add Section", self._add_section)
        if kind in ("section", "entry"):
            menu.addAction("Add Entry", self._add_entry)
        menu.addSeparator()
        menu.addAction("Move Up", lambda: self._move(-1))
        menu.addAction("Move Down", lambda: self._move(1))
        menu.addAction("Delete", self._delete_selected)
        menu.exec(self.tree.viewport().mapToGlobal(pos))

    # ── live edit handlers (commit as you type) ─────────────────────
    def _on_module_edit(self, *_):
        if self._loading or not self._cur or self._cur[0] != "module":
            return
        m = self._cur[1]
        m["name"] = self.mod_name.text().strip() or "Module"
        m["desc"] = self.mod_desc.text().strip()
        m["color"] = self.mod_color.currentData() or "teal"
        m["overview"] = self.mod_overview.toPlainText().strip()
        self._style_item(self._cur_item, "module", m)
        self._touch()

    def _on_section_edit(self, *_):
        if self._loading or not self._cur or self._cur[0] != "section":
            return
        s = self._cur[1]
        s["name"] = self.sec_name.text().strip() or "Section"
        self._style_item(self._cur_item, "section", s)
        self._touch()

    def _on_entry_edit(self, *_):
        if self._loading or not self._cur or self._cur[0] != "entry":
            return
        e = self._cur[1]
        e["purpose"] = self.ent_purpose.text().strip() or "Entry"
        e["code"] = self.ent_code.markup()
        e["note"] = self.ent_note.toPlainText().strip()
        e["note_type"] = self.ent_note_type.currentData() or "info"
        self._style_item(self._cur_item, "entry", e)
        self._touch()

    def _on_tag_edit(self, *_):
        """Tags are rewritten ONLY when a tag field is edited, so merely opening
        or editing an entry can never drop imported tags."""
        if self._loading or not self._cur or self._cur[0] != "entry":
            return
        tags = []
        for ttype, ed in self.ent_tag_rows:
            tags += [{"type": ttype, "text": p.strip()} for p in ed.text().split("|") if p.strip()]
        self._cur[1]["tags"] = tags
        self._touch()

    # ── add / delete / move ─────────────────────────────────────────
    def _add_module(self):
        if not self.doc:
            return
        name, ok = QInputDialog.getText(self, "Add Module", "Module name:")
        name = name.strip()
        if not ok or not name:
            return
        m = make_module(name, color=COLOR_CYCLE[len(self.doc["modules"]) % len(COLOR_CYCLE)])
        m["id"] = unique_id_for(self.doc, name, "module")
        self.doc["modules"].append(m)
        self._touch()
        self._rebuild_tree(select=m["id"])

    def _add_section(self):
        if not self._cur:
            return
        kind, obj = self._cur
        info = self._index[obj["id"]]
        module = obj if kind == "module" else (info[3] if kind == "section" else self._index[info[3]["id"]][3])
        name, ok = QInputDialog.getText(self, "Add Section", f"Section name (in {module['name']}):")
        name = name.strip()
        if not ok or not name:
            return
        s = make_section(name)
        s["id"] = unique_id_for(self.doc, name, "section")
        module["sections"].append(s)
        self._touch()
        self._rebuild_tree(select=s["id"])

    def _add_entry(self):
        if not self._cur:
            return
        kind, obj = self._cur
        info = self._index[obj["id"]]
        section = obj if kind == "section" else info[3]
        e = make_entry()
        e["id"] = unique_id_for(self.doc, "e-" + uuid.uuid4().hex[:8], "entry")
        pos = len(section["entries"])
        if kind == "entry":
            pos = next(i for i, x in enumerate(section["entries"]) if x is obj) + 1
        section["entries"].insert(pos, e)
        self._touch()
        self._rebuild_tree(select=e["id"])
        self.ent_purpose.setFocus()
        self.ent_purpose.selectAll()

    @staticmethod
    def _pos(container, obj) -> int:
        return next(i for i, x in enumerate(container) if x is obj)

    def _delete_selected(self):
        if not self._cur:
            return
        kind, obj = self._cur
        _, _, container, owner = self._index[obj["id"]]
        n = {"module": "module and everything in it", "section": "section and all its entries", "entry": "entry"}[kind]
        B = QMessageBox.StandardButton
        if QMessageBox.question(self, "Confirm delete", f"Delete this {n}?", B.Yes | B.No, B.No) != B.Yes:
            return
        del container[self._pos(container, obj)]
        self._touch()
        self._rebuild_tree(select=owner["id"] if owner else None)

    def _move(self, delta: int):
        if not self._cur:
            return
        obj = self._cur[1]
        _, _, container, _ = self._index[obj["id"]]
        i = self._pos(container, obj)
        j = i + delta
        if not 0 <= j < len(container):
            return
        container[i], container[j] = container[j], container[i]
        self._touch()
        self._rebuild_tree(select=obj["id"])


# ═════════════════════════════════════════════════════════════════════
#  ENTRY POINT
# ═════════════════════════════════════════════════════════════════════
def main():
    app = QApplication(sys.argv)
    app.setApplicationName("RT-Notes")
    app.setStyle("Fusion")
    pal = QPalette()
    for role, key in ((QPalette.ColorRole.Window, "bg"), (QPalette.ColorRole.WindowText, "text"),
                      (QPalette.ColorRole.Base, "bg2"), (QPalette.ColorRole.AlternateBase, "bg3"),
                      (QPalette.ColorRole.Text, "text"), (QPalette.ColorRole.Button, "bg3"),
                      (QPalette.ColorRole.ButtonText, "text"), (QPalette.ColorRole.Highlight, "accent"),
                      (QPalette.ColorRole.HighlightedText, "bg")):
        pal.setColor(role, QColor(G[key]))
    app.setPalette(pal)
    app.setStyleSheet(STYLESHEET)          # applied once; dialogs inherit it

    win = MainWindow()
    win.show()
    if len(sys.argv) > 1 and os.path.isfile(sys.argv[1]):
        win.open_path(sys.argv[1])
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
