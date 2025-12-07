# history.py — ประวัติการซื้อ (แสดง OrderID จริงในหมายเหตุ) + โชว์เฉพาะ ไอดี/Password (ตัวใหญ่ขึ้น)
import sys
import re
import html
from typing import List, Optional
from PyQt6.QtWidgets import (
    QApplication, QWidget, QLabel, QPushButton, QVBoxLayout, QHBoxLayout,
    QFrame, QScrollArea, QTextEdit
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QGuiApplication

from db_helper import StoreDB, normalize_platform

# ---------- Theme ----------
PANEL_BG   = "#161922"
PANEL_BR   = "rgba(255,255,255,0.10)"
TEXT       = "#E5E7EB"
TEXT_FADE  = "#9CA3AF"
TABLE_BG   = "#0F121A"
ACCENT     = "#8B5CF6"
BADGE_PENDING_BG = "#F59E0B"
BADGE_PAID_BG    = "#10B981"

APP_STYLES = f"""
* {{
  font-family: "Kanit","Noto Sans Thai","Segoe UI",system-ui,-apple-system,sans-serif;
  font-size: 14px;
  color: {TEXT};
}}
QWidget {{ background: transparent; }}
QFrame[p="surface"] {{
  background: {PANEL_BG};
  border: 1px solid {PANEL_BR};
  border-radius: 14px;
}}
QFrame[p="table"] {{
  background: {TABLE_BG};
  border: 1px solid {PANEL_BR};
  border-radius: 12px;
}}
QLabel[h="title"] {{
  font-size: 20px;
  font-weight: 900;
  letter-spacing: .5px;
}}
QPushButton[p="tab"] {{
  background: rgba(255,255,255,0.06);
  color: #E5E7EB;
  padding: 10px 16px;
  border-radius: 12px;
  border: 1px solid rgba(255,255,255,0.12);
  font-weight: 800;
}}
QPushButton[p="tab"]:hover {{ background: rgba(255,255,255,0.10); }}
QPushButton[p="tab"][active="true"] {{
  background: {ACCENT};
  color: #fff;
  border-color: transparent;
}}
QPushButton[p="back"] {{
  background: rgba(255,255,255,0.08);
  color: #E5E7EB;
  border: 1px solid rgba(255,255,255,0.16);
  border-radius: 12px;
  padding: 8px 14px;
  font-weight: 800;
}}
QPushButton[p="back"]:hover {{ background: rgba(255,255,255,0.14); }}
QLabel[c="muted"] {{ color: {TEXT_FADE}; }}
QFrame[r="row"] {{ border-bottom: 1px solid rgba(255,255,255,0.06); }}

/* กล่อง payload อ่านง่าย */
QTextEdit[role="payload"] {{
  background: rgba(255,255,255,0.04);
  border: 1px solid rgba(255,255,255,0.10);
  border-radius: 10px;
  padding: 10px 12px;
}}
"""

# ---------- Helper: ดึง user/pass จาก payload รูปแบบใดๆ ----------
def _extract_user_pass_from_any(payload: str) -> tuple[str, str]:
    """
    รองรับหลากหลายรูปแบบ:
      - "DELIVER: user/pass"
      - "Account: user/pass"
      - "ไอดี: user" + "รหัส: pass"
      - "ID: user" + "Password: pass"
      - บรรทัดเดียว "user/pass"
    """
    t = (payload or "").strip()

    m = re.search(r"(?i)\bDELIVER\s*:\s*([^/\s]+)\s*/\s*(\S+)", t)
    if m:
        return m.group(1).strip(), m.group(2).strip()

    m = re.search(r"(?i)\bAccount\s*:\s*([^/\s]+)\s*/\s*(\S+)", t)
    if m:
        return m.group(1).strip(), m.group(2).strip()

    mid = re.search(r"ไอดี\s*[:：]\s*(\S+)", t)
    mpw = re.search(r"(?:รหัส|พาสเวิร์ด|Password)\s*[:：]\s*(\S+)", t, flags=re.IGNORECASE)
    if mid and mpw:
        return mid.group(1).strip(), mpw.group(1).strip()

    mid = re.search(r"(?i)\bID\s*[:：]\s*(\S+)", t)
    mpw = re.search(r"(?i)\bPassword\s*[:：]\s*(\S+)", t)
    if mid and mpw:
        return mid.group(1).strip(), mpw.group(1).strip()

    m = re.search(r"^\s*(\S+)\s*/\s*(\S+)\s*$", t, flags=re.MULTILINE)
    if m:
        return m.group(1).strip(), m.group(2).strip()

    return "", ""

# ---------- Row ----------
class PurchaseRow(QFrame):
    def __init__(self, order_id: int, dt: str, title: str, price: float, info: str, status: str,
                 payload: Optional[str] = None):
        super().__init__()
        self.setProperty("r", "row")
        self._order_id = order_id  # เก็บไว้เพื่อแสดงในหมายเหตุเสมอ

        row = QHBoxLayout(self)
        row.setContentsMargins(16, 10, 16, 10)
        row.setSpacing(16)

        # วันที่/เวลา
        col_dt = QLabel(dt)
        col_dt.setMinimumWidth(160)
        col_dt.setProperty("c", "muted")
        row.addWidget(col_dt, 0)

        # สินค้า (#order • title)
        col_title = QLabel(f"#{order_id} • {title}")
        col_title.setWordWrap(True)
        row.addWidget(col_title, 2)

        # ราคา
        col_price = QLabel(f"{price:.2f} บาท")
        col_price.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        col_price.setMinimumWidth(92)
        row.addWidget(col_price, 0)

        # ========= ข้อมูล (หมายเหตุ = OrderID จริง + payload 2 บรรทัด ตัวใหญ่) =========
        self._has_payload = (status or "").lower() == "paid" and bool(payload)
        self._hidden = True  # เริ่มซ่อนรหัสผ่าน

        uid, pw = ("", "")
        if self._has_payload:
            uid, pw = _extract_user_pass_from_any(payload or "")
        self._uid = uid or "-"
        self._pw  = pw or "-"

        # QTextEdit read-only สำหรับแสดงผล
        self._info_edit = QTextEdit()
        self._info_edit.setProperty("role", "payload")
        self._info_edit.setReadOnly(True)
        self._info_edit.setAcceptRichText(True)
        self._info_edit.setMinimumHeight(110)
        self._info_edit.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._info_edit.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        # HTML เริ่มต้น
        info_html = self._format_orderid_only(self._order_id)
        payload_html = self._render_twoline_payload(self._hidden) if self._has_payload else ""
        self._info_edit.setHtml(self._wrap_container_html(info_html, payload_html))
        row.addWidget(self._info_edit, 3)

        # ========= status + ปุ่ม =========
        box = QVBoxLayout()
        box.setSpacing(6)
        box.addWidget(self._status_badge(status), 0, Qt.AlignmentFlag.AlignRight)

        if self._has_payload:
            btn_toggle = QPushButton("แสดง/ซ่อน รหัส")
            btn_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_toggle.clicked.connect(self._toggle)
            box.addWidget(btn_toggle, 0, Qt.AlignmentFlag.AlignRight)

            btn_copy = QPushButton("คัดลอกข้อความ")
            btn_copy.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_copy.clicked.connect(self._copy_to_clipboard)
            box.addWidget(btn_copy, 0, Qt.AlignmentFlag.AlignRight)

        box.addStretch(1)
        row.addLayout(box, 0)

    # ---------- HTML builders ----------
    def _wrap_container_html(self, info_html: str, payload_html: str) -> str:
        # ครอบทั้งหมดด้วย div; หมายเหตุขนาดปกติ ส่วน payload ทำตัวใหญ่ขึ้นในฟังก์ชัน _render_twoline_payload
        return (
            "<div style=\"font-family:'Kanit','Noto Sans Thai','Segoe UI',system-ui,-apple-system;"
            "font-size:15px; line-height:1.6; color:#E5E7EB;\">"
            f"{info_html}{payload_html}</div>"
        )

    def _format_orderid_only(self, order_id: int) -> str:
        # หมายเหตุโชว์ OrderID จริง (ไม่เติม DEMO-)
        safe = html.escape(str(order_id))
        return (
            "<div style='margin-bottom:10px;'>"
            "<div style='opacity:.85; font-weight:800; margin-bottom:4px;'>หมายเหตุ</div>"
            f"<div style='white-space:pre-wrap'><b>OrderID:</b> {safe}</div>"
            "</div><div style='height:8px'></div>"
        )

    def _render_twoline_payload(self, hidden: bool) -> str:
        # ทำตัวใหญ่ขึ้น เฉพาะบล็อค “ข้อมูลส่งให้ลูกค้า”
        uid = html.escape(self._uid)
        pw_text = "*****" if hidden and self._pw not in ("", "-") else html.escape(self._pw)
        return (
            "<div style='opacity:.9; font-weight:900; margin:2px 0 8px 0; font-size:16px;'>ข้อมูลส่งให้ลูกค้า</div>"
            "<div style=\"font-family:'JetBrains Mono','Cascadia Mono','Consolas',monospace;"
            "font-size:17px; line-height:1.7; letter-spacing:.2px;\">"
            f"<div style='white-space:pre-wrap'><span style='opacity:.9; font-weight:800'>ไอดี:</span> <span>{uid}</span></div>"
            f"<div style='white-space:pre-wrap'><span style='opacity:.9; font-weight:800'>Password:</span> <span>{pw_text}</span></div>"
            "</div>"
        )

    # ---------- Toggle / Copy ----------
    def _toggle(self):
        self._hidden = not self._hidden
        info_html = self._format_orderid_only(self._order_id)
        payload_html = self._render_twoline_payload(self._hidden) if self._has_payload else ""
        self._info_edit.setHtml(self._wrap_container_html(info_html, payload_html))

    def _copy_to_clipboard(self):
        # คัดลอกตามที่แสดง (ถ้า hidden จะคัดลอกรหัสแบบ *****)
        pw = "*****" if self._hidden and self._pw not in ("", "-") else self._pw
        text = f"ไอดี: {self._uid}\nPassword: {pw}"
        QGuiApplication.clipboard().setText(text)

    # ---------- Badge ----------
    def _status_badge(self, status: str) -> QLabel:
        st = (status or "").lower().strip()
        if st == "paid":
            bg, text = BADGE_PAID_BG, "ชำระแล้ว"
        else:
            bg, text = BADGE_PENDING_BG, "รอตรวจ"
        lbl = QLabel(text)
        lbl.setStyleSheet(
            f"QLabel{{background:{bg}; color:#0B1220; border-radius:10px; "
            f"padding:6px 10px; font-weight:900;}}"
        )
        lbl.setMinimumWidth(90)
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        return lbl

# ---------- Table ----------
class PurchaseTable(QWidget):
    def __init__(self):
        super().__init__()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(8)

        head = QFrame(); head.setProperty("p", "surface")
        h = QHBoxLayout(head); h.setContentsMargins(16, 12, 16, 12); h.setSpacing(16)
        h.addWidget(self._head_label("วันที่/เวลา", 140), 0)
        h.addWidget(self._head_label("สินค้า"), 2)
        h.addWidget(self._head_label("ราคา", align_right=True, minw=92), 0)
        h.addWidget(self._head_label("ข้อมูล"), 3)
        h.addWidget(self._head_label("สถานะ/การดำเนินการ", center=True, minw=160), 0)
        outer.addWidget(head)

        body = QFrame(); body.setProperty("p", "table")
        b = QVBoxLayout(body); b.setContentsMargins(10, 10, 10, 10); b.setSpacing(0)

        self.scroll = QScrollArea(); self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setStyleSheet("QScrollArea{background:transparent;} QScrollArea>viewport{background:transparent;}")

        self.container = QWidget()
        self.col = QVBoxLayout(self.container); self.col.setContentsMargins(0,0,0,0); self.col.setSpacing(0)
        self.scroll.setWidget(self.container)

        b.addWidget(self.scroll)
        outer.addWidget(body, 1)

    def _head_label(self, text, minw: int = 0, align_right: bool = False, center: bool = False):
        lbl = QLabel(text); lbl.setProperty("c", "muted"); lbl.setStyleSheet("font-weight: 800;")
        if minw: lbl.setMinimumWidth(minw)
        if center:
            lbl.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter)
        elif align_right:
            lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        return lbl

    def set_rows(self, rows: List[tuple]):
        while self.col.count():
            it = self.col.takeAt(0)
            w = it.widget()
            if w: w.setParent(None)
        if not rows:
            empty = QLabel("ยังไม่มีประวัติการซื้อในหมวดนี้")
            empty.setProperty("c", "muted")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setMinimumHeight(160)
            self.col.addWidget(empty)
        else:
            for (order_id, dt, title, price, info, status, payload) in rows:
                try:
                    pf = float(price)
                except Exception:
                    pf = 0.0
                self.col.addWidget(PurchaseRow(order_id, dt, title, pf, info, status, payload))
        self.col.addStretch(1)

