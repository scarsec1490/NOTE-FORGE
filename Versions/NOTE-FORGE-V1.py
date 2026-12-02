#!/usr/bin/env python3
"""
RT-NOTES GUI TOOL  —  CPENT-style output
=========================================
A PyQt6 tool for creating and editing Red Team Notes HTML files
that output in the clean CPENT module format.

Requirements:
    pip install PyQt6 beautifulsoup4

Usage:
    python3 rt_notes_tool.py
"""

import sys
import os
import re
import datetime
from pathlib import Path
from bs4 import BeautifulSoup

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QFileDialog, QTreeWidget, QTreeWidgetItem,
    QSplitter, QTextEdit, QLineEdit, QComboBox, QDialog,
    QDialogButtonBox, QFormLayout, QMessageBox, QFrame,
    QScrollArea, QStackedWidget, QGroupBox, QTabWidget,
    QPlainTextEdit, QMenu, QSizePolicy
)
from PyQt6.QtCore import Qt, QTimer, QRect, QSize
from PyQt6.QtGui import QFont, QColor, QPalette, QPainter, QTextFormat

# ─────────────────────────────────────────────
#  COLOUR CONSTANTS  (minimal GUI chrome)
# ─────────────────────────────────────────────
G = {
    "bg":      "#0d0f14",
    "bg2":     "#13161e",
    "bg3":     "#1a1e2a",
    "border":  "#252a38",
    "border2": "#2e3548",
    "text":    "#e2e8f0",
    "muted":   "#8892a4",
    "dim":     "#4a5568",
    "accent":  "#7c6af7",
    "teal":    "#5eead4",
    "orange":  "#f97316",
    "green":   "#34d399",
    "red":     "#fb7185",
    "yellow":  "#fbbf24",
}

MODULE_COLORS = {
    "teal":   {"bg": "rgba(94,234,212,.15)",  "color": "#5eead4",  "hbg": "rgba(94,234,212,.04)"},
    "purple": {"bg": "rgba(124,106,247,.2)",  "color": "#a89cf7",  "hbg": "rgba(124,106,247,.04)"},
    "yellow": {"bg": "rgba(251,191,36,.15)",  "color": "#fbbf24",  "hbg": "rgba(251,191,36,.04)"},
    "orange": {"bg": "rgba(249,115,22,.15)",  "color": "#fb923c",  "hbg": "rgba(249,115,22,.04)"},
    "green":  {"bg": "rgba(52,211,153,.15)",  "color": "#34d399",  "hbg": "rgba(52,211,153,.04)"},
    "red":    {"bg": "rgba(251,113,133,.2)",  "color": "#fb7185",  "hbg": "rgba(251,113,133,.06)"},
}

COLOR_CYCLE = ["teal", "purple", "yellow", "orange", "green", "red"]
TIP_TYPES   = ["info", "warn", "ok"]

# ─────────────────────────────────────────────
#  GUI STYLESHEET
# ─────────────────────────────────────────────
STYLESHEET = f"""
QWidget {{
    background-color: {G['bg']};
    color: {G['text']};
    font-family: 'Inter', 'Segoe UI', sans-serif;
    font-size: 13px;
}}
QPushButton {{
    background-color: {G['bg3']};
    color: {G['muted']};
    border: 1px solid {G['border2']};
    border-radius: 5px;
    padding: 6px 14px;
    font-size: 12px;
}}
QPushButton:hover {{
    background-color: {G['border']};
    color: {G['text']};
    border-color: {G['muted']};
}}
QPushButton:pressed {{ background-color: {G['bg']}; }}
QPushButton#btnPrimary {{
    color: {G['accent']};
    border-color: {G['accent']};
    background-color: rgba(124,106,247,0.08);
}}
QPushButton#btnPrimary:hover {{ background-color: rgba(124,106,247,0.15); }}
QPushButton#btnGreen {{
    color: {G['green']};
    border-color: {G['green']};
    background-color: rgba(52,211,153,0.08);
}}
QPushButton#btnGreen:hover {{ background-color: rgba(52,211,153,0.15); }}
QPushButton#btnDanger {{
    color: {G['red']};
    border-color: {G['red']};
    background-color: rgba(251,113,133,0.08);
}}
QPushButton#btnDanger:hover {{ background-color: rgba(251,113,133,0.15); }}
QTreeWidget {{
    background-color: {G['bg2']};
    border: 1px solid {G['border']};
    border-radius: 4px;
    color: {G['text']};
    outline: none;
}}
QTreeWidget::item {{ padding: 5px 8px; border-bottom: 1px solid {G['bg3']}; }}
QTreeWidget::item:selected {{
    background-color: rgba(124,106,247,0.12);
    color: {G['accent']};
}}
QTreeWidget::item:hover {{ background-color: rgba(255,255,255,0.03); }}
QLineEdit, QPlainTextEdit, QTextEdit {{
    background-color: {G['bg3']};
    border: 1px solid {G['border2']};
    border-radius: 4px;
    color: {G['text']};
    padding: 7px 11px;
    selection-background-color: rgba(124,106,247,0.25);
    line-height: 1.6;
}}
QLineEdit {{ min-height: 32px; }}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus {{ border-color: {G['accent']}; border-width: 1px; }}
QComboBox {{
    background-color: {G['bg3']};
    border: 1px solid {G['border2']};
    border-radius: 4px;
    color: {G['text']};
    padding: 5px 10px;
    min-width: 120px;
}}
QComboBox:focus {{ border-color: {G['accent']}; }}
QComboBox::drop-down {{ border: none; width: 20px; }}
QComboBox QAbstractItemView {{
    background-color: {G['bg3']};
    border: 1px solid {G['border2']};
    color: {G['text']};
    selection-background-color: rgba(124,106,247,0.15);
}}
QFrame#hLine {{ background-color: {G['border']}; max-height: 1px; }}
QFrame#vLine {{ background-color: {G['border']}; max-width: 1px; }}
QSplitter::handle {{ background-color: {G['border']}; }}
QSplitter::handle:hover {{ background-color: {G['accent']}; }}
QTabWidget::pane {{ border: 1px solid {G['border']}; background-color: {G['bg2']}; }}
QTabBar::tab {{
    background-color: {G['bg3']};
    color: {G['muted']};
    padding: 6px 16px;
    border: 1px solid {G['border']};
    border-bottom: none;
    font-size: 11px;
}}
QTabBar::tab:selected {{
    color: {G['accent']};
    background-color: {G['bg2']};
    border-top: 2px solid {G['accent']};
}}
QTabBar::tab:hover {{ color: {G['text']}; }}
QScrollBar:vertical {{ background: {G['bg']}; width: 6px; border-radius: 3px; }}
QScrollBar::handle:vertical {{ background: {G['border2']}; border-radius: 3px; min-height: 20px; }}
QScrollBar::handle:vertical:hover {{ background: {G['accent']}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; }}
QScrollBar:horizontal {{ background: {G['bg']}; height: 6px; }}
QScrollBar::handle:horizontal {{ background: {G['border2']}; border-radius: 3px; }}
QScrollBar::handle:horizontal:hover {{ background: {G['accent']}; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0px; }}
QGroupBox {{
    border: 1px solid {G['border']};
    border-radius: 6px;
    margin-top: 14px;
    font-size: 11px;
    color: {G['muted']};
    padding: 8px;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    background-color: {G['bg2']};
}}
QDialog {{ background-color: {G['bg2']}; border: 1px solid {G['border2']}; }}
QMenu {{
    background-color: {G['bg3']};
    border: 1px solid {G['border2']};
    color: {G['text']};
    padding: 4px;
}}
QMenu::item {{ padding: 6px 18px; border-radius: 3px; }}
QMenu::item:selected {{ background-color: rgba(124,106,247,0.12); color: {G['accent']}; }}
QMenu::separator {{ height: 1px; background: {G['border']}; margin: 4px 0; }}
"""

# ─────────────────────────────────────────────
#  HTML OUTPUT  (CPENT-style)
# ─────────────────────────────────────────────

