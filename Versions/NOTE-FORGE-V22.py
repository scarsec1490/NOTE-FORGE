#!/usr/bin/env python3
"""
NOTE-FORGE  V22  —  single-file notes editor (Advanced-Level HTML output)
(V22 = V21 + an optional LIGHT THEME. A sun / moon switch in the top bar flips the desktop UI between the
 original dark theme (switch OFF, the default) and a new light theme (switch ON); Ctrl+Shift+T does the same.
 The choice is remembered. Dark is exactly V21. Parser, data model, autosave, backups, shortcuts and the saved
 HTML output are untouched (byte-for-byte the same as V21).
(V21 = V20 + a visual-only polish pass on the desktop UI: richer button / row / menu / scrollbar states,
 gradient plates, a second ambient glow on the backdrop, hover glow on home cards, an outline on the selected
 sidebar row and a lit edge under the top bar. Palette, layout metrics, data model, parser, autosave, backups,
 shortcuts and the saved HTML output are untouched (byte-for-byte the same as V20).
 V20 = V19 + the NOTE-FORGE logo (embedded) in the UI; nothing else changed.
 V19 = V18 with a more detailed desktop UI only: document plate, framed action tray, edge rulers, id chips,
 editor statistics strip, framed list panels with empty-state hints, feature strip on the home screen.
 Saved HTML output is byte-for-byte the same as V18.)
================================================================
Everything lives in this one file: GUI, HTML/CSS/JS template, parser.

Install:   pip install PyQt6
Optional:  pip install beautifulsoup4     (only needed to open OLD-format files)
Run:       python3 NOTE-FORGE-V22.py [notes.html]

How it keeps your notes safe
  * The generated HTML embeds the full data as JSON  -> lossless re-open.
  * Old files (made by the previous tool) are imported with formatting intact.
  * Saves are atomic (temp file + fsync + replace). Before overwriting, the
    on-disk file is copied into  .NOTE-FORGE-backups/  (timestamped, last 10 kept,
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

Click-to-copy snippets  (new in V15)
  * Select part of a command and press the  Copy  button in the Format bar
    (or Ctrl+Shift+C). In the saved .html that part is tinted; hovering it shows
    a small COPY button that copies just that snippet (with $VARS substituted).
    Press the button again on the same text to remove it.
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

from PyQt6.QtCore import (QEasingCurve, QEvent, QMimeData, QPointF, QRect, QRectF, QSettings, QSize, Qt, QTimer,
                          QVariantAnimation, pyqtSignal)
from PyQt6.QtGui import (QBrush, QColor, QFont, QFontMetrics, QImage, QKeySequence, QLinearGradient, QPainter, QPainterPath, QPalette,
                         QPen, QRadialGradient, QShortcut, QTextBlockFormat, QTextCharFormat,
                         QTextCursor, QTextFormat, QTextListFormat, QIntValidator)
from PyQt6.QtWidgets import (
    QAbstractButton, QAbstractItemView, QApplication, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QFrame,
    QGroupBox, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QMainWindow,
    QMenu, QMessageBox, QPlainTextEdit, QPushButton, QStackedLayout, QStackedWidget,
    QStyle, QStyledItemDelegate, QStyleOptionViewItem, QTextEdit,
    QTabWidget, QTableWidget, QTableWidgetItem, QTreeWidget, QTreeWidgetItem, QTreeWidgetItemIterator,
    QVBoxLayout, QWidget, QFileDialog,
)

# ═════════════════════════════════════════════════════════════════════
#  LOGO (V20) — NOTE-FORGE.ico embedded so the script stays a single file
# ═════════════════════════════════════════════════════════════════════
import base64 as _b64
_LOGO_ICO_B64 = (
    "AAABAAcAEBAAAAAAIAAwAwAAdgAAABgYAAAAACAAtQUAAKYDAAAgIAAAAAAgAKEIAABbCQAAMDAAAAAAIADpDwAA/BEAAEBAAAAA"
    "ACAAfhgAAOUhAACAgAAAAAAgANlIAABjOgAAAAAAAAAAIADO4wAAPIMAAIlQTkcNChoKAAAADUlIRFIAAAAQAAAAEAgGAAAAH/P/"
    "YQAAAvdJREFUeJyVU1tsTFEUXefcuZc+tKgq1da0pqUT1DMZRVQlTEpJJC1CREI80wTxK8cV8YUP4tMrERKPIKIeIcKHiGcpndSk"
    "UTqpmulrZjpm5j7O9tGHtn/2zzn7ZK2VvdfZG/iPEIL46Dc27KS87GqXM2/Cck1jxDlngA1TJomI8dSJ2U8ePToXqKm5ody8WWuP"
    "FlDcbqGMG+N/GI0FKw0yoSoOAATDisM2Tewrv9TqnjF7dfUJ5heCuK4zCQAcEByAnfLzV5Gm0sJoImgQjTcU1WmATTUcvMAIxzoT"
    "GredDS9DT+u8d93HdJDo58ExWImhKIZm2QZJOU7aNtmmwQyzD+FwAJqVj+P3qgwVGQUOZfzF86j1SCQB6BgyxaFgjKo5VIBg2wkY"
    "ZhSxaBtcshzT5Qr0cZtHeEgmZV+6fSOpAIwGWgAA0Mfu58GWZn+kpzuMUPArYm1dKItvQXX6TgRdGuzFVWBxyRkpFq9lQyZyQJce"
    "j5h4+dn1KdPnlbYVFRfywswKWZFxBOsXb8JSbxom1W3EtPxKTE0vQ1rB5JSKi43luSevZA38ArElzgsF+VN6XmUtiOWmZqYkezti"
    "6veWzygpLcGWHVtx5049vvi+ofd3h9WlaVqk0BWg/FxP98nD7UxAcB263I57c/2ov92I567JxWly9946+H3v0NTgR+n8ORTsCCoN"
    "viYEon+eoSd0AEZXMwDOAEBAcJ3pktZQxqKnh/ZaJT591sy56sa1G1iz/w29/uRjze1fI60/fu2SkdbbRAQQMbB+IwEANahRBu+V"
    "83Z8WOets/ZnPEjcOvMpsWzlegt57ldQ1UH0EJYBAIEYAJzaen9RY/vHs28Djz0mT6CoYzNyUkrwPus0wuYfjF226n2n07knfHTf"
    "h342IzYo4kW91pt37WrP2J9FXcFQmMXTUJbjRSIRR1PvC5Y6wZJ2KmV2Zud8N5cc3IZzVclhqzBiLwAwsH8zBjYSNwo7LIiICSH4"
    "wIBxIQQfykV/DqIR5L9/lEzZ7gNOtQAAAABJRU5ErkJggolQTkcNChoKAAAADUlIRFIAAAAYAAAAGAgGAAAA4Hc9+AAABXxJREFU"
    "eJytVGtsVEUYPd/cxz7otqX03VKKYMC11aIVIcWugg2tQcXHRWyUqAF8Bo0QTES9e41GoyYkJoaoMVHjI7YkakRAY8SqWMND1FCQ"
    "SlposbRlH2XZ7u69e2fGH9QGyiOaeJLJZPLNnDPznW8+wnlgGIYy3D5MHQBCE2IdZ+17VLa3L+Pn4/jfYJqSXSyunr2UZJqgHdvX"
    "LSVxYhGDIkgRjLHTHAIcUrjIyqyQUrBgacOnlkXfmKEdqtVxg3s+ATrjLgywBKb1eksTy0/m+D269BIIHMQIjAgSAi7PgrtZpNKn"
    "8PCC99xgcL6x/AX6bPXVe7S39tZnJwqMP880T89LKt55qmVpE/PkSzuVGXGYlueQkutIluNIynGIchyQ33Gyo3ZpQYCl/sTmV+46"
    "ary1tz5rGG3KBQUsy5IEhu4Dv17x7bbtyvDxYQVgqketVHWlUtWUClVlJaqulqsetUTNZGwt7hwU0uU41pX45Pm7O5dv3ryMT/Rk"
    "PEWmaTLLskTz3LXPFc5SzD27fhCR2ElWVDgHUgpw1wYRw2hyAJnkKXBywN04AnqBSKVtFvAVUZV215ydJ9b+Np7uM022LAsEhiPd"
    "h2r+6B+iZGYEpKkQnEMIDikk0pkIook+VOtLQKqKw867sDMOg+q6Tiaj52K4CsBvBg5Q+7kemJAQqLi0+uC80AKZPzkXrssBSZBC"
    "QgqB9Ggcc/Vm1PtaITJpKFoAntwy6DSJfJ486fd6L2yyZQFtbVIZ6Ombv3tnJxuJJ6SUNvoGvkLkr32IHTuMRq0Vt5dvwGBqHzL+"
    "IbhL7oOrSkjhQjIi1aeoRlubMhwKjqeeJioCKNdQ1c+0LAQ4cmgqLlEWYRqbh8neqWieXYyOzB/YdM8k0K+/IPDhe0iyI9zH8rWa"
    "zAMLf8KGHWeSqYAkgOTi0MbqO9ddVTzY66/9vO01ckYHpbR1eAevwSwK4dqaWnh8cQTrBKJ5l6K4PAJfYhrKZqxGf+ptovx8KJcH"
    "rm+49Rtv3589ff3Pre6ClEQG2pR2LOON0zc1lVbYX89Y6GLm9FmuBGNp28bezp+xf/9OePw+PPzoWlRUlyE6FMdPP+5B70A/ooPH"
    "kbId2CpzTxVX6smqanA70RB/PdyJcJgIAExIZoFECz5ujaLjw66crQjk5jp5OQVKcdkUam65BVs+/wCp0TSef/EVfLFlM6LREcQi"
    "MSRTSRmNREQkmdbskkpk7cRt6N77GQxDQXs7ZwBggUQIprqN3f3R7Z5VDy12Holp8Xz9UPduNhKLwHYcPLnuWVxVewVWrWjFoa5D"
    "qJ/bgCklFdI/abJy0oWW1Cd9lx0eWnQm+TnuGjj91bdBlrVqH1kldF16Tn0jf/yJl92bmlfwWPIUDz/2Kp9dsYg/tCacralr4Ere"
    "1COYctlSEP1T7xftruMiYMB0PPbI/Lo75Jr1Lzi1eIq/8cBu3tPzF39w+Uu8oXFpNlBVw9VrmhoJAEIhFTAu3Iv+QRBdEgipEEAp"
    "lP3EIZ2sw8g3BGVrFT59+iACQQ8ixwcpZaeEvGmJVwJAR4eEGZQXvT3G/oWu6jAXfLl+cXBNrLC42r6xycgUeufYTf6N9kqt026Z"
    "t96uu3ZhJsdfZBfdvDJVsLHtGdK0szjOWZgwWViG5YrqTXV5l6XfH9L7ao6N9ODo4W6MxGO4vLgFs/XFEBLYH/saffJ7FEyZjLLS"
    "csRy83CstOT3hFpwP97csA/hMMGa0OwO4AARkajV7515YqC3J5I9ussDn6orfsqnK2ViOI3Dyi7pIkuJ7AgUpxKR0ST6e7uI86gr"
    "ikoLUTV7Boh+gWFc3GgA40Xxr/CfNkPSWDUoYy8cGyE1NDaAkHp2DMrpM/I/Kf0v+Bu622uh21BelgAAAABJRU5ErkJggolQTkcN"
    "ChoKAAAADUlIRFIAAAAgAAAAIAgGAAAAc3p69AAACGhJREFUeJzll3tw1cUVxz+7v9+9Nzf3QkKehBAeIwKCgoIVsUoCU1qwVKrl"
    "xuporU/qqxVlEEadC1OqdBg7QzttZaoVRu1MkzogxpEyFJPWJ4Ig8kgQCCGEmxASkvu+v/vb3f4RtQJJrJ3+0ZmemTPzmz27e757"
    "9pzvbw/8D4uAkAXIr6OhUI31X0VhWza2ZfWpfb7aFyhAmLD8GqfsT4wI34FvR+Mjq4yKzJTaZ4RECGGEsITpW2YALbRRxtUOGqWV"
    "m7Wmjb5+y3ObH1obCtVYtbUhDcJ8LQCVVNoNNLhjCx5elBYf1OYYG4ZaSCmQ0kIIEKJvmUGhlIvSLsp1ORtt49E5rzJ58jWrb14t"
    "ngpXvmWvaqhSg4GwBzKMneabmuwpUYl42ulOnrGlAZ11ENLqQy0AY1BKobUCI0GA7U0aEeHJ39xz0vvwCyMfD2GsWsyAkTgHQCVh"
    "u4FV7tTgknvLc4NPDr9yrrP1jU2+TCpKwbBJ5OVNQKnMZ7M1Wrto5WCMJpFo42xPB0XFPmOBk9pdvuyXNx+2H68Rj6G/yIkLQJyT"
    "LA0cNIAQOnty05ZXTq1d85RsaWo1wrLIpJMk4j0k4r0k4r3EP/tOJmM4mSyOkyHrZmk6vkv4A8qOpxNO2z7n0Z/fvGedx35Gh8Om"
    "33w7b9AIWClGcjC/6o4pL3p9ye/t27VXHW05JIcERxEMjv7sxAqtsxijyWR6OdvVTK63iKTbiZtNUJxbhlKCVCaVHRoo8hX7r35i"
    "V9uvnw4RsmqpVQNGoJKVFqzSRbkV93V90n5De2unc7q93TJaoTVoZaFciXIF2hWgfdgigMRPmX8eAWs0QkpOJVpoTx8lLjpES3SX"
    "jnS3VAosaqkdPAcaWKUAGdP7XznyybFvux/HK4cECxS2lBiNJQ1aKEAjpOBM5z6iiS6KfZdQzhyisoVeGgn4CjG4CCGFzxOUuXZu"
    "yqT6L4RzIhAmLADjZfyY229/sGzJiifMyLFlQmezGK3JOg5u1kE5WbKZNEb5mZV/C7cU/QKpLFzTDXhxC0rQWmEAg0FKa0B2PCcC"
    "9X2AXI8Ql+/YXDcxZnU6yUTclj4P0XgLXWcPYakcAqaMpOpiQcFSFlbczqb2rXSZI7jxVvTcRehYO55TRzC5XjAgrYGJ8RxLVRgd"
    "CoW93VM/fL5D97yYTCe9ttenwCCFTY5VxFBrNKO9s/hG8C5KvbM4QSOFdhDX6iH10HL03IV4m48gfAH6yl8iLVuGw8oeN+9hm7A5"
    "x+cAVAy5LFyqrN1rjXAdjWtLFaDcmkWpNY1p/vm40sXn09wwvYLxQ3KYV3yMQ/OGwIaXGbHtFOnkfqLqY4XQnnH2jVsa0xsWDnYF"
    "AjCh+esv+9bdFxXl5FQM+0vtX2efPCaMzCSlUBI7W4jnxHTGeiYwboKHQABK8jRDxnfQna+YKFySsWZYOIOx2RzSH7xO57CMUH6/"
    "CZSNGjdrzsa79PCy7LG2tlOnlt75N4wRCGFsgBA1spZq1XHIuf7t9S1rxs0+wOLqGeQOnaNTqbTs7Y3SHung7frt7D22gfpTURbf"
    "vwxvRTne0gIEHuYdPs743a1ETkc4a04jLktT4o6UaSFNUh+d1HXQfiHtenFPfHo3ANW1ElBfXEEYI1chdCV/eraXhkePD9ueKi+o"
    "8BaUFovC0mJsr0UiFuW666qorVnP8eMtLF/xDJWzZxGJnOCd9z6ksamJrjNniEWjJBMxskrhGqFS3hydnDDZ55w8/AQf1T9NKGRR"
    "20dIX84BUROqkT98tVots//x0l7P1tvqxUalXUd5Ra6VcRJixsyrqZzzXUaUFVH32kts2/Yma599jnfefYuuzg4mTppCe3sH8XgC"
    "bYxuajxgTsdSHlNQikpFnzORw/dTU2NRXf0FG365DE11bUiHMRJn5Z1V2ZtihfbIuz60X/dFvB8b7TgGwOORRGNRli1fzZjyMaxY"
    "soTS4SWEfnQPw8srON39LtJjm9bWZrvTkajCUX/Xlm8NkV1vEg5Lqqv1QIl/QWWs4/ikxaLud5d7f5KwyVfXXDvfXf3Mi2rGjPnq"
    "D8//WWUyRq1d8XslKVa33rZUVd+yWE2/8jo3UDDSkD9mD8On/OBL+/ZLBv29BwwgajCyGnEQwwPfF1s2n6Z1a1YljbAM0WY/v31i"
    "B9OmT+Gn4fto3tvD0cgxikblmUQGmRxSEMmrmj27d+O6nj7HIcF5P6FBUQGmGqHChGVo5LP+zdkbtuVQ+LzPFFhpN+nmB0q4qvsB"
    "tt7qsPOD/Vy+YCJFpcXUb69Tjc1NwjPhkl/1blzXw4IFuYAeyPlgADAYURWukrUnH0uZp4wcJvTQrEoaqXyi3dnDpzmbmOmbwo4H"
    "YxztbMH221i2TwRsr7Hy8ivLjMkVdXVJ1q/3YPp/C8AgTPi5/CynblZP0dFfvO/WXdsS26luuvFOsef93Zw4EmXmkB8zle+wM/eP"
    "VMyH995poK250chRE630wkUHuPiiR3hg0fbB9r8AgMEIIaQxb+ih7x+O3PvarjdXH08fyumItqYP7Nkp09k4JcFLKE18k7G+a/GJ"
    "PNp69hMZvpUu04RyXC6dfIVK5xf6z1aMTkXnzl4en3fVhm4hop+z3+AAjBFVYqUVGO5+JMq7Lvs0uZdsJkM27ZBKpUjGUowoHE95"
    "8FJG+Mbh6BStqUOcON1ETLWRVzAMfzAH7WZIZR0SF11MsmDUfn22+ArqV6qvAiAAM4lQsIvu5R0cxc9QJELY+E0OAYJWiRHKi42X"
    "IAUGIEEPjkgLx04Sz3YS54xwRVoYOwnZmKH8YkPhpDXseznBv5qKfyMHPrf295g5f+Wg7cdXu7hA+hqUgWwAVeeN1tP//AaorISG"
    "Bvc/wPd/IP8E8aj+pG9QwC8AAAAASUVORK5CYIKJUE5HDQoaCgAAAA1JSERSAAAAMAAAADAIBgAAAFcC+YcAAA+wSURBVHic7Zl5"
    "kF1Vncc/55x773uvu9/L687S2TsJiYFmWMZARJCEIBhBASnoFhCJCw4qDljqCErGl5eCGtHBpURQ0SkRZaBbUUoNW7AJW4QQliRA"
    "CJ2NpPfudL/ufuu95/zmj04AlSxEramy/Fa9unVf/e45v+/5Led3fgf+if9fqLcnLiqTebvf7MOKP3nLZlcIKDm8sQ4DGTL6bz5m"
    "Rv7qMQ9xNUWBkjsykqrEt8zW8YIirOD7gB9gbagSCX/vavpASBSFCsA5X6BCCISEGFMWbWNq1ZqH2ltbs6NNTS2mtbXZ/t0IZDIZ"
    "nc1m3Zkn3np+gU3fy5e2TtWhUVonQFmUEpRSoBQKUEohIggOEEQcViKcOEQcgiOM8iye/5GXPvihz53zwU+qbZlMm5fNLon+DgRE"
    "geJ90zfVdvrffLW7+GhdTb4uClJpXdJ5MVorrbTsdWWllBobUomMEXA4O6a0tRZrI8QpNTC8w33ihFu90xc172yv+uX7vvrVi7cc"
    "LomD+OAKBcjLuzfW9gy314aDoa1KTNd5fxBlnBJPwEfha6V8g/I1OtCYwFPa85T2fKU8Tymz790o7SmMF2gTL1Zct9dQ37n04Ztv"
    "fvjobHZJlMm0eYe+uGPwDiagFCw+1x2zrX8a5VEfXInhXIQVhXKWSOxeuTE3Anl9ZkFwziLOjT1FUBiiKKKqSntVtYS9G2qnVxdP"
    "fOi27699/6eufPeGTEa8bFZFwCFlqP1aoIkmA1l32rTs8q6BR+752g0ro3MvXqamH9GA0UK5UkAEYvE64vHxBEEtQZAmFtTi+2l8"
    "P4XvpQj8NL4/jlisDs+rwbkIsUIQCKk0xqQLYe/65JTSY/NX//iWF/81m1VRJiMHXdh9OIBgE9BKcVSdGm7oU1dffIUbLA6YSqkM"
    "8TKxeALfH8/8OVfixO4NUkEpQSQa+7kIcSHWlVAijBY62P7ar7E2wihDVTXEqzF7Ejbc/Ehx4uRy+OAPbnz5rE9fo55paRLT3KoO"
    "mp32S6CVVgC1Z+T5W3fa9bOjcmm2V1aSqpqqSGgQQz6/mxc2fhNBENln8bHMw97/RBxjjgVRVETE4nkxHnr2LhY1nkcySJOqwQwl"
    "vXDL0/0TMPUPrrpJzj77i+qPmYzobFa5AxE4SKBkNCrrmpfe/JHO/Jqfl0f7rQsDtXtgO85qlFL4fmLM699EwDnZ+y6IQKk0BNbg"
    "myRlm0NrxUi+hwnxSdTVTKFUjnACFVuxvvL8hskn5o5MX3XKbU83vrRCrVBZsvslsV8LNNFiWmm2p027PjOUfznz1ZUrw2eeftqs"
    "/+Na+oY7yBWHSI+bx5Hv+CyCQ5zFSQVx4Zjb2DLOlVEKtm7/HcODnUxLvYtc+VUGC69QnahjoNxHb8/ONyJRKYOTUuerr44rpxsv"
    "U+roaxaTMcDbJ7APhZHKu0Zf6FT//uHL3XBp0FTKJVxQIhavYXS0g+dfuPF1FxKxIHvdSQStfUQclfIono5DpYaZ1RcwMHo9Whvi"
    "QQqCJG9OOE5CrW1CnAqDg+l2QAKtvCiA6i8+//2OyvqZYbF4pAmNpOJTlMRBnAOliSUSIArnLKDGfF4UUVRiZKQTjSFQtVgXkGY2"
    "STmewCSJXBFtzOs7tlIACiUOozwVBIek/4EskHWQ0duj7O/PP/umybnw2R8Xcv22XLTs7i1QDsvUVM9k3uxPIM5ibQUnFZwtIRJR"
    "Kg2ws3A/NjQgaRaml1Kv3str0SZ8XUUYFVB+FWCRsAhKs7cYQWMw5tDqvAPEQJNpJWtPmrL8xj17XvryFzJfDh9//HHz3Lq1dPfv"
    "oiSKQrGT5zZ8A0RwYlFOo9A4iVBW40Kf+VWncMHUSymVGnikbx1uXDcRIdoJ4YSpUBnB9I6CNmMTC6AURuu/zU5cyXFscbCbz3x4"
    "mYxWRrBRCLEQP5ZAnCWyw2P+byGQFD41lGQP2Bhnjb+Cy2Z+iu6wj9t2tZCsTrNHtqAiiyRSRIs/hHnoZ2M680YkKKXR+yywGFhz"
    "GARaaRRADYUvfafHvjJXBeXZCpFEIq1CfxhnLYIABoMHGGqYyjg1gx63iZOTl3BK9TJeHm1nc2kzibjB+UMMD76KnnYEUfPlSMJh"
    "BgZQfhxx0Vg5shf6YGXa63L7RdZBk95avueBurqzP53w6g1KiSiNc2O7rrMCTuO7FIFLU6tnMcOcyFRzPMdWXcTDex6CmhGW1C9k"
    "TtXRlEZ60EvPpZD9FtGCd2JW/xqfJFonEFGMJS8BpdFOjel2gNXfrwWamlpMY+NE9dRTG0wy2WRefGyHX7ZxxDjECBqNoDHK4Lka"
    "knY2Co8JagHvqFqMK6bpZ4jqZIxcKcHlZ84g/kSFTTNOoe+KE4i2dWMe+A3VG/uo8Y+maDsoUQblUGgwHtoE3uK2No+f7vAWf6wN"
    "HoE1b1FuvyWBN52QIoA4N+SNyZO3PeJ5DueK4AI80qSYRoO/jLhKyVHB8WpKUMuU+AyUr2msn8tkPyCYBecmjuBHiSMYLm2BdDUc"
    "cywjei4ND09mpGsVOXsHQhFLAfHiRPlKZc2SJREQcfuhWUABcmz9pdUnnnXm4uPOqE/mC6lJfcN76ra/Nriga9cSMeUjdQKFdoA1"
    "mKiacGA8tn0n0ydNV8mJz2Hq4oxLCIkY6HrFUCqiDYeqEublNX0jIeWYj25MUakNOKojotuvJ1V3AqpKCKtj2lWnJZzmvf+UeT+/"
    "RRtdsdVVhV2FUrTrV7+6idWtOd4U829OVUoQ5s29NDmT92x6xzvjM+Yvsrxn4WLqp0/Aot3ISIH+vn6GBnMMD4/ge4ZH29bw2q6X"
    "eOGlp+js7OMDHzif0884BxFHTSrJ5PqJVMXi9A8OMdjZxVDHIIO5YYZzg4wWRhlllLJziI1Rdo4QTegZwrinXfV4chNnYo47jsLa"
    "VX/ofuK+9/PMMxb1RoH3Z7k2o2GlS/GZuY2c1tbF3VPKEzdXjp5znNdwxDQzfdYM0hPGg+dTLBUJYnEefuA+UtXjOHHh8fzglq+z"
    "dfsWliw5nwubLiOdTjJl6kTq6sZRqkRs3d7B5vZtdHV00tffQ25okFI+TyE/SrE4SrkSEglEShHGqqRQN7USLlgYdy8++iyrf7UI"
    "pQqIvDnj/mU12kSLaVXNdmnqe+9sKC9sWxd8r2a7Wud06OlIylRVVZGuq2X8xAk0zJnNju2vMH78BI49/t2kUx6td/+Yp9c9yYIF"
    "p/LJT13NnLmzMRra219h27Yd7O7oYmgox+jIKPlCnnKpSLlSphKGeEEMqw0VbagEsbA876gg7N7ayyO/O6mi9Q5xTvNnhd1b7naL"
    "afPWsCS6iFtOn2cW3n9v4ka1I/aMq1JJL7QVwqhCFFlAiMI8513wYebMOQoUzJ/XQMtdt3H/A79lzqyjuPqL13HM8cfx0Ys+SCzm"
    "M2fOXMqVCuLAicM5sNahtGbzK5spFIqOIC42NdHHVsrSveW9KP0E4gzwFwect8xCa1gSZWjzsiz5w5X2Z5d9tJD939WVO1nrtYZW"
    "54npuDEBiBLCcKwC9WM+Wjn6B4b47OeuZdL4Sfzszp+w8rov8YUvL8f3All02gfUJR/9OFu2tLO7o5u+3h5yuUGiyLG7Y6eLnBY9"
    "YZYfjZsILmqT4f7rUGrt/pTfLwGA7Bsk7rpC3Tx8VnjJdUfZ95y8Rt/FZv1ghInwdKCdGzt/a22wUUQs5jOUG+GL1y5n2qQZ/Nd3"
    "rue7N3yDQphXIyNFtmzZyoYNm+jp7SGXy1Eqleju7rQ7drX7ZsJMXLxqrYz038iu5+/dq4ren/IHJLCPRBMt5oe2eRWw6kvce96Z"
    "0b9dPUOfuOQZuYtB72WLoJxzxIKA9p3ttK3+Ldd8ZTnDwyMsv345k9PTuHbFShwaW1F0dHTy8P134pxQDiOGhoZdJajxdXryC9aG"
    "X+fVx+5m7Cin9tYWBzxSHrTgaKXZNtFiBFH/bc+79xty8uk1dvyZ88OLt9RFx2krRae1QZwllqjiySc38sNv/YREwmd0dJSrrruc"
    "lVddj8ckCvkyxVKFs89Zxhlnf4RYda0rBDWeS45b7ro2nkDnhrvGEkyTQSk5mPKHRGAfCYWSJlpMC2Lu5KLVr8lTl0yzp1lNXEVR"
    "JNY6Ihsxx5zKxjbDTde0EguEnoFBFl1wEp9Ysox8rsJQbg/PrH+aVb+/x27v6PDM/KOfda9tuAGlIljsjXWsWw+5V/q2usOtNNtm"
    "lG2iJdjK7etrmHBrmqNMRMGJA+ciEnYiTTVfo7L6dL6+7Cn8mKNjoIe5753BnFkz6R8YYP26Nnp3taug4QjH3CP+kwsvNCxa5MGa"
    "v3Vr8a3R2Dj2nBEbf3tSVeFEVBhZxEEXa+ky67hq4SnMfeAkvvOxdQQJoa88jE5qXOhIVCeJBQmtEjHsvPnbaW21XHnlYelyGB9l"
    "dPal5sqmRgmEPV8ZUrslKlsRcUShJdKDPJm7g5923cfSC8dRtaqR27/5ODVJDxsJ1jnECcrzrN/bp8xQ7ofVW7vraW6uHI4+h/xB"
    "W6bNExGlTdb9cmnP0v8ZvfuJl1OPXqAniHvqyUdNb+9u/CBOJBWs38fju37Jfzz4WxqOnsmeP0zjwXsfpTpZjTgBcYhWJhgdcVWP"
    "rz3Vtvx+ffqxTcuU7zlENG1th9xafNvXRR+vv+MXYazrkleC5xiJ94S9HdvM4FAXUyZP4+RTz+KBe+6jxk4nrWaj3WQmq0Ya0//C"
    "6sHbqHtXH5NmzWD1/XcTRSGCwgtqbHlWo++WLMKJ/EK+fe2lb0efgxFQmUxGnXPOCiO/23NhNDl31drOF05qH34xsmEo/T39ZqC/"
    "ny1bXqC7ayfj66aTlAamcjKzY6czLd5AvpKnq7iDouti4/CvmXC8sG37RozWLDrtLKpTNWC0G7FKeqfM9HvevWBNf0P9LcPHFH7D"
    "itaIbHasxXc4BPZ155om3vztecdWf/6Pw6vorXSWnRVdKo1QqZQIw5BisUAhPyypmsmqYeqRTEjMpNavV7XxNCJId6GLnvxWunt6"
    "6drzMgQhtbX11CSrxs7Vooico+TEVVLJWPmMcymN6O/Kj679PC0thub9X0EdiIACZD7nJn1d17nDbawJGcLHx+mQsXsAhcJglI+v"
    "EnjE0TaOJwliJEkwCSGkxCAVRglNnkiXsLpCRIVyOIIoi9MW0RZRDheWITEOjlwwKkO7p9H+9DB/2rT4Exw0WIYoOqN2XVybSGnP"
    "TnLK+mKNJ8bGMFThUSM+NWKkmjhJqQ6qqTYxaryEVMfARUoNl8vkKFMol8m7PCU3pMrsAb9MSQZU2curciyvyianCABjle1sF+z+"
    "a6B/GBxiFmoyB5Wg6ZAn3Xv3cCiS//gW+Cf+ib8S/weRY922N2gy3gAAAABJRU5ErkJggolQTkcNChoKAAAADUlIRFIAAABAAAAA"
    "QAgGAAAAqmlx3gAAGEVJREFUeJztm3mcXVWV779rn3PufGtMZagkkIEEEoYAIjQNhIBD2zSKopV2QBBt9Elj+16/tp9zpcAn8vzQ"
    "7wOIA2iDoiiJDQiIEGhlDMSgQAIBQhJIyFDzeKcz7L3eH/cmjYp0VYDP+6NZn88dqs65++7122ut/VtrrwtvypvypvxXFnktnz31"
    "1G5vxYoVwH2vz2xeQTZvPlzXrFlp37AvODDR1wLclKW7W80bNbY/9Y+ogOgVn9H00wO3dDU3VY9MBS4QFVVVkUDVNwZVFfGMeMao"
    "iKjqPmtTHCDqRAV1zqGqarGiKAk1FBQTOY08b6wv+m1Pj/xs9Wr1Vq4UB+j/RwBUFPj4yb/vuHXd124v6fMnjE68SK00SkArIh6I"
    "BWloKyD79Jb6O1VFUQQF6u+dJji19f+oQ7V+rRoNc+Yxn+bmy0uLz14pF+tq9eR1BmFKAJzKKk/oSY576bKvjJl1J/SNP1lNlQJv"
    "ftsJjKQHMUYRMY0HjXkqRgwORRBRVBGH4hAE6yyiPgaDtRZnFecU1FAOJ3RoV0mCoXzPt//37zKyUr5YBwEH8rqAMCXfup8e29Wl"
    "Xil+cXmoe50XecFhHaf5w7k+P2TCD13VDwn9SEI/ktiPJfFjsX4kiW+N8xNjPeepbwXfifgJ6ieqfqLOt6q+Q32H8xXrO2LfiQTZ"
    "Fs8b3kXU3H/sF35w2eZvykqxuhrzCnFIOICgPtXgomvWiB2vlRka6TNaydBbGWS82o+o4FyC2gRnE2wSkSQR1sYkSUwch/W/k4gk"
    "CUniEGvj+r22fp9NIqxLsDbBWYuzjlSAtHfi9z4XRvkXl/zT9ZdtueLPgKAcgGtM1gWk8azdn9xw/KPP3tQ6Fi9RrXrie4IdCahV"
    "Q3zfa5ivA1VEpO77si/+KXbfaKr1GTtX939V1NVdwzmLIKgqxij5PDR3Wn/npiSaObboH370ja2+rJS/rwdGfU3uMCkL6O7uFkH0"
    "7MWXf+uuDd9c/75Prphz42136ulnv18WH7uUQw5ZQqk0iCKNFa/iNMa6iCSpNR5VrAtJbI04rhAnVeK40rgWYpMI5+qWY22CquKs"
    "IwggV4BsVih0On/r721UW7fwwn/92rZrVq4Uq4roa9iWJ2MB0tPT47pR/66hb7ynPDhm777qYXfPz+7zNj/zJJVShfHyHjzP4GyC"
    "YjhkwTlk0m1YlwAOre97jeEU1QTU1V0GB87hXIyqRTVh+4t3kCQlVB2e8fF8SKUhnRUKs9TftG48OqjWdMF1l2z3ROQTqmpUFDkA"
    "S5iUCygqwip3Uk0qXhx7ax/9gUaexbMemVQzmovIZVvrCqvBxgHWZLAurpu2KlDfvRQLum+7A3UJikWd4lRxzmJd3YUARkb7yWXA"
    "C0CdRcUj3Wb8DQ8/Ey0Isx//3pe2+iJyXnd3t6FHmao7TAYAFVYZ6HHbo9M/3xs9eUlL6+zFmcyEsQMeLbmDKOd24Zxr+HTIc1uv"
    "rg+trgFg41nrEDSUE1XV/VcbgDiXYDyDEY98uol7Nq3hnY99gEPnrCDJQJKDuBAQzen0tz/9bJRKZc/9cXc1+MiqzDmwSnqmCMJU"
    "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"
    "sZ7+JKF67vmkwdtd73q/T//ps21GDn1K84jD/57LL3d84xuetWpZvXq/82O/aYDVrDYXrbxI5OtSjMp8yjGHmMHzl8uJH5nRrX5X"
    "tN5U+0oQOSmPlHG+Qydt4VxK5jpF23Xeih2CI4qivDnDO5KkSrNZZ/HiUc5/2stY+6V/J85iSmaERPupmBHKzCPWIcoyQKRVrJQx"
    "kqBBCOoQioESPuH42iOY7OzlBvcVgmmxw93CoceNcMpp59FMW1x3/c/YvvlOqrUhvM+haWNjWu1GHjoaS9GxAibvdZDRUXRgiOAN"
    "OtNQqQyoxHGzuvO+v5jcueFnwDYAVC0XXaSsWbNfIOT9IgCrUbOmmJEe8fJT//yM89/2pPMeccEhj55fundqk59gimbakFYrxbkO"
    "MzMztJptmq08795pt2g06rRaLYL33HfvRu68ez2RjfKK3+BJ4hrN5hTzR5egnTLSKlG2w5R1mKpZRNUs0gqjUmaUigwQSx+WhBAC"
    "rTBNO0yQ6TipTtL00ywtHQUac2u6jszMsCu9jaMfcTinnvF0fnbpWrZtuYNq3xCqnhCg02lw9llP5vAVx6F4klIJYyO85qPqEE+w"
    "EWlSoV3rY6pUQofny9Yli2VjfWbc/egnX84u/sSnYGJDftNWm/0hBPtBAFRA9HD+9rTnn3LGW57+tJNWnvW8ZZYqodHM/E2T99jd"
    "rSlUoV5vMTPTJOs40k4bl+WlWI16k5mZBi7LK3KCV+7ZdCvrb7wsXxlb7JqJzaA02xkGQ40lVFlIjUOocihDHM6IOZyhaDFD0SCD"
    "UUyfNXhV9rRT9nam2KvbmGAzTe5nL7dRIqHEMGPcgo8nGctu5bTTz2ZiaoqNd15LX/9IoQECL3vJGzjtzPOYnJlENWDjfOyryzJS"
    "l9HOHA0P0z4wY2MmagNMzBumsXih5/gl8dSwZfz6O9rtH/78m+lXv/NJNnznKmYLl/YZ7VMB6J78p8/7yHtf8Yxn/eUzzjnCTCZT"
    "4au/+IG/fP3Vdryxk1DK8qmZxfzcvAcv4H2HoHkZVpZmxdgWT+bySVtJXGFifA/tdh1jrKoi1dI8jjrqNJYsWcDo4CEsqC1mMBml"
    "lowwUplPrTxAfxLTV4ZymWI7mFJvKJP1wHSWMt3Yy9j0DvY0t7Ojvo3xsQZ77p/inh3X0konacsuStWEdrtBkpTpdJocveJUFiwc"
    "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"
)


@lru_cache(maxsize=1)
def logo_icon():
    """QIcon with every size stored in the embedded NOTE-FORGE.ico (needs a running QApplication)."""
    import struct
    from PyQt6.QtGui import QIcon, QPixmap
    data = _b64.b64decode("".join(_LOGO_ICO_B64))
    ic = QIcon()
    try:
        count = struct.unpack_from("<H", data, 4)[0]
        for i in range(count):                                   # ICONDIRENTRY: 16 bytes each
            size, offset = struct.unpack_from("<II", data, 6 + i * 16 + 8)
            pm = QPixmap()
            if pm.loadFromData(data[offset:offset + size]) and not pm.isNull():
                ic.addPixmap(pm)
    except Exception:
        pass
    if ic.isNull():                                              # fallback: let Qt read the first image
        pm = QPixmap()
        pm.loadFromData(data, "ICO")
        ic = QIcon(pm)
    return ic


def logo_pixmap(size: int):
    """Logo scaled crisply for a label of roughly `size` px (accounts for HiDPI)."""
    from PyQt6.QtGui import QPixmap
    app = QApplication.instance()
    dpr = app.devicePixelRatio() if app and hasattr(app, "devicePixelRatio") else 1.0
    px = int(round(size * max(1.0, dpr)))
    pm = logo_icon().pixmap(QSize(px, px))
    pm.setDevicePixelRatio(max(1.0, dpr))
    return pm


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

# ═════════════════════════════════════════════════════════════════════
#  V22 — LIGHT THEME: palette pairs and translation helpers
#  G is the LIVE palette (painters and f-strings read it at use time). G_DARK is the original palette and is never
#  edited. Every dark colour has exactly one light partner, so styles can be converted in both directions.
# ═════════════════════════════════════════════════════════════════════
G_DARK = dict(G)
G_LIGHT = {
    "bg": "#edf0f7", "bg2": "#f7f8fc", "bg3": "#fbfcff",
    "border": "#dbe0ec", "border2": "#c6cde0",
    "text": "#1b2033", "muted": "#566079", "dim": "#7a849b",
    "accent": "#6552e8", "teal": "#0f8579", "orange": "#e2570b",
    "green": "#047857", "red": "#e11d48", "yellow": "#b45309",
}
THEME = {"name": "dark"}

_LIT_PAIRS = (                                   # literal dark colours used by the UI -> light partner
    ("#1f2434", "#fefefe"), ("#171b26", "#fdfdfe"), ("#161a25", "#fcfcfe"), ("#12151d", "#f3f5fb"),
    ("#10131a", "#f5f6fc"), ("#1e2332", "#fdfdff"), ("#283049", "#f3f1ff"), ("#151925", "#e4e8f3"),
    ("#2c3348", "#e9ecf5"), ("#3a4259", "#a9b2cc"), ("#a8d9ff", "#1f4f8f"), ("#a89cf7", "#5b45d6"),
    ("#c792ea", "#8b3fcf"), ("#fb923c", "#dd5a10"),
)
_RGBA_PAIRS = (                                  # rgba( r,g,b, prefixes (alpha stays as written)
    ("rgba(124,106,247,", "rgba(101,82,232,"), ("rgba(251,113,133,", "rgba(225,29,72,"),
    ("rgba(251,191,36,", "rgba(180,83,9,"), ("rgba(255,255,255,", "rgba(27,32,51,"),
    ("rgba(46,53,72,", "rgba(198,205,224,"), ("rgba(52,211,153,", "rgba(4,120,87,"),
    ("rgba(94,234,212,", "rgba(15,133,121,"),
)
_HEX_PAIRS = [(G_DARK[k], G_LIGHT[k]) for k in G_DARK] + list(_LIT_PAIRS)
_HEX_TO_LIGHT = {a.lower(): b for a, b in _HEX_PAIRS}
_HEX_TO_DARK = {b.lower(): a for a, b in _HEX_PAIRS}
_RGBA_TO_LIGHT = dict(_RGBA_PAIRS)
_RGBA_TO_DARK = {b: a for a, b in _RGBA_PAIRS}
_HEX_RX = re.compile(r"#[0-9a-fA-F]{6}(?![0-9a-fA-F])")
_RGBA_RX = re.compile(r"rgba\(\d+,\d+,\d+,")


def retheme(text: str, to: str) -> str:
    """Convert every themed colour inside a stylesheet / rich-text string to theme `to` ("dark" | "light")."""
    if not text:
        return text
    hx, rg = (_HEX_TO_LIGHT, _RGBA_TO_LIGHT) if to == "light" else (_HEX_TO_DARK, _RGBA_TO_DARK)
    text = _HEX_RX.sub(lambda m: hx.get(m.group(0).lower(), m.group(0)), text)
    return _RGBA_RX.sub(lambda m: rg.get(m.group(0), m.group(0)), text)


def theme_color(c, to: str):
    """One colour (#rrggbb) converted to theme `to`; anything else is returned unchanged."""
    if not isinstance(c, str) or len(c) != 7 or not c.startswith("#"):
        return c
    return (_HEX_TO_LIGHT if to == "light" else _HEX_TO_DARK).get(c.lower(), c)


def tc(c):
    """A dark-theme literal colour converted for the theme that is active right now (None passes through)."""
    return theme_color(c, THEME["name"])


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
RESERVED_IDS = frozenset({"sidebar", "mainContent", "searchInput", "searchCount", "rt-data",
                          "focusBtn", "focusExit", "v6Live"})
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


def make_doc(title="NOTE-FORGE", subtitle="", modules=None) -> dict:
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
    doc["title"] = str(doc.get("title") or "NOTE-FORGE")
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
_FMT_TAG = re.compile(r'(<span class="(?:h1|h2|h3|b|it|sm|lg|kw|cp|fs\d{1,3}|[uo]l[1-3])">|</span>)')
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
# ── embedded web-fonts (Inter + JetBrains Mono, latin subset, variable weight; SIL OFL) ──
_FONT_FACE_CSS = (
    "@font-face{font-family:'Inter';font-style:normal;font-weight:100 900;font-display:swap;"
    "src:url(data:font/woff2;base64," + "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" + ") format('woff2')}\n"
    "@font-face{font-family:'JetBrains Mono';font-style:normal;font-weight:100 800;font-display:swap;"
    "src:url(data:font/woff2;base64," + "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" + ") format('woff2')}\n"
    "@font-face{font-family:'JetBrains Mono';font-style:italic;font-weight:100 800;font-display:swap;"
    "src:url(data:font/woff2;base64," + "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" + ") format('woff2')}\n"
)

_MONO = "'JetBrains Mono',ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,'Liberation Mono',monospace"
_SANS = "'Inter',system-ui,-apple-system,'Segoe UI',Roboto,'Helvetica Neue',Arial,sans-serif"

BASE_CSS = r""":root{--bg:#0d0f14;--bg2:#13161e;--bg3:#1a1e2a;--border:#252a38;--border2:#2e3548;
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
html.vars-hidden .var-bar{display:none}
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
/* ── premium typography ── */
body{font-optical-sizing:auto;font-feature-settings:"cv11","ss03","calt";letter-spacing:-.006em;word-spacing:-.02em}
.brand h1{font-weight:650;font-size:19px;letter-spacing:-.022em}
.brand p{font-family:var(--sans);font-weight:500;font-size:11.5px;letter-spacing:.005em}
.search-bar input{font-family:var(--sans);font-size:13px;letter-spacing:-.003em}
.search-bar input::placeholder{letter-spacing:0}
.search-count,.mod-count,.mod-num{font-family:var(--sans);font-weight:500;font-variant-numeric:tabular-nums}
.ctrl-btn,.nav a{font-family:var(--sans);font-weight:550;font-size:11.5px;letter-spacing:.005em}
.nav a .mod-count-pill{font-weight:600}
.sidebar-header{font-family:var(--sans);font-weight:650;font-size:10px;letter-spacing:.14em}
.sidebar-module-title{font-weight:600;letter-spacing:-.005em}
.sidebar-sub-title{font-family:var(--sans);font-weight:650;font-size:10px;letter-spacing:.12em}
.sidebar-entry{font-size:12px;letter-spacing:-.004em}
.sidebar-empty{font-family:var(--sans)}
.module-header h2{font-weight:650;font-size:17.5px;letter-spacing:-.02em}
.mod-badge{font-family:var(--sans);font-weight:600;font-size:11px;letter-spacing:.015em}
.section-title{font-weight:650;font-size:13px;letter-spacing:.1em}
.section-title h3{font-weight:650;font-size:inherit;letter-spacing:inherit}
.overview,.tip-box{font-size:13.25px;line-height:1.75;letter-spacing:-.004em;word-spacing:-.02em}
.overview strong,.tip-box strong{font-weight:650}
.cmd-purpose{font-weight:560;font-size:13.75px;letter-spacing:-.011em;line-height:1.5}
.tag{font-family:var(--sans);font-weight:600;font-size:10.5px;letter-spacing:.025em;padding:2px 9px}
.tool-btn{font-family:var(--sans);font-weight:650;font-size:9.5px;letter-spacing:.1em}
.entry-content{font-family:var(--mono);font-size:13px;line-height:1.78;padding:16px 20px;font-weight:400;letter-spacing:0;word-spacing:0}
.entry-content .b{font-weight:700}
.entry-content .it{font-style:italic}
.entry-content .h1,.entry-content .h2,.entry-content .h3{font-family:var(--sans);word-spacing:-.02em;font-optical-sizing:auto}
.entry-content .h1{font-weight:700;letter-spacing:-.025em;line-height:1.3;margin:14px 0 7px}
.entry-content .h2{font-weight:650;letter-spacing:-.018em;line-height:1.35;margin:12px 0 6px}
.entry-content .h3{font-weight:650;letter-spacing:-.01em;line-height:1.4;margin:10px 0 5px}
.entry-content>.h1:first-child,.entry-content>.h2:first-child,.entry-content>.h3:first-child{margin-top:0}
.entry-content .ul1,.entry-content .ul2,.entry-content .ul3,.entry-content .ol1,.entry-content .ol2,.entry-content .ol3{margin-bottom:3px}
table{font-size:12.75px;letter-spacing:-.004em}
th{font-family:var(--sans);font-weight:650;font-size:10.5px;letter-spacing:.09em}
td{font-variant-numeric:tabular-nums}
code{font-size:12px;font-weight:450;padding:1px 6px}
.var-title{font-family:var(--sans);font-weight:650;font-size:10px;letter-spacing:.14em}
.var-item{font-weight:500}
.var-item input{font-size:12px}
.var-reset{font-family:var(--sans);font-weight:600;font-size:10.5px;letter-spacing:.04em;cursor:pointer}
.footer{font-family:var(--sans);font-weight:500;font-size:11px;letter-spacing:.06em}
.palette input{font-family:var(--sans);font-size:14.5px;letter-spacing:-.008em}
.palette-item{font-family:var(--sans)}
.palette-item .pi-label{font-weight:550;letter-spacing:-.005em}
.palette-hint{font-family:var(--sans);font-weight:500}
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

# ── V5 template additions: extra style layers, head script, extra JS ──
POLISH_CSS = r"""/* ════════════════════════════════════════════════════════════════════
   Refinement layer: Apple-style dark UI.
   Visual only. No markup, class names or scripts were changed.
   Wrapped in @media screen so the original print stylesheet still wins.
   ════════════════════════════════════════════════════════════════════ */
@media screen{

/* ── Tokens: same dark identity, calmer and more neutral surfaces ───── */
:root{
  --bg:#0b0c10;            /* page */
  --bg2:#12141a;           /* chrome */
  --bg3:#1a1d26;
  --border:rgba(255,255,255,.07);
  --border2:rgba(255,255,255,.13);
  --text:#eceef3;
  --muted:#9097a6;
  --code-bg:#090a0e;
  --glass:rgba(16,18,24,.72);
  --r-sm:8px; --r-md:12px; --r-lg:18px;
  --ease:cubic-bezier(.25,.1,.25,1);
  --sans:-apple-system,BlinkMacSystemFont,'SF Pro Text','SF Pro Display','Inter',system-ui,'Segoe UI',Roboto,'Helvetica Neue',Arial,sans-serif;
}
body{background:var(--bg)}
::selection{background:rgba(124,106,247,.38);color:#fff}
:focus-visible{outline-offset:3px;border-radius:6px}

/* ── Header: frosted glass ──────────────────────────────────────────── */
.top{
  background:var(--glass);
  -webkit-backdrop-filter:saturate(180%) blur(24px);
  backdrop-filter:saturate(180%) blur(24px);
  border-bottom:1px solid var(--border);
}
.topbar{border-bottom:none;padding:14px 32px 10px;gap:12px 20px}
.brand h1{font-size:19px;font-weight:650;letter-spacing:-.022em;color:#fff}
.brand p{color:var(--muted);font-weight:450}

.search-bar input{
  background:rgba(255,255,255,.065);
  border:1px solid transparent;
  border-radius:999px;
  padding:8px 18px;
  font-size:13.5px;
  max-width:380px;
  transition:background .2s var(--ease),border-color .2s var(--ease),box-shadow .2s var(--ease);
}
.search-bar input::placeholder{color:#7d8493}
.search-bar input:hover{background:rgba(255,255,255,.085)}
.search-bar input:focus{
  background:rgba(255,255,255,.09);
  border-color:rgba(124,106,247,.75);
  box-shadow:0 0 0 4px rgba(124,106,247,.2);
}
.search-bar kbd{
  background:rgba(255,255,255,.06);
  border:1px solid var(--border2);
  border-bottom-width:2px;
  border-radius:6px;
  padding:1px 7px;
  color:var(--muted);
}
.search-count{color:var(--muted);font-weight:500}

.ctrl-btn{
  background:rgba(255,255,255,.065);
  border:1px solid transparent;
  border-radius:999px;
  color:#c5cad5;
  padding:7px 14px;
  transition:background .18s var(--ease),color .18s var(--ease);
}
.ctrl-btn:hover{background:rgba(255,255,255,.12);color:#fff;border-color:transparent}
.ctrl-btn:active{background:rgba(255,255,255,.16)}

.hamburger{
  background:rgba(255,255,255,.07);
  border:none;
  border-radius:10px;
  width:36px;height:36px;
}

/* ── Module tabs: segmented pills ───────────────────────────────────── */
.nav{border-bottom:none;padding:2px 32px 12px;gap:4px}
.nav a{
  background:transparent;
  border:1px solid transparent;
  border-radius:999px;
  color:var(--muted);
  padding:6px 14px;
  transition:background .18s var(--ease),color .18s var(--ease);
}
.nav a:hover{background:rgba(255,255,255,.07);color:#fff;border-color:transparent}
.nav a.nav-active{background:rgba(255,255,255,.13);color:#fff;border-color:transparent}
.nav a .mod-count-pill{opacity:.6}

/* ── Sidebar: quiet source list ─────────────────────────────────────── */
.sidebar{background:#0e1015;border-right:1px solid var(--border);padding-bottom:32px}
.sidebar-header{
  background:#0e1015;
  border-bottom:none;
  padding:16px 18px 6px;
  font-size:12px;
  font-weight:650;
  letter-spacing:.01em;
  text-transform:none;
  color:var(--muted);
}
.sidebar-module-title{border-bottom:none;padding:6px 18px 10px;font-size:13px;font-weight:650;color:#fff}
.sidebar-dot{width:9px;height:9px}
.sidebar-sub{padding:10px 10px 2px}
.sidebar-sub-title{
  border-bottom:none;
  padding:6px 8px 4px;
  margin-bottom:2px;
  font-size:11.5px;
  font-weight:650;
  letter-spacing:.01em;
  text-transform:none;
  color:#7d8493;
}
.sidebar-entry{
  border-left:none;
  border-radius:var(--r-sm);
  padding:7px 10px;
  margin:1px 0;
  font-size:12.5px;
  color:#b3b9c6;
  transition:background .15s var(--ease),color .15s var(--ease);
}
.sidebar-entry:hover{background:rgba(255,255,255,.06);color:#fff;border-left:none}
.sidebar-entry.active{background:rgba(124,106,247,.2);color:#e4e0ff;border-left:none;font-weight:550}
.sidebar-empty{color:#6f7686}

/* ── Layout ─────────────────────────────────────────────────────────── */
.container{max-width:980px;padding:32px 36px 48px}

/* ── Module cards ───────────────────────────────────────────────────── */
.module{
  background:#101218;
  border:1px solid var(--border);
  border-radius:var(--r-lg);
  box-shadow:0 1px 0 rgba(255,255,255,.035) inset,0 24px 48px -28px rgba(0,0,0,.7);
  margin-bottom:40px;
}
.module-header{
  padding:20px 26px;
  gap:14px;
  border-bottom:1px solid var(--border);
  transition:background .2s var(--ease);
}
.module:not([open]) .module-header{border-bottom-color:transparent}
.module-header:hover{background:var(--chbg)}
.mod-toggle{color:var(--muted);transition:transform .22s var(--ease)}
.mod-num{width:38px;height:38px;border-radius:11px;font-size:12.5px}
.module-header h2{font-size:18px;font-weight:650;letter-spacing:-.02em;color:#fff}
.mod-count{color:var(--muted)}
.mod-badge{border:none;padding:4px 12px;font-size:11.5px}
.module-body{background:transparent;padding:22px 26px 22px}

/* ── Sections ───────────────────────────────────────────────────────── */
.section-title{
  background:rgba(255,255,255,.04);
  border-left:none;
  border-radius:var(--r-md);
  padding:11px 16px;
  margin:28px 0 14px;
  font-size:14.5px;
  font-weight:650;
  letter-spacing:-.01em;
  transition:background .18s var(--ease);
}
.section-title:hover{background:rgba(255,255,255,.065)}
.section-title h3{text-transform:none;letter-spacing:-.012em;font-size:inherit;font-weight:650;color:#fff}
.sec-toggle{color:var(--c,var(--muted));transition:transform .22s var(--ease)}

.overview{
  background:rgba(255,255,255,.035);
  border:1px solid var(--border);
  border-left:1px solid var(--border);
  border-radius:var(--r-md);
  color:#b6bcc8;
}

/* ── Note cards ─────────────────────────────────────────────────────── */
.entry{margin-bottom:16px}
.cmd-block{
  background:#14161d;
  border:1px solid var(--border);
  border-radius:14px;
  box-shadow:0 1px 2px rgba(0,0,0,.35);
  transition:border-color .2s var(--ease),box-shadow .2s var(--ease);
}
.cmd-block:hover{border-color:var(--border2);box-shadow:0 8px 24px -12px rgba(0,0,0,.6)}
.cmd-block.has-risk{border-left:1px solid rgba(251,113,133,.45);box-shadow:inset 3px 0 0 var(--red)}
.cmd-meta{background:transparent;padding:13px 20px}
.cmd-purpose{font-size:14px;font-weight:620;letter-spacing:-.012em;color:#f3f5f9}
.tag{border-radius:999px;padding:2px 10px}

.pre-wrapper{border-top:1px solid var(--border)}
.pre-tools{background:#0d0f14;border-bottom:1px solid var(--border);padding:7px 12px;gap:6px}
.tool-btn{
  background:rgba(255,255,255,.06);
  border:1px solid transparent;
  border-radius:999px;
  color:#a3aab8;
  padding:3px 11px;
  transition:background .15s var(--ease),color .15s var(--ease);
}
.tool-btn:hover{background:rgba(255,255,255,.12);color:#fff;border-color:transparent}
.copy-btn.copied{color:var(--green);background:rgba(52,211,153,.14);border-color:transparent}
.copy-btn.warn{color:var(--yellow);background:rgba(251,191,36,.14);border-color:transparent}
.wrap-btn[aria-pressed="true"]{color:#d6d0ff;background:rgba(124,106,247,.22);border-color:transparent}

/* note body: softer, more readable than green-on-black; structure colours kept */
.entry-content{
  background:var(--code-bg);
  color:#d5dae4;
  font-size:13.5px;
  line-height:1.8;
  padding:20px 24px;
}
.entry-content .h1{color:#fff}
.entry-content .b{color:#fff}

/* ── Callouts ───────────────────────────────────────────────────────── */
.tip-box{border-left:1px solid transparent;border-radius:var(--r-md);padding:12px 18px}
.tip-warn{border:1px solid rgba(249,115,22,.25)}
.tip-info{border:1px solid rgba(124,106,247,.28)}
.tip-ok{border:1px solid rgba(52,211,153,.25)}

/* ── Tables & inline code ───────────────────────────────────────────── */
th{text-transform:none;letter-spacing:0;font-size:12px;font-weight:600;color:var(--muted)}
td{border-bottom:1px solid var(--border)}
code{background:rgba(255,255,255,.07);border:none;border-radius:6px;color:#a9d6ff;padding:2px 7px}

/* ── Variable bar (if present) ──────────────────────────────────────── */
.var-bar{border-bottom:1px solid var(--border)}
.var-title{color:var(--muted)}
.var-item input{
  background:rgba(255,255,255,.065);
  border:1px solid transparent;
  border-radius:999px;
  padding:5px 12px;
  transition:border-color .2s var(--ease),box-shadow .2s var(--ease);
}
.var-item input:focus{border-color:rgba(124,106,247,.75);box-shadow:0 0 0 3px rgba(124,106,247,.2)}
.var-reset{background:rgba(255,255,255,.07);border:1px solid transparent;border-radius:999px;color:#c5cad5}
.var-reset:hover{background:rgba(255,255,255,.12);color:#fff;border-color:transparent}

/* ── Jump-to flash: a soft halo instead of a hard ring ──────────────── */
@keyframes flash{
  0%{box-shadow:0 0 0 4px rgba(124,106,247,.5)}
  100%{box-shadow:0 0 0 0 rgba(124,106,247,0)}
}
.flash{animation:flash 1.1s var(--ease);border-radius:14px}

/* ── ⌘K palette: Spotlight style ────────────────────────────────────── */
.palette-overlay{
  background:rgba(0,0,0,.38);
  -webkit-backdrop-filter:blur(6px);
  backdrop-filter:blur(6px);
}
.palette{
  width:min(620px,92vw);
  background:rgba(26,28,36,.88);
  -webkit-backdrop-filter:saturate(180%) blur(36px);
  backdrop-filter:saturate(180%) blur(36px);
  border:1px solid rgba(255,255,255,.1);
  border-radius:20px;
  box-shadow:0 40px 90px -20px rgba(0,0,0,.7),0 0 0 .5px rgba(255,255,255,.06) inset;
}
.palette input{
  background:transparent;
  border-bottom:1px solid var(--border);
  font-size:17px;
  padding:20px 24px;
  color:#fff;
}
.palette input::placeholder{color:#767d8c}
.palette-results{padding:8px}
.palette-item{
  border-bottom:none;
  border-radius:10px;
  padding:10px 14px;
}
.palette-item .pi-label{font-size:13.5px;color:#e6e9ef}
.palette-item .pi-sub{font-family:var(--sans);color:#8a91a1}
.palette-item.active{background:rgba(124,106,247,.28)}
.palette-item.active .pi-label{color:#fff}
.palette-item.active .pi-sub{color:#cfc9ff}
.palette-hint{background:transparent;border-top:1px solid var(--border);padding:10px 20px;color:#7d8493}

/* ── Scrollbars ─────────────────────────────────────────────────────── */
::-webkit-scrollbar{width:11px;height:11px}
::-webkit-scrollbar-track{background:transparent}
::-webkit-scrollbar-thumb{background:rgba(255,255,255,.15);border-radius:999px;border:3px solid transparent;background-clip:content-box}
::-webkit-scrollbar-thumb:hover{background:rgba(255,255,255,.28);background-clip:content-box;border:3px solid transparent}

/* ── Footer ─────────────────────────────────────────────────────────── */
.footer{border-top:1px solid var(--border);color:#6f7686}

/* ── Small screens (re-stated so the base rules above don't undo them) ─ */
@media (max-width:900px){
  .topbar{padding:12px 16px 8px}
  .nav{padding:2px 16px 10px}
  .var-bar{padding-left:16px;padding-right:16px}
  .container{padding:16px 12px 32px}
  .module{border-radius:16px}
  .module-header{padding:16px 18px}
  .module-body{padding:16px 14px 14px}
  .entry-content{padding:16px 16px;font-size:13px}
  .cmd-meta{padding:12px 16px}
  .search-bar input{max-width:none}
  .sidebar{box-shadow:0 0 0 1px var(--border),24px 0 60px -10px rgba(0,0,0,.7)}
  body.sidebar-open::after{background:rgba(0,0,0,.45);-webkit-backdrop-filter:blur(3px);backdrop-filter:blur(3px)}
}

/* ── Motion preferences ─────────────────────────────────────────────── */
@media (prefers-reduced-motion:reduce){
  *{transition-duration:.01ms!important}
  .flash{animation:none;outline:3px solid var(--accent)}
}


/* ════════ v2: depth, richer colour, higher contrast ════════ */

/* Deeper base + brighter text (fixes the washed-out look) */
:root{
  --bg:#07080c;
  --bg2:#0e1016;
  --bg3:#161924;
  --border:rgba(255,255,255,.09);
  --border2:rgba(255,255,255,.17);
  --text:#f2f4f9;
  --muted:#a3aabb;
  --code-bg:#05060a;
  --accent:#8b7bff;
  --glass:rgba(10,11,16,.74);
}
body{
  background:
    radial-gradient(1100px 460px at 68% -140px,rgba(124,106,247,.14),transparent 70%),
    var(--bg);
  background-repeat:no-repeat;
}

/* Header: livelier brand + reading progress (pure CSS, no scripts) */
.brand h1{
  background:linear-gradient(180deg,#ffffff 30%,#c7bfff 100%);
  -webkit-background-clip:text;background-clip:text;
  -webkit-text-fill-color:transparent;color:transparent;
}
.brand p{color:#a3aabb}
.top{position:sticky}
@supports (animation-timeline:scroll()){
  .top::after{
    content:'';position:absolute;left:0;right:0;bottom:-1px;height:2px;
    background:linear-gradient(90deg,#8b7bff,#5eead4);
    transform-origin:0 50%;transform:scaleX(0);
    animation:rprogress linear both;animation-timeline:scroll(root block);
    pointer-events:none;
  }
  @keyframes rprogress{to{transform:scaleX(1)}}
}
.search-bar input{background:rgba(255,255,255,.085);color:#fff}
.search-bar input::placeholder{color:#8e95a6}
.ctrl-btn{background:rgba(255,255,255,.09);color:#dfe3ec}
.ctrl-btn:hover{background:rgba(255,255,255,.16)}
.nav a{color:#aab1c1}
.nav a.nav-active{
  background:rgba(139,123,255,.26);color:#fff;
  box-shadow:inset 0 0 0 1px rgba(139,123,255,.55);
}
.nav a:hover{background:rgba(255,255,255,.09)}

/* Press feedback */
.ctrl-btn:active,.tool-btn:active,.nav a:active,.hamburger:active,.var-reset:active{transform:scale(.96)}
.ctrl-btn,.tool-btn,.nav a,.hamburger,.var-reset{transition:background .18s var(--ease),color .18s var(--ease),transform .12s var(--ease)}

/* Sidebar */
.sidebar{background:#0a0b10}
.sidebar-header{background:#0a0b10;color:#a3aabb}
.sidebar-sub-title{color:#8f97a8}
.sidebar-entry{color:#c4cad6}
.sidebar-entry:hover{background:rgba(255,255,255,.08);color:#fff}
.sidebar-entry.active{background:rgba(139,123,255,.28);color:#fff;box-shadow:inset 0 0 0 1px rgba(139,123,255,.45)}
.sidebar-dot{box-shadow:0 0 10px 1px currentColor}

/* Modules take on their own colour */
.module{
  background:#0c0e14;
  border-color:rgba(255,255,255,.09);
  box-shadow:0 1px 0 rgba(255,255,255,.05) inset,0 30px 60px -30px rgba(0,0,0,.85);
}
@supports (color:color-mix(in srgb,red,blue)){
  .module{border-color:color-mix(in srgb,var(--c,#8b7bff) 30%,rgba(255,255,255,.08))}
  .module-header{background:linear-gradient(90deg,color-mix(in srgb,var(--c,#8b7bff) 16%,transparent),transparent 75%)}
  .module-header:hover{background:linear-gradient(90deg,color-mix(in srgb,var(--c,#8b7bff) 22%,transparent),transparent 80%)}
  .section-title{
    background:color-mix(in srgb,var(--c,#8b7bff) 10%,#11131a);
    box-shadow:inset 0 0 0 1px color-mix(in srgb,var(--c,#8b7bff) 24%,transparent);
  }
  .section-title:hover{background:color-mix(in srgb,var(--c,#8b7bff) 16%,#11131a)}
  .cmd-block{border-color:color-mix(in srgb,var(--c,#8b7bff) 14%,rgba(255,255,255,.08))}
  .cmd-block:hover{border-color:color-mix(in srgb,var(--c,#8b7bff) 45%,rgba(255,255,255,.1))}
}
.mod-num{box-shadow:inset 0 0 0 1px var(--c);background:var(--cbg)}
.module-header h2{color:#fff}
.mod-badge{background:var(--cbg);color:var(--c);font-weight:650}
.mod-count{color:#a3aabb}
.section-title h3{color:#fff}
.sec-toggle{color:var(--c,#8b7bff)}

/* Note cards */
.cmd-block{background:#10131b}
.cmd-meta{background:rgba(255,255,255,.035)}
.cmd-purpose{color:#fff;font-size:14.5px}
.cmd-purpose::before{
  content:'';display:inline-block;width:8px;height:8px;border-radius:50%;
  background:var(--c,#8b7bff);margin-right:11px;vertical-align:1px;
  box-shadow:0 0 0 3px color-mix(in srgb,var(--c,#8b7bff) 22%,transparent);
}
.pre-tools{background:#0a0c11}
.tool-btn{background:rgba(255,255,255,.08);color:#c0c6d3}
.tool-btn:hover{background:rgba(255,255,255,.16);color:#fff}

/* Note text: crisp, high contrast, vivid structure colours */
.entry-content{background:var(--code-bg);color:#e9edf5}
.entry-content .h1{color:#fff;font-size:20px}
.entry-content .h2{color:#b9adff}
.entry-content .h3{color:#5ff2dc}
.entry-content .b{color:#fff}
.entry-content .it{color:#ffd166}
.entry-content .lg{font-size:15.5px}

/* Callouts and overview: more colour, still calm */
.overview{background:rgba(139,123,255,.08);border-color:rgba(139,123,255,.25);color:#cfd4e0}
.tip-warn{background:rgba(249,115,22,.12);border-color:rgba(249,115,22,.35);color:#ffc29b}
.tip-info{background:rgba(139,123,255,.13);border-color:rgba(139,123,255,.38);color:#d9d3ff}
.tip-ok{background:rgba(52,211,153,.12);border-color:rgba(52,211,153,.35);color:#8ff0cd}
.tag-when{background:rgba(139,123,255,.2);color:#cfc7ff}
.tag-why{background:rgba(94,234,212,.15);color:#7ff5e0}
.tag-tool{background:rgba(249,115,22,.17);color:#ffb27a}
.tag-risk{background:rgba(251,113,133,.17);color:#ff9aab}
th{color:#a3aabb}
code{background:rgba(139,123,255,.14);color:#c9e4ff}

/* Palette */
.palette{background:rgba(18,20,28,.9)}
.palette-item.active{background:rgba(139,123,255,.34)}
.palette-item .pi-label{color:#f2f4f9}
.palette-item .pi-sub{color:#9aa1b2}

::-webkit-scrollbar-thumb{background:rgba(255,255,255,.2);background-clip:content-box}
.footer{color:#8c93a4}

/* ════════ v3: typography system ════════
   Scale (notes):  title 22 · section 17 · sub-section 15.5 · body 14.5 · small 12
   Scale (UI):     page title 20 · card title 15 · sidebar 13 · controls 12.5
   Headings: Inter / SF.  Body stays monospace so ASCII diagrams stay aligned. */

:root{--mono:'JetBrains Mono',ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,monospace}
body{
  font-size:14px;
  font-feature-settings:"cv11","ss03","calt","tnum" 0;
  -webkit-font-smoothing:antialiased;
}

/* ── App chrome ── */
.brand h1{font-size:20px;font-weight:700;letter-spacing:-.03em}
.brand p{font-size:12px;font-weight:450;letter-spacing:0}
.search-bar input{font-size:14px;font-weight:450;letter-spacing:-.006em}
.search-count{font-size:12px;font-variant-numeric:tabular-nums}
.ctrl-btn,.nav a{font-size:12.5px;font-weight:560;letter-spacing:-.003em}
.nav a .mod-count-pill{font-size:11px;font-variant-numeric:tabular-nums}

/* ── Sidebar ── */
.sidebar-header{font-size:12px;font-weight:650;letter-spacing:.005em}
.sidebar-module-title{font-size:12.5px;font-weight:660;letter-spacing:-.005em;white-space:nowrap}
.sidebar-module-title span:last-child{overflow:hidden;text-overflow:ellipsis}
.sidebar-sub-title{font-size:11.5px;font-weight:650;letter-spacing:.015em}
.sidebar-entry{font-size:13px;font-weight:480;letter-spacing:-.008em;line-height:1.45}
.sidebar-entry.active{font-weight:600}

/* ── Module & section headers ── */
.module-header h2{font-size:21px;font-weight:700;letter-spacing:-.03em;line-height:1.25}
.mod-count{font-size:12px;font-weight:500;letter-spacing:0}
.mod-badge{font-size:12px;font-weight:650;letter-spacing:0}
.mod-num{font-size:13px;font-weight:650}
.section-title{font-size:16px}
.section-title h3{font-size:16px;font-weight:680;letter-spacing:-.022em;line-height:1.3}

/* ── Note card titles & controls ── */
.cmd-purpose{font-size:15.5px;font-weight:650;letter-spacing:-.018em;line-height:1.4}
.tag{font-size:11px;font-weight:600;letter-spacing:.01em}
.tool-btn{font-size:10.5px;font-weight:650;letter-spacing:.07em}
.overview{font-size:14px;line-height:1.7;letter-spacing:-.006em}
.tip-box{font-size:13.5px;line-height:1.7;letter-spacing:-.005em}
table{font-size:13.5px}
th{font-size:12.5px;font-weight:620;letter-spacing:-.003em}
td{font-size:13.5px;line-height:1.6}
code{font-size:12.5px;font-weight:500}

/* ── Note body ── */
.entry-content{
  font-size:14px;
  line-height:1.85;
  font-weight:400;
  letter-spacing:0;
  font-variant-ligatures:none;
  -webkit-font-smoothing:antialiased;
}
.entry-content .lg{font-size:14.5px}
.entry-content .sm{font-size:12px}

/* headings: one clear hierarchy */
.entry-content .h1{font-size:22px;font-weight:720;letter-spacing:-.035em;line-height:1.25;margin:18px 0 10px}
.entry-content .h2{font-size:17px;font-weight:680;letter-spacing:-.022em;line-height:1.35;margin:18px 0 8px}
.entry-content .h3{font-size:15.5px;font-weight:660;letter-spacing:-.015em;line-height:1.4;margin:14px 0 6px}
.entry-content>.h1:first-child,.entry-content>.h2:first-child,.entry-content>.h3:first-child{margin-top:0}

/* sizes the notes set by hand: map onto the scale so nothing outranks its heading */
.entry-content .h1 .fs20,.entry-content .h1 .fs18,.entry-content .h1 .fs16{font-size:22px}
.entry-content .h2 .fs20,.entry-content .h2 .fs18,.entry-content .h2 .fs16{font-size:17px}
.entry-content .h3 .fs20,.entry-content .h3 .fs18,.entry-content .h3 .fs16{font-size:15.5px}
.entry-content .b .fs20,.entry-content .b .fs18,.entry-content .b .fs16{font-size:15px;font-weight:700}
/* text nested inside a heading takes the heading's size, not body size */
.entry-content .h1 .lg,.entry-content .h2 .lg,.entry-content .h3 .lg{font-size:inherit}

/* emphasis */
.entry-content .b{font-weight:700}
.entry-content .it{font-weight:500}

/* ── Palette ── */
.palette input{font-size:18px;font-weight:450;letter-spacing:-.014em}
.palette-item .pi-label{font-size:14px;font-weight:560;letter-spacing:-.01em}
.palette-item .pi-sub{font-size:11.5px}
.palette-hint{font-size:11.5px}
.footer{font-size:12px}

@media (max-width:900px){
  .brand h1{font-size:18px}
  .module-header h2{font-size:17px}
  .section-title,.section-title h3{font-size:15px}
  .cmd-purpose{font-size:14.5px}
  .entry-content{font-size:13px;line-height:1.8}
  .entry-content .lg{font-size:13.5px}
  .entry-content .h1{font-size:19px}
  .entry-content .h2{font-size:16px}
  .entry-content .h3{font-size:14.5px}
  .entry-content .h1 .fs20,.entry-content .h1 .fs18,.entry-content .h1 .fs16{font-size:19px}
  .entry-content .h2 .fs20,.entry-content .h2 .fs18,.entry-content .h2 .fs16{font-size:16px}
  .entry-content .h3 .fs20,.entry-content .h3 .fs18,.entry-content .h3 .fs16{font-size:14.5px}
}

}
"""

NAV_CSS = r"""/* ═══ Navigator upgrades: current-section highlight + minimize ═══ */
@media screen{

/* ── Current section: soft tint, glowing marker, brighter title ── */
.sidebar-sub{
  position:relative;
  margin:2px 8px;
  padding:8px 6px 6px 12px;
  border-radius:12px;
  transition:background .3s var(--ease,ease);
}
.sidebar-sub-title{
  position:relative;
  padding-left:10px;
  transition:color .2s var(--ease,ease);
}
.sidebar-sub-title::before{
  content:'';position:absolute;left:-6px;top:50%;
  width:6px;height:6px;margin-top:-3px;border-radius:50%;
  background:transparent;
  transition:background .2s var(--ease,ease),box-shadow .2s var(--ease,ease);
}
.sidebar-sub.is-current{
  background:linear-gradient(90deg,rgba(139,123,255,.13),rgba(139,123,255,.025));
}
.sidebar-sub.is-current .sidebar-sub-title{color:#ddd8ff}
.sidebar-sub.is-current .sidebar-sub-title::before{
  background:var(--accent,#8b7bff);
  box-shadow:0 0 0 3px rgba(139,123,255,.25);
}

/* ── Minimize button (sits on the navigator's edge) ── */
.nav-toggle{
  position:fixed;z-index:40;
  top:calc(var(--top-h,120px) + 9px);left:246px;
  width:28px;height:28px;padding:0;
  display:flex;align-items:center;justify-content:center;
  border-radius:50%;cursor:pointer;
  background:rgba(22,25,34,.88);
  -webkit-backdrop-filter:blur(12px) saturate(160%);backdrop-filter:blur(12px) saturate(160%);
  border:1px solid var(--border2,rgba(255,255,255,.17));
  color:var(--muted,#a3aabb);
  box-shadow:0 6px 16px -6px rgba(0,0,0,.7);
  transition:left .28s var(--ease,ease),background .15s,color .15s,transform .12s;
}
.nav-toggle:hover{background:rgba(139,123,255,.32);color:#fff}
.nav-toggle:active{transform:scale(.9)}
.nav-toggle:focus-visible{outline:2px solid #b9adff;outline-offset:2px}
.nav-toggle svg{display:block;transition:transform .28s var(--ease,ease)}
html.nav-min .nav-toggle{left:14px}
html.nav-min .nav-toggle svg{transform:rotate(180deg)}

/* ── Desktop collapse ── */
@media (min-width:901px){
  .sidebar{
    transition:width .28s var(--ease,ease),min-width .28s var(--ease,ease),
               max-width .28s var(--ease,ease),border-color .28s var(--ease,ease);
  }
  html.nav-min .sidebar{
    width:0;min-width:0;max-width:0;overflow:hidden;
    border-right-color:transparent;
    visibility:hidden;
    transition:width .28s var(--ease,ease),min-width .28s var(--ease,ease),
               max-width .28s var(--ease,ease),border-color .28s var(--ease,ease),
               visibility 0s linear .28s;
  }
}
/* keep the floating button off the cards on narrower desktops */
@media (min-width:901px) and (max-width:1180px){
  html.nav-min .container{padding-left:60px}
}
/* the mobile drawer already has its own toggle */
@media (max-width:900px){.nav-toggle{display:none}}
@media (prefers-reduced-motion:reduce){
  .nav-toggle,.nav-toggle svg,.sidebar,.sidebar-sub,.sidebar-sub-title::before{transition:none!important}
}
}
@media print{.nav-toggle{display:none!important}}
"""

V6_CSS = r"""/* ═══ V6 additions: starred notes · module cross-fade · focus mode ═══ */
.sr-only{position:absolute;width:1px;height:1px;margin:-1px;padding:0;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap;border:0}
@media screen{

/* ── 1 · Starred notes ── */
.star-btn{
  flex-shrink:0;display:inline-flex;align-items:center;justify-content:center;
  width:30px;height:30px;margin:-4px 0 -4px auto;padding:0;
  border:0;border-radius:999px;background:transparent;cursor:pointer;
  color:#7d8493;
  transition:background .18s var(--ease,ease),color .18s var(--ease,ease),transform .12s var(--ease,ease);
}
.star-btn svg{width:16px;height:16px;display:block;fill:none;stroke:currentColor;stroke-width:1.5;stroke-linejoin:round}
.star-btn:hover{background:rgba(255,255,255,.08);color:var(--yellow,#fbbf24)}
.star-btn:active{transform:scale(.88)}
.star-btn[aria-pressed="true"]{color:var(--yellow,#fbbf24)}
.star-btn[aria-pressed="true"] svg{fill:currentColor}
.star-btn.pop svg{animation:v6-starpop .3s var(--ease,ease)}
@keyframes v6-starpop{40%{transform:scale(1.28)}}

.sidebar-starred{margin:2px 8px 6px;padding:8px 6px 8px 12px;border-bottom:1px solid var(--border)}
.sidebar-starred-title{
  display:flex;align-items:center;gap:7px;
  padding:6px 8px 4px 10px;margin-bottom:2px;
  font-family:var(--sans);font-size:11.5px;font-weight:650;letter-spacing:.015em;color:#8f97a8;
}
.sidebar-starred-title svg{width:12px;height:12px;flex-shrink:0;fill:var(--yellow,#fbbf24);stroke:none}
.sidebar-starred-count{margin-left:auto;font-weight:500;font-variant-numeric:tabular-nums;color:#6f7686}

/* ── 2 · Module cross-fade (native View Transitions, short and quiet) ── */
::view-transition-old(root),::view-transition-new(root){
  animation-duration:.2s;animation-timing-function:cubic-bezier(.25,.1,.25,1);
}

/* ── 3 · Focus mode ── */
#focusBtn svg{width:11px;height:11px;vertical-align:-1px;fill:none;stroke:currentColor;stroke-width:1.5;stroke-linecap:round;stroke-linejoin:round}
.focus-exit{display:none}
html.focus-mode .top,
html.focus-mode .sidebar,
html.focus-mode .nav-toggle{display:none}
html.focus-mode body.sidebar-open::after{display:none}
html.focus-mode .focus-exit{display:inline-flex}
.focus-exit{
  position:fixed;z-index:90;top:calc(env(safe-area-inset-top,0px) + 12px);right:16px;
  align-items:center;gap:8px;padding:6px 8px 6px 12px;
  font-family:var(--mono);font-size:10px;line-height:1.4;letter-spacing:.02em;white-space:nowrap;
  color:var(--muted,#9097a6);cursor:pointer;
  background:rgba(22,25,34,.88);
  -webkit-backdrop-filter:blur(12px) saturate(160%);backdrop-filter:blur(12px) saturate(160%);
  border:1px solid var(--border2,rgba(255,255,255,.17));border-radius:999px;
  box-shadow:0 6px 16px -6px rgba(0,0,0,.7);
  opacity:.6;
  transition:opacity .18s var(--ease,ease),color .18s var(--ease,ease),background .18s var(--ease,ease);
}
.focus-exit:hover,.focus-exit:focus-visible{opacity:1;color:#fff;background:rgba(139,123,255,.32)}
.focus-exit kbd{font-family:var(--mono);font-size:10px;color:inherit;border:1px solid var(--border2,rgba(255,255,255,.17));border-radius:3px;padding:0 5px}
@media (min-width:901px) and (max-width:1180px){html.focus-mode .container{padding-left:36px}}

@media (prefers-reduced-motion:reduce){
  ::view-transition-group(*),::view-transition-old(*),::view-transition-new(*){animation:none!important}
  .star-btn.pop svg{animation:none}
}
}
@media print{.star-btn,.focus-exit{display:none!important}}
"""


CP_CSS = r"""
/* ═══ V15: click-to-copy snippets (.cp) + tighter note spacing ═══ */
.entry-content .cp{
  background:rgba(94,234,212,.09);border-radius:4px;padding:1px 4px;margin:0 -1px;
  box-shadow:inset 0 -1px 0 rgba(94,234,212,.38);cursor:pointer;
  -webkit-box-decoration-break:clone;box-decoration-break:clone;
  transition:background .15s var(--ease,ease),box-shadow .15s var(--ease,ease);
}
.entry-content .cp:hover,.entry-content .cp:focus-visible{background:rgba(94,234,212,.18);box-shadow:inset 0 -1px 0 rgba(94,234,212,.7)}
.entry-content .cp:focus-visible{outline:2px solid rgba(94,234,212,.5);outline-offset:1px}
.entry-content .cp.cp-flash{background:rgba(52,211,153,.32)}
.cp-pop{
  position:fixed;left:0;top:0;z-index:400;display:inline-flex;align-items:center;gap:5px;
  font-family:var(--sans);font-weight:650;font-size:10px;letter-spacing:.08em;line-height:1;
  padding:5px 10px;border-radius:999px;border:1px solid rgba(255,255,255,.14);
  background:#1a1e2a;color:#c0c6d3;cursor:pointer;box-shadow:0 4px 14px rgba(0,0,0,.45);
  opacity:0;visibility:hidden;transform:translateY(3px);pointer-events:none;
  transition:opacity .14s ease,transform .14s ease,visibility 0s linear .14s,background .15s,color .15s;
}
.cp-pop.show{opacity:1;visibility:visible;transform:none;pointer-events:auto;transition-delay:0s}
.cp-pop:hover{background:#262c3d;color:#5eead4}
.cp-pop.copied{color:var(--green,#34d399);border-color:rgba(52,211,153,.4)}
.cp-pop.warn{color:var(--yellow,#fbbf24);border-color:rgba(251,191,36,.4)}
.cp-pop svg{width:11px;height:11px;fill:none;stroke:currentColor;stroke-width:1.2;display:block}
@media (prefers-reduced-motion:reduce){.cp-pop,.entry-content .cp{transition:none}}
@media print{.cp-pop{display:none!important}.entry-content .cp{background:none!important;box-shadow:none!important;padding:0!important;margin:0!important}}

/* line spacing: compact, even rhythm (overrides the earlier loose 1.8-1.85 values) */
.entry-content{line-height:1.55;padding:16px 22px}
.entry-content .h1{line-height:1.25;margin:12px 0 4px}
.entry-content .h2{line-height:1.3;margin:10px 0 3px}
.entry-content .h3{line-height:1.35;margin:8px 0 2px}
.entry-content>.h1:first-child,.entry-content>.h2:first-child,.entry-content>.h3:first-child{margin-top:0}
.entry-content .ul1,.entry-content .ul2,.entry-content .ul3,
.entry-content .ol1,.entry-content .ol2,.entry-content .ol3{line-height:1.5;margin-bottom:0}
.entry-content .sm,.entry-content .lg{line-height:1.4}
.entry-content span[class^="fs"]{line-height:1.3}
@media (max-width:900px){.entry-content{line-height:1.55;padding:14px 16px}}
"""

CP_JS = r"""
;(function () {
  'use strict';
  try {
    var pop = document.createElement('button');
    pop.type = 'button'; pop.className = 'cp-pop';
    pop.innerHTML = '<svg viewBox="0 0 12 12" aria-hidden="true"><rect x="4" y="4" width="7" height="7" rx="1.5"/><path d="M8 4V2.5A1.5 1.5 0 0 0 6.5 1h-4A1.5 1.5 0 0 0 1 2.5v4A1.5 1.5 0 0 0 2.5 8H4"/></svg><span>COPY</span>';
    document.body.appendChild(pop);
    var label = pop.querySelector('span'), cur = null, hideT, revertT;
    var SEL = '.entry-content .cp';

    function setLabel(t, cls) { label.textContent = t; pop.classList.remove('copied', 'warn'); if (cls) pop.classList.add(cls); }
    function hide() { pop.classList.remove('show'); cur = null; }
    function scheduleHide() {
      clearTimeout(hideT);
      hideT = setTimeout(hide, (pop.classList.contains('copied') || pop.classList.contains('warn')) ? 900 : 160);
    }
    function place(el, y) {
      var rs = el.getClientRects(); if (!rs.length) { hide(); return; }
      var r = rs[0];
      for (var i = 0; i < rs.length; i++) if (y >= rs[i].top && y <= rs[i].bottom) { r = rs[i]; break; }
      var pw = pop.offsetWidth, ph = pop.offsetHeight;
      var hdr = document.querySelector('.top');
      var minTop = hdr ? hdr.getBoundingClientRect().bottom + 4 : 4;
      var left = Math.max(6, Math.min(Math.round(r.right - pw), window.innerWidth - pw - 6));
      var top = r.top - ph + 2;
      if (top < minTop) top = r.bottom - 2;
      top = Math.min(top, window.innerHeight - ph - 6);
      pop.style.left = left + 'px'; pop.style.top = Math.round(top) + 'px';
    }
    function show(el, y) {
      clearTimeout(hideT);
      if (cur !== el) { clearTimeout(revertT); setLabel('COPY'); }
      cur = el; place(el, y); pop.classList.add('show');
    }
    function snippet(el) { return el.textContent.replace(/^\s+|\s+$/g, ''); }
    function copyText(text, ok, fail) {
      function fallback() {
        var ta = document.createElement('textarea'), done = false;
        ta.value = text; ta.style.cssText = 'position:fixed;opacity:0';
        document.body.appendChild(ta); ta.select();
        try { done = document.execCommand('copy'); } catch (_) {}
        document.body.removeChild(ta);
        done ? ok() : fail();
      }
      if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(ok, fallback);
      else fallback();
    }
    function doCopy(el) {
      var unset = el.querySelectorAll('mark.x:not(.set)').length;
      copyText(snippet(el), function () {
        setLabel(unset ? 'COPIED · ' + unset + ' UNSET' : 'COPIED', unset ? 'warn' : 'copied');
        el.classList.add('cp-flash'); setTimeout(function () { el.classList.remove('cp-flash'); }, 500);
        clearTimeout(revertT); revertT = setTimeout(function () { setLabel('COPY'); }, 1600);
      }, function () {                                   /* clipboard blocked: select it so Ctrl+C works */
        try { var rg = document.createRange(); rg.selectNodeContents(el); var s = getSelection(); s.removeAllRanges(); s.addRange(rg); } catch (_) {}
        setLabel('PRESS CTRL+C');
      });
    }

    document.addEventListener('mouseover', function (e) {
      var t = e.target; if (!t || !t.closest) return;
      var c = t.closest(SEL);
      if (c) show(c, e.clientY);
      else if (cur && !t.closest('.cp-pop')) scheduleHide();
    }, {passive: true});
    document.addEventListener('click', function (e) {          /* touch screens have no hover: tap shows it */
      var c = e.target && e.target.closest ? e.target.closest(SEL) : null;
      if (c && !(getSelection && String(getSelection()))) show(c, e.clientY);
    });
    pop.addEventListener('mousedown', function (e) { e.preventDefault(); });
    pop.addEventListener('mouseenter', function () { clearTimeout(hideT); });
    pop.addEventListener('mouseleave', scheduleHide);
    pop.addEventListener('click', function (e) { e.preventDefault(); e.stopPropagation(); if (cur) doCopy(cur); });
    window.addEventListener('scroll', hide, {passive: true, capture: true});
    window.addEventListener('resize', hide);
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') hide();
      else if (e.key === 'Enter' && cur && e.target === cur) { e.preventDefault(); doCopy(cur); }
    });
    Array.prototype.forEach.call(document.querySelectorAll(SEL), function (n) {   /* keyboard: Tab to a snippet, Enter copies */
      n.tabIndex = 0;
      n.addEventListener('focus', function () { var r = n.getBoundingClientRect(); show(n, r.top + 1); });
      n.addEventListener('blur', scheduleHide);
    });
  } catch (err) { /* the copy buttons are optional: never break the page */ }
})();
"""


HEAD_SCRIPT = r"""try{if(localStorage.getItem("nn-navigator-minimized")==="1")document.documentElement.classList.add("nav-min")}catch(e){}"""
HEAD_SCRIPT_VARS = r"""try{if(localStorage.getItem("nn-vars-hidden")==="1")document.documentElement.classList.add("vars-hidden")}catch(e){}"""

# "Hide VARS" toggle in the top bar (only rendered when the document has variables)
VARS_TOGGLE_BTN = r"""
      <button type="button" class="ctrl-btn" id="varsToggleBtn" aria-expanded="true" aria-controls="varsBar" title="Hide the VARS bar"><span>Hide </span>VARS</button>"""

EXTRA_JS = r"""/* Navigator upgrades (additive: reads the existing sidebar, never edits the page's own script) */
(function () {
  'use strict';
  try {
    var KEY = 'nn-navigator-minimized';
    var root = document.documentElement;
    var sb = document.getElementById('sidebar');
    if (!sb) return;
    var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    /* 1 ── minimize / restore the navigator ─────────────────────────────── */
    var btn = document.createElement('button');
    btn.type = 'button'; btn.id = 'navToggle'; btn.className = 'nav-toggle';
    btn.setAttribute('aria-controls', 'sidebar');
    btn.innerHTML = '<svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true" focusable="false">' +
      '<path d="M10 3.5 5.5 8l4.5 4.5" fill="none" stroke="currentColor" stroke-width="1.8" ' +
      'stroke-linecap="round" stroke-linejoin="round"/></svg>';
    document.body.appendChild(btn);

    function label() {
      var min = root.classList.contains('nav-min');
      var text = min ? 'Show navigator' : 'Minimize navigator';
      btn.setAttribute('aria-expanded', min ? 'false' : 'true');
      btn.setAttribute('aria-label', text);
      btn.title = text + '  ( [ )';
    }
    function setMin(min) {
      root.classList.toggle('nav-min', min);
      label();
      try { localStorage.setItem(KEY, min ? '1' : '0'); } catch (e) {}
    }
    btn.addEventListener('click', function () { setMin(!root.classList.contains('nav-min')); });
    document.addEventListener('keydown', function (e) {
      if (e.key !== '[' || e.ctrlKey || e.metaKey || e.altKey) return;
      if (root.classList.contains('focus-mode')) return;
      if (window.matchMedia && window.matchMedia('(max-width: 900px)').matches) return;
      var t = e.target, tag = ((t && t.tagName) || '').toLowerCase();
      if (tag === 'input' || tag === 'textarea' || tag === 'select' || (t && t.isContentEditable)) return;
      e.preventDefault(); setMin(!root.classList.contains('nav-min'));
    });
    label();

    /* 2 ── highlight the section currently being read ───────────────────── */
    var secEl = null, lastActive = null;

    function subFor(section) {
      var mod = section.closest('.module');
      if (!mod) return null;
      var title = sb.querySelector('.sidebar-module-title span:last-child');
      if (!title || title.textContent !== (mod.dataset.name || '')) return null; /* sidebar shows another module */
      var secs = mod.querySelectorAll('.section');
      var subs = sb.querySelectorAll('.sidebar-sub');
      if (secs.length !== subs.length) return null;
      return subs[Array.prototype.indexOf.call(secs, section)] || null;
    }
    function keepInView(a) {
      var r = a.getBoundingClientRect(), s = sb.getBoundingClientRect();
      if (!s.height) return;
      var d = 0;
      if (r.top < s.top + 70) d = r.top - s.top - 90;
      else if (r.bottom > s.bottom - 30) d = r.bottom - s.bottom + 90;
      if (d) sb.scrollBy({top: d, behavior: reduce ? 'auto' : 'smooth'});
    }
    function refresh() {
      var act = sb.querySelector('.sidebar-entry.active');
      var cur = (secEl && subFor(secEl)) || (act && act.closest('.sidebar-sub')) || null;
      sb.querySelectorAll('.sidebar-sub').forEach(function (s) {
        var on = s === cur;
        if (s.classList.contains('is-current') !== on) s.classList.toggle('is-current', on);
      });
      sb.querySelectorAll('.sidebar-entry').forEach(function (a) {
        if (a === act) { if (a.getAttribute('aria-current') !== 'location') a.setAttribute('aria-current', 'location'); }
        else if (a.hasAttribute('aria-current')) a.removeAttribute('aria-current');
      });
      if (act && act !== lastActive) { lastActive = act; keepInView(act); }
    }

    if (window.IntersectionObserver) {
      var io = new IntersectionObserver(function (list) {
        list.forEach(function (en) { if (en.isIntersecting) secEl = en.target; });
        refresh();
      }, {rootMargin: '-15% 0px -75% 0px'});
      document.querySelectorAll('.section').forEach(function (s) { io.observe(s); });
    }
    /* the page's own script rebuilds the sidebar and moves .active: follow along */
    new MutationObserver(refresh).observe(sb, {
      subtree: true, childList: true, attributes: true, attributeFilter: ['class']
    });
    refresh();
  } catch (err) { /* enhancements are optional: never break the notes */ }
})();
"""

BASE_JS = r"""
(function () {
  'use strict';
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  var ACCENT = {teal:'#5eead4', purple:'#a89cf7', yellow:'#fbbf24', orange:'#fb923c', green:'#34d399', red:'#fb7185'};
  var REDUCE = !!(window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches);
  function scrollTo(node) { if (node) node.scrollIntoView({behavior: REDUCE ? 'auto' : instantScroll ? 'instant' : 'smooth', block: 'start'}); }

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
      items.forEach(function (n) {      /* add a break only if the source has not already put one there */
        var nx = n.nextSibling;
        if (!(nx && nx.nodeType === 3 && /^\n/.test(nx.nodeValue))) n.appendChild(document.createTextNode('\n'));
      });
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
      e.preventDefault();
      if (inFocus()) setFocus(false, function () { input.focus(); input.select(); });   /* search lives in the hidden header */
      else { input.focus(); input.select(); }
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
        var a = $('.sidebar-sub .sidebar-entry[href="#' + en.target.id + '"]', sidebar);
        if (a) a.classList.add('active');
      });
    }, {rootMargin: '-15% 0px -75% 0px'});
    $$('.entry', mod).forEach(function (en) { entryIO.observe(en); });
  }
  function buildSidebar(modId) {
    var mod = document.getElementById(modId);
    sidebar.textContent = '';
    sidebar.appendChild(el('div', 'sidebar-header', 'Navigator'));
    renderStarred();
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
    var sg = $('.sidebar-starred', sidebar);        /* the Starred group follows the search too */
    if (sg) { var sl = $$('.sidebar-entry', sg); sg.hidden = sl.length > 0 && sl.every(function (a) { return a.hidden; }); }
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
    e.preventDefault();
    var modId = a.getAttribute('href').slice(1);
    fade(function () { openModule(modId, a, true); }, true);
    closeDrawer();
  });
  sidebar.addEventListener('click', function (e) {
    var a = e.target.closest('.sidebar-entry'); if (!a) return;
    if (a.classList.contains('sidebar-star-link')) {      /* a pinned note: may live in another module */
      e.preventDefault(); gotoId(a.getAttribute('href').slice(1), true); closeDrawer(); return;
    }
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
  /* ══ V6 · helpers: native cross-fade + screen-reader announcements ══════════ */
  var instantScroll = false, ready = false;
  var live = $('#v6Live');
  function announce(msg) {
    if (!live) return;
    live.textContent = '';
    setTimeout(function () { live.textContent = msg; }, 30);
  }
  function canFade() {
    return typeof document.startViewTransition === 'function' &&
      !(window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches);
  }
  /* Runs update() inside a short cross-fade (View Transitions API). Where that is unsupported,
     or reduced motion is on, update() simply runs as before. snap: jump instead of smooth-scroll. */
  function fade(update, snap) {
    if (!canFade()) { update(); return; }
    var ran = false;
    function run() { ran = true; instantScroll = !!snap; try { update(); } finally { instantScroll = false; } }
    try {
      var vt = document.startViewTransition(run);
      if (vt) ['ready', 'finished'].forEach(function (k) { if (vt[k] && vt[k].catch) vt[k].catch(function () {}); });
    } catch (_) { if (!ran) run(); }
  }

  /* ══ V6 · starred notes ═════════════════════════════════════════════════ */
  var STARKEY = 'rt-starred:' + location.pathname + '|' + document.title;
  var STAR_SVG = '<svg viewBox="0 0 16 16" aria-hidden="true" focusable="false"><path d="M8.00 1.80 L9.76 6.27 L14.56 6.57 L10.85 9.63 L12.06 14.28 L8.00 11.70 L3.94 14.28 L5.15 9.63 L1.44 6.57 L6.24 6.27Z" stroke-linejoin="round"/></svg>';
  function readStars() {
    var o = {};
    try {
      var a = JSON.parse(localStorage.getItem(STARKEY) || '[]');
      if (Array.isArray(a)) a.forEach(function (id) { if (typeof id === 'string') o[id] = true; });
    } catch (_) {}
    return o;
  }
  var starSet = readStars();
  function saveStars() {
    try {
      var ids = Object.keys(starSet);
      if (ids.length) localStorage.setItem(STARKEY, JSON.stringify(ids)); else localStorage.removeItem(STARKEY);
    } catch (_) {}
  }
  function noteTitle(en) { var p = $('.cmd-purpose', en); return p ? p.textContent.trim() : ''; }
  function paintStars() {
    $$('.star-btn').forEach(function (b) {
      var id = b.getAttribute('data-star'), on = !!starSet[id];
      var en = document.getElementById(id), t = en ? noteTitle(en) : '';
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
      b.setAttribute('aria-label', (on ? 'Remove star from' : 'Star') + (t ? ' \u201c' + t + '\u201d' : ' this note'));
      b.title = on ? 'Starred. Click to remove' : 'Star this note';
    });
  }
  /* the Starred group sits right under the Navigator header; pins from every module */
  function renderStarred() {
    var old = $('.sidebar-starred', sidebar); if (old) old.remove();
    var head = $('.sidebar-header', sidebar); if (!head) return;
    var items = $$('.entry').filter(function (en) { return starSet[en.id]; });
    if (!items.length) return;
    var box = el('div', 'sidebar-starred');
    var title = el('div', 'sidebar-starred-title');
    title.innerHTML = STAR_SVG;
    title.appendChild(el('span', null, 'Starred'));
    title.appendChild(el('span', 'sidebar-starred-count', String(items.length)));
    box.appendChild(title);
    items.forEach(function (en) {
      var mod = en.closest('.module'), sec = en.closest('.section');
      var label = noteTitle(en) || '(entry)';
      var where = [mod && mod.dataset.name, sec && sec.dataset.name].filter(Boolean).join(' \u203a ');
      var a = el('a', 'sidebar-entry sidebar-star-link', label);
      a.href = '#' + en.id; a.title = where ? label + '\n' + where : label;
      box.appendChild(a);
    });
    head.parentNode.insertBefore(box, head.nextSibling);
  }
  function toggleStar(id) {
    var en = document.getElementById(id); if (!en) return;
    var on = !starSet[id];
    if (on) starSet[id] = true; else delete starSet[id];
    saveStars(); paintStars(); renderStarred(); syncSidebar();
    announce((on ? 'Starred ' : 'Removed star from ') + '\u201c' + noteTitle(en) + '\u201d');
  }
  $$('.entry').forEach(function (en) {
    var meta = $('.cmd-meta', en); if (!meta || !en.id) return;
    var b = el('button', 'star-btn'); b.type = 'button';
    b.setAttribute('data-star', en.id); b.innerHTML = STAR_SVG;
    meta.appendChild(b);
  });
  paintStars();
  document.addEventListener('click', function (e) {
    var b = e.target.closest ? e.target.closest('.star-btn') : null; if (!b) return;
    toggleStar(b.getAttribute('data-star'));
    b.classList.remove('pop'); void b.offsetWidth; b.classList.add('pop');
  });
  window.addEventListener('storage', function (e) {        /* keep other open tabs in step */
    if (e.key !== STARKEY) return;
    starSet = readStars(); paintStars(); renderStarred(); syncSidebar();
  });

  /* ══ V6 · focus mode (F toggles, Esc leaves): hides header + sidebar ═════════ */
  var focusBtn = $('#focusBtn'), focusExit = $('#focusExit'), docEl = document.documentElement;
  function inFocus() { return docEl.classList.contains('focus-mode'); }
  function setFocus(on, after) {
    on = !!on;
    if (on === inFocus()) { if (after) after(); return; }
    var ae = document.activeElement;
    fade(function () {
      docEl.classList.toggle('focus-mode', on);
      if (on) closeDrawer();
      setTop();
      if (after) after();
      else if (on) { if (ae && ae !== document.body && (top.contains(ae) || sidebar.contains(ae)) && focusExit) focusExit.focus({preventScroll: true}); }
      else if (ae === focusExit && focusBtn) focusBtn.focus({preventScroll: true});
    }, false);
    announce(on ? 'Focus mode on. Press F or Escape to exit.' : 'Focus mode off.');
  }
  if (focusBtn) focusBtn.addEventListener('click', function () { setFocus(true); });
  if (focusExit) focusExit.addEventListener('click', function () { setFocus(false); });
  document.addEventListener('keydown', function (e) {
    if (e.ctrlKey || e.metaKey || e.altKey || e.repeat) return;
    var t = e.target, tag = ((t && t.tagName) || '').toLowerCase();
    if (tag === 'input' || tag === 'textarea' || tag === 'select' || (t && t.isContentEditable)) return;
    if (paletteOpen()) return;
    if (e.key === 'f' || e.key === 'F') { e.preventDefault(); setFocus(!inFocus()); }
    else if (e.key === 'Escape' && inFocus() && !e.defaultPrevented) { e.preventDefault(); setFocus(false); }
  });

  var first = $('.module');
  if (first) openModule(first.id, $('.nav a'), false);

  /* unified "jump to id" used by sidebar clicks, the palette and deep links:
     opens whatever <details> contain the target, scrolls to it, flashes it */
  function gotoId(id, openModuleNav) {
    var tgt = document.getElementById(id);
    if (!tgt) return;
    if (history.replaceState) { try { history.replaceState(null, '', '#' + encodeURIComponent(id)); } catch (_) {} }
    var pm = tgt.closest('.module');
    var switching = openModuleNav !== false && pm && pm.id !== curModule;
    function go() {
      openAncestors(tgt);
      if (switching) openModule(pm.id, $('.nav a[href="#' + pm.id + '"]'), false);
      scrollTo(tgt);
      tgt.classList.remove('flash'); void tgt.offsetWidth; tgt.classList.add('flash');
    }
    if (switching && ready) fade(go, true); else go();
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
    vInputs.forEach(function (i) { defaults[i.getAttribute('data-var')] = i.defaultValue; });  /* the value attribute, not whatever the browser restored */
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
      clearTimeout(vTimer);               /* a pending debounced update must not undo the reset */
      vInputs.forEach(function (i) { i.value = defaults[i.getAttribute('data-var')]; });
      applyVars();
      try { localStorage.removeItem(VARKEY); } catch (_) {}
      var old = vReset.textContent; vReset.textContent = 'done \u2713'; vReset.disabled = true;
      setTimeout(function () { vReset.textContent = old; vReset.disabled = false; }, 900);
    });
    applyVars();
  }

  /* ── vars bar: hide/show toggle (state persisted, applied pre-paint via inline script) ── */
  var varsToggleBtn = $('#varsToggleBtn');
  if (varsToggleBtn) {
    var VARS_HIDE_KEY = 'nn-vars-hidden';
    var setVarsHidden = function (hidden) {
      document.documentElement.classList.toggle('vars-hidden', hidden);
      varsToggleBtn.setAttribute('aria-expanded', hidden ? 'false' : 'true');
      var label = hidden ? 'Show VARS' : 'Hide VARS';
      varsToggleBtn.title = label + ' bar';
      varsToggleBtn.innerHTML = '<span>' + (hidden ? 'Show ' : 'Hide ') + '</span>VARS';
      try { localStorage.setItem(VARS_HIDE_KEY, hidden ? '1' : '0'); } catch (_) {}
    };
    varsToggleBtn.addEventListener('click', function () {
      setVarsHidden(!document.documentElement.classList.contains('vars-hidden'));
    });
    /* sync the button's label/aria state with whatever the pre-paint script already applied */
    setVarsHidden(document.documentElement.classList.contains('vars-hidden'));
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
  ready = true;
})();
"""

PAGE_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>__TITLE__</title>
<style>__CSS__</style>
<style id="apple-polish">__POLISH__</style>
<meta name="theme-color" content="#07080c">
<style id="nav-enhance">__NAVCSS__</style>
<style id="v6-features">
__V6CSS__</style>
<script>__HEADJS__</script>
<script>__HEADJS2__</script>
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
      <button type="button" class="ctrl-btn" id="focusBtn" title="Focus mode (F)" aria-label="Enter focus mode"><svg viewBox="0 0 12 12" aria-hidden="true" focusable="false"><path d="M1.5 4.5v-3h3M7.5 1.5h3v3M10.5 7.5v3h-3M4.5 10.5h-3v-3"/></svg><span> Focus</span></button>__VARSBTN__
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
    <div class="footer">__TITLE__ · CREATED BY SHAHIDKHAN (SCARSEC) · __DATE__</div>
  </div>
</div>
<div class="palette-overlay" id="paletteOverlay" hidden>
  <div class="palette" role="dialog" aria-modal="true" aria-label="Command palette">
    <input type="text" id="paletteInput" placeholder="Jump to a module, section, or entry…" autocomplete="off" spellcheck="false" aria-label="Jump to">
    <div class="palette-results" id="paletteResults" role="listbox"></div>
    <div class="palette-hint">↑↓ navigate · Enter jump · Shift+Enter copy · Esc close</div>
  </div>
</div>
<button type="button" class="focus-exit" id="focusExit" aria-label="Exit focus mode" title="Exit focus mode (F or Esc)">Exit focus<kbd>F</kbd></button>
<div class="sr-only" id="v6Live" role="status" aria-live="polite" aria-atomic="true"></div>
<script type="application/json" id="rt-data">__DATA__</script>
<script>__JS__</script>
<script>__JS2__</script>
</body>
</html>
"""
_PAGE_RE = re.compile(r"__(TITLE|SUBTITLE|DATE|NAV|MODULES|DATA|CSS|JS|VARS|VARSBTN|POLISH|NAVCSS|HEADJS|HEADJS2|JS2|V6CSS)__")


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
    return ('<div class="var-bar" id="varsBar"><span class="var-title">VARS</span>' + items +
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
        "DATA": data, "CSS": _FONT_FACE_CSS + BASE_CSS + size_css, "JS": BASE_JS, "VARS": _vars_html(variables),
        "POLISH": POLISH_CSS, "NAVCSS": NAV_CSS, "HEADJS": HEAD_SCRIPT, "HEADJS2": HEAD_SCRIPT_VARS, "JS2": EXTRA_JS + "\n" + CP_JS, "V6CSS": V6_CSS + CP_CSS,
        "VARSBTN": VARS_TOGGLE_BTN if variables else "",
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
    title = h1.get_text(strip=True) if h1 else "NOTE-FORGE"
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
        raise ValueError("No NOTE-FORGE content found in this file.")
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
    """Copy the current on-disk file to  .NOTE-FORGE-backups/<name>.<timestamp>.html
    and prune to the newest BACKUP_KEEP copies of THIS file."""
    p = Path(path)
    if not p.is_file():
        return
    bdir = p.parent / ".NOTE-FORGE-backups"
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
/* ── UI refresh: Apple-Notes-like surfaces. Colours are unchanged (G palette);
      only radii, spacing, hairlines, hover/focus/pressed states and type are new. ── */
QWidget {{ background-color:{G['bg']}; color:{G['text']};
    font-family:'SF Pro Text','-apple-system','Inter','Segoe UI Variable Text','Segoe UI','Helvetica Neue',sans-serif;
    font-size:13px; }}
QLabel {{ background:transparent; }}

/* Buttons: softer corners, flat hairline, clear hover / pressed / focus */
QPushButton {{ background-color:{G['bg3']}; color:{G['muted']}; border:1px solid {G['border']};
    border-radius:9px; padding:7px 15px; font-size:12px; font-weight:500; }}
QPushButton:hover {{ background-color:{G['border']}; color:{G['text']}; border-color:{G['border2']}; }}
QPushButton:pressed {{ background-color:{G['bg']}; }}
QPushButton:focus {{ border-color:{G['accent']}; }}
QPushButton:disabled {{ color:{G['dim']}; background-color:{G['bg2']}; border-color:{G['border']}; }}
/* "ghost" = quiet toolbar action (no visible box until hovered) */
QPushButton[ghost="true"] {{ background-color:transparent; border:1px solid transparent; color:{G['muted']}; }}
QPushButton[ghost="true"]:hover {{ background-color:rgba(255,255,255,0.06); color:{G['text']}; }}
QPushButton[ghost="true"]:pressed {{ background-color:rgba(255,255,255,0.03); }}
QPushButton#btnPrimary {{ color:{G['accent']}; border-color:rgba(124,106,247,0.45); background-color:rgba(124,106,247,0.10); }}
QPushButton#btnPrimary:hover {{ background-color:rgba(124,106,247,0.20); border-color:{G['accent']}; }}
QPushButton#btnGreen {{ color:{G['green']}; border-color:rgba(52,211,153,0.40); background-color:rgba(52,211,153,0.09); }}
QPushButton#btnGreen:hover {{ background-color:rgba(52,211,153,0.18); border-color:{G['green']}; }}
QPushButton#btnGreen:disabled, QPushButton#btnPrimary:disabled {{ color:{G['dim']}; border-color:{G['border']}; background:{G['bg2']}; }}
QPushButton#btnDanger {{ color:{G['red']}; border-color:rgba(251,113,133,0.40); background-color:rgba(251,113,133,0.09); }}
QPushButton#btnDanger:hover {{ background-color:rgba(251,113,133,0.18); border-color:{G['red']}; }}
QPushButton#btnDanger:disabled {{ color:{G['dim']}; border-color:{G['border']}; background:{G['bg2']}; }}

/* Lists / trees: rounded, borderless rows (Notes-style selection pills) */
QTreeWidget {{ background-color:{G['bg2']}; border:1px solid {G['border']}; border-radius:10px; outline:none; padding:6px; }}
QTreeWidget#sidebarTree {{ background-color:{G['bg']}; border:1px solid {G['border']}; border-radius:10px; padding:4px; }}
QTreeWidget#sidebarTree:focus {{ border-color:rgba(124,106,247,0.55); }}
QTreeWidget::item {{ padding:6px 8px; border:none; border-radius:7px; margin:1px 0; }}
QTreeWidget::item:hover {{ background-color:rgba(255,255,255,0.045); }}
QTreeWidget::item:selected {{ background-color:rgba(124,106,247,0.20); color:{G['text']}; }}
QTreeWidget::item:selected:!active {{ background-color:rgba(124,106,247,0.12); }}

/* Inputs: pill / rounded, hover hint, focus ring in accent */
QLineEdit, QPlainTextEdit {{ background-color:{G['bg3']}; border:1px solid {G['border']}; border-radius:9px;
    padding:8px 12px; selection-background-color:rgba(124,106,247,0.38); }}
QLineEdit {{ min-height:20px; }}
QLineEdit:hover, QPlainTextEdit:hover {{ border-color:{G['border2']}; }}
QLineEdit:focus, QPlainTextEdit:focus {{ border:1px solid {G['accent']}; background-color:{G['bg2']}; }}
QLineEdit#searchBox {{ border-radius:15px; padding:6px 14px; background-color:{G['bg3']}; }}
QComboBox {{ background-color:{G['bg3']}; border:1px solid {G['border']}; border-radius:9px; padding:6px 12px; min-width:120px; }}
QComboBox:hover {{ border-color:{G['border2']}; }}
QComboBox:focus {{ border:1px solid {G['accent']}; }}
QComboBox::drop-down {{ border:none; width:22px; }}
QComboBox QAbstractItemView {{ background-color:{G['bg3']}; border:1px solid {G['border2']}; border-radius:8px; padding:4px;
    outline:none; selection-background-color:rgba(124,106,247,0.25); selection-color:{G['text']}; }}

/* Tabs: segmented pills over a hairline instead of boxed tabs */
QTabWidget::pane {{ border:none; border-top:1px solid {G['border']}; background-color:transparent; top:-1px; }}
QTabWidget::tab-bar {{ left:2px; }}
QTabBar::tab {{ background-color:transparent; color:{G['muted']}; padding:7px 16px; margin:0 4px 8px 0;
    border:none; border-radius:8px; font-size:12px; font-weight:500; }}
QTabBar::tab:selected {{ color:{G['text']}; background-color:{G['bg3']}; }}
QTabBar::tab:hover:!selected {{ color:{G['text']}; background-color:rgba(255,255,255,0.05); }}

/* Slim, quiet scrollbars */
QScrollBar:vertical {{ background:transparent; width:12px; margin:2px; }}
QScrollBar::handle:vertical {{ background:{G['border2']}; border-radius:4px; min-height:28px; margin:0 2px; }}
QScrollBar::handle:vertical:hover {{ background:{G['dim']}; }}
QScrollBar::handle:vertical:pressed {{ background:{G['accent']}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height:0px; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background:transparent; }}
QScrollBar:horizontal {{ background:transparent; height:12px; margin:2px; }}
QScrollBar::handle:horizontal {{ background:{G['border2']}; border-radius:4px; min-width:28px; margin:2px 0; }}
QScrollBar::handle:horizontal:hover {{ background:{G['dim']}; }}
QScrollBar::handle:horizontal:pressed {{ background:{G['accent']}; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width:0px; }}
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{ background:transparent; }}

QGroupBox {{ border:1px solid {G['border']}; border-radius:12px; margin-top:16px; font-size:11px; color:{G['muted']}; padding:14px 12px 10px 12px; }}
QGroupBox::title {{ subcontrol-origin:margin; left:14px; padding:0 6px; background-color:{G['bg2']}; }}
QDialog {{ background-color:{G['bg2']}; }}
QMenu {{ background-color:{G['bg3']}; border:1px solid {G['border2']}; border-radius:10px; padding:6px; }}
QMenu::item {{ padding:7px 20px; border-radius:6px; }}
QMenu::item:selected {{ background-color:rgba(124,106,247,0.20); color:{G['text']}; }}
QMenu::separator {{ height:1px; background:{G['border']}; margin:5px 8px; }}
QTableWidget {{ background-color:{G['bg2']}; border:1px solid {G['border']}; border-radius:10px; gridline-color:{G['border']}; }}
QTableWidget::item {{ padding:6px 8px; }}
QTableWidget::item:selected {{ background-color:rgba(124,106,247,0.20); color:{G['text']}; }}
QHeaderView::section {{ background-color:{G['bg3']}; color:{G['muted']}; border:none; border-bottom:1px solid {G['border']}; padding:7px 10px; font-size:11px; font-weight:600; }}
QToolTip {{ background:{G['bg3']}; color:{G['text']}; border:1px solid {G['border2']}; border-radius:6px; padding:5px 8px; }}

/* ── Detail pass: structural borders, rules, badges (palette unchanged) ── */
QFrame#accentRule {{ border:none; min-height:2px; max-height:2px;
    background:qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 {G['accent']}, stop:0.45 {G['teal']}, stop:1 rgba(94,234,212,0)); }}
QFrame#hairRule {{ border:none; min-height:1px; max-height:1px; background:{G['border']}; }}
QFrame#fadeRule {{ border:none; min-height:1px; max-height:1px;
    background:qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 {G['accent']}, stop:0.35 {G['border2']}, stop:1 rgba(46,53,72,0)); }}
QFrame#vsep {{ border:none; min-width:1px; max-width:1px; min-height:18px; max-height:18px; background:{G['border2']}; margin:0 3px; }}
QFrame#card {{ background-color:{G['bg2']}; border:1px solid {G['border']}; border-radius:12px; }}
QFrame#card QLabel {{ background:transparent; border:none; }}
QLabel#brandMark {{ background-color:rgba(124,106,247,0.14); color:{G['accent']}; border:1px solid rgba(124,106,247,0.50);
    border-radius:9px; font-size:16px; min-width:32px; max-width:32px; min-height:32px; max-height:32px; }}
QLabel#verChip {{ background-color:{G['bg3']}; color:{G['muted']}; border:1px solid {G['border2']}; border-radius:7px;
    padding:1px 7px; font-size:10px; font-weight:600; }}
QLabel#statusPill {{ background-color:{G['bg3']}; color:{G['muted']}; border:1px solid {G['border']}; border-radius:10px;
    padding:2px 12px; font-size:12px; }}
QLabel#kbd {{ background-color:{G['bg2']}; color:{G['muted']}; border:1px solid {G['border2']}; border-bottom:2px solid {G['border2']};
    border-radius:6px; padding:2px 8px; font-size:11px; }}
QLabel#kbdText {{ color:{G['dim']}; font-size:11px; }}
QLabel#emptyRing {{ background-color:{G['bg2']}; color:{G['border2']}; border:1px dashed {G['border2']}; border-radius:44px;
    font-size:38px; min-width:88px; max-width:88px; min-height:88px; max-height:88px; }}
QLabel#panelTitle {{ font-size:22px; font-weight:600; border:none; border-left:4px solid {G['accent']}; padding-left:12px; }}
QLabel#listHdr {{ color:{G['dim']}; font-size:11px; font-weight:600; margin-top:10px; padding-bottom:6px; border-bottom:1px solid {G['border']}; }}
QTabBar::tab:selected {{ border:1px solid {G['border2']}; border-bottom:2px solid {G['accent']}; }}
QDialog QLabel#dlgTitle {{ font-size:18px; font-weight:600; border-left:4px solid {G['accent']}; padding-left:11px; }}

/* ── Forge pass: tonal depth, lit button edges, state colour. Same palette, same metrics. ── */
QPushButton {{ background-color:qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #1f2434, stop:1 {G['bg3']}); }}
QPushButton#btnPrimary {{ background-color:qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 rgba(124,106,247,0.24), stop:1 rgba(124,106,247,0.08));
    border-bottom-color:rgba(124,106,247,0.85); }}
QPushButton#btnGreen {{ background-color:qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 rgba(52,211,153,0.22), stop:1 rgba(52,211,153,0.07));
    border-bottom-color:rgba(52,211,153,0.80); }}
QPushButton#btnDanger {{ background-color:qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 rgba(251,113,133,0.22), stop:1 rgba(251,113,133,0.07));
    border-bottom-color:rgba(251,113,133,0.80); }}
QTabBar::tab:selected {{ background-color:qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 rgba(124,106,247,0.18), stop:1 {G['bg3']}); }}
QFrame#card {{ background-color:qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #161a25, stop:1 {G['bg2']}); }}
QGroupBox::title {{ color:{G['accent']}; }}
QLabel#brandMark {{ background-color:qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 rgba(124,106,247,0.36), stop:1 rgba(94,234,212,0.14));
    border:1px solid rgba(124,106,247,0.70); }}
QLabel#heroMark {{ background-color:qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 rgba(124,106,247,0.30), stop:1 rgba(94,234,212,0.10));
    color:{G['text']}; border:1px solid rgba(124,106,247,0.60); border-radius:18px; font-size:30px;
    min-width:68px; max-width:68px; min-height:68px; max-height:68px; }}
QLabel#taglinePill {{ background-color:{G['bg2']}; color:{G['muted']}; border:1px solid {G['border']}; border-radius:14px;
    padding:5px 18px; font-size:13px; }}
QLabel#hdrChip {{ border-radius:9px; font-size:16px; font-weight:600;
    min-width:34px; max-width:34px; min-height:34px; max-height:34px; }}
QLabel#panelTitle {{ border:none; padding-left:0px; }}
QLabel#statusPill[state="dirty"] {{ color:{G['yellow']}; background-color:rgba(251,191,36,0.08); border-color:rgba(251,191,36,0.50); }}

/* ── V18 detail pass: footer plate, breadcrumbs, dialog chips, tooltips, branch gutter. Palette unchanged. ── */
QFrame#footer {{ background-color:qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #12151d, stop:1 {G['bg']});
    border:none; border-top:1px solid {G['border']}; }}
QFrame#footer QLabel {{ background:transparent; border:none; }}
QLabel#footPath {{ color:{G['muted']}; font-size:11px; }}
QLabel#footStat {{ color:{G['dim']}; font-size:11px; }}
QLabel#footState {{ font-size:11px; font-weight:600; }}
QLabel#crumb {{ background-color:{G['bg2']}; color:{G['muted']}; border:1px solid {G['border']}; border-left:3px solid {G['accent']};
    border-radius:8px; padding:5px 12px; font-size:12px; }}
QLabel#dlgChip {{ background-color:rgba(124,106,247,0.12); color:{G['accent']}; border:1px solid rgba(124,106,247,0.50);
    border-radius:9px; font-size:15px; min-width:30px; max-width:30px; min-height:30px; max-height:30px; }}
QToolTip {{ border-left:3px solid {G['accent']}; }}
QWidget#dlgHdr {{ background:transparent; }}
QDialog QWidget#dlgHdr QLabel#dlgTitle {{ border:none; padding-left:0px; }}
QMessageBox QPushButton, QDialogButtonBox QPushButton {{ min-width:84px; }}
QTreeView::branch {{ background:transparent; }}
QTabBar::tab:!selected {{ border-bottom:2px solid transparent; }}
QPlainTextEdit:read-only {{ color:{G['muted']}; }}

/* ── V19 detail pass: document plate, action tray, id chips, stat strip, list frames, spec strip.
      Same palette, same weights (400/500/600); every raised surface = 1px border first, then a soft top highlight. ── */
QFrame#docPlate {{ background-color:qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #171b26, stop:1 {G['bg2']});
    border:1px solid {G['border']}; border-radius:12px; }}
QFrame#docPlate QLabel {{ background:transparent; border:none; }}
QLabel#docTitle {{ font-size:14px; font-weight:600; color:{G['text']}; }}
QLabel#docSub {{ font-size:11px; color:{G['muted']}; }}
QLabel#docDot {{ font-size:11px; }}
QFrame#tray {{ background-color:{G['bg']}; border:1px solid {G['border']}; border-radius:12px; }}
QFrame#tray QPushButton {{ padding:6px 12px; }}
QLabel#idChip {{ background-color:{G['bg2']}; color:{G['muted']}; border:1px solid {G['border2']}; border-radius:7px;
    padding:3px 10px; font-size:11px; }}
QFrame#statStrip {{ background-color:{G['bg2']}; border:1px solid {G['border']}; border-radius:9px; }}
QFrame#statStrip QLabel {{ background:transparent; border:none; font-size:11px; }}
QLabel#stripKey {{ color:{G['dim']}; }}
QLabel#stripVal {{ color:{G['muted']}; font-weight:600; }}
QLabel#stripMode {{ color:{G['muted']}; font-weight:500; }}
QLabel#listCount {{ color:{G['dim']}; font-size:11px; margin-top:10px; padding-bottom:6px; border-bottom:1px solid {G['border']}; }}
QTreeWidget#subList {{ background-color:{G['bg2']}; border:1px solid {G['border']}; border-radius:10px; padding:4px; }}
QTreeWidget#subList::item {{ padding:7px 8px; margin:0; border-radius:0; }}
QTreeWidget#subList::item:hover {{ background-color:rgba(255,255,255,0.03); }}
QFrame#specStrip {{ background-color:{G['bg2']}; border:1px solid {G['border']}; border-radius:12px; }}
QFrame#specStrip QLabel {{ background:transparent; border:none; }}
QLabel#specGlyph {{ font-size:15px; }}
QLabel#specTitle {{ font-size:12px; font-weight:600; color:{G['text']}; }}
QLabel#specDesc {{ font-size:11px; color:{G['dim']}; }}
QTreeWidget#sidebarTree::branch:selected:has-children:open, QTreeWidget#sidebarTree::branch:selected:has-children:closed,
QTreeWidget#sidebarTree::branch:selected:!has-children, QTreeWidget#sidebarTree::branch:selected {{ background:{G['bg']}; }}
QDialog QTableWidget {{ alternate-background-color:{G['bg3']}; }}
QTabBar::tab:selected:hover {{ border-color:{G['accent']}; border-bottom:2px solid {G['accent']}; }}
QPushButton:checked {{ border-color:rgba(124,106,247,0.55); }}

/* ── V21 pass: state polish only. Same palette, same metrics; later rules refine, never replace, the ones above. ── */
QPushButton:hover {{ background-color:qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #283049, stop:1 {G['border']}); }}
QPushButton:pressed {{ background-color:qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 {G['bg']}, stop:1 #151925); }}
QPushButton:default {{ border-color:rgba(124,106,247,0.55); }}
QPushButton[ghost="true"]:hover {{ background-color:rgba(255,255,255,0.07); }}
QPushButton#btnPrimary:pressed {{ background-color:rgba(124,106,247,0.30); }}
QPushButton#btnGreen:pressed {{ background-color:rgba(52,211,153,0.26); }}
QPushButton#btnDanger:pressed {{ background-color:rgba(251,113,133,0.26); }}

QTreeWidget#sidebarTree::item:hover:!selected {{ background-color:rgba(255,255,255,0.05); }}
QTreeWidget#sidebarTree::item:selected {{ background-color:qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 rgba(124,106,247,0.30), stop:1 rgba(124,106,247,0.08)); }}
QTreeWidget#sidebarTree::item:selected:!active {{ background-color:rgba(124,106,247,0.14); }}
QTreeWidget#subList::item:selected {{ background-color:rgba(124,106,247,0.16); }}

QLineEdit:focus, QPlainTextEdit:focus {{ selection-background-color:rgba(124,106,247,0.45); }}
QLineEdit#searchBox:hover {{ border-color:{G['border2']}; }}
QLineEdit#searchBox:focus {{ border:1px solid {G['accent']}; background-color:{G['bg2']}; }}
QComboBox:on {{ border:1px solid {G['accent']}; }}

QTabBar::tab:hover:!selected {{ border-bottom:2px solid rgba(124,106,247,0.40); }}

QScrollBar::handle:vertical {{ background:qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 {G['border2']}, stop:1 #3a4259); }}
QScrollBar::handle:horizontal {{ background:qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 {G['border2']}, stop:1 #3a4259); }}
QScrollBar::handle:vertical:hover, QScrollBar::handle:horizontal:hover {{ background:rgba(124,106,247,0.60); }}
QScrollBar::handle:vertical:pressed, QScrollBar::handle:horizontal:pressed {{ background:{G['accent']}; }}

QMenu {{ background-color:qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #1e2332, stop:1 {G['bg3']}); }}
QMenu::item:selected {{ background-color:qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 rgba(124,106,247,0.32), stop:1 rgba(124,106,247,0.10)); }}
QMenu::item:disabled {{ color:{G['dim']}; }}
QToolTip {{ padding:6px 10px; border-radius:8px; }}

QFrame#card, QFrame#docPlate {{ border-top-color:#2c3348; }}
QFrame#tray {{ background-color:qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #10131a, stop:1 {G['bg']}); }}
QFrame#statStrip, QFrame#specStrip {{ background-color:qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #161a25, stop:1 {G['bg2']}); }}
QLabel#verChip {{ color:{G['accent']}; background-color:rgba(124,106,247,0.10); border-color:rgba(124,106,247,0.40); }}
QLabel#statusPill {{ background-color:qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #1f2434, stop:1 {G['bg3']}); }}
QLabel#statusPill[state="dirty"] {{ background-color:rgba(251,191,36,0.08); }}
QLabel#crumb {{ background-color:qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 rgba(124,106,247,0.10), stop:1 {G['bg2']}); }}
QLabel#kbd {{ background-color:qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #1a1e2a, stop:1 {G['bg2']}); }}
QTableWidget::item:hover {{ background-color:rgba(255,255,255,0.04); }}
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


def _rule(kind: str = "hairRule") -> QFrame:
    """Thin decorative divider (objectName picks the look in STYLESHEET)."""
    f = QFrame()
    f.setObjectName(kind)
    f.setFixedHeight(2 if kind == "accentRule" else 1)
    f.setFrameShape(QFrame.Shape.NoFrame)
    return f


def _vsep() -> QFrame:
    f = QFrame()
    f.setObjectName("vsep")
    f.setFrameShape(QFrame.Shape.NoFrame)
    return f


def _mono(size: int) -> QFont:
    f = QFont("JetBrains Mono", size)
    f.setStyleHint(QFont.StyleHint.Monospace)
    return f


# ═════════════════════════════════════════════════════════════════════
#  FORGE DETAILS  (decorative only: lit corners, dot-grid backdrop, tree rails)
# ═════════════════════════════════════════════════════════════════════
KIND_ROLE = int(Qt.ItemDataRole.UserRole) + 1      # sidebar item kind: "module" / "section" / "entry"
_HDR_GLYPH = {"Module": ("▣", G["accent"]), "Section": ("▸", G["teal"]), "Entry": ("›", G["green"])}


def _rgba(hexcolor: str, a: float) -> str:
    c = QColor(hexcolor)
    return f"rgba({c.red()},{c.green()},{c.blue()},{a})"


def _corner_path(corner: int, rect: QRectF, radius: float, arm: float) -> QPainterPath:
    """Open L-shaped path hugging one rounded corner (0 top-left, 1 top-right, 2 bottom-right, 3 bottom-left)."""
    l, t, r, b = rect.left(), rect.top(), rect.right(), rect.bottom()
    d = 2 * radius
    pth = QPainterPath()
    if corner == 0:
        pth.moveTo(l, t + arm)
        pth.lineTo(l, t + radius)
        pth.arcTo(QRectF(l, t, d, d), 180, -90)
        pth.lineTo(l + arm, t)
    elif corner == 1:
        pth.moveTo(r, t + arm)
        pth.lineTo(r, t + radius)
        pth.arcTo(QRectF(r - d, t, d, d), 0, 90)
        pth.lineTo(r - arm, t)
    elif corner == 2:
        pth.moveTo(r, b - arm)
        pth.lineTo(r, b - radius)
        pth.arcTo(QRectF(r - d, b - d, d, d), 0, -90)
        pth.lineTo(r - arm, b)
    else:
        pth.moveTo(l, b - arm)
        pth.lineTo(l, b - radius)
        pth.arcTo(QRectF(l, b - d, d, d), 180, 90)
        pth.lineTo(l + arm, b)
    return pth


def _draw_corners(p: QPainter, widget_rect, radius: float, arm: float, colors, alpha: int = 255, width: float = 1.6):
    """Light up the corners of a rounded box. colors = (TL, TR, BR, BL); None skips a corner."""
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setBrush(Qt.BrushStyle.NoBrush)
    rect = QRectF(widget_rect).adjusted(0.5, 0.5, -0.5, -0.5)      # sit exactly on the 1px border
    for i, col in enumerate(colors):
        if not col:
            continue
        c = QColor(col)
        c.setAlpha(alpha)
        p.setPen(QPen(c, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawPath(_corner_path(i, rect, radius - 0.5, arm))
    p.restore()


def _draw_ruler(p: QPainter, rect, edge: str = "bottom", step: int = 8, tall: int = 8,
                color: str | None = None, accent: str | None = None, strength: float = 1.0):
    """Measuring-tape ticks along one edge that fade out left to right (decorative)."""
    color = color or G["border2"]                  # V22: resolved at paint time so the theme can change
    accent = accent or G["accent"]
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
    w = max(1, rect.width())
    for n, x in enumerate(range(0, w, step)):
        major, mid = n % 8 == 0, n % 4 == 0
        ln = tall if major else (round(tall * 0.62) if mid else round(tall * 0.34))
        fade = max(0.0, 1.0 - x / w)
        c = QColor(accent if major else color)
        c.setAlpha(int((170 if major else 105) * fade * strength))
        p.setPen(QPen(c, 1))
        xx = rect.left() + x
        if edge == "bottom":
            p.drawLine(xx, rect.bottom() - 1, xx, rect.bottom() - 1 - ln)
        else:
            p.drawLine(xx, rect.top(), xx, rect.top() + ln)
    p.restore()


class RulerStrip(QWidget):
    """Thin ruler used under panel headings; ticks take the heading's colour."""

    def __init__(self, color: str = G["accent"], parent=None):
        super().__init__(parent)
        self._color = color
        self.setFixedHeight(9)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, _ev):
        p = QPainter(self)
        _draw_ruler(p, self.rect(), "top", step=8, tall=8, accent=self._color)


class TopBar(QFrame):
    """Top bar (styled by QSS) with a faint ruler along its bottom edge."""

    def paintEvent(self, ev):
        super().paintEvent(ev)
        p = QPainter(self)
        _draw_ruler(p, self.rect(), "bottom", step=8, tall=9, strength=0.9)
        _lg = QLinearGradient(0, 0, self.width(), 0)                # V21: lit edge under the bar
        _c0, _c1, _c2 = QColor(G["accent"]), QColor(G["teal"]), QColor(G["teal"])
        _c0.setAlpha(160)
        _c1.setAlpha(95)
        _c2.setAlpha(0)
        _lg.setColorAt(0.0, _c0)
        _lg.setColorAt(0.4, _c1)
        _lg.setColorAt(1.0, _c2)
        p.fillRect(QRectF(0, self.height() - 1, self.width(), 1), QBrush(_lg))
        p.setPen(QColor(255, 255, 255, 14))                      # V19: 1px top edge light
        p.drawLine(0, 0, self.width(), 0)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)        # V19: two bolts in the bar's outer corners
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(G["border2"]))
        for x in (7, self.width() - 7):
            p.drawEllipse(QPointF(x, 8), 1.7, 1.7)


class CornerOverlay(QWidget):
    """Transparent overlay on an editor: lit corner brackets that brighten while the editor has focus."""

    def __init__(self, host: QWidget, radius: float = 10, arm: float = 16, colors=None):
        super().__init__(host)
        self._host, self._radius, self._arm = host, radius, arm
        self._colors = colors or (G["accent"], None, G["teal"], None)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        host.installEventFilter(self)
        self._fit()

    def _fit(self):
        self.setGeometry(self._host.rect())
        self.raise_()
        self.show()

    def eventFilter(self, obj, ev):
        t = ev.type()
        if t in (QEvent.Type.Resize, QEvent.Type.Show):
            self._fit()
        elif t in (QEvent.Type.FocusIn, QEvent.Type.FocusOut):
            self.update()
        return False

    def paintEvent(self, _ev):
        p = QPainter(self)
        hot = self._host.hasFocus()
        _draw_corners(p, self.rect(), self._radius, self._arm + (10 if hot else 0), self._colors,
                      alpha=245 if hot else 175, width=1.9 if hot else 1.5)


class ForgeDialog(QDialog):
    """Dialog base: accent edge on top and registration corners (decorative only)."""

    def paintEvent(self, ev):
        super().paintEvent(ev)
        p = QPainter(self)
        g = QLinearGradient(0, 0, self.width(), 0)
        a, t, z = QColor(G["accent"]), QColor(G["teal"]), QColor(G["teal"])
        z.setAlpha(0)
        g.setColorAt(0.0, a)
        g.setColorAt(0.5, t)
        g.setColorAt(1.0, z)
        p.fillRect(QRectF(0, 0, self.width(), 2), QBrush(g))
        _draw_corners(p, QRectF(self.rect()).adjusted(9, 11, -9, -9), 10, 18, (G["accent"], None, G["teal"], None), alpha=150)


def _dlg_header(glyph: str, text: str) -> QWidget:
    box = QWidget()
    box.setObjectName("dlgHdr")
    row = QHBoxLayout(box)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(12)
    chip = QLabel(glyph)
    chip.setObjectName("dlgChip")
    chip.setAlignment(Qt.AlignmentFlag.AlignCenter)
    t = QLabel(text)
    t.setObjectName("dlgTitle")
    row.addWidget(chip)
    row.addWidget(t)
    row.addStretch()
    return box


def extra_css() -> str:
    """Chevron arrows for combo boxes and the outline tree (PNG files written to the temp folder).
    Needs a running QApplication; if anything fails the UI simply keeps the default arrows."""
    try:
        d = Path(tempfile.gettempdir()) / "note-forge-ui"
        d.mkdir(exist_ok=True)

        def chev(name: str, kind: str, color: str):
            for scale, suffix in ((1, ""), (2, "@2x")):
                img = QImage(12 * scale, 12 * scale, QImage.Format.Format_ARGB32)
                img.fill(0)
                p = QPainter(img)
                p.setRenderHint(QPainter.RenderHint.Antialiasing)
                p.setPen(QPen(QColor(color), 1.6 * scale, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                pts = ((2.5, 4.5), (6, 8), (9.5, 4.5)) if kind == "down" else ((4.5, 2.5), (8, 6), (4.5, 9.5))
                p.drawLine(QPointF(pts[0][0] * scale, pts[0][1] * scale), QPointF(pts[1][0] * scale, pts[1][1] * scale))
                p.drawLine(QPointF(pts[1][0] * scale, pts[1][1] * scale), QPointF(pts[2][0] * scale, pts[2][1] * scale))
                p.end()
                img.save(str(d / f"{name}{suffix}.png"))
            return (d / f"{name}.png").as_posix()

        sfx = "_light" if THEME["name"] == "light" else ""      # V22: separate files per theme (Qt caches by path)
        down, right = chev("chev_down" + sfx, "down", G["muted"]), chev("chev_right" + sfx, "right", G["muted"])
        return f"""
QComboBox::drop-down {{ border:none; border-left:1px solid {G['border']}; width:24px; }}
QComboBox::down-arrow {{ image:url("{down}"); width:12px; height:12px; }}
QTreeView::branch:has-children:closed {{ image:url("{right}"); }}
QTreeView::branch:has-children:open {{ image:url("{down}"); }}
"""
    except Exception:
        return ""


def _make_palette() -> QPalette:
    pal = QPalette()
    for role, key in ((QPalette.ColorRole.Window, "bg"), (QPalette.ColorRole.WindowText, "text"),
                      (QPalette.ColorRole.Base, "bg2"), (QPalette.ColorRole.AlternateBase, "bg3"),
                      (QPalette.ColorRole.Text, "text"), (QPalette.ColorRole.Button, "bg3"),
                      (QPalette.ColorRole.ButtonText, "text"), (QPalette.ColorRole.Highlight, "accent"),
                      (QPalette.ColorRole.HighlightedText, "bg")):
        pal.setColor(role, QColor(G[key]))
    if THEME["name"] == "light":
        pal.setColor(QPalette.ColorRole.HighlightedText, QColor("#ffffff"))
    return pal


def apply_theme(name: str) -> None:
    """V22: switch the application-wide parts (live palette G, QPalette, stylesheet). STYLESHEET itself stays the
    original dark text; the light one is derived from it, so dark is always exactly what V21 shipped."""
    name = "light" if name == "light" else "dark"
    THEME["name"] = name
    G.update(G_LIGHT if name == "light" else G_DARK)
    app = QApplication.instance()
    if app is not None:
        app.setPalette(_make_palette())
        app.setStyleSheet(retheme(STYLESHEET, name) + extra_css())


def _mix(a: str, b: str, t: float) -> QColor:
    ca, cb = QColor(a), QColor(b)
    return QColor(round(ca.red() + (cb.red() - ca.red()) * t), round(ca.green() + (cb.green() - ca.green()) * t),
                  round(ca.blue() + (cb.blue() - ca.blue()) * t), round(ca.alpha() + (cb.alpha() - ca.alpha()) * t))


class ThemeSwitch(QAbstractButton):
    """V22: sun / moon switch for the top bar.  OFF = the original dark theme, ON = the light theme."""
    W, H = 62, 30

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setFixedSize(self.W, self.H)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setAccessibleName("Light theme")
        self._t = 0.0                                          # 0 = dark / moon, 1 = light / sun
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(240)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._set_t)
        self.toggled.connect(self._on_toggled)
        self._retip()

    def _retip(self):
        self.setToolTip("Light theme is on  -  click to go back to dark   (Ctrl+Shift+T)" if self.isChecked()
                        else "Switch to the light theme   (Ctrl+Shift+T)")

    def _set_t(self, v):
        self._t = float(v)
        self.update()

    def _on_toggled(self, on: bool):
        self._anim.stop()
        self._anim.setStartValue(self._t)
        self._anim.setEndValue(1.0 if on else 0.0)
        self._anim.start()
        self._retip()

    def set_state(self, on: bool):
        """Follow the active theme without emitting toggled (used when the theme is set from code)."""
        self.blockSignals(True)
        self.setChecked(on)
        self.blockSignals(False)
        self._anim.stop()
        self._t = 1.0 if on else 0.0
        self._retip()
        self.update()

    def sizeHint(self):
        return QSize(self.W, self.H)

    def paintEvent(self, _ev):
        t, W, H = self._t, float(self.W), float(self.H)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        track = QRectF(0.5, 0.5, W - 1, H - 1)
        rad = (H - 1) / 2
        g = QLinearGradient(0, 0, 0, H)                        # sky: night plate -> pale daylight
        g.setColorAt(0, _mix("#262d48", "#efeaff", t))
        g.setColorAt(1, _mix("#141826", "#d6e8ff", t))
        p.setPen(QPen(_mix("#3a4259", "#b9c2dc", t), 1.0))
        p.setBrush(g)
        p.drawRoundedRect(track, rad, rad)
        p.setPen(Qt.PenStyle.NoPen)
        star = QColor("#c9c2ff")                               # a few stars that fade out in daylight
        for x, y, r in ((38, 9, 1.0), (47, 17, 0.8), (33, 20, 0.7), (51, 8, 0.7)):
            star.setAlphaF(0.85 * (1 - t))
            p.setBrush(star)
            p.drawEllipse(QPointF(x, y), r, r)
        cloud = QColor("#ffffff")                              # a soft cloud that fades in with daylight
        cloud.setAlphaF(0.95 * t)
        p.setBrush(cloud)
        for x, y, w, h in ((16, 21, 11, 5), (21, 18, 8, 6), (12, 19, 6, 4)):
            p.drawEllipse(QPointF(x, y), w / 2, h / 2)
        kd = H - 8.0                                           # knob
        cx = 4 + kd / 2 + t * (W - 8 - kd)
        cy = H / 2
        sh = QColor(0, 0, 0)
        sh.setAlphaF(0.07)
        p.setBrush(sh)
        p.drawEllipse(QPointF(cx, cy + 1.2), kd / 2, kd / 2)
        kg = QLinearGradient(cx, cy - kd / 2, cx, cy + kd / 2)
        kg.setColorAt(0, _mix("#d9d3ff", "#ffffff", t))
        kg.setColorAt(1, _mix("#b1a6ff", "#ffeec8", t))
        p.setPen(QPen(_mix("#8d80f0", "#f0c36a", t), 1.0))
        p.setBrush(kg)
        p.drawEllipse(QPointF(cx, cy), kd / 2 - 0.5, kd / 2 - 0.5)
        p.setPen(Qt.PenStyle.NoPen)
        if t < 1.0:                                            # moon (crescent)
            p.setOpacity(1 - t)
            rm = kd * 0.27
            moon = QPainterPath()
            moon.addEllipse(QPointF(cx, cy), rm, rm)
            bite = QPainterPath()
            bite.addEllipse(QPointF(cx + rm * 0.55, cy - rm * 0.38), rm * 0.88, rm * 0.88)
            p.setBrush(QColor("#4a3fb0"))
            p.drawPath(moon.subtracted(bite))
        if t > 0.0:                                            # sun (disc + 8 rays)
            p.setOpacity(t)
            p.setBrush(QColor("#f59e0b"))
            p.drawEllipse(QPointF(cx, cy), kd * 0.17, kd * 0.17)
            p.setPen(QPen(QColor("#f59e0b"), 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.save()
            p.translate(cx, cy)
            for _i in range(8):
                p.drawLine(QPointF(0, -kd * 0.27), QPointF(0, -kd * 0.36))
                p.rotate(45)
            p.restore()
        p.setOpacity(1.0)
        if self.hasFocus() or self.underMouse():               # keyboard focus ring / hover hint
            ring = QColor(G["accent"])
            ring.setAlpha(230 if self.hasFocus() else 120)
            p.setPen(QPen(ring, 1.6))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(track.adjusted(1, 1, -1, -1), rad - 1, rad - 1)


class ForgeBackdrop(QWidget):
    """Quiet blueprint backdrop: faint dot grid that melts into the edges, plus a soft accent glow."""

    def __init__(self, glow: float = 1.0, parent=None):
        super().__init__(parent)
        self._glow = glow
        self._anchor = None

    def set_anchor(self, widget):
        """Widget (hero / empty-state glyph) that the dial rings are drawn around."""
        self._anchor = widget

    def paintEvent(self, _ev):
        w, h = self.width(), self.height()
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(G["bg"]))
        dot = QColor(G["border2"])
        dot.setAlpha(170)
        p.setPen(QPen(dot, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        step = 28
        for x in range(step // 2, w, step):
            for y in range(step // 2, h, step):
                p.drawPoint(x, y)
        cx, cy, rad = w / 2, h * 0.40, max(w, h) * 0.62
        vg = QRadialGradient(cx, cy, rad)                 # vignette: grid fades towards the window edge
        c0, c1, c2 = QColor(G["bg"]), QColor(G["bg"]), QColor(G["bg"])
        c0.setAlpha(0)
        c1.setAlpha(60)
        c2.setAlpha(255)
        vg.setColorAt(0.0, c0)
        vg.setColorAt(0.45, c1)
        vg.setColorAt(1.0, c2)
        p.fillRect(self.rect(), QBrush(vg))
        gl = QRadialGradient(cx, h * 0.36, max(w, h) * 0.42)
        g0, g1 = QColor(G["accent"]), QColor(G["accent"])
        g0.setAlpha(int(46 * self._glow))
        g1.setAlpha(0)
        gl.setColorAt(0.0, g0)
        gl.setColorAt(1.0, g1)
        p.fillRect(self.rect(), QBrush(gl))
        gl2 = QRadialGradient(w * 0.88, h * 0.94, max(w, h) * 0.34)    # V21: faint teal counter-glow
        t0, t1 = QColor(G["teal"]), QColor(G["teal"])
        t0.setAlpha(int(20 * self._glow))
        t1.setAlpha(0)
        gl2.setColorAt(0.0, t0)
        gl2.setColorAt(1.0, t1)
        p.fillRect(self.rect(), QBrush(gl2))
        self._paint_dial(p)
        self._paint_marks(p, w, h)

    def _paint_dial(self, p: QPainter):
        """Concentric rings and a gauge arc of ticks around the anchor widget."""
        a = self._anchor
        if a is None or not a.isVisible() or a.width() < 8:
            return
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setBrush(Qt.BrushStyle.NoBrush)
        c = QPointF(a.geometry().center())
        r = a.width() / 2 + 20
        acc, tl = QColor(G["accent"]), QColor(G["teal"])
        acc.setAlpha(85)
        p.setPen(QPen(acc, 1.0))
        p.drawEllipse(c, r, r)
        dash = QPen(QColor(G["border2"]), 1.0)
        dash.setDashPattern([2.0, 5.0])
        p.setPen(dash)
        p.drawEllipse(c, r + 18, r + 18)
        import math
        for i in range(-150, -29, 6):
            ang = math.radians(i)
            major = i % 30 == 0
            col = QColor(G["teal"] if major else G["border2"])
            col.setAlpha(150 if major else 170)
            p.setPen(QPen(col, 1.2 if major else 1.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            r1, r2 = r + 34, r + 34 + (8 if major else 4)
            p.drawLine(QPointF(c.x() + r1 * math.cos(ang), c.y() + r1 * math.sin(ang)),
                       QPointF(c.x() + r2 * math.cos(ang), c.y() + r2 * math.sin(ang)))
        p.setPen(Qt.PenStyle.NoPen)
        dot = QColor(G["accent"])
        dot.setAlpha(200)
        p.setBrush(dot)
        for sx in (-1, 1):
            p.drawEllipse(QPointF(c.x() + sx * (r + 18), c.y()), 2.6, 2.6)
        p.restore()

    @staticmethod
    def _paint_marks(p: QPainter, w: int, h: int):
        """Crop / registration marks in the four corners and a short tick at each edge centre."""
        p.save()
        m, ln = 16, 22
        cols = (G["accent"], G["border2"], G["teal"], G["border2"])
        for (x, y, dx, dy), col in zip(((m, m, 1, 1), (w - m, m, -1, 1), (w - m, h - m, -1, -1), (m, h - m, 1, -1)), cols):
            c = QColor(col)
            c.setAlpha(210 if col in (G["accent"], G["teal"]) else 170)
            p.setPen(QPen(c, 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(x, y, x + dx * ln, y)
            p.drawLine(x, y, x, y + dy * ln)
        t = QColor(G["border2"])
        t.setAlpha(160)
        p.setPen(QPen(t, 1.2))
        p.drawLine(w // 2, m, w // 2, m + 6)
        p.drawLine(w // 2, h - m, w // 2, h - m - 6)
        p.drawLine(m, h // 2, m + 6, h // 2)
        p.drawLine(w - m, h // 2, w - m - 6, h // 2)
        p.restore()


class ForgeCard(QFrame):
    """Form card (styled by QFrame#card) with two lit corners: top-left accent, bottom-right teal."""

    _tint = None

    def set_tint(self, color):
        """Light the corners in a module's colour (None = default accent / teal)."""
        self._tint = color
        self.update()

    def paintEvent(self, ev):
        super().paintEvent(ev)
        p = QPainter(self)
        a = self._tint or G["accent"]
        _draw_corners(p, self.rect(), 12, 22, (a, None, self._tint or G["teal"], None), alpha=230)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)      # rivets on the two quiet corners
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(G["border2"]))
        for x, y in ((self.width() - 9, 9), (9, self.height() - 9)):
            p.drawEllipse(QPointF(x, y), 1.8, 1.8)
        p.setPen(QColor(255, 255, 255, 12))                    # V19: soft top edge light
        p.drawLine(16, 1, self.width() - 16, 1)
        _draw_ruler(p, QRect(18, 0, max(1, self.width() - 36), self.height() - 4), "bottom", step=8, tall=5,
                    accent=self._tint or G["accent"], strength=0.55)


class HomeCard(QPushButton):
    """Home-screen card: two corners lit at rest, all four extend and brighten on hover / focus."""

    def __init__(self, color: str, parent=None):
        super().__init__(parent)
        self._color = color
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)

    def paintEvent(self, ev):
        super().paintEvent(ev)
        p = QPainter(self)
        hot = self.underMouse() or self.hasFocus()
        if hot:                                                # V21: soft wash in the card's colour
            p.save()
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            wash = QColor(self._color)
            wash.setAlpha(22)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(wash)
            p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 16, 16)
            p.restore()
        p.save()                                               # engraved inner outline
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        ic = QColor(self._color)
        ic.setAlpha(95 if hot else 38)
        pen = QPen(ic, 1.0)
        pen.setDashPattern([2.0, 4.0])
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(self.rect()).adjusted(7.5, 7.5, -7.5, -7.5), 11, 11)
        p.restore()
        if hot:
            _draw_corners(p, self.rect(), 16, 36, (self._color,) * 4, alpha=255, width=2.0)
        else:
            _draw_corners(p, self.rect(), 16, 24, (self._color, None, self._color, None), alpha=140)


class ForgeTreeDelegate(QStyledItemDelegate):
    """Sidebar rows: coloured rail on the left, a soft tint behind modules and a count pill on the right."""

    @staticmethod
    def _count(index) -> int:
        if index.data(KIND_ROLE) in ("module", "section"):
            return index.model().rowCount(index)
        return 0

    @staticmethod
    def _pill_w(fm: QFontMetrics, n: int) -> int:
        return max(22, fm.horizontalAdvance(str(n)) + 14)

    def sizeHint(self, option, index):
        sz = super().sizeHint(option, index)
        if index.data(KIND_ROLE) == "module":
            sz.setHeight(sz.height() + 4)
        return sz

    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        n = self._count(index)
        if n:                                              # leave room for the pill: elide the label ourselves
            fm = QFontMetrics(option.font)
            room = option.rect.width() - self._pill_w(fm, n) - 40
            option.text = fm.elidedText(option.text, Qt.TextElideMode.ElideRight, max(48, room))

    def paint(self, painter, option, index):
        kind = index.data(KIND_ROLE)
        sel = bool(option.state & QStyle.StateFlag.State_Selected)
        r = option.rect
        brush = index.data(Qt.ItemDataRole.ForegroundRole)
        mcol = QColor(brush.color()) if isinstance(brush, QBrush) else QColor(G["accent"])
        if kind == "module":                               # faint module-coloured band under the row
            painter.save()
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            band = QColor(mcol)
            band.setAlpha(26)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(band)
            painter.drawRoundedRect(QRectF(r).adjusted(1, 1, -1, -1), 7, 7)
            painter.restore()
        super().paint(painter, option, index)
        if sel:                                            # V21: hairline outline round the selected row
            painter.save()
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            oc = QColor(mcol if kind == "module" else G["accent"])
            oc.setAlpha(80)
            painter.setPen(QPen(oc, 1.0))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(QRectF(r).adjusted(1.5, 1.5, -1.5, -1.5), 7, 7)
            painter.restore()
        if kind == "entry":                                # V19: slim rail so entry rows line up with sections
            painter.save()
            rail = QColor(G["green"] if sel else G["border2"])
            rail.setAlpha(230 if sel else 110)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(rail)
            painter.drawRoundedRect(QRectF(r.left() + 3, r.top() + 8, 2.0, r.height() - 16), 1.0, 1.0)
            painter.restore()
            return
        if kind not in ("module", "section"):
            return
        if kind == "module":
            col = QColor(mcol)
            col.setAlpha(255 if sel else 175)
            width, inset = 3.0, 7.0
        else:
            col = QColor(G["accent"] if sel else G["border2"])
            width, inset = 2.0, 9.0
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(col)
        painter.drawRoundedRect(QRectF(r.left() + 3, r.top() + inset, width, r.height() - 2 * inset), width / 2, width / 2)
        n = self._count(index)
        if n:                                              # count pill (modules: sections, sections: entries)
            f = QFont(option.font)
            f.setBold(False)
            f.setPointSizeF(max(7.0, option.font.pointSizeF() - 2.0) if option.font.pointSizeF() > 0 else 8.0)
            painter.setFont(f)
            fm = QFontMetrics(f)
            pw, ph = self._pill_w(fm, n), 16
            pill = QRectF(r.right() - pw - 8, r.center().y() - ph / 2 + 0.5, pw, ph)
            base = QColor(mcol if kind == "module" else G["teal"])
            fill, edge = QColor(base), QColor(base)
            fill.setAlpha(60 if sel else 30)
            edge.setAlpha(150 if sel else 80)
            painter.setPen(QPen(edge, 1))
            painter.setBrush(fill)
            painter.drawRoundedRect(pill, ph / 2, ph / 2)
            txt = QColor(base)
            txt.setAlpha(255 if sel else 210)
            painter.setPen(txt)
            painter.drawText(pill, Qt.AlignmentFlag.AlignCenter, str(n))
        painter.restore()


class EdgeRuler(QWidget):
    """V19: vertical measuring ticks along one side of a panel (decorative, never takes the mouse)."""

    def __init__(self, host: QWidget, edge: str = "right", span: int = 9, accent: str = G["accent"]):
        super().__init__(host)
        self._host, self._edge, self._span, self._accent = host, edge, span, accent
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        host.installEventFilter(self)
        self._fit()

    def _fit(self):
        h = self._host
        self.setGeometry(h.width() - self._span - 1 if self._edge == "right" else 0, 0, self._span, h.height())
        self.raise_()
        self.show()

    def eventFilter(self, obj, ev):
        if ev.type() in (QEvent.Type.Resize, QEvent.Type.Show):
            self._fit()
        return False

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        h, w = max(1, self.height()), self.width()
        for n, y in enumerate(range(10, h - 10, 8)):
            major, mid = n % 8 == 0, n % 4 == 0
            ln = 7 if major else (5 if mid else 3)
            t = y / h
            fade = min(1.0, 4.0 * t * (1.0 - t))              # bell curve: strongest mid-height, gone at the ends
            c = QColor(self._accent if major else G["border2"])
            c.setAlpha(int((150 if major else 95) * fade))
            p.setPen(QPen(c, 1))
            if self._edge == "right":
                p.drawLine(w - 1, y, w - 1 - ln, y)
            else:
                p.drawLine(0, y, ln, y)


class FooterBar(QFrame):
    """Footer plate (styled by QSS) with a faint ruler along its top edge."""

    def paintEvent(self, ev):
        super().paintEvent(ev)
        p = QPainter(self)
        _draw_ruler(p, QRect(0, 1, self.width(), self.height()), "top", step=8, tall=4, strength=0.7)


class FmtBar(QFrame):
    """Format toolbar container (styled by QSS): soft top light and a ruler along the bottom edge."""

    def paintEvent(self, ev):
        super().paintEvent(ev)
        p = QPainter(self)
        p.setPen(QColor(255, 255, 255, 12))
        p.drawLine(12, 1, self.width() - 12, 1)
        _draw_ruler(p, QRect(14, 0, max(1, self.width() - 28), self.height() - 2), "bottom", step=8, tall=4, strength=0.6)


class SubList(QTreeWidget):
    """Framed list panel with a one-line hint while empty (display only)."""

    def __init__(self, hint: str = "", parent=None):
        super().__init__(parent)
        self._hint = hint
        self.setObjectName("subList")
        self.setHeaderHidden(True)
        self.setRootIsDecorated(False)
        self.setIndentation(0)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._corners = CornerOverlay(self, 10, 14)

    def paintEvent(self, ev):
        super().paintEvent(ev)
        if self._hint and self.topLevelItemCount() == 0:
            p = QPainter(self.viewport())
            p.setPen(QColor(G["dim"]))
            p.drawText(self.viewport().rect().adjusted(16, 0, -16, 0),
                       int(Qt.AlignmentFlag.AlignCenter) | int(Qt.TextFlag.TextWordWrap), self._hint)


class RowDelegate(QStyledItemDelegate):
    """Rows of the list panels: coloured rail on the left, hairline divider underneath."""

    def __init__(self, color: str, parent=None):
        super().__init__(parent)
        self._color = color

    def sizeHint(self, option, index):
        sz = super().sizeHint(option, index)
        sz.setHeight(max(sz.height(), 32))
        return sz

    def paint(self, painter, option, index):
        super().paint(painter, option, index)
        r = option.rect
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rail = QColor(self._color)
        rail.setAlpha(190)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(rail)
        painter.drawRoundedRect(QRectF(r.left() + 2, r.top() + 8, 2.0, r.height() - 16), 1.0, 1.0)
        painter.setPen(QColor(G["border"]))
        painter.drawLine(r.left() + 8, r.bottom(), r.right() - 8, r.bottom())
        painter.restore()


class StatStrip(QFrame):
    """Slim plate under the content editor: lines / words / characters and the active view."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("statStrip")
        self.setFixedHeight(32)
        row = QHBoxLayout(self)
        row.setContentsMargins(14, 0, 14, 0)
        row.setSpacing(8)
        self._vals: dict[str, QLabel] = {}
        for key in ("Lines", "Words", "Characters"):
            k, v = QLabel(key), QLabel("0")
            k.setObjectName("stripKey")
            v.setObjectName("stripVal")
            row.addWidget(k)
            row.addWidget(v)
            row.addSpacing(6)
            self._vals[key] = v
        row.addStretch()
        self._mode = QLabel("")
        self._mode.setObjectName("stripMode")
        self._mode.setTextFormat(Qt.TextFormat.RichText)
        row.addWidget(self._mode)

    def set_counts(self, text: str):
        self._vals["Lines"].setText(str(text.count("\n") + 1 if text else 0))
        self._vals["Words"].setText(str(len(text.split())))
        self._vals["Characters"].setText(str(len(text)))

    def set_mode(self, raw: bool):
        col, word = (G["yellow"], "Raw markup") if raw else (G["teal"], "Formatted view")
        self._mode.setText(f'<span style="color:{col};">●</span>&nbsp;&nbsp;{word}')


def _spec_strip(items) -> QFrame:
    """Home-screen strip: what the tool does for your notes (glyph, title, one line)."""
    box = ForgeCard()
    box.setObjectName("specStrip")
    row = QHBoxLayout(box)
    row.setContentsMargins(18, 12, 18, 12)
    row.setSpacing(14)
    for i, (glyph, color, title, desc) in enumerate(items):
        if i:
            row.addWidget(_vsep())
        g = QLabel(glyph)
        g.setObjectName("specGlyph")
        g.setStyleSheet(f"color:{color};")
        col = QVBoxLayout()
        col.setSpacing(1)
        t, d = QLabel(title), QLabel(desc)
        t.setObjectName("specTitle")
        d.setObjectName("specDesc")
        col.addWidget(t)
        col.addWidget(d)
        cell = QHBoxLayout()                              # each cell centres its glyph + text
        cell.setSpacing(9)
        cell.addStretch()
        cell.addWidget(g)
        cell.addLayout(col)
        cell.addStretch()
        row.addLayout(cell, 1)
    return box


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
        self.cursorPositionChanged.connect(self._on_cursor)
        self.setStyleSheet(
            # UI refresh: generous padding, rounded right corners, hairline border, accent focus ring
            f"QPlainTextEdit{{background-color:{G['bg']};color:#a8d9ff;border:1px solid {G['border']};"
            f"border-left:none;border-radius:0 10px 10px 0;padding:12px 14px;}}"
            f"QPlainTextEdit:hover{{border-color:{G['border2']};}}"
            f"QPlainTextEdit:focus{{border:1px solid {G['accent']};border-left:none;}}")
        self._corners = CornerOverlay(self, 10, 16, (None, G["accent"], G["teal"], None))   # V18: lit right corners

    def _on_cursor(self):
        """Decorative: faint tint on the line being edited; the gutter highlights its number."""
        sel = QTextEdit.ExtraSelection()
        tint = QColor(G["accent"])
        tint.setAlpha(20)
        sel.format.setBackground(QBrush(tint))
        sel.format.setProperty(QTextFormat.Property.FullWidthSelection, True)
        cur = self.textCursor()
        cur.clearSelection()
        sel.cursor = cur
        self.setExtraSelections([sel])
        self._ln_area.update()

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
        p.setPen(QColor(G["border"]))          # UI refresh: hairline gutter divider
        p.drawLine(self._ln_area.width() - 1, event.rect().top(), self._ln_area.width() - 1, event.rect().bottom())
        p.setPen(QColor(G["dim"]))
        p.setFont(self._ln_font)
        block = self.firstVisibleBlock()
        n = block.blockNumber()
        top = round(self.blockBoundingGeometry(block).translated(self.contentOffset()).top())
        bottom = top + round(self.blockBoundingRect(block).height())
        h = self.fontMetrics().height()
        w = self._ln_area.width() - 6
        cur_n = self.textCursor().blockNumber()
        c_dim, c_hot = QColor(G["dim"]), QColor(G["accent"])
        while block.isValid() and top <= event.rect().bottom():
            if block.isVisible() and bottom >= event.rect().top():
                p.setPen(c_hot if n == cur_n else c_dim)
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
    "cp": dict(bg=(94, 234, 212, 46), ul=(94, 234, 212)),   # copy snippet: teal tint + dashed underline
}
_CLS_STYLE_LIGHT = {                         # V22: the same classes, tuned for the light editor surface
    "h1": dict(weight=700, color=G_LIGHT["text"]),
    "h2": dict(weight=600, color="#5b45d6"),
    "h3": dict(weight=600, color="#0f8579"),
    "b": dict(weight=700, color=G_LIGHT["text"]),
    "it": dict(italic=True, color="#b45309"),
    "kw": dict(color="#8b3fcf"),
    "cp": dict(bg=(15, 133, 121, 40), ul=(15, 133, 121)),
}


def _cls_style(c: str) -> dict:
    return (_CLS_STYLE_LIGHT if THEME["name"] == "light" else _CLS_STYLE).get(c, {})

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
        st = _cls_style(c)
        px = _px_of(c)
        if px:
            f.setFontPointSize(px * _BASE_PT / _BASE_PX)
        if "weight" in st:
            f.setFontWeight(st["weight"])
        if st.get("italic"):
            f.setFontItalic(True)
        if "bg" in st:
            f.setBackground(QColor(*st["bg"]))
        if "ul" in st:
            f.setUnderlineStyle(QTextCharFormat.UnderlineStyle.DashUnderline)
            f.setUnderlineColor(QColor(*st["ul"]))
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
            # UI refresh: roomy writing surface, rounded corners, hairline border, accent focus ring
            f"QTextEdit{{background-color:{G['bg']};color:#a8d9ff;border:1px solid {G['border']};"
            f"border-radius:10px;padding:14px 18px;}}"
            f"QTextEdit:hover{{border-color:{G['border2']};}}"
            f"QTextEdit:focus{{border:1px solid {G['accent']};}}")
        self._corners = CornerOverlay(self, 10, 16)                              # V18: lit corners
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

    def retheme_colors(self):
        """V22: re-apply the colour of every formatted span for the active theme (text, structure and the
        document's modified flag are untouched; nothing is emitted, so no autosave / dirty mark is triggered)."""
        doc = self.document()
        spans = []
        block = doc.begin()
        while block.isValid():
            it = block.begin()
            while not it.atEnd():
                fr = it.fragment()
                if fr.isValid():
                    cl = _classes_of(fr.charFormat())
                    if cl:
                        spans.append((fr.position(), fr.length(), cl))
                it += 1
            block = block.next()
        P = QTextFormat.Property
        was_modified = doc.isModified()
        sb, db = self.blockSignals(True), doc.blockSignals(True)
        try:
            for pos, ln, cl in spans:
                nf = _fmt_for(cl)
                patch = QTextCharFormat()
                if nf.hasProperty(P.ForegroundBrush):
                    patch.setForeground(nf.foreground())
                if nf.hasProperty(P.BackgroundBrush):
                    patch.setBackground(nf.background())
                if nf.hasProperty(P.TextUnderlineColor):
                    patch.setUnderlineColor(nf.underlineColor())
                if not patch.properties():
                    continue
                cur = QTextCursor(doc)
                cur.setPosition(pos)
                cur.setPosition(pos + ln, QTextCursor.MoveMode.KeepAnchor)
                cur.mergeCharFormat(patch)
            cf = self.currentCharFormat()                      # text typed next keeps the new colours too
            cl = _classes_of(cf)
            if cl:
                nf = _fmt_for(cl)
                if nf.hasProperty(P.ForegroundBrush):
                    cf.setForeground(nf.foreground())
                if nf.hasProperty(P.BackgroundBrush):
                    cf.setBackground(nf.background())
                if nf.hasProperty(P.TextUnderlineColor):
                    cf.setUnderlineColor(nf.underlineColor())
                self.setCurrentCharFormat(cf)
        finally:
            self.blockSignals(sb)
            doc.blockSignals(db)
            doc.setModified(was_modified)
        self.viewport().update()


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
                         ("Ctrl+2", "h2"), ("Ctrl+3", "h3"), ("Ctrl+Shift+C", "cp")):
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
    l.setStyleSheet(f"color:{G['muted']};font-size:12px;font-weight:500;min-width:90px;")   # UI refresh
    return l


class NewFileDialog(ForgeDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("New Notes File")
        self.setMinimumSize(500, 400)
        lay = QVBoxLayout(self)
        lay.setSpacing(14)
        lay.setContentsMargins(28, 26, 28, 24)           # UI refresh: more breathing room
        lay.addWidget(_dlg_header("＋", "Create New Notes File"))
        lay.addWidget(_rule("fadeRule"))
        form = QFormLayout()
        self.title_edit = QLineEdit("NOTE-FORGE")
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
        avail.setStyleSheet(f"color:{G['dim']};font-size:11px;")
        gl.addWidget(avail)
        lay.addWidget(grp)
        lay.addWidget(_rule("hairRule"))
        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        btns.button(QDialogButtonBox.StandardButton.Ok).setText("Create")
        btns.button(QDialogButtonBox.StandardButton.Ok).setObjectName("btnPrimary")
        lay.addWidget(btns)

    def get_doc(self) -> dict:
        mods = []
        for line in self.modules_text.toPlainText().splitlines():
            parts = [p.strip() for p in line.split("|")]
            if not parts[0]:
                continue
            color = parts[2] if len(parts) > 2 and parts[2] in MODULE_COLORS else COLOR_CYCLE[len(mods) % 6]
            mods.append(make_module(parts[0], parts[1] if len(parts) > 1 else "", color))
        return make_doc(self.title_edit.text().strip() or "NOTE-FORGE",
                        self.subtitle_edit.text().strip(), mods)


class VariablesDialog(ForgeDialog):
    """Edit the document's NAME = value variables."""

    def __init__(self, variables, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Variables")
        self.setMinimumSize(560, 400)
        self.result_vars: list = []
        lay = QVBoxLayout(self)
        lay.setSpacing(14)
        lay.setContentsMargins(28, 26, 28, 24)           # UI refresh
        lay.addWidget(_dlg_header("$", "Variables"))
        lay.addWidget(_rule("fadeRule"))
        hint = QLabel("Use  $NAME  or  ${NAME}  inside commands (letters, digits, _ ; not starting with a digit). "
                      "The exported page gets a bar where you can change these live — every command updates and "
                      "COPY gives the substituted text. Values here are the defaults.")
        hint.setWordWrap(True)
        hint.setStyleSheet(f"color:{G['muted']};font-size:12px;")
        lay.addWidget(hint)
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["Name", "Default value"])
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setColumnWidth(0, 190)
        self.table.setAlternatingRowColors(True)
        for v in variables:
            self._add_row(v["name"], v["value"])
        lay.addWidget(self.table, 1)
        self._tbl_corners = CornerOverlay(self.table, 10, 14)      # V19: lit corners on the table frame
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
        lay.addWidget(_rule("hairRule"))
        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        btns.button(QDialogButtonBox.StandardButton.Ok).setObjectName("btnPrimary")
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
        QShortcut(QKeySequence("Ctrl+Shift+T"), self).activated.connect(self._toggle_theme)     # V22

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

        topbar = TopBar()
        # UI refresh: taller bar, hairline bottom divider, quieter title/status typography
        topbar.setFixedHeight(58)
        topbar.setObjectName("topbar")
        topbar.setStyleSheet(f"QFrame#topbar{{background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #171b26,stop:1 {G['bg2']});"
                             f"border:none;border-bottom:1px solid {G['border']};}}")
        tb = QHBoxLayout(topbar)
        tb.setContentsMargins(22, 0, 22, 0)
        tb.setSpacing(6)
        mark = QLabel()
        mark.setPixmap(logo_pixmap(24))                      # V20: NOTE-FORGE logo
        mark.setObjectName("brandMark")
        mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tb.addWidget(mark)
        tb.addSpacing(4)
        brand = QLabel("NOTE-FORGE")
        _bf = brand.font()
        _bf.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.4)
        brand.setFont(_bf)
        brand.setStyleSheet(f"font-size:17px;font-weight:600;")
        tb.addWidget(brand)
        ver = QLabel("V22")
        ver.setObjectName("verChip")
        tb.addWidget(ver, 0, Qt.AlignmentFlag.AlignVCenter)
        tb.addSpacing(8)
        tb.addWidget(_vsep())                               # V19: divider between brand and file status
        tb.addSpacing(8)
        self.status_lbl = QLabel("")
        self.status_lbl.setObjectName("statusPill")
        tb.addWidget(self.status_lbl, 0, Qt.AlignmentFlag.AlignVCenter)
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
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            if b not in (self.btn_new, self.btn_save):      # secondary actions become quiet "ghost" buttons
                b.setProperty("ghost", True)
            if b in (self.btn_save, self.btn_vars):
                tb.addWidget(_vsep())                       # visual grouping only
            tb.addWidget(b)
        tb.addWidget(_vsep())                               # V22: light / dark switch (OFF = original dark theme)
        self.theme_switch = ThemeSwitch()
        self.theme_switch.toggled.connect(self._on_theme_switch)
        tb.addWidget(self.theme_switch, 0, Qt.AlignmentFlag.AlignVCenter)
        self.btn_new.clicked.connect(self._action_new)
        self.btn_open.clicked.connect(self._action_open)
        self.btn_save.clicked.connect(self._action_save)
        self.btn_save_as.clicked.connect(self._action_save_as)
        self.btn_vars.clicked.connect(self._action_vars)
        self.btn_preview.clicked.connect(self._action_preview)
        root.addWidget(_rule("accentRule"))                 # gradient accent edge above the bar
        root.addWidget(topbar)

        self.stack = QStackedWidget()
        root.addWidget(self.stack)
        self.stack.addWidget(self._build_home_page())     # 0
        self.stack.addWidget(self._build_editor_page())   # 1
        root.addWidget(self._build_footer())

    def _build_footer(self) -> QWidget:
        """V18: slim status plate at the bottom (file path, saved state, counts). Display only."""
        bar = FooterBar()
        bar.setObjectName("footer")
        bar.setFixedHeight(28)
        row = QHBoxLayout(bar)
        row.setContentsMargins(18, 0, 18, 0)
        row.setSpacing(10)
        self.foot_state = QLabel("")
        self.foot_state.setObjectName("footState")
        self.foot_path = QLabel("")
        self.foot_path.setObjectName("footPath")
        self.foot_stats = QLabel("")
        self.foot_stats.setObjectName("footStat")
        self.foot_stats.setTextFormat(Qt.TextFormat.RichText)
        hint = QLabel("autosave every 30 s")
        hint.setObjectName("footStat")
        row.addWidget(self.foot_state)
        row.addWidget(_vsep())
        row.addWidget(self.foot_path)
        row.addStretch()
        row.addWidget(self.foot_stats)
        row.addWidget(_vsep())
        row.addWidget(hint)
        return bar

    def _update_footer(self):
        if not hasattr(self, "foot_path"):
            return
        self._update_plate()
        if not self.doc:
            self.foot_state.setText("●  ready")
            self.foot_state.setStyleSheet(f"color:{G['teal']};")
            self.foot_path.setText("Create a new notes file or open an existing one")
            self.foot_path.setToolTip("")
            self.foot_stats.setText("")
            return
        mods = self.doc["modules"]
        secs = sum(len(m["sections"]) for m in mods)
        ents = sum(len(x["entries"]) for m in mods for x in m["sections"])
        if self.dirty:
            self.foot_state.setText("●  unsaved changes")
            self.foot_state.setStyleSheet(f"color:{G['yellow']};")
        else:
            self.foot_state.setText("●  saved" if self.path else "●  not saved yet")
            self.foot_state.setStyleSheet(f"color:{G['green'] if self.path else G['muted']};")
        full = self.path or "untitled  (use Save to choose a location)"
        self.foot_path.setText(QFontMetrics(self.foot_path.font()).elidedText(full, Qt.TextElideMode.ElideMiddle, 520))
        self.foot_path.setToolTip(full)

        def n(v, col, word):
            return f'<span style="color:{col};font-weight:600;">{v}</span> {word}'
        self.foot_stats.setText("&nbsp;&nbsp;&nbsp;".join((n(len(mods), G["accent"], "modules"), n(secs, G["teal"], "sections"),
                                                          n(ents, G["green"], "entries"))))

    @staticmethod
    def _crumb() -> QLabel:
        c = QLabel("")
        c.setObjectName("crumb")
        c.setTextFormat(Qt.TextFormat.RichText)
        return c

    @staticmethod
    def _crumb_html(m: dict, s: dict | None) -> str:
        mc = tc(MODULE_COLORS[m["color"]]["color"])
        t = f'<span style="color:{mc};font-weight:600;">▣  {html.escape(m["name"])}</span>'
        if s is not None:
            t += f'&nbsp;&nbsp;<span style="color:{G["dim"]};">›</span>&nbsp;&nbsp;<span style="color:{G["text"]};">▸  {html.escape(s["name"])}</span>'
        return t

    def _update_crumbs(self, kind, info):
        try:
            if kind == "section":
                self.crumb_sec.setText(self._crumb_html(info[3], None))
            elif kind == "entry":
                sec = info[3]
                self.crumb_ent.setText(self._crumb_html(self._index[sec["id"]][3], sec))
        except Exception:
            pass

    def _update_id_chip(self, kind, obj):
        """V19: show the selected item's id in its panel header."""
        hdr = {"module": self.hdr_mod, "section": self.hdr_sec, "entry": self.hdr_ent}.get(kind)
        if hdr is not None:
            hdr.id_chip.setText("#" + str(obj.get("id", "")))
            hdr.id_chip.setVisible(bool(obj.get("id")))

    def _update_strip(self, *_):
        """V19: lines / words / characters of the Content editor (display only)."""
        if hasattr(self, "stat_strip"):
            self.stat_strip.set_counts(self.ent_code._active().toPlainText())

    def _update_plate(self):
        """V19: document title / subtitle / state dot in the sidebar plate (display only)."""
        if not hasattr(self, "doc_title"):
            return
        if not self.doc:
            self.doc_title.setText("No document")
            self.doc_sub.setText("Nothing open")
            self.doc_dot.setStyleSheet(f"color:{G['dim']};")
            return
        fm = QFontMetrics(self.doc_title.font())
        self.doc_title.setText(fm.elidedText(self.doc.get("title") or "NOTE-FORGE", Qt.TextElideMode.ElideRight, 190))
        self.doc_sub.setText(QFontMetrics(self.doc_sub.font()).elidedText(
            self.doc.get("subtitle") or "No subtitle", Qt.TextElideMode.ElideRight, 190))
        self.doc_dot.setStyleSheet(f"color:{G['yellow'] if self.dirty else G['green']};")
        self.doc_dot.setToolTip("Unsaved changes" if self.dirty else "All changes saved")

    def _tint_module_card(self, m: dict):
        self.mod_card.set_tint(tc(MODULE_COLORS.get(m.get("color"), {}).get("color")))

    def _build_home_page(self):
        page = ForgeBackdrop()                         # dot-grid + glow backdrop (decorative)
        lay = QVBoxLayout(page)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.setSpacing(12)
        hero = QLabel()
        hero.setPixmap(logo_pixmap(52))                      # V20: NOTE-FORGE logo
        hero.setObjectName("heroMark")
        hero.setAlignment(Qt.AlignmentFlag.AlignCenter)
        page.set_anchor(hero)
        title = QLabel("NOTE-FORGE")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        _tf = title.font()
        _tf.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 3.0)
        title.setFont(_tf)
        title.setStyleSheet("font-size:40px;font-weight:600;")                     # UI refresh
        sub = QLabel("·  ⚒️CREATED BY SHAHIDKHAN⚒️  ·  ⚒️FORGE-YOUR-NOTES⚒️  ·")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub.setObjectName("taglinePill")
        cards = QHBoxLayout()
        cards.setSpacing(20)
        cards.setAlignment(Qt.AlignmentFlag.AlignCenter)
        cards.addWidget(self._home_card("New File", "Start fresh. Define modules,\nthen add sections and entries.",
                                        G["accent"], self._action_new))
        cards.addWidget(self._home_card("Open File", "Load an existing notes HTML file\n(old and new formats).",
                                        G["teal"], self._action_open))
        # ornament: faded rules either side of a diamond
        orn = QHBoxLayout()
        orn.setSpacing(10)
        orn.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lrule, rrule = _rule("fadeRule"), _rule("fadeRule")
        lrule.setFixedWidth(120)
        rrule.setFixedWidth(120)
        dia = QLabel("◆")
        dia.setStyleSheet(f"color:{G['accent']};font-size:10px;")
        orn.addWidget(lrule)
        orn.addWidget(dia)
        orn.addWidget(rrule)
        # keyboard hints as key-caps
        keys = QHBoxLayout()
        keys.setSpacing(8)
        keys.setAlignment(Qt.AlignmentFlag.AlignCenter)
        for k, t in (("Ctrl+N", "new"), ("Ctrl+O", "open"), ("Ctrl+S", "save")):
            kb = QLabel(k)
            kb.setObjectName("kbd")
            kt = QLabel(t)
            kt.setObjectName("kbdText")
            keys.addWidget(kb)
            keys.addWidget(kt)
            keys.addSpacing(10)
        lay.addWidget(hero, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addSpacing(4)
        lay.addWidget(title)
        lay.addWidget(sub, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addSpacing(2)
        lay.addLayout(orn)
        lay.addSpacing(14)
        lay.addLayout(cards)
        lay.addSpacing(6)
        lay.addLayout(keys)
        lay.addSpacing(10)
        strip = _spec_strip((("⛁", G["accent"], "Safe saves", "atomic write"),
                             ("⟲", G["teal"], "Backups", "last 10 kept"),
                             ("$", G["yellow"], "Variables", "$NAME in commands"),
                             ("⧉", G["green"], "Copy snippets", "one click")))
        strip.setFixedWidth(640)
        lay.addWidget(strip, 0, Qt.AlignmentFlag.AlignHCenter)
        return page

    def _home_card(self, title, desc, color, cb):
        card = HomeCard(color)
        card.setFixedSize(270, 192)
        card.setCursor(Qt.CursorShape.PointingHandCursor)
        # UI refresh: large radius, hairline border, accent border + lifted surface on hover
        card.setStyleSheet(
            f"QPushButton{{background-color:{G['bg2']};border:1px solid {G['border']};border-radius:16px;}}"
            f"QPushButton:hover{{background-color:{G['bg3']};border-color:{color};}}"
            f"QPushButton:pressed{{background-color:{G['bg']};}}"
            f"QPushButton:focus{{border-color:{color};}}")
        inner = QVBoxLayout(card)
        inner.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge = QLabel("＋" if title == "New File" else "▤")
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge.setFixedSize(38, 38)
        badge.setStyleSheet(f"color:{color};font-size:18px;background:{G['bg3']};border:1px solid {G['border2']};border-radius:11px;")
        badge.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        bar = QLabel()
        bar.setFixedSize(34, 3)
        bar.setStyleSheet(f"background:{color};border:none;border-radius:1px;")
        bar.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        inner.addWidget(bar, 0, Qt.AlignmentFlag.AlignCenter)
        inner.addSpacing(8)
        inner.addWidget(badge, 0, Qt.AlignmentFlag.AlignCenter)
        inner.addSpacing(4)
        t = QLabel(title)
        t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        t.setStyleSheet(f"font-size:15px;font-weight:600;color:{color};")
        d = QLabel(desc)
        d.setAlignment(Qt.AlignmentFlag.AlignCenter)
        d.setStyleSheet(f"font-size:12px;color:{G['muted']};")
        inner.setSpacing(6)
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
        # UI refresh: sidebar surface separated from the editor by a single hairline
        left.setStyleSheet(f"QWidget#leftPanel{{background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #161a25,stop:1 {G['bg2']});"
                           f"border:none;border-right:1px solid {G['border']};}}")
        left.setObjectName("leftPanel")
        ll = QVBoxLayout(left)
        ll.setContentsMargins(14, 16, 14, 14)
        ll.setSpacing(8)
        plate = ForgeCard()                                  # V19: which document is open
        plate.setObjectName("docPlate")
        pr_ = QHBoxLayout(plate)
        pr_.setContentsMargins(14, 9, 14, 9)
        pr_.setSpacing(10)
        pcol = QVBoxLayout()
        pcol.setSpacing(1)
        self.doc_title, self.doc_sub = QLabel(""), QLabel("")
        self.doc_title.setObjectName("docTitle")
        self.doc_sub.setObjectName("docSub")
        pcol.addWidget(self.doc_title)
        pcol.addWidget(self.doc_sub)
        self.doc_dot = QLabel("●")
        self.doc_dot.setObjectName("docDot")
        pr_.addLayout(pcol, 1)
        pr_.addWidget(self.doc_dot, 0, Qt.AlignmentFlag.AlignVCenter)
        ll.addWidget(plate)
        self.filter_edit = QLineEdit()
        self.filter_edit.setObjectName("searchBox")          # pill-shaped search field
        self.filter_edit.setPlaceholderText("🔍  Filter  (names, commands, tags)")
        self.filter_edit.setClearButtonEnabled(True)
        self.filter_edit.textChanged.connect(lambda _=None: self._filter_timer.start(150))
        ll.addWidget(self.filter_edit)

        self.tree = QTreeWidget()
        self.tree.setObjectName("sidebarTree")               # borderless list inside the sidebar
        self.tree.setHeaderHidden(True)
        self.tree.setItemDelegate(ForgeTreeDelegate(self.tree))   # coloured row rails
        self.tree.setIndentation(18)
        self._tree_corners = CornerOverlay(self.tree, 10, 14)       # V18: lit corners on the outline
        _tp = self.tree.palette()                            # soft highlight for the branch gutter (matches the selection pill)
        for _grp in (QPalette.ColorGroup.Active, QPalette.ColorGroup.Inactive):
            _tp.setColor(_grp, QPalette.ColorRole.Highlight, QColor(36, 36, 70, 0))
        self.tree.setPalette(_tp)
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
        for b in (self.btn_add_mod, self.btn_add_sub, self.btn_add_entry, self.btn_delete, self.btn_up, self.btn_down):
            b.setCursor(Qt.CursorShape.PointingHandCursor)
        tray = QFrame()                                      # V19: the action buttons live in one framed tray
        tray.setObjectName("tray")
        tl_ = QVBoxLayout(tray)
        tl_.setContentsMargins(8, 8, 8, 8)
        tl_.setSpacing(6)
        tl_.addWidget(self.btn_add_mod)
        tl_.addWidget(self.btn_add_sub)
        tl_.addWidget(self.btn_add_entry)
        tl_.addWidget(_rule("hairRule"))
        mv = QHBoxLayout()
        mv.setSpacing(6)
        mv.addWidget(self.btn_up)
        mv.addWidget(self.btn_down)
        mv.addWidget(self.btn_delete, 3)
        tl_.addLayout(mv)
        ll.addWidget(tray)
        self._side_ruler = EdgeRuler(left, "right", 9)       # V19: measuring ticks on the sidebar's inner edge
        lay.addWidget(left)

        self.detail_stack = QStackedWidget()
        empty = ForgeBackdrop(glow=0.55)
        el = QVBoxLayout(empty)
        el.setAlignment(Qt.AlignmentFlag.AlignCenter)
        el.setSpacing(8)
        # UI refresh: calm, uncluttered empty state (glyph + title + one-line hint)
        glyph = QLabel("✎")
        glyph.setObjectName("emptyRing")
        glyph.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty.set_anchor(glyph)
        etitle = QLabel("No selection")
        etitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        etitle.setStyleSheet(f"color:{G['muted']};font-size:16px;font-weight:600;")
        hint = QLabel("Select an item on the left, or add a new one")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hint.setStyleSheet(f"color:{G['dim']};font-size:12px;")
        el.addWidget(glyph, 0, Qt.AlignmentFlag.AlignCenter)
        el.addSpacing(6)
        el.addWidget(etitle)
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
        glyph, col = _HDR_GLYPH.get(text, ("◆", G["accent"]))   # same glyphs as the sidebar tree
        box = QWidget()
        v = QVBoxLayout(box)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(10)
        row = QHBoxLayout()
        row.setSpacing(12)
        chip = QLabel(glyph)
        chip.setObjectName("hdrChip")
        chip.setAlignment(Qt.AlignmentFlag.AlignCenter)
        chip.setStyleSheet(f"color:{col};background:{_rgba(col, 0.12)};border:1px solid {_rgba(col, 0.50)};")
        l = QLabel(text)
        l.setObjectName("panelTitle")
        row.addWidget(chip)
        row.addWidget(l)
        row.addStretch()
        idc = QLabel("")                                    # V19: shows the item's id (= anchor in the saved page)
        idc.setObjectName("idChip")
        idc.setFont(_mono(9))
        idc.setToolTip("Id of this item: the anchor in the saved page (used by the LINK button)")
        idc.hide()
        row.addWidget(idc)
        box.id_chip = idc
        v.addLayout(row)
        v.addWidget(_rule("fadeRule"))
        v.addWidget(RulerStrip(col))                       # V18: ruler ticks in the heading colour
        v.setSpacing(0)
        v.insertSpacing(1, 10)
        return box

    @staticmethod
    def _list_hdr(text):
        box = QWidget()
        row = QHBoxLayout(box)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        l = QLabel(text.upper())
        l.setObjectName("listHdr")
        cnt = QLabel("")                                    # V19: live count on the right of the header rule
        cnt.setObjectName("listCount")
        cnt.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        row.addWidget(l, 1)
        row.addWidget(cnt)
        box.count_lbl = cnt
        return box

    def _build_module_panel(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(36, 30, 36, 28)       # UI refresh: generous margins
        lay.setSpacing(14)
        self.hdr_mod = self._hdr("Module")
        lay.addWidget(self.hdr_mod)
        form = QFormLayout()
        form.setSpacing(12)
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
        form.setContentsMargins(18, 16, 18, 16)
        card = ForgeCard()
        card.setObjectName("card")
        card.setLayout(form)
        self.mod_card = card
        lay.addWidget(card)
        self.mod_list_hdr = self._list_hdr("Sections in this module")
        lay.addWidget(self.mod_list_hdr)
        self.mod_list = SubList("No sections yet.  Press  Add Section  on the left to create the first one.")
        self.mod_list.setItemDelegate(RowDelegate(G["teal"], self.mod_list))
        lay.addWidget(self.mod_list)
        for sig in (self.mod_name.textChanged, self.mod_desc.textChanged,
                    self.mod_color.currentIndexChanged, self.mod_overview.textChanged):
            sig.connect(self._on_module_edit)
        return w

    def _build_section_panel(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(36, 30, 36, 28)       # UI refresh: generous margins
        lay.setSpacing(14)
        self.hdr_sec = self._hdr("Section")
        lay.addWidget(self.hdr_sec)
        self.crumb_sec = self._crumb()
        lay.addWidget(self.crumb_sec)
        form = QFormLayout()
        self.sec_name = QLineEdit()
        form.addRow(_fld("Name"), self.sec_name)
        form.setContentsMargins(18, 16, 18, 16)
        card = ForgeCard()
        card.setObjectName("card")
        card.setLayout(form)
        lay.addWidget(card)
        self.sec_list_hdr = self._list_hdr("Entries")
        lay.addWidget(self.sec_list_hdr)
        self.sec_list = SubList("No entries yet.  Press  Add Entry  on the left to create the first one.")
        self.sec_list.setItemDelegate(RowDelegate(G["green"], self.sec_list))
        lay.addWidget(self.sec_list)
        self.sec_name.textChanged.connect(self._on_section_edit)
        return w

    def _build_entry_panel(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(36, 30, 36, 28)       # UI refresh: generous margins
        lay.setSpacing(14)
        self.hdr_ent = self._hdr("Entry")
        lay.addWidget(self.hdr_ent)
        self.crumb_ent = self._crumb()
        lay.addWidget(self.crumb_ent)
        tabs = QTabWidget()

        t1 = QWidget()
        f1 = QVBoxLayout(t1)
        f1.setContentsMargins(2, 14, 2, 4)
        f1.setSpacing(10)
        pr = QHBoxLayout()
        pr.addWidget(_fld("Purpose"))
        self.ent_purpose = QLineEdit()
        pr.addWidget(self.ent_purpose)
        f1.addLayout(pr)
        self._settings = QSettings("NOTE-FORGE", "notes-creator")
        self.ent_code = CodePane(raw=self._settings.value("raw_mode", False, type=bool))
        self.ent_code.setPlaceholderText("# Paste commands here\nnmap -sV -sC -p- target.com")
        f1.addWidget(self._build_fmt_toolbar())
        f1.addWidget(self.ent_code, 1)
        self.stat_strip = StatStrip()                       # V19: lines / words / characters + active view
        f1.addWidget(self.stat_strip)
        self.ent_code.changed.connect(self._update_strip)
        self.ent_code.modeChanged.connect(self.stat_strip.set_mode)
        self.stat_strip.set_mode(self.ent_code.is_raw())
        self.ent_code.formatsChanged.connect(self._sync_fmt_buttons)
        self.ent_code.modeChanged.connect(self._on_code_mode)
        self._on_code_mode(self.ent_code.is_raw())
        tabs.addTab(t1, "Content")

        t2 = QWidget()
        f2 = QVBoxLayout(t2)
        f2.setContentsMargins(2, 14, 2, 4)
        f2.setSpacing(10)
        f2.addWidget(QLabel("Tags (optional) — separate several of one type with  |"))
        self.ent_tag_rows = []
        for label, ttype in (("When", "when"), ("Why", "why"), ("Tool", "tool"), ("Risk", "risk")):
            row = QHBoxLayout()
            lb = QLabel(label)
            lb.setFixedWidth(62)
            tcol = tc({"when": "#a89cf7", "why": "#5eead4", "tool": "#fb923c", "risk": "#fb7185"}[ttype])
            lb.setStyleSheet(f"color:{G['muted']};font-size:12px;font-weight:500;border-left:3px solid {tcol};padding-left:8px;")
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
        f3.setContentsMargins(2, 14, 2, 4)
        f3.setSpacing(10)
        tr = QHBoxLayout()
        tl = QLabel("Box type:")
        tl.setStyleSheet(f"color:{G['muted']};font-size:12px;font-weight:500;")
        self.ent_note_type = QComboBox()
        labels = {"info": "ℹ  Info (blue)", "warn": "⚠  Warning (orange)", "ok": "✓  Success (green)"}
        for nt in TIP_TYPES:
            self.ent_note_type.addItem(labels[nt], nt)
        tr.addWidget(tl)
        tr.addWidget(self.ent_note_type)
        tr.addStretch()
        f3.addLayout(tr)
        nl = QLabel("Note text (HTML supported, e.g. <strong>Tip:</strong> …).  Leave empty for no note box.")
        nl.setStyleSheet(f"color:{G['dim']};font-size:11px;")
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
        bar = FmtBar()
        bar.setObjectName("fmtBar")
        # UI refresh: one soft rounded container; buttons are flat pills that fill on hover / when active
        bar.setStyleSheet(
            f"QWidget#fmtBar{{background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #171b26,stop:1 {G['bg2']});"
            f"border:1px solid {G['border']};border-radius:12px;}}"
            f"QWidget#fmtBar QPushButton{{background:transparent;color:{G['muted']};border:1px solid transparent;"
            f"border-radius:8px;padding:2px 9px;font-size:12px;min-width:26px;min-height:24px;}}"
            f"QWidget#fmtBar QPushButton:hover{{background:rgba(255,255,255,0.07);color:{G['text']};}}"
            f"QWidget#fmtBar QPushButton:pressed{{background:rgba(255,255,255,0.03);}}"
            f"QWidget#fmtBar QPushButton:disabled{{color:{G['dim']};background:transparent;}}"
            f"QWidget#fmtBar QPushButton:checked{{background:rgba(124,106,247,0.28);border-color:rgba(124,106,247,0.55);color:{G['text']};}}"
            f"QWidget#fmtBar QComboBox{{background:{G['bg']};color:{G['text']};border:1px solid {G['border']};border-radius:8px;"
            f"padding:1px 6px;min-width:0;min-height:24px;font-size:12px;}}"
            f"QWidget#fmtBar QComboBox:hover{{border-color:{G['border2']};}}"
            f"QWidget#fmtBar QComboBox:focus{{border-color:{G['accent']};}}"
            f"QWidget#fmtBar QComboBox::drop-down{{border:none;width:16px;}}")
        col = QVBoxLayout(bar)
        col.setContentsMargins(8, 6, 8, 6)
        col.setSpacing(4)
        row, row2 = QHBoxLayout(), QHBoxLayout()
        row.setSpacing(4)
        row2.setSpacing(4)
        col.addLayout(row)
        col.addLayout(row2)

        def label(text, r):
            lb = QLabel(text)
            lb.setStyleSheet(f"color:{G['dim']};font-size:11px;font-weight:500;background:transparent;border:none;")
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
        row.addWidget(_vsep())
        btn("B", "Bold   (Ctrl+B)", "b", f"color:{G['text']};font-weight:700;")
        btn("I", "Italic   (Ctrl+I)", "it", f"color:{G['yellow']};font-style:italic;")
        row.addWidget(_vsep())
        btn("sm", "Small text", "sm")
        btn("LG", "Large text", "lg")
        row.addWidget(_vsep())
        btn("` `", "Highlight as keyword", "kw", "color:#c792ea;")
        btn("Copy", "Make the selection a click-to-copy snippet: in the saved page a small COPY button "
                    "appears when you hover it   (Ctrl+Shift+C; press again to remove)", "cp", "color:#5eead4;font-weight:600;")
        row.addWidget(_vsep())
        b_clear = QPushButton("✕")
        b_clear.setToolTip("Clear formatting of the selection   (Ctrl+0)")
        b_clear.clicked.connect(lambda _=False: self.ent_code.clear_format())
        row.addWidget(b_clear)
        row.addStretch()
        self._fmt_hint = QLabel("")
        self._fmt_hint.setStyleSheet(f"color:{G['dim']};font-size:10px;background:transparent;border:none;")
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
        row2.addWidget(_vsep())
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
        row2.addWidget(_vsep())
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
                               "select text, then click  ·  Ctrl+B / I / 1-3  ·  Ctrl+Shift+C copy-snippet  ·  Ctrl+Shift+L / O lists  ·  Tab indents")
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
            self.setWindowTitle("NOTE-FORGE")
            self.status_lbl.setText("No file open")
            self._paint_status(False)
            self._update_footer()
            return
        name = os.path.basename(self.path) if self.path else "untitled"
        star = " *" if self.dirty else ""
        self.setWindowTitle(f"NOTE-FORGE — {name}{star}")
        self.status_lbl.setText(f"{'Editing' if self.path else 'New file'}  [{name}]{'  • unsaved' if self.dirty else ''}")
        self._paint_status(bool(self.dirty))
        self._update_footer()

    def _paint_status(self, dirty: bool):
        """Decorative: the status pill turns amber while there are unsaved changes."""
        state = "dirty" if dirty else "clean"
        if self.status_lbl.property("state") != state:
            self.status_lbl.setProperty("state", state)
            self.status_lbl.style().unpolish(self.status_lbl)
            self.status_lbl.style().polish(self.status_lbl)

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
        p = Path(tempfile.gettempdir()) / "NOTE-FORGE-preview.html"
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

    # ── V22: light / dark theme ─────────────────────────────────────
    def _toggle_theme(self):
        self.theme_switch.toggle()

    def _on_theme_switch(self, on: bool):
        self.set_theme("light" if on else "dark")

    def set_theme(self, name: str, persist: bool = True):
        """Switch the whole window between the dark (original) and light theme. Content, selection, undo history
        and the unsaved flag are never touched - only colours change."""
        name = "light" if name == "light" else "dark"
        self.theme_switch.set_state(name == "light")
        if persist:
            self._settings.setValue("theme", name)
        if name == THEME["name"]:
            return
        self.setUpdatesEnabled(False)
        try:
            apply_theme(name)
            widgets = [self] + self.findChildren(QWidget)
            for w in widgets:
                self._retheme_widget(w, name)
        finally:
            self.setUpdatesEnabled(True)
        for w in [self] + self.findChildren(QWidget):
            w.update()

    @staticmethod
    def _retheme_widget(w, name: str):
        ss = w.styleSheet()
        if ss:
            new = retheme(ss, name)
            if new != ss:
                w.setStyleSheet(new)
        for attr in ("_color", "_accent", "_tint"):             # colours painters keep from construction time
            v = getattr(w, attr, None)
            if isinstance(v, str):
                setattr(w, attr, theme_color(v, name))
        cols = getattr(w, "_colors", None)
        if isinstance(cols, (tuple, list)):
            w._colors = tuple(theme_color(c, name) for c in cols)
        if isinstance(w, QLabel) and w.textFormat() != Qt.TextFormat.PlainText:
            txt = w.text()
            if "color:" in txt:
                new = retheme(txt, name)
                if new != txt:
                    w.setText(new)
        if isinstance(w, QAbstractItemView):
            d = w.itemDelegate()
            if d is not None and isinstance(getattr(d, "_color", None), str):
                d._color = theme_color(d._color, name)
        if isinstance(w, QTreeWidget):
            it = QTreeWidgetItemIterator(w)
            while it.value():
                item = it.value()
                brush = item.foreground(0)
                if brush.style() != Qt.BrushStyle.NoBrush:
                    item.setForeground(0, QColor(theme_color(brush.color().name(), name)))
                it += 1
        if isinstance(w, RichEditor):
            w.retheme_colors()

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
        item.setData(0, KIND_ROLE, kind)
        col = tc(MODULE_COLORS[obj["color"]]["color"]) if kind == "module" else (G["text"] if kind == "section" else G["muted"])
        item.setForeground(0, QColor(col))
        f = item.font(0)
        f.setBold(kind == "module")                         # modules read as group headings
        item.setFont(0, f)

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
        self._update_footer()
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
        self._update_crumbs(kind, info)
        self._update_id_chip(kind, obj)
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
                n = len(obj["sections"])
                self.mod_list_hdr.count_lbl.setText(f"{n} section{'' if n == 1 else 's'}")
                self._tint_module_card(obj)
                self.detail_stack.setCurrentIndex(1)
            elif kind == "section":
                self.sec_name.setText(obj["name"])
                self.sec_list.clear()
                for e in obj["entries"]:
                    QTreeWidgetItem(self.sec_list, ["›  " + e["purpose"][:70]])
                n = len(obj["entries"])
                self.sec_list_hdr.count_lbl.setText(f"{n} entr{'y' if n == 1 else 'ies'}")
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
                self._update_strip()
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
        self._tint_module_card(m)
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
    app.setApplicationName("NOTE-FORGE")
    app.setWindowIcon(logo_icon())                       # V20: taskbar / title-bar icon
    app.setStyle("Fusion")
    pal = QPalette()
    for role, key in ((QPalette.ColorRole.Window, "bg"), (QPalette.ColorRole.WindowText, "text"),
                      (QPalette.ColorRole.Base, "bg2"), (QPalette.ColorRole.AlternateBase, "bg3"),
                      (QPalette.ColorRole.Text, "text"), (QPalette.ColorRole.Button, "bg3"),
                      (QPalette.ColorRole.ButtonText, "text"), (QPalette.ColorRole.Highlight, "accent"),
                      (QPalette.ColorRole.HighlightedText, "bg")):
        pal.setColor(role, QColor(G[key]))
    app.setPalette(pal)
    app.setStyleSheet(STYLESHEET + extra_css())          # applied once; dialogs inherit it

    win = MainWindow()
    if str(QSettings("NOTE-FORGE", "notes-creator").value("theme", "dark")) == "light":     # V22: remembered choice
        win.set_theme("light", persist=False)
    win.show()
    if len(sys.argv) > 1 and os.path.isfile(sys.argv[1]):
        win.open_path(sys.argv[1])
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