# ---------- Page ----------
class PurchaseHistory(QWidget):
    def __init__(self, stacked_widget=None, username: str = "Guest", db: Optional[StoreDB] = None,
                 background_path: Optional[str] = None, back_index: Optional[int] = None):
        super().__init__()
        self.stacked_widget = stacked_widget
        self.username = username or "Guest"
        self.db = db
        self.background_path = background_path
        self.back_index = back_index

        self.setStyleSheet(APP_STYLES)

        root = QVBoxLayout(self); root.setContentsMargins(24, 18, 24, 24); root.setSpacing(14)

        # Top bar
        top = QHBoxLayout(); top.setSpacing(10)
        self.back_btn = QPushButton("← Back"); self.back_btn.setProperty("p", "back")
        self.back_btn.setCursor(Qt.CursorShape.PointingHandCursor); self.back_btn.clicked.connect(self._go_back)
        top.addWidget(self.back_btn, 0, Qt.AlignmentFlag.AlignLeft)

        title = QLabel("ประวัติการซื้อสินค้า"); title.setProperty("h", "title")
        top.addWidget(title, 0, Qt.AlignmentFlag.AlignVCenter); top.addStretch(1)
        root.addLayout(top)

        # Tabs
        tabs = QHBoxLayout(); tabs.setSpacing(12)
        self.btn_steam    = self._tab_btn("Steam")
        self.btn_ea       = self._tab_btn("EA")
        self.btn_rov      = self._tab_btn("ROV")
        self.btn_valorant = self._tab_btn("Valorant")
        for b in (self.btn_steam, self.btn_ea, self.btn_rov, self.btn_valorant):
            tabs.addWidget(b)
        root.addLayout(tabs)

        self.section_title = QLabel("Steam"); self.section_title.setStyleSheet("font-size:18px; font-weight:900;")
        root.addWidget(self.section_title)

        self.table = PurchaseTable(); root.addWidget(self.table, 1)

        # events
        self.btn_steam.clicked.connect(lambda: self._switch("Steam"))
        self.btn_ea.clicked.connect(lambda: self._switch("EA"))
        self.btn_rov.clicked.connect(lambda: self._switch("ROV"))
        self.btn_valorant.clicked.connect(lambda: self._switch("Valorant"))

        # first load
        self._switch("Steam", first=True)

    def set_user(self, username: str):
        self.username = username or "Guest"
        current = self.section_title.text().strip() or "Steam"
        self._switch(current, first=True)

    # ---- internals ----
    def _go_back(self):
        if self.stacked_widget is not None:
            if isinstance(self.back_index, int) and 0 <= self.back_index < self.stacked_widget.count():
                self.stacked_widget.setCurrentIndex(self.back_index)
                return
            preferred_names = ("Category", "UserHome", "Home", "MainMenu")
            for i in range(self.stacked_widget.count()):
                w = self.stacked_widget.widget(i)
                if w and w.__class__.__name__ in preferred_names:
                    self.stacked_widget.setCurrentIndex(i)
                    return
            self.stacked_widget.setCurrentIndex(0)
        else:
            self.close()

    def _tab_btn(self, text: str) -> QPushButton:
        b = QPushButton(text); b.setProperty("p", "tab")
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setProperty("active", False); b.style().unpolish(b); b.style().polish(b)
        return b

    def _mark_active(self, btn: QPushButton):
        for b in (self.btn_steam, self.btn_ea, self.btn_rov, self.btn_valorant):
            b.setProperty("active", b is btn); b.style().unpolish(b); b.style().polish(b)

    def _switch(self, tab: str, first: bool = False):
        tab = normalize_platform(tab)
        self.section_title.setText(tab)
        mapping = {"Steam": self.btn_steam, "EA": self.btn_ea, "ROV": self.btn_rov, "Valorant": self.btn_valorant}
        self._mark_active(mapping.get(tab, self.btn_steam))
        rows = self._fetch_rows(tab)
        self.table.set_rows(rows)

    def _pick(self, row, *names, default=""):
        keys = set(row.keys())
        for n in names:
            if n in keys:
                return row[n]
        return default

    def _fetch_rows(self, tab: str) -> List[tuple]:
        if self.db is None or not self.username:
            return []
        platform = normalize_platform(tab)
        try:
            recs = self.db.get_orders_by_platform(self.username, platform)
        except Exception:
            return []
        rows: List[tuple] = []
        for r in recs:
            oid    = self._pick(r, "id", default=0)
            dt     = self._pick(r, "created_at", "ts", "datetime", default="")
            title  = self._pick(r, "game_title", "title", default="")
            price  = self._pick(r, "price", "amount", default=0.0)
            info   = self._pick(r, "info", "note", default="")
            status = self._pick(r, "status", default="pending")
            payload = self.db.get_delivery_by_order(oid) if status.lower() == "paid" else None
            rows.append((oid, dt, title, price, info, status, payload))
        return rows


PurchaseHistoryPage = PurchaseHistory

# ---------- Standalone test ----------
if __name__ == "__main__":
    app = QApplication(sys.argv)
    db = StoreDB("folkgamestore.db")
    w = PurchaseHistory(username="FolkDev", db=db)
    w.resize(1280, 760)
    w.show()
    sys.exit(app.exec())