HTML_CSS = """<style>
  @import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600&family=Inter:wght@300;400;500;600&display=swap');

  :root {
    --bg: #0d0f14; --bg2: #13161e; --bg3: #1a1e2a;
    --border: #252a38; --border2: #2e3548;
    --text: #e2e8f0; --muted: #8892a4;
    --accent: #7c6af7; --accent2: #5eead4;
    --accent3: #f97316; --accent4: #fb7185;
    --accent5: #34d399; --accent6: #fbbf24;
    --code-bg: #040608;
  }

  * { box-sizing: border-box; margin: 0; padding: 0; }

  body {
    font-family: 'Inter', sans-serif;
    background: var(--bg);
    color: var(--text);
    font-size: 14px;
    line-height: 1.6;
  }

  /* ── Header ── */
  .header {
    background: var(--bg2);
    border-bottom: 1px solid var(--border);
    padding: 24px 32px;
    position: sticky; top: 0; z-index: 100;
  }
  .header h1 { font-size: 18px; font-weight: 600; color: var(--text); letter-spacing: -0.3px; }
  .header p  { font-size: 12px; color: var(--muted); margin-top: 2px; }

  /* ── Search bar ── */
  .search-bar {
    padding: 10px 32px;
    background: var(--bg2);
    border-bottom: 1px solid var(--border);
    display: flex; align-items: center; gap: 10px;
  }
  .search-bar input {
    flex: 1; max-width: 320px;
    background: var(--bg3); border: 1px solid var(--border2);
    color: var(--text); font-family: 'JetBrains Mono', monospace;
    font-size: 12px; padding: 5px 12px; border-radius: 4px;
    outline: none; transition: border-color .15s;
  }
  .search-bar input::placeholder { color: var(--muted); }
  .search-bar input:focus { border-color: var(--accent); }
  .search-count { font-size: 11px; color: var(--muted); font-family: 'JetBrains Mono', monospace; }

  /* ── Nav ── */
  .nav {
    display: flex; gap: 6px; flex-wrap: wrap;
    padding: 12px 32px; background: var(--bg2);
    border-bottom: 1px solid var(--border);
    position: sticky; top: 113px; z-index: 99;
  }
  .nav a {
    font-size: 11px; padding: 4px 10px; border-radius: 4px;
    background: var(--bg3); color: var(--muted);
    text-decoration: none; border: 1px solid var(--border);
    transition: all .15s; white-space: nowrap;
    font-family: 'JetBrains Mono', monospace;
  }
  .nav a:hover { color: var(--text); border-color: var(--border2); }

  /* ── Container ── */
  .container { max-width: 1100px; margin: 0 auto; padding: 32px; }

  /* ── Scroll offset for sticky header ── */
  .module, .cmd-block {
    scroll-margin-top: 175px;
  }

  /* ── Module card ── */
  .module {
    margin-bottom: 48px;
    border: 1px solid var(--border);
    border-radius: 10px;
    overflow: hidden;
  }
  .module-header {
    padding: 18px 24px;
    display: flex; align-items: center; gap: 14px;
    border-bottom: 1px solid var(--border);
  }
  .mod-num {
    width: 36px; height: 36px; border-radius: 8px;
    display: flex; align-items: center; justify-content: center;
    font-size: 12px; font-weight: 600;
    font-family: 'JetBrains Mono', monospace; flex-shrink: 0;
  }
  .module-header h2 { font-size: 16px; font-weight: 600; color: var(--text); }
  .mod-badge {
    margin-left: auto; font-size: 11px; padding: 3px 10px;
    border-radius: 20px; font-weight: 500; white-space: nowrap;
    font-family: 'JetBrains Mono', monospace;
  }
  .module-body { padding: 24px; background: var(--bg); }

  /* ── Section title (subsection divider) ── */
  .section-title {
    font-size: 17px; font-weight: 700;
    text-transform: uppercase; letter-spacing: .12em;
    color: var(--text); margin: 32px 0 14px;
    text-align: center;
    padding: 10px 0 12px;
    border-top: 1px solid var(--border);
    border-bottom: 2px solid var(--border2);
    background: var(--bg3);
    border-radius: 6px;
    position: relative;
  }
  .section-title::before {
    content: '';
    display: block;
    width: 40px; height: 3px;
    background: var(--accent);
    border-radius: 2px;
    margin: 0 auto 8px;
  }
  .section-title:first-child { margin-top: 0; }

  /* ── Overview block ── */
  .overview {
    font-size: 13px; color: var(--muted); line-height: 1.7;
    margin-bottom: 16px; padding: 12px 16px;
    background: var(--bg3); border-radius: 6px;
    border-left: 3px solid var(--accent);
  }

  /* ── Command block ── */
  .cmd-block {
    margin-bottom: 12px;
    border: 1px solid var(--border);
    border-radius: 8px; overflow: hidden;
    transition: border-color .15s;
  }
  .cmd-block:hover { border-color: var(--border2); }
  .cmd-meta {
    padding: 9px 14px; background: var(--bg3);
    border-bottom: 1px solid var(--border);
    display: flex; justify-content: space-between;
    align-items: center; flex-wrap: wrap; gap: 6px;
  }
  .cmd-purpose { font-size: 12px; color: var(--text); font-weight: 500; }
  .cmd-tags { display: flex; gap: 4px; flex-wrap: wrap; }
  .tag { font-size: 10px; padding: 2px 8px; border-radius: 3px; font-family: 'JetBrains Mono', monospace; letter-spacing: .02em; }
  .tag-when { background: rgba(124,106,247,.15); color: #a89cf7; }
  .tag-why  { background: rgba(94,234,212,.1);  color: #5eead4; }
  .tag-tool { background: rgba(249,115,22,.12); color: #fb923c; }
  .tag-risk { background: rgba(251,113,133,.12); color: #fb7185; }

  /* ── Code block ── */
  .pre-wrapper { position: relative; }
  pre {
    font-family: 'JetBrains Mono', monospace;
    font-size: 12px; line-height: 1.55; font-weight: 400;
    padding: 10px 44px 10px 14px;
    background: var(--code-bg);
    color: #a8d8a8;
    overflow-x: auto; white-space: pre;
    margin: 0; tab-size: 4;
    border-top: 1px solid #0d1117;
  }
  .copy-btn {
    position: absolute; top: 6px; right: 8px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 9px; padding: 3px 8px; border-radius: 3px;
    background: var(--bg3); border: 1px solid var(--border2);
    color: var(--muted); cursor: pointer; transition: all .15s; z-index: 10;
    letter-spacing: .04em;
  }
  .copy-btn:hover { color: var(--teal); border-color: var(--teal); }
  .copy-btn.copied { color: var(--green); border-color: var(--green); }

  /* ── Entry rich-text content area ── */
  .entry-content {
    font-family: 'JetBrains Mono', monospace;
    font-size: 12px; line-height: 1.7; font-weight: 400;
    padding: 10px 14px;
    background: var(--code-bg);
    color: #a8d8a8;
    overflow-x: auto;
    white-space: pre-wrap;
    word-break: break-all;
    margin: 0;
    border-top: 1px solid #0d1117;
  }
  /* heading/format spans override the base green explicitly */
  .entry-content .h1 { font-size: 18px; font-weight: 700; color: var(--text); display: block; margin: 6px 0 2px; }
  .entry-content .h2 { font-size: 15px; font-weight: 600; color: #a89cf7; display: block; margin: 5px 0 2px; }
  .entry-content .h3 { font-size: 13px; font-weight: 600; color: #5eead4; display: block; margin: 4px 0 2px; }
  .entry-content .b  { font-weight: 700; color: var(--text); }
  .entry-content .it { font-style: italic; color: #fbbf24; }
  .entry-content .sm { font-size: 10px; }
  .entry-content .lg { font-size: 15px; }

  /* ── Syntax colours (inline spans) ── */
  .comment { color: #4a6a5a; font-style: italic; }
  .flag    { color: #7ec8e3; }
  .val     { color: #f0a05a; }
  .str     { color: #98d482; }
  .kw      { color: #c792ea; }
  .ip      { color: #ff9966; }

  /* ── Tip boxes ── */
  .tip-box { padding: 10px 14px; border-radius: 6px; margin: 8px 0; font-size: 12px; line-height: 1.6; }
  .tip-warn { background: rgba(249,115,22,.08); border-left: 3px solid var(--accent3); color: #f5a97f; }
  .tip-info { background: rgba(124,106,247,.08); border-left: 3px solid var(--accent);  color: #c4bbf7; }
  .tip-ok   { background: rgba(52,211,153,.08);  border-left: 3px solid var(--accent5); color: #6ee7b7; }
  .tip-box strong { font-weight: 600; margin-right: 4px; }

  /* ── Table ── */
  table { width: 100%; border-collapse: collapse; font-size: 12px; margin: 10px 0; }
  th {
    text-align: left; padding: 7px 12px;
    background: var(--bg3); color: var(--muted);
    font-weight: 500; font-size: 11px;
    border-bottom: 1px solid var(--border);
  }
  td { padding: 7px 12px; border-bottom: 1px solid var(--border); color: var(--text); vertical-align: top; }
  tr:last-child td { border-bottom: none; }
  td:first-child { font-family: 'JetBrains Mono', monospace; color: #a8d9ff; font-size: 11px; }

  code {
    font-family: 'JetBrains Mono', monospace; font-size: 11px;
    background: var(--bg3); border: 1px solid var(--border2);
    color: #a8d9ff; padding: 1px 5px; border-radius: 3px;
  }

  mark { background: rgba(251,191,36,.25); color: var(--accent6); border-radius: 2px; padding: 0 2px; }
  hr.divider { border: none; border-top: 1px solid var(--border); margin: 16px 0; }

  ::-webkit-scrollbar { width: 6px; height: 6px; }
  ::-webkit-scrollbar-track { background: var(--bg); }
  ::-webkit-scrollbar-thumb { background: var(--border2); border-radius: 3px; }
  ::-webkit-scrollbar-thumb:hover { background: var(--accent); }

  .footer {
    text-align: center; padding: 28px; color: var(--muted);
    font-size: 11px; border-top: 1px solid var(--border);
    margin-top: 8px; font-family: 'JetBrains Mono', monospace;
  }

  /* ── Sidebar layout ── */
  .page-layout {
    display: flex;
    align-items: flex-start;
  }

  .sidebar {
    width: 260px;
    min-width: 220px;
    max-width: 280px;
    flex-shrink: 0;
    position: sticky;
    top: 160px;
    height: calc(100vh - 160px);
    overflow-y: auto;
    background: var(--bg2);
    border-right: 1px solid var(--border);
    padding: 0;
    transition: all .2s;
  }

  .sidebar-header {
    padding: 12px 14px 8px;
    font-size: 10px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: .1em;
    color: var(--muted);
    font-family: 'JetBrains Mono', monospace;
    border-bottom: 1px solid var(--border);
    background: var(--bg3);
    position: sticky;
    top: 0;
    z-index: 2;
  }

  .sidebar-module-title {
    padding: 10px 14px 6px;
    font-size: 11px;
    font-weight: 600;
    color: var(--text);
    border-bottom: 1px solid var(--border);
    display: flex;
    align-items: center;
    gap: 8px;
    background: var(--bg2);
    position: sticky;
    top: 33px;
    z-index: 1;
  }

  .sidebar-module-dot {
    width: 8px; height: 8px;
    border-radius: 50%;
    flex-shrink: 0;
  }

  .sidebar-empty {
    padding: 20px 14px;
    font-size: 11px;
    color: var(--muted);
    font-family: 'JetBrains Mono', monospace;
    text-align: center;
    line-height: 1.8;
  }

  .sidebar-sub {
    padding: 8px 14px 2px;
  }

  .sidebar-sub-title {
    font-size: 10px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: .08em;
    color: var(--muted);
    padding: 6px 0 4px;
    border-bottom: 1px solid var(--border);
    margin-bottom: 4px;
    font-family: 'JetBrains Mono', monospace;
  }

  .sidebar-entry {
    display: block;
    padding: 5px 8px;
    margin: 2px 0;
    font-size: 11px;
    color: var(--muted);
    border-radius: 4px;
    cursor: pointer;
    transition: all .12s;
    border-left: 2px solid transparent;
    font-family: 'Inter', sans-serif;
    line-height: 1.4;
    text-decoration: none;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .sidebar-entry:hover {
    background: rgba(124,106,247,0.08);
    color: var(--text);
    border-left-color: var(--accent);
  }

  .sidebar-entry.active {
    background: rgba(124,106,247,0.12);
    color: var(--accent);
    border-left-color: var(--accent);
  }

  .main-content {
    flex: 1;
    min-width: 0;
  }

  .container { max-width: 1100px; margin: 0 auto; padding: 32px; }

  /* highlight flash on jump */
  @keyframes entry-flash {
    0%   { box-shadow: 0 0 0 3px rgba(124,106,247,0.6); }
    100% { box-shadow: 0 0 0 0px rgba(124,106,247,0); }
  }
  .entry-flash {
    animation: entry-flash 1s ease-out;
  }

  /* nav active state */
  .nav a.nav-active {
    color: var(--text);
    border-color: var(--border2);
    background: var(--bg);
  }
</style>"""

HTML_SCRIPT = """<script>
// ── Copy code ──────────────────────────────────────────────────
function copyCode(btn) {
  const raw = btn.getAttribute('data-raw');
  const text = raw !== null ? raw : Array.from(btn.parentElement.querySelectorAll('.ln'))
    .map(s => s.textContent.replace(/\\u200b/g, '')).join('\\n').trim();
  navigator.clipboard.writeText(text).then(() => {
    btn.textContent = 'COPIED'; btn.classList.add('copied');
    setTimeout(() => { btn.textContent = 'COPY'; btn.classList.remove('copied'); }, 2000);
  });
}

const searchInput = document.getElementById('searchInput');
const searchCount = document.getElementById('searchCount');
const container   = document.getElementById('mainContent');
let origHTML = '';
window.addEventListener('DOMContentLoaded', () => {
  origHTML = container.innerHTML;
  initSidebar();
});
searchInput.addEventListener('input', function() {
  const q = this.value.trim();
  container.innerHTML = origHTML;
  if (!q) { searchCount.textContent = ''; return; }
  const re = new RegExp('(' + q.replace(/[.*+?^${}()|[\\\\]\\\\]/g, '\\\\$&') + ')', 'gi');
  let hits = 0;
  function walk(node) {
    if (node.nodeType === 3) {
      if (re.test(node.textContent)) {
        const span = document.createElement('span');
        span.innerHTML = node.textContent.replace(re, '<mark>$1</mark>');
        hits += (node.textContent.match(re) || []).length;
        node.parentNode.replaceChild(span, node); return;
      }
    }
    if (node.nodeType === 1 && !['SCRIPT','STYLE'].includes(node.tagName))
      Array.from(node.childNodes).forEach(walk);
  }
  walk(container);
  searchCount.textContent = hits ? hits + ' hits' : 'no results';
});

// ── Sidebar ────────────────────────────────────────────────────
const MODULE_ACCENT = {
  teal:   '#5eead4', purple: '#a89cf7', yellow: '#fbbf24',
  orange: '#fb923c', green:  '#34d399', red:    '#fb7185',
};

let activeEntryEl = null;

function initSidebar() {
  document.querySelectorAll('.nav a').forEach(a => {
    a.addEventListener('click', function(e) {
      e.preventDefault();
      const targetId = this.getAttribute('href').replace('#', '');
      openModule(targetId, this);
    });
  });
}

function openModule(moduleId, navLink) {
  document.querySelectorAll('.nav a').forEach(a => a.classList.remove('nav-active'));
  if (navLink) navLink.classList.add('nav-active');
  buildSidebar(moduleId);
  const modEl = document.getElementById(moduleId);
  if (modEl) modEl.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function buildSidebar(moduleId) {
  const sidebar = document.getElementById('sidebar');
  const modEl   = document.getElementById(moduleId);

  if (!modEl) {
    sidebar.innerHTML = '<div class="sidebar-header">Navigator</div><div class="sidebar-empty">Module not found.</div>';
    return;
  }

  const modName  = modEl.getAttribute('data-section-name') || moduleId;
  const modColor = modEl.getAttribute('data-section-color') || 'teal';
  const accent   = MODULE_ACCENT[modColor] || '#7c6af7';

  let html = '<div class="sidebar-header">Navigator</div>';
  html += '<div class="sidebar-module-title">'
       + '<span class="sidebar-module-dot" style="background:' + accent + '"></span>'
       + '<span>' + modName + '</span></div>';

  const subs = modEl.querySelectorAll('[data-subsection-id]');
  if (!subs.length) {
    html += '<div class="sidebar-empty">No sections found.</div>';
  } else {
    subs.forEach(function(sub) {
      const subName = sub.getAttribute('data-subsection-name') || 'Section';
      html += '<div class="sidebar-sub"><div class="sidebar-sub-title">' + subName + '</div>';
      const entries = sub.querySelectorAll('[data-entry-id]');
      if (!entries.length) {
        html += '<div style="font-size:10px;color:var(--muted);padding:4px 8px;font-family:JetBrains Mono,monospace;">— empty —</div>';
      } else {
        entries.forEach(function(entry) {
          const eid     = entry.getAttribute('data-entry-id') || '';
          const purpose = entry.querySelector('.cmd-purpose');
          const label   = purpose ? purpose.textContent.trim() : eid;
          html += '<a class="sidebar-entry" href="#' + eid + '" title="' + label + '">' + label + '</a>';
        });
      }
      html += '</div>';
    });
  }

  sidebar.innerHTML = html;

  sidebar.querySelectorAll('.sidebar-entry').forEach(function(link) {
    link.addEventListener('click', function() {
      sidebar.querySelectorAll('.sidebar-entry').forEach(function(e) { e.classList.remove('active'); });
      link.classList.add('active');
    });
  });
}

function jumpToEntry(entryId, sidebarLink) {
  document.querySelectorAll('.sidebar-entry').forEach(function(e) { e.classList.remove('active'); });
  if (sidebarLink) { sidebarLink.classList.add('active'); activeEntryEl = sidebarLink; }

  const target = document.querySelector('[data-entry-id="' + entryId + '"]');
  if (!target) return;

  target.scrollIntoView({ behavior: 'smooth', block: 'start' });

  target.classList.remove('entry-flash');
  void target.offsetWidth;
  target.classList.add('entry-flash');
  setTimeout(function() { target.classList.remove('entry-flash'); }, 1100);
}
</script>"""


# ─────────────────────────────────────────────
#  CODE EDITOR WITH LINE NUMBERS
# ─────────────────────────────────────────────

class LineNumberArea(QWidget):
    def __init__(self, editor):
        super().__init__(editor)
        self.editor = editor

    def sizeHint(self):
        return QSize(self.editor.line_number_area_width(), 0)

    def paintEvent(self, event):
        self.editor.line_number_area_paint_event(event)


class CodeEditor(QPlainTextEdit):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.line_number_area = LineNumberArea(self)
        self.setFont(QFont("JetBrains Mono", 11))
        self.setTabStopDistance(28)
        self.blockCountChanged.connect(self.update_line_number_area_width)
        self.updateRequest.connect(self.update_line_number_area)
        self.update_line_number_area_width(0)
        self.setStyleSheet(f"""
            QPlainTextEdit {{
                background-color: {G['bg']};
                color: #a8d9ff;
                border: 1px solid {G['border2']};
                border-left: none;
                border-radius: 0 4px 4px 0;
                padding: 8px 10px;
                selection-background-color: rgba(124,106,247,0.25);
                line-height: 1.7;
            }}
            QPlainTextEdit:focus {{
                border-color: {G['accent']};
            }}
        """)

    def line_number_area_width(self):
        digits = len(str(max(1, self.blockCount())))
        return 10 + self.fontMetrics().horizontalAdvance('9') * max(digits, 3)

    def update_line_number_area_width(self, _):
        self.setViewportMargins(self.line_number_area_width(), 0, 0, 0)

    def update_line_number_area(self, rect, dy):
        if dy:
            self.line_number_area.scroll(0, dy)
        else:
            self.line_number_area.update(0, rect.y(), self.line_number_area.width(), rect.height())
        if rect.contains(self.viewport().rect()):
            self.update_line_number_area_width(0)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        cr = self.contentsRect()
        self.line_number_area.setGeometry(QRect(cr.left(), cr.top(), self.line_number_area_width(), cr.height()))

    def line_number_area_paint_event(self, event):
        painter = QPainter(self.line_number_area)
        painter.fillRect(event.rect(), QColor(G['bg3']))

        # Draw right border line
        painter.setPen(QColor(G['border2']))
        painter.drawLine(self.line_number_area.width() - 1, event.rect().top(),
                         self.line_number_area.width() - 1, event.rect().bottom())

        block = self.firstVisibleBlock()
        block_number = block.blockNumber()
        top = round(self.blockBoundingGeometry(block).translated(self.contentOffset()).top())
        bottom = top + round(self.blockBoundingRect(block).height())

        while block.isValid() and top <= event.rect().bottom():
            if block.isVisible() and bottom >= event.rect().top():
                number = str(block_number + 1)
                painter.setPen(QColor(G['dim']))
                painter.setFont(QFont("JetBrains Mono", 9))
                painter.drawText(0, top, self.line_number_area.width() - 6,
                                 self.fontMetrics().height(),
                                 Qt.AlignmentFlag.AlignRight, number)
            block = block.next()
            top = bottom
            bottom = top + round(self.blockBoundingRect(block).height())
            block_number += 1


def slug(text: str) -> str:
    return re.sub(r'[^a-z0-9]+', '-', text.lower()).strip('-')


def abbr(text: str) -> str:
    words = text.split()
    if len(words) == 1:
        return text[:3].upper()
    return ''.join(w[0] for w in words[:4]).upper()


def _cs(color_name: str) -> dict:
    return MODULE_COLORS.get(color_name, MODULE_COLORS["teal"])


# ─────────────────────────────────────────────
#  HTML BUILDER
# ─────────────────────────────────────────────

def build_html_file(title: str, subtitle: str, sections: list) -> str:
    today = datetime.date.today().isoformat()

    nav_links = "\n".join(
        f'  <a href="#{s["id"]}">{s["name"]}</a>'
        for s in sections
    )

    modules_html = "\n\n".join(
        build_module_html(s, i + 1) for i, s in enumerate(sections)
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600&family=Inter:wght@300;400;500;600&display=swap" rel="stylesheet">
{HTML_CSS}
</head>
<body>

<div class="header">
  <h1>{title}</h1>
  <p>{subtitle} · {today}</p>
</div>

<div class="search-bar">
  <input type="text" id="searchInput" placeholder="Search notes..." autocomplete="off">
  <span class="search-count" id="searchCount"></span>
</div>

<div class="nav">
{nav_links}
</div>

<div class="page-layout">

  <div class="sidebar" id="sidebar">
    <div class="sidebar-header">Navigator</div>
    <div class="sidebar-empty">← Click a module above<br>to explore its sections<br>and entries here.</div>
  </div>

  <div class="main-content">
    <div class="container" id="mainContent">
{modules_html}
    </div>

    <div class="footer">
      {title} · {subtitle} · For authorized testing only · {today}
    </div>
  </div>

</div>

{HTML_SCRIPT}
</body>
</html>"""


def build_module_html(sec: dict, num: int) -> str:
    sid      = sec["id"]
    name     = sec["name"]
    desc     = sec.get("desc", "")
    color    = sec.get("color", "teal")
    overview = sec.get("overview", "")
    cs       = _cs(color)

    badge_html = ""
    if desc:
        badge_html = (
            f'<span class="mod-badge" style="background:{cs["bg"]};'
            f'color:{cs["color"]};border:1px solid {cs["color"]}33">{desc}</span>'
        )

    overview_html = ""
    if overview:
        overview_html = f'<div class="overview" data-field="overview">{overview}</div>\n    '

    subs_html = "\n    ".join(
        build_subsection_html(sub) for sub in sec.get("subsections", [])
    )
    if not subs_html:
        subs_html = '<div class="tip-info tip-box"><strong>Empty:</strong> Add subsections and entries using the tool.</div>'

    return (
        f'<!-- MODULE: {name.upper()} -->\n'
        f'<div class="module" id="{sid}" '
        f'data-section-id="{sid}" data-section-name="{name}" data-section-color="{color}">\n'
        f'  <div class="module-header" style="background:{cs["hbg"]}">\n'
        f'    <div class="mod-num" style="background:{cs["bg"]};color:{cs["color"]}">{num:02d}</div>\n'
        f'    <h2>{name}</h2>\n'
        f'    {badge_html}\n'
        f'  </div>\n'
        f'  <div class="module-body">\n'
        f'    {overview_html}{subs_html}\n'
        f'  </div>\n'
        f'</div>'
    )


def build_subsection_html(sub: dict) -> str:
    sub_id   = sub.get("id", "sub")
    sub_name = sub.get("name", "Section")

    entries_html = "\n    ".join(
        build_entry_html(e) for e in sub.get("entries", [])
    )
    if not entries_html:
        entries_html = '<div class="tip-info tip-box"><strong>Empty:</strong> Add entries using the tool.</div>'

    return (
        f'<div data-subsection-id="{sub_id}" data-subsection-name="{sub_name}">\n'
        f'  <div class="section-title">{sub_name}</div>\n'
        f'  {entries_html}\n'
        f'</div>'
    )


def build_entry_html(entry: dict) -> str:
    import html as html_module
    import re as _re

    eid       = entry.get("id", "")
    purpose   = entry.get("purpose", "Entry")
    code      = entry.get("code", "")
    tags      = entry.get("tags", [])
    note      = entry.get("note", "")
    note_type = entry.get("note_type", "info")

    tags_html = "".join(
        f'<span class="tag tag-{t["type"]}">{t["text"]}</span>'
        for t in tags
    )
    tags_div = f'<div class="cmd-tags">{tags_html}</div>' if tags_html else ""

    code_html = ""
    if code:

        def highlight_line(raw_line):
            """Apply inline syntax highlighting to a single command line."""
            # Full-line comment
            stripped = raw_line.lstrip()
            if stripped.startswith('#'):
                return f'<span class="comment">{html_module.escape(raw_line)}</span>'

            # Tokenise: we'll build the output character by character via regex
            result = []
            i = 0
            line = raw_line

            # Patterns checked in order (all anchored to current position via pos)
            # We'll use a single pass with finditer over tokens
            TOKEN = _re.compile(
                r'(?P<comment>#[^\n]*)' +                          # inline comment
                r'|(?P<str>"[^"]*"|\'[^\']*\')' +                  # quoted string
                r"|(?P<ip>\b\d{1,3}(?:\.\d{1,3}){3}(?::\d+)?\b)" + # IP address
                r"|(?P<flag>--?[a-zA-Z][a-zA-Z0-9_\-]*)" +         # -f / --flag
                r"|(?P<val>\b(?:[a-zA-Z0-9_\-]+\.(?:com|net|org|io|local|txt|py|sh|php|html|xml|json|log|conf|cfg|exe|dll|zip|tar|gz|sql))\b)" + # filename/domain
                r"|(?P<kw>\b(?:nmap|gobuster|ffuf|nikto|sqlmap|hydra|hashcat|john|msfconsole|msfvenom|metasploit|burpsuite|curl|wget|python|python3|bash|sh|nc|netcat|ssh|ftp|scp|rsync|git|docker|kubectl|aws|az|gcloud|crackmapexec|impacket|bloodhound|mimikatz|rubeus|kerbrute|enum4linux|smbclient|rpcclient|ldapsearch|evil-winrm|wpscan|dirbuster|dirb|feroxbuster|amass|subfinder|assetfinder|httpx|nuclei|nessus|openvas|masscan|zmap|shodan|censys|theHarvester|maltego|recon-ng|set|beef|responder|bettercap|ettercap|scapy|tcpdump|wireshark|strings|file|xxd|objdump|gdb|pwndbg|radare2|ghidra|ida|ltrace|strace|sudo|su|chmod|chown|find|grep|awk|sed|cut|sort|uniq|cat|head|tail|less|more|echo|printf|export|env|ps|netstat|ss|lsof|who|w|last|history|uname|id|whoami|ifconfig|ip|route|arp|ping|traceroute|nslookup|dig|host|whois)\b)"
            )

            last = 0
            for m in TOKEN.finditer(line):
                start, end = m.start(), m.end()
                # plain text before this token
                if start > last:
                    result.append(html_module.escape(line[last:start]))
                kind = m.lastgroup
                token_text = html_module.escape(m.group())
                if kind == 'comment':
                    result.append(f'<span class="comment">{token_text}</span>')
                elif kind == 'str':
                    result.append(f'<span class="str">{token_text}</span>')
                elif kind == 'ip':
                    result.append(f'<span class="ip">{token_text}</span>')
                elif kind == 'flag':
                    result.append(f'<span class="flag">{token_text}</span>')
                elif kind == 'val':
                    result.append(f'<span class="val">{token_text}</span>')
                elif kind == 'kw':
                    result.append(f'<span class="kw">{token_text}</span>')
                last = end

            # remaining plain text
            if last < len(line):
                result.append(html_module.escape(line[last:]))

            return "".join(result)

        # Process line by line:
        # - Lines containing GUI formatting tags (<span class="h1"> etc) pass through as-is
        # - Plain lines get normal syntax highlighting
        FMT_TAG = _re.compile(r'<span class="(h1|h2|h3|b|it|sm|lg)"')
        def render_line(l):
            if FMT_TAG.search(l):
                return l  # already has HTML formatting from GUI toolbar
            return highlight_line(l)

        rendered = "\n".join(render_line(l) for l in code.split('\n'))

        code_html = (
            f'\n<div class="pre-wrapper">'
            f'<button class="copy-btn" onclick="copyCode(this)" data-raw="{html_module.escape(code, quote=True)}">COPY</button>'
            f'<div class="entry-content" data-raw="{html_module.escape(code, quote=True)}">{rendered}</div>'
            f'</div>'
        )

    note_html = ""
    if note:
        note_html = f'\n<div class="tip-box tip-{note_type}">{note}</div>'

    return (
        f'<div class="cmd-block" id="{eid}" data-entry-id="{eid}">\n'
        f'  <div class="cmd-meta">\n'
        f'    <span class="cmd-purpose">{purpose}</span>\n'
        f'    {tags_div}\n'
        f'  </div>{code_html}\n'
        f'</div>{note_html}'
    )


# ─────────────────────────────────────────────
#  HTML PARSER
# ─────────────────────────────────────────────

def parse_html_file(filepath: str) -> dict:
    with open(filepath, "r", encoding="utf-8") as f:
        soup = BeautifulSoup(f.read(), "html.parser")

    h1_el = soup.find("h1")
    title = h1_el.get_text(strip=True) if h1_el else "RT-NOTES"

    subtitle = ""
    hdr_el = soup.find(class_="header")
    if hdr_el:
        p_el = hdr_el.find("p")
        if p_el:
            parts = p_el.get_text(strip=True).split("·")
            subtitle = parts[0].strip() if parts else ""

    sections = []
    for sec_div in soup.find_all(attrs={"data-section-id": True}):
        sid   = sec_div.get("data-section-id", "")
        sname = sec_div.get("data-section-name", sid)
        color = sec_div.get("data-section-color", "teal")

        badge_el = sec_div.find(class_="mod-badge")
        desc = badge_el.get_text(strip=True) if badge_el else ""

        ov_el = sec_div.find(attrs={"data-field": "overview"})
        overview = ov_el.get_text(strip=True) if ov_el else ""

        subsections = []
        for sub_div in sec_div.find_all(attrs={"data-subsection-id": True}):
            sub_id   = sub_div.get("data-subsection-id", "")
            sub_name = sub_div.get("data-subsection-name", sub_id)

            entries = []
            for entry_div in sub_div.find_all(attrs={"data-entry-id": True}):
                eid = entry_div.get("data-entry-id", "")

                purpose_el = entry_div.find(class_="cmd-purpose")
                purpose = purpose_el.get_text(strip=True) if purpose_el else ""

                # Read code: data-raw attr holds the exact original string (new format).
                # Fall back to pre tag plain text for legacy files.
                code = ""
                content_el = entry_div.find(class_="entry-content")
                if content_el:
                    # data-raw stores the exact text the user typed (including any GUI
                    # formatting tags like <span class="h1">...</span> as literal text)
                    raw_attr = content_el.get("data-raw")
                    if raw_attr is not None:
                        code = raw_attr  # perfect round-trip, no loss
                    else:
                        # Older entry-content without data-raw — strip to plain text
                        for btn in content_el.find_all("button"):
                            btn.decompose()
                        code = content_el.get_text()
                else:
                    # Legacy: old files saved with <pre>
                    pre_el = entry_div.find("pre")
                    if pre_el:
                        for btn in pre_el.find_all("button"):
                            btn.decompose()
                        code = pre_el.get_text()

                tags = []
                for tag_el in entry_div.find_all(class_=re.compile(r"^tag tag-")):
                    classes = tag_el.get("class", [])
                    ttype_cls = [c for c in classes if c.startswith("tag-") and c != "tag"]
                    ttype = ttype_cls[0].replace("tag-", "") if ttype_cls else "when"
                    tags.append({"type": ttype, "text": tag_el.get_text(strip=True)})

                note = ""; note_type = "info"
                next_sib = entry_div.find_next_sibling()
                if next_sib and "tip-box" in next_sib.get("class", []):
                    note = next_sib.get_text(strip=True)
                    for nt in ["warn", "ok", "info"]:
                        if f"tip-{nt}" in next_sib.get("class", []):
                            note_type = nt; break

                entries.append({
                    "id": eid, "purpose": purpose, "code": code,
                    "tags": tags, "note": note, "note_type": note_type,
                })

            subsections.append({"id": sub_id, "name": sub_name, "entries": entries})

        sections.append({
            "id": sid, "name": sname, "color": color,
            "desc": desc, "overview": overview, "subsections": subsections,
        })

    return {"title": title, "subtitle": subtitle, "sections": sections, "filepath": filepath}


# ─────────────────────────────────────────────
#  DIALOGS
# ─────────────────────────────────────────────

def _fld(text):
    l = QLabel(text)
    l.setStyleSheet(f"color:{G['muted']};font-size:11px;min-width:110px;")
    return l


class NewFileDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("New Notes File")
        self.setMinimumSize(500, 400)
        self.setStyleSheet(STYLESHEET)
        lay = QVBoxLayout(self)
        lay.setSpacing(12); lay.setContentsMargins(20, 20, 20, 20)

        hdr = QLabel("Create New Notes File")
        hdr.setStyleSheet(f"font-size:15px;font-weight:600;color:{G['text']};")
        lay.addWidget(hdr)

        sep = QFrame(); sep.setObjectName("hLine"); sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"background:{G['border']};max-height:1px;")
        lay.addWidget(sep)

        form = QFormLayout(); form.setSpacing(10)
        self.title_edit = QLineEdit("RT-NOTES")
        self.subtitle_edit = QLineEdit("Red Team Field Notes")
        form.addRow(_fld("Title"), self.title_edit)
        form.addRow(_fld("Subtitle"), self.subtitle_edit)
        lay.addLayout(form)

        grp = QGroupBox("Modules  (one per line:  Name | Badge text | Color)")
        gl = QVBoxLayout(grp)
        self.sections_text = QPlainTextEdit()
        self.sections_text.setFixedHeight(160)
        self.sections_text.setPlaceholderText(
            "OSINT | Open source intelligence | teal\n"
            "Web App | OWASP Top 10 & beyond | orange\n"
            "Active Directory | AD exploitation | purple\n"
            "Post Exploitation | Persistence & pivoting | red\n"
        )
        gl.addWidget(self.sections_text)
        avail = QLabel(f"Colors: {', '.join(MODULE_COLORS.keys())}")
        avail.setStyleSheet(f"color:{G['dim']};font-size:10px;")
        gl.addWidget(avail)
        lay.addWidget(grp)

        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self.accept); btns.rejected.connect(self.reject)
        btns.button(QDialogButtonBox.StandardButton.Ok).setText("Create")
        btns.button(QDialogButtonBox.StandardButton.Ok).setObjectName("btnPrimary")
        lay.addWidget(btns)

    def get_data(self):
        sections = []
        for i, line in enumerate(self.sections_text.toPlainText().strip().split("\n")):
            parts = [p.strip() for p in line.split("|")]
            if not parts[0]:
                continue
            name  = parts[0]
            desc  = parts[1] if len(parts) > 1 else ""
            color = parts[2] if len(parts) > 2 and parts[2] in MODULE_COLORS else COLOR_CYCLE[i % len(COLOR_CYCLE)]
            sections.append({
                "id": slug(name), "name": name, "desc": desc, "color": color,
                "overview": "", "subsections": [],
            })
        return {
            "title": self.title_edit.text().strip() or "RT-NOTES",
            "subtitle": self.subtitle_edit.text().strip(),
            "sections": sections, "filepath": None,
        }


class AddModuleDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Add Module")
        self.setMinimumSize(420, 280)
        self.setStyleSheet(STYLESHEET)
        lay = QVBoxLayout(self)
        lay.setSpacing(10); lay.setContentsMargins(18, 18, 18, 18)

        hdr = QLabel("New Module")
        hdr.setStyleSheet(f"font-size:14px;font-weight:600;color:{G['text']};")
        lay.addWidget(hdr)

        form = QFormLayout(); form.setSpacing(10)
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("e.g. Web Application Testing")
        self.desc_edit = QLineEdit()
        self.desc_edit.setPlaceholderText("e.g. OWASP Top 10 & beyond")
        self.overview_edit = QTextEdit(); self.overview_edit.setFixedHeight(70)
        self.overview_edit.setPlaceholderText("Brief overview of this module...")
        self.color_combo = QComboBox()
        for c in MODULE_COLORS:
            self.color_combo.addItem(c.capitalize(), c)

        form.addRow(_fld("Name"),     self.name_edit)
        form.addRow(_fld("Badge"),    self.desc_edit)
        form.addRow(_fld("Color"),    self.color_combo)
        form.addRow(_fld("Overview"), self.overview_edit)
        lay.addLayout(form)

        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self.accept); btns.rejected.connect(self.reject)
        btns.button(QDialogButtonBox.StandardButton.Ok).setText("Add")
        btns.button(QDialogButtonBox.StandardButton.Ok).setObjectName("btnGreen")
        lay.addWidget(btns)

    def get_data(self):
        name = self.name_edit.text().strip()
        return {
            "id": slug(name), "name": name, "desc": self.desc_edit.text().strip(),
            "color": self.color_combo.currentData(),
            "overview": self.overview_edit.toPlainText().strip(),
            "subsections": [],
        }


class AddSubsectionDialog(QDialog):
    def __init__(self, module_name: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Add Section — {module_name}")
        self.setMinimumSize(380, 150)
        self.setStyleSheet(STYLESHEET)
        lay = QVBoxLayout(self)
        lay.setSpacing(10); lay.setContentsMargins(18, 18, 18, 18)

        hdr = QLabel("New Section Title")
        hdr.setStyleSheet(f"font-size:13px;font-weight:600;color:{G['text']};")
        lay.addWidget(hdr)

        form = QFormLayout(); form.setSpacing(10)
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("e.g. Scanning & Enumeration")
        form.addRow(_fld("Name"), self.name_edit)
        lay.addLayout(form)

        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self.accept); btns.rejected.connect(self.reject)
        btns.button(QDialogButtonBox.StandardButton.Ok).setText("Add")
        btns.button(QDialogButtonBox.StandardButton.Ok).setObjectName("btnGreen")
        lay.addWidget(btns)

    def get_data(self):
        name = self.name_edit.text().strip()
        return {"id": slug(name), "name": name, "entries": []}


class AddEntryDialog(QDialog):
    def __init__(self, subsection_name: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Add Entry — {subsection_name}")
        self.setMinimumSize(560, 500)
        self.setStyleSheet(STYLESHEET)
        lay = QVBoxLayout(self)
        lay.setSpacing(10); lay.setContentsMargins(18, 18, 18, 18)

        hdr = QLabel(f"New Entry  →  {subsection_name}")
        hdr.setStyleSheet(f"font-size:13px;font-weight:600;color:{G['text']};")
        lay.addWidget(hdr)

        tabs = QTabWidget()

        # Content
        t1 = QWidget(); f1 = QFormLayout(t1); f1.setSpacing(10)
        self.purpose_edit = QLineEdit()
        self.purpose_edit.setPlaceholderText("e.g. Nmap – full port scan with service detection")
        self.code_edit = CodeEditor()
        self.code_edit.setPlaceholderText("# Paste commands here\nnmap -sV -sC -p- target.com")
        self.code_edit.setMinimumHeight(220)
        f1.addRow(_fld("Purpose / Title"), self.purpose_edit)
        f1.addRow(_fld("Commands / Code"),  self.code_edit)
        tabs.addTab(t1, "Content")

        # Tags
        t2 = QWidget(); f2 = QVBoxLayout(t2); f2.setSpacing(8)
        f2.addWidget(QLabel("Optional tags:"))
        self.tag_rows = []
        for label, ttype in [("When", "when"), ("Why", "why"), ("Tool", "tool"), ("Risk", "risk")]:
            row = QHBoxLayout()
            lbl = QLabel(label); lbl.setFixedWidth(50)
            lbl.setStyleSheet(f"color:{G['muted']};font-size:11px;")
            edt = QLineEdit(); edt.setPlaceholderText(f"{label}: …")
            row.addWidget(lbl); row.addWidget(edt)
            self.tag_rows.append((ttype, edt))
            f2.addLayout(row)
        f2.addStretch()
        tabs.addTab(t2, "Tags")

        # Note
        t3 = QWidget(); t3_lay = QVBoxLayout(t3); t3_lay.setSpacing(8); t3_lay.setContentsMargins(10, 10, 10, 10)

        # Type selector row
        type_row = QHBoxLayout()
        type_lbl = QLabel("Box type:")
        type_lbl.setStyleSheet(f"color:{G['muted']};font-size:11px;")
        self.note_type_combo = QComboBox()
        TYPE_LABELS = {"info": "ℹ  Info (blue)", "warn": "⚠  Warning (orange)", "ok": "✓  Success (green)"}
        for nt in TIP_TYPES:
            self.note_type_combo.addItem(TYPE_LABELS[nt], nt)
        type_row.addWidget(type_lbl); type_row.addWidget(self.note_type_combo); type_row.addStretch()
        t3_lay.addLayout(type_row)

        note_lbl = QLabel("Note text (HTML supported, e.g. <strong>Tip:</strong> …)")
        note_lbl.setStyleSheet(f"color:{G['muted']};font-size:10px;")
        t3_lay.addWidget(note_lbl)

        self.note_edit = QPlainTextEdit()
        self.note_edit.setPlaceholderText("<strong>Tip:</strong> Run this before pivoting to avoid detection.\nUse <code>--stealth</code> flag on noisy networks.")
        self.note_edit.setMinimumHeight(120)
        self.note_edit.setFont(QFont("JetBrains Mono", 10))
        t3_lay.addWidget(self.note_edit)

        hint = QLabel("Leave empty to skip the note box entirely.")
        hint.setStyleSheet(f"color:{G['dim']};font-size:10px;font-style:italic;")
        t3_lay.addWidget(hint)
        t3_lay.addStretch()
        tabs.addTab(t3, "Note Box")

        lay.addWidget(tabs)

        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self.accept); btns.rejected.connect(self.reject)
        btns.button(QDialogButtonBox.StandardButton.Ok).setText("Add Entry")
        btns.button(QDialogButtonBox.StandardButton.Ok).setObjectName("btnGreen")
        lay.addWidget(btns)

    def get_data(self):
        tags = []
        for ttype, edt in self.tag_rows:
            v = edt.text().strip()
            if v:
                tags.append({"type": ttype, "text": v})
        return {
            "id": "",
            "purpose":   self.purpose_edit.text().strip() or "Entry",
            "code":      self.code_edit.toPlainText(),
            "tags":      tags,
            "note":      self.note_edit.toPlainText().strip(),
            "note_type": self.note_type_combo.currentData(),
        }


# ─────────────────────────────────────────────
#  MAIN WINDOW
# ─────────────────────────────────────────────

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("RT-Notes")
        self.setMinimumSize(1080, 700)
        self.setStyleSheet(STYLESHEET)
        self.doc = None
        self._build_ui()
        self._show_home()

        # ── Autosave every 30 seconds ──
        self._autosave_timer = QTimer(self)
        self._autosave_timer.setInterval(30_000)
        self._autosave_timer.timeout.connect(self._autosave)
        self._autosave_timer.start()

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Top bar
        topbar = QFrame()
        topbar.setFixedHeight(52)
        topbar.setStyleSheet(f"background:{G['bg2']};border-bottom:1px solid {G['border']};")
        tb = QHBoxLayout(topbar)
        tb.setContentsMargins(20, 0, 20, 0); tb.setSpacing(10)

        brand = QLabel("RT-Notes")
        brand.setStyleSheet(f"font-size:17px;font-weight:700;color:{G['text']};letter-spacing:-.3px;")
        tb.addWidget(brand)

        div = QFrame(); div.setObjectName("vLine")
        div.setStyleSheet(f"background:{G['border']};max-width:1px;min-height:28px;")
        tb.addWidget(div)

        self.status_lbl = QLabel("No file open")
        self.status_lbl.setStyleSheet(f"color:{G['muted']};font-size:11px;")
        tb.addWidget(self.status_lbl)

        tb.addStretch()

        self.btn_new     = QPushButton("New File")
        self.btn_open    = QPushButton("Open File")
        self.btn_save    = QPushButton("Save")
        self.btn_save_as = QPushButton("Save As")
        self.btn_preview = QPushButton("Preview ↗")

        self.btn_new.setObjectName("btnPrimary")
        self.btn_save.setObjectName("btnGreen")

        for btn in [self.btn_new, self.btn_open, self.btn_save, self.btn_save_as, self.btn_preview]:
            tb.addWidget(btn)

        self.btn_save.setEnabled(False)
        self.btn_save_as.setEnabled(False)
        self.btn_preview.setEnabled(False)

        self.btn_new.clicked.connect(self._action_new)
        self.btn_open.clicked.connect(self._action_open)
        self.btn_save.clicked.connect(self._action_save)
        self.btn_save_as.clicked.connect(self._action_save_as)
        self.btn_preview.clicked.connect(self._action_preview)

        root.addWidget(topbar)

        self.stack = QStackedWidget()
        root.addWidget(self.stack)

        self.stack.addWidget(self._build_home_page())   # 0
        self.stack.addWidget(self._build_editor_page()) # 1

    # Home ──────────────────────────────────────────────────────
    def _build_home_page(self):
        page = QWidget(); page.setStyleSheet(f"background:{G['bg']};")
        lay = QVBoxLayout(page)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter); lay.setSpacing(14)

        title = QLabel("RT-Notes")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet(f"font-size:38px;font-weight:700;color:{G['text']};letter-spacing:-1.5px;")

        sub = QLabel("Red Team Notes Editor  ·  CPENT-style output")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub.setStyleSheet(f"color:{G['muted']};font-size:12px;")

        div = QFrame(); div.setFrameShape(QFrame.Shape.HLine)
        div.setStyleSheet(f"background:{G['border']};max-height:1px;margin:8px 80px;")

        cards = QHBoxLayout(); cards.setSpacing(18); cards.setAlignment(Qt.AlignmentFlag.AlignCenter)
        cards.addWidget(self._home_card("New File",
            "Start fresh. Define modules, sections,\nand add commands with tags & notes.",
            G["accent"], self._action_new))
        cards.addWidget(self._home_card("Open File",
            "Load an existing RT-Notes HTML file\nand continue editing.",
            G["teal"], self._action_open))

        hint = QLabel("Outputs clean, searchable HTML in the CPENT notes format")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hint.setStyleSheet(f"color:{G['dim']};font-size:10px;margin-top:6px;")

        for w in [title, sub, div]:
            lay.addWidget(w)
        lay.addLayout(cards)
        lay.addWidget(hint)
        return page

    def _home_card(self, title, desc, color, callback):
        card = QPushButton(); card.setFixedSize(260, 160)
        card.setCursor(Qt.CursorShape.PointingHandCursor)
        card.setStyleSheet(f"""
            QPushButton {{ background-color:{G['bg2']}; border:1px solid {G['border2']}; border-radius:8px; }}
            QPushButton:hover {{ background-color:{G['bg3']}; border-color:{color}; }}
        """)
        inner = QVBoxLayout(card)
        inner.setAlignment(Qt.AlignmentFlag.AlignCenter); inner.setSpacing(8)
        t = QLabel(title); t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        t.setStyleSheet(f"font-size:14px;font-weight:600;color:{color};background:transparent;")
        d = QLabel(desc); d.setAlignment(Qt.AlignmentFlag.AlignCenter); d.setWordWrap(True)
        d.setStyleSheet(f"font-size:11px;color:{G['muted']};background:transparent;")
        inner.addWidget(t); inner.addWidget(d)
        card.clicked.connect(callback)
        return card

    # Editor ────────────────────────────────────────────────────
    def _build_editor_page(self):
        page = QWidget()
        lay = QHBoxLayout(page); lay.setContentsMargins(0,0,0,0); lay.setSpacing(0)

        # Left tree panel
        left = QWidget(); left.setFixedWidth(290)
        left.setStyleSheet(f"background:{G['bg2']};border-right:1px solid {G['border']};")
        ll = QVBoxLayout(left); ll.setContentsMargins(12,12,12,12); ll.setSpacing(8)

        lhdr = QLabel("Document Structure")
        lhdr.setStyleSheet(f"color:{G['muted']};font-size:10px;text-transform:uppercase;letter-spacing:.05em;")
        ll.addWidget(lhdr)

        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True); self.tree.setIndentation(14)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._tree_context_menu)
        self.tree.itemSelectionChanged.connect(self._on_tree_select)
        ll.addWidget(self.tree)

        sep = QFrame(); sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"background:{G['border']};")
        ll.addWidget(sep)

        self.btn_add_mod = QPushButton("＋  Add Module")
        self.btn_add_mod.setObjectName("btnPrimary")
        self.btn_add_mod.clicked.connect(self._add_module)
        ll.addWidget(self.btn_add_mod)

        self.btn_add_sub = QPushButton("＋  Add Section")
        self.btn_add_sub.setObjectName("btnGreen")
        self.btn_add_sub.setEnabled(False)
        self.btn_add_sub.clicked.connect(self._add_subsection)
        ll.addWidget(self.btn_add_sub)

        self.btn_add_entry = QPushButton("＋  Add Entry")
        self.btn_add_entry.setEnabled(False)
        self.btn_add_entry.clicked.connect(self._add_entry)
        ll.addWidget(self.btn_add_entry)

        self.btn_delete = QPushButton("✕  Delete Selected")
        self.btn_delete.setObjectName("btnDanger")
        self.btn_delete.setEnabled(False)
        self.btn_delete.clicked.connect(self._delete_selected)
        ll.addWidget(self.btn_delete)

        lay.addWidget(left)

        # Right detail panel
        self.detail_stack = QStackedWidget()
        self.detail_stack.setStyleSheet(f"background:{G['bg']};")

        empty = QWidget(); el = QVBoxLayout(empty); el.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hint = QLabel("← Select an item or add content")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hint.setStyleSheet(f"color:{G['dim']};font-size:13px;")
        el.addWidget(hint)
        self.detail_stack.addWidget(empty)          # 0

        self.detail_stack.addWidget(self._build_module_panel())     # 1
        self.detail_stack.addWidget(self._build_subsection_panel()) # 2
        self.detail_stack.addWidget(self._build_entry_panel())      # 3

        lay.addWidget(self.detail_stack)
        return page

    def _build_module_panel(self):
        w = QWidget(); w.setStyleSheet(f"background:{G['bg']};")
        lay = QVBoxLayout(w); lay.setContentsMargins(24,20,24,20); lay.setSpacing(12)

        lay.addWidget(self._panel_hdr("Module Properties"))

        form = QFormLayout(); form.setSpacing(10)
        self.mod_name_edit     = QLineEdit()
        self.mod_desc_edit     = QLineEdit()
        self.mod_color_combo   = QComboBox()
        for c in MODULE_COLORS: self.mod_color_combo.addItem(c.capitalize(), c)
        self.mod_overview_edit = QTextEdit(); self.mod_overview_edit.setFixedHeight(90)

        form.addRow(_fld("Name"),     self.mod_name_edit)
        form.addRow(_fld("Badge"),    self.mod_desc_edit)
        form.addRow(_fld("Color"),    self.mod_color_combo)
        form.addRow(_fld("Overview"), self.mod_overview_edit)
        lay.addLayout(form)

        row = QHBoxLayout()
        self.mod_save_btn = QPushButton("Save Changes"); self.mod_save_btn.setObjectName("btnGreen")
        self.mod_save_btn.clicked.connect(self._save_module_edits)
        row.addWidget(self.mod_save_btn); row.addStretch()
        lay.addLayout(row)

        lay.addWidget(self._list_hdr("Sections in this module"))
        self.mod_sub_list = QTreeWidget(); self.mod_sub_list.setHeaderHidden(True)
        self.mod_sub_list.setStyleSheet(f"background:{G['bg2']};border:1px solid {G['border']};")
        lay.addWidget(self.mod_sub_list)
        return w

    def _build_subsection_panel(self):
        w = QWidget(); w.setStyleSheet(f"background:{G['bg']};")
        lay = QVBoxLayout(w); lay.setContentsMargins(24,20,24,20); lay.setSpacing(12)

        lay.addWidget(self._panel_hdr("Section Properties"))

        form = QFormLayout(); form.setSpacing(10)
        self.sub_name_edit = QLineEdit()
        form.addRow(_fld("Name"), self.sub_name_edit)
        lay.addLayout(form)

        row = QHBoxLayout()
        self.sub_save_btn = QPushButton("Save Changes"); self.sub_save_btn.setObjectName("btnGreen")
        self.sub_save_btn.clicked.connect(self._save_subsection_edits)
        row.addWidget(self.sub_save_btn); row.addStretch()
        lay.addLayout(row)

        lay.addWidget(self._list_hdr("Entries"))
        self.sub_entry_list = QTreeWidget(); self.sub_entry_list.setHeaderHidden(True)
        self.sub_entry_list.setStyleSheet(f"background:{G['bg2']};border:1px solid {G['border']};")
        lay.addWidget(self.sub_entry_list)
        return w

    def _fmt_wrap(self, open_tag: str, close_tag: str):
        """Wrap selected text in the code editor with HTML tags, or insert at cursor."""
        cursor = self.ent_code_edit.textCursor()
        if cursor.hasSelection():
            sel = cursor.selectedText()
            cursor.insertText(f"{open_tag}{sel}{close_tag}")
        else:
            cursor.insertText(f"{open_tag}{close_tag}")
            # Move cursor between the tags
            pos = cursor.position() - len(close_tag)
            cursor.setPosition(pos)
            self.ent_code_edit.setTextCursor(cursor)
        self.ent_code_edit.setFocus()

    def _build_fmt_toolbar(self) -> QWidget:
        """Build the formatting toolbar widget for the entry content editor."""
        bar = QWidget()
        bar.setStyleSheet(f"""
            QWidget {{ background: {G['bg3']}; border: 1px solid {G['border2']};
                       border-radius: 5px; padding: 0px; }}
            QPushButton {{
                background: {G['bg']}; color: {G['muted']};
                border: 1px solid {G['border']}; border-radius: 3px;
                padding: 2px 8px; font-size: 11px; min-width: 28px; min-height: 22px;
                font-family: 'JetBrains Mono', monospace;
            }}
            QPushButton:hover {{ color: {G['text']}; border-color: {G['accent']};
                                 background: rgba(124,106,247,0.12); }}
            QPushButton:pressed {{ background: rgba(124,106,247,0.2); }}
        """)
        row = QHBoxLayout(bar)
        row.setContentsMargins(6, 4, 6, 4); row.setSpacing(3)

        lbl = QLabel("Format:")
        lbl.setStyleSheet(f"color:{G['dim']};font-size:10px;font-family:'JetBrains Mono',monospace;"
                          f"background:transparent;border:none;padding-right:4px;")
        row.addWidget(lbl)

        def _sep():
            s = QFrame(); s.setFrameShape(QFrame.Shape.VLine)
            s.setStyleSheet(f"background:{G['border2']};max-width:1px;margin:3px 2px;border:none;")
            return s

        def _btn(label, tip, open_tag, close_tag, extra_style=""):
            b = QPushButton(label); b.setToolTip(tip)
            if extra_style:
                b.setStyleSheet(b.styleSheet() + extra_style)
            b.clicked.connect(lambda: self._fmt_wrap(open_tag, close_tag))
            return b

        # Headings
        h1 = _btn("H1", "Heading 1 — large title", '<span class="h1">', '</span>',
                  f"color:{G['text']};font-weight:700;font-size:12px;")
        h2 = _btn("H2", "Heading 2 — section title", '<span class="h2">', '</span>',
                  "color:#a89cf7;font-weight:600;")
        h3 = _btn("H3", "Heading 3 — sub-title", '<span class="h3">', '</span>',
                  "color:#5eead4;font-weight:600;")
        row.addWidget(h1); row.addWidget(h2); row.addWidget(h3)
        row.addWidget(_sep())

        # Bold / Italic
        b_btn = _btn("B", "Bold", '<span class="b">', '</span>',
                     f"color:{G['text']};font-weight:700;")
        i_btn = _btn("I", "Italic", '<span class="it">', '</span>',
                     f"color:{G['yellow']};font-style:italic;")
        row.addWidget(b_btn); row.addWidget(i_btn)
        row.addWidget(_sep())

        # Size presets
        sm_btn = _btn("sm", "Small text", '<span class="sm">', '</span>',
                      f"color:{G['muted']};font-size:9px;")
        lg_btn = _btn("LG", "Large text", '<span class="lg">', '</span>',
                      f"color:{G['text']};font-size:13px;font-weight:600;")
        row.addWidget(sm_btn); row.addWidget(lg_btn)
        row.addWidget(_sep())

        # Inline code highlight
        code_btn = _btn("` `", "Inline code/highlight", '<span class="kw">', '</span>',
                        "color:#c792ea;font-family:'JetBrains Mono',monospace;")
        row.addWidget(code_btn)

        row.addStretch()

        hint = QLabel("Select text then click a button")
        hint.setStyleSheet(f"color:{G['dim']};font-size:9px;background:transparent;border:none;"
                           f"font-family:'JetBrains Mono',monospace;")
        row.addWidget(hint)
        return bar

    def _build_entry_panel(self):
        w = QWidget(); w.setStyleSheet(f"background:{G['bg']};")
        scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setStyleSheet("border:none;")
        inner = QWidget()
        lay = QVBoxLayout(inner); lay.setContentsMargins(24,20,24,20); lay.setSpacing(12)

        lay.addWidget(self._panel_hdr("Entry Properties"))

        tabs = QTabWidget()

        t1 = QWidget(); f1 = QVBoxLayout(t1); f1.setSpacing(8); f1.setContentsMargins(8,8,8,8)

        # Purpose field
        purpose_row = QHBoxLayout()
        purpose_row.addWidget(_fld("Purpose"))
        self.ent_purpose_edit = QLineEdit()
        purpose_row.addWidget(self.ent_purpose_edit)
        f1.addLayout(purpose_row)

        # Formatting toolbar
        cmd_lbl = QLabel("Commands / Content")
        cmd_lbl.setStyleSheet(f"color:{G['muted']};font-size:11px;margin-top:4px;")
        f1.addWidget(cmd_lbl)
        f1.addWidget(self._build_fmt_toolbar())

        # Code editor
        self.ent_code_edit = CodeEditor(); self.ent_code_edit.setMinimumHeight(220)
        f1.addWidget(self.ent_code_edit)
        tabs.addTab(t1, "Content")

        t2 = QWidget(); f2 = QVBoxLayout(t2); f2.setSpacing(8)
        f2.addWidget(QLabel("Tags (optional):"))
        self.ent_tag_rows = []
        for label, ttype in [("When","when"),("Why","why"),("Tool","tool"),("Risk","risk")]:
            row = QHBoxLayout()
            lbl = QLabel(label); lbl.setFixedWidth(50)
            lbl.setStyleSheet(f"color:{G['muted']};font-size:11px;")
            edt = QLineEdit(); row.addWidget(lbl); row.addWidget(edt)
            self.ent_tag_rows.append((ttype, edt)); f2.addLayout(row)
        f2.addStretch()
        tabs.addTab(t2, "Tags")

        t3 = QWidget(); t3_lay = QVBoxLayout(t3); t3_lay.setSpacing(8); t3_lay.setContentsMargins(10, 10, 10, 10)
        type_row = QHBoxLayout()
        type_lbl2 = QLabel("Box type:")
        type_lbl2.setStyleSheet(f"color:{G['muted']};font-size:11px;")
        self.ent_note_type = QComboBox()
        TYPE_LABELS = {"info": "ℹ  Info (blue)", "warn": "⚠  Warning (orange)", "ok": "✓  Success (green)"}
        for nt in TIP_TYPES: self.ent_note_type.addItem(TYPE_LABELS[nt], nt)
        type_row.addWidget(type_lbl2); type_row.addWidget(self.ent_note_type); type_row.addStretch()
        t3_lay.addLayout(type_row)
        note_lbl2 = QLabel("Note text (HTML supported, e.g. <strong>Tip:</strong> …)")
        note_lbl2.setStyleSheet(f"color:{G['muted']};font-size:10px;")
        t3_lay.addWidget(note_lbl2)
        self.ent_note_edit = QPlainTextEdit(); self.ent_note_edit.setMinimumHeight(100)
        self.ent_note_edit.setFont(QFont("JetBrains Mono", 10))
        t3_lay.addWidget(self.ent_note_edit)
        t3_lay.addStretch()
        tabs.addTab(t3, "Note Box")

        lay.addWidget(tabs)

        row = QHBoxLayout()
        self.ent_save_btn = QPushButton("Save Changes"); self.ent_save_btn.setObjectName("btnGreen")
        self.ent_save_btn.clicked.connect(self._save_entry_edits)
        row.addWidget(self.ent_save_btn); row.addStretch()
        lay.addLayout(row)

        scroll.setWidget(inner)
        outer = QVBoxLayout(w); outer.setContentsMargins(0,0,0,0); outer.addWidget(scroll)
        return w

    def _panel_hdr(self, text):
        l = QLabel(text); l.setStyleSheet(f"font-size:13px;font-weight:600;color:{G['text']};"); return l

    def _list_hdr(self, text):
        l = QLabel(text); l.setStyleSheet(f"color:{G['muted']};font-size:10px;text-transform:uppercase;margin-top:10px;"); return l

    # Show pages ────────────────────────────────────────────────
    def _show_home(self):
        self.stack.setCurrentIndex(0)
        for b in [self.btn_save, self.btn_save_as, self.btn_preview]: b.setEnabled(False)

    def _show_editor(self):
        self.stack.setCurrentIndex(1)
        for b in [self.btn_save, self.btn_save_as, self.btn_preview]: b.setEnabled(True)
        self._rebuild_tree()

    # Actions ───────────────────────────────────────────────────
    def _action_new(self):
        dlg = NewFileDialog(self)
        if dlg.exec() != QDialog.DialogCode.Accepted: return
        data = dlg.get_data()
        if not data["sections"]:
            QMessageBox.warning(self, "No Modules", "Add at least one module."); return
        self.doc = data
        self.status_lbl.setText(f"New file  [{data['title']}]")
        self._show_editor()

    def _action_open(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open RT-Notes File", "", "HTML Files (*.html *.htm)")
        if not path: return
        try:
            self.doc = parse_html_file(path)
            self.status_lbl.setText(f"Editing  [{os.path.basename(path)}]")
            self._show_editor()
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to parse file:\n{e}")

    def _action_save(self):
        if not self.doc: return
        if not self.doc.get("filepath"): self._action_save_as(); return
        self._write_file(self.doc["filepath"])

    def _action_save_as(self):
        if not self.doc: return
        path, _ = QFileDialog.getSaveFileName(self, "Save As", self.doc.get("filepath") or "notes.html", "HTML Files (*.html)")
        if not path: return
        self.doc["filepath"] = path; self._write_file(path)
        self.status_lbl.setText(f"Editing  [{os.path.basename(path)}]")

    def _autosave(self):
        """Silently save every 30 seconds if a file path exists."""
        if not self.doc or not self.doc.get("filepath"):
            return
        try:
            html = build_html_file(self.doc["title"], self.doc["subtitle"], self.doc["sections"])
            with open(self.doc["filepath"], "w", encoding="utf-8") as f:
                f.write(html)
            name = os.path.basename(self.doc["filepath"])
            self.status_lbl.setText(f"Autosaved  [{name}]")
            QTimer.singleShot(2500, lambda: self.status_lbl.setText(f"Editing  [{name}]"))
        except Exception:
            pass  # Silent — don't interrupt the user

    def _write_file(self, path):
        try:
            html = build_html_file(self.doc["title"], self.doc["subtitle"], self.doc["sections"])
            with open(path, "w", encoding="utf-8") as f: f.write(html)
            name = os.path.basename(path)
            self.status_lbl.setText(f"Saved  [{name}]")
            QTimer.singleShot(3000, lambda: self.status_lbl.setText(f"Editing  [{name}]"))
        except Exception as e:
            QMessageBox.critical(self, "Save Error", str(e))

    def _action_preview(self):
        if not self.doc: return
        import tempfile, webbrowser
        html = build_html_file(self.doc["title"], self.doc["subtitle"], self.doc["sections"])
        tmp = tempfile.NamedTemporaryFile(suffix=".html", delete=False, mode="w", encoding="utf-8")
        tmp.write(html); tmp.close()
        webbrowser.open(f"file://{tmp.name}")

    # Tree ──────────────────────────────────────────────────────
    def _rebuild_tree(self):
        self.tree.clear()
        if not self.doc: return
        for sec in self.doc["sections"]:
            color = _cs(sec.get("color","teal"))["color"]
            si = QTreeWidgetItem([f"▣  {sec['name']}"])
            si.setData(0, Qt.ItemDataRole.UserRole, {"type":"section","id":sec["id"]})
            si.setForeground(0, QColor(color))
            for sub in sec.get("subsections",[]):
                subi = QTreeWidgetItem([f"  ▸  {sub['name']}"])
                subi.setData(0, Qt.ItemDataRole.UserRole, {"type":"subsection","sec_id":sec["id"],"sub_id":sub["id"]})
                subi.setForeground(0, QColor(G["text"]))
                for entry in sub.get("entries",[]):
                    label = entry.get("purpose","")[:50]
                    ei = QTreeWidgetItem([f"      ›  {label}"])
                    ei.setData(0, Qt.ItemDataRole.UserRole, {"type":"entry","sec_id":sec["id"],"sub_id":sub["id"],"entry_id":entry["id"]})
                    ei.setForeground(0, QColor(G["muted"]))
                    subi.addChild(ei)
                si.addChild(subi)
            self.tree.addTopLevelItem(si)
        self.tree.expandAll()

    def _on_tree_select(self):
        items = self.tree.selectedItems()
        if not items:
            self.btn_add_sub.setEnabled(False); self.btn_add_entry.setEnabled(False)
            self.btn_delete.setEnabled(False); self.detail_stack.setCurrentIndex(0); return
        data = items[0].data(0, Qt.ItemDataRole.UserRole)
        if not data: return
        t = data["type"]; self.btn_delete.setEnabled(True)
        if t == "section":
            self.btn_add_sub.setEnabled(True); self.btn_add_entry.setEnabled(False)
            self._show_module_detail(data["id"])
        elif t == "subsection":
            self.btn_add_sub.setEnabled(True); self.btn_add_entry.setEnabled(True)
            self._show_subsection_detail(data["sec_id"], data["sub_id"])
        elif t == "entry":
            self.btn_add_sub.setEnabled(False); self.btn_add_entry.setEnabled(True)
            self._show_entry_detail(data["sec_id"], data["sub_id"], data["entry_id"])

    def _tree_context_menu(self, pos):
        item = self.tree.itemAt(pos)
        if not item: return
        data = item.data(0, Qt.ItemDataRole.UserRole)
        if not data: return
        menu = QMenu(); t = data["type"]
        if t == "section":
            menu.addAction("Add Section", self._add_subsection)
            menu.addSeparator(); menu.addAction("Delete Module", self._delete_selected)
        elif t == "subsection":
            menu.addAction("Add Entry", self._add_entry)
            menu.addSeparator(); menu.addAction("Delete Section", self._delete_selected)
        elif t == "entry":
            menu.addAction("Delete Entry", self._delete_selected)
        menu.exec(self.tree.viewport().mapToGlobal(pos))

    # Detail panels ─────────────────────────────────────────────
    def _show_module_detail(self, sec_id):
        sec = self._find_section(sec_id)
        if not sec: return
        self.mod_name_edit.setText(sec["name"])
        self.mod_desc_edit.setText(sec.get("desc",""))
        idx = self.mod_color_combo.findData(sec.get("color","teal"))
        if idx >= 0: self.mod_color_combo.setCurrentIndex(idx)
        self.mod_overview_edit.setPlainText(sec.get("overview",""))
        self.mod_sub_list.clear()
        for sub in sec.get("subsections",[]):
            QTreeWidgetItem(self.mod_sub_list, [f"▸  {sub['name']}  [{len(sub.get('entries',[]))} entries]"])
        self.detail_stack.setCurrentIndex(1)

    def _show_subsection_detail(self, sec_id, sub_id):
        sub = self._find_subsection(sec_id, sub_id)
        if not sub: return
        self.sub_name_edit.setText(sub["name"])
        self.sub_entry_list.clear()
        for e in sub.get("entries",[]):
            QTreeWidgetItem(self.sub_entry_list, [f"›  {e.get('purpose','')[:60]}"])
        self.detail_stack.setCurrentIndex(2)

    def _show_entry_detail(self, sec_id, sub_id, entry_id):
        entry = self._find_entry(sec_id, sub_id, entry_id)
        if not entry: return
        self.ent_purpose_edit.setText(entry.get("purpose",""))
        self.ent_code_edit.setPlainText(entry.get("code",""))
        self.ent_note_edit.setPlainText(entry.get("note",""))
        idx = self.ent_note_type.findData(entry.get("note_type","info"))
        if idx >= 0: self.ent_note_type.setCurrentIndex(idx)
        tags_map = {t["type"]: t["text"] for t in entry.get("tags",[])}
        for ttype, edt in self.ent_tag_rows: edt.setText(tags_map.get(ttype,""))
        self.detail_stack.setCurrentIndex(3)

    # Save edits ────────────────────────────────────────────────
    def _save_module_edits(self):
        items = self.tree.selectedItems()
        if not items: return
        data = items[0].data(0, Qt.ItemDataRole.UserRole)
        if not data or data["type"] != "section": return
        sec = self._find_section(data["id"])
        if not sec: return
        sec["name"]     = self.mod_name_edit.text().strip()
        sec["desc"]     = self.mod_desc_edit.text().strip()
        sec["color"]    = self.mod_color_combo.currentData()
        sec["overview"] = self.mod_overview_edit.toPlainText().strip()
        self._rebuild_tree()

    def _save_subsection_edits(self):
        items = self.tree.selectedItems()
        if not items: return
        data = items[0].data(0, Qt.ItemDataRole.UserRole)
        if not data or data["type"] != "subsection": return
        sub = self._find_subsection(data["sec_id"], data["sub_id"])
        if not sub: return
        sub["name"] = self.sub_name_edit.text().strip()
        self._rebuild_tree()

    def _save_entry_edits(self):
        items = self.tree.selectedItems()
        if not items: return
        data = items[0].data(0, Qt.ItemDataRole.UserRole)
        if not data or data["type"] != "entry": return
        entry = self._find_entry(data["sec_id"], data["sub_id"], data["entry_id"])
        if not entry: return
        entry["purpose"]   = self.ent_purpose_edit.text().strip()
        entry["code"]      = self.ent_code_edit.toPlainText()
        entry["note"]      = self.ent_note_edit.toPlainText().strip()
        entry["note_type"] = self.ent_note_type.currentData()
        tags = []
        for ttype, edt in self.ent_tag_rows:
            v = edt.text().strip()
            if v: tags.append({"type": ttype, "text": v})
        entry["tags"] = tags
        self._rebuild_tree()

    # Add / Delete ──────────────────────────────────────────────
    def _add_module(self):
        dlg = AddModuleDialog(self)
        if dlg.exec() != QDialog.DialogCode.Accepted: return
        sec = dlg.get_data()
        if not sec["name"]: return
        self.doc["sections"].append(sec); self._rebuild_tree()

    def _add_subsection(self):
        items = self.tree.selectedItems()
        if not items: return
        data = items[0].data(0, Qt.ItemDataRole.UserRole)
        if not data: return
        sec_id = data["id"] if data["type"] == "section" else data.get("sec_id")
        sec = self._find_section(sec_id)
        if not sec: return
        dlg = AddSubsectionDialog(sec["name"], self)
        if dlg.exec() != QDialog.DialogCode.Accepted: return
        sub = dlg.get_data()
        if not sub["name"]: return
        existing = {s["id"] for s in sec.get("subsections",[])}
        base = sub["id"]; c = 2
        while sub["id"] in existing: sub["id"] = f"{base}-{c}"; c += 1
        sec.setdefault("subsections",[]).append(sub); self._rebuild_tree()

    def _add_entry(self):
        items = self.tree.selectedItems()
        if not items: return
        data = items[0].data(0, Qt.ItemDataRole.UserRole)
        if not data or data["type"] not in ("subsection","entry"): return
        sub = self._find_subsection(data["sec_id"], data["sub_id"])
        if not sub: return
        dlg = AddEntryDialog(sub["name"], self)
        if dlg.exec() != QDialog.DialogCode.Accepted: return
        entry = dlg.get_data()
        entry["id"] = f"{sub['id']}-{len(sub.get('entries',[]))+1:03d}"
        sub.setdefault("entries",[]).append(entry); self._rebuild_tree()

    def _delete_selected(self):
        items = self.tree.selectedItems()
        if not items: return
        data = items[0].data(0, Qt.ItemDataRole.UserRole)
        if not data: return
        t = data["type"]
        msg = {"section":"Delete this module and all contents?",
               "subsection":"Delete this section and all entries?",
               "entry":"Delete this entry?"}.get(t,"Delete?")
        if QMessageBox.question(self,"Confirm",msg,
                                QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes: return
        if t == "section":
            self.doc["sections"] = [s for s in self.doc["sections"] if s["id"] != data["id"]]
        elif t == "subsection":
            sec = self._find_section(data["sec_id"])
            if sec: sec["subsections"] = [s for s in sec.get("subsections",[]) if s["id"] != data["sub_id"]]
        elif t == "entry":
            sub = self._find_subsection(data["sec_id"], data["sub_id"])
            if sub: sub["entries"] = [e for e in sub.get("entries",[]) if e["id"] != data["entry_id"]]
        self.detail_stack.setCurrentIndex(0); self._rebuild_tree()

    # Finders ───────────────────────────────────────────────────
    def _find_section(self, sid):
        for s in (self.doc or {}).get("sections",[]): 
            if s["id"] == sid: return s
        return None

    def _find_subsection(self, sec_id, sub_id):
        sec = self._find_section(sec_id)
        if not sec: return None
        for s in sec.get("subsections",[]): 
            if s["id"] == sub_id: return s
        return None

    def _find_entry(self, sec_id, sub_id, entry_id):
        sub = self._find_subsection(sec_id, sub_id)
        if not sub: return None
        for e in sub.get("entries",[]): 
            if e["id"] == entry_id: return e
        return None


# ─────────────────────────────────────────────
#  ENTRY POINT
# ─────────────────────────────────────────────

def main():
    app = QApplication(sys.argv)
    app.setApplicationName("RT-Notes")
    app.setStyle("Fusion")

    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window,          QColor(G["bg"]))
    palette.setColor(QPalette.ColorRole.WindowText,      QColor(G["text"]))
    palette.setColor(QPalette.ColorRole.Base,            QColor(G["bg2"]))
    palette.setColor(QPalette.ColorRole.AlternateBase,   QColor(G["bg3"]))
    palette.setColor(QPalette.ColorRole.Text,            QColor(G["text"]))
    palette.setColor(QPalette.ColorRole.Button,          QColor(G["bg3"]))
    palette.setColor(QPalette.ColorRole.ButtonText,      QColor(G["text"]))
    palette.setColor(QPalette.ColorRole.Highlight,       QColor(G["accent"]))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor(G["bg"]))
    app.setPalette(palette)
    app.setStyleSheet(STYLESHEET)

    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
