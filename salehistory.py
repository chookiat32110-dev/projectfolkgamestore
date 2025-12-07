# salehistory.py

import sys, os, sqlite3
from typing import Optional, List, Tuple, Dict

from PyQt6.QtCore import Qt, QDate, QLocale, QPointF
from PyQt6.QtGui import (
    QFont, QPixmap, QIcon, QPainter, QColor, QLinearGradient
)
from PyQt6.QtWidgets import (
    QApplication, QWidget, QLabel, QPushButton, QVBoxLayout, QHBoxLayout,
    QFrame, QGridLayout, QDateEdit, QComboBox, QSpinBox, QTableWidget,
    QTableWidgetItem, QMessageBox, QHeaderView, QAbstractItemView,
    QCalendarWidget, QScrollArea
)

from db_helper import StoreDB

# ===== THEME (calm / single-tone) =====
ACCENT       = "#7C3AED"   # ม่วงเรียบ
ACCENT_HOVER = "#8B5CF6"   # โทนสว่างขึ้นเล็กน้อย
BORDER_SOFT  = "rgba(255,255,255,0.12)"
CARD_BG_TOP  = "#101320"
CARD_BG_BOT  = "#0B0E17"

BG_GRAD = """
QWidget {
    background: transparent;
    color: #E5E7EB;
}
"""

BTN_STYLE = f"""
QPushButton {{
  background: {ACCENT};
  color: white;
  font-weight: 800;
  border: 1px solid rgba(255,255,255,0.10);
  border-radius: 10px;
  padding: 8px 14px;
}}
QPushButton:hover {{ background: {ACCENT_HOVER}; }}
QPushButton:pressed {{ background: #6D28D9; }}
QPushButton:disabled {{ background: #3F2E7A; color: #C7BFFC; }}
"""

BTN_GHOST = f"""
QPushButton {{
  background: rgba(255,255,255,0.06);
  color: #E5E7EB;
  font-weight: 700;
  border: 1px solid {BORDER_SOFT};
  border-radius: 10px;
  padding: 8px 12px;
}}
QPushButton:hover {{ background: rgba(255,255,255,0.10); }}
QPushButton:checked {{
  background: {ACCENT};
  color: white;
  border-color: transparent;
}}
"""

CHIP_STYLE = """
QLabel {
  background: rgba(255,255,255,0.07);
  border: 1px solid rgba(255,255,255,0.12);
  border-radius: 10px;
  padding: 8px 12px;
  font-weight: 700;
  color: #D1D5DB;
}
"""

BADGE_STYLE = f"""
QLabel {{
  background: {ACCENT};
  color: white;
  font-weight: 900;
  border: 1px solid rgba(255,255,255,0.18);
  border-radius: 999px;
  padding: 6px 12px;
}}
"""

CARD_STYLE = f"""
QFrame#card {{
  background: qlineargradient(x1:0,y1:0,x2:0,y2:1,
    stop:0 {CARD_BG_TOP}, stop:1 {CARD_BG_BOT});
  border-radius: 14px;
  border: 1px solid {BORDER_SOFT};
}}
QFrame#card:hover {{ border: 1px solid rgba(167,139,250,0.45); }}
"""

TABLE_STYLE = f"""
QTableWidget {{
  background: rgba(15,19,32,0.55);
  gridline-color: rgba(255,255,255,0.06);
  selection-background-color: rgba(124,58,237,0.35);
  selection-color: #E5E7EB;
  border: 1px solid {BORDER_SOFT};
  border-radius: 10px;
}}
QHeaderView::section {{
  background: rgba(255,255,255,0.06);
  color: #E5E7EB;
  border: none;
  border-right: 1px solid rgba(255,255,255,0.06);
  padding: 10px 12px;
  font-weight: 900;
}}
"""


class SalesSummary(QWidget):
    """
    สรุปยอดขาย + รายละเอียดไอดีที่ขายออก
    """
    def __init__(
        self,
        db: Optional[StoreDB] = None,
        logo_path: str = "picapp/logo1.png",
        stacked_widget=None,
        back_index: Optional[int] = None,
        on_back=None,
        bg_path: Optional[str] = None,
    ):
        super().__init__()
        self.db = db or StoreDB("folkgamestore.db")
        self.conn: sqlite3.Connection = self.db.conn
        self.setWindowTitle("Sales Summary — FOLKGAMESTORE")
        self.setMinimumSize(1100, 760)
        self.setStyleSheet(BG_GRAD)

        # ----- Background image (optional) -----
        self._bg_pix = QPixmap()
        if bg_path and os.path.exists(bg_path):
            self._bg_pix = QPixmap(bg_path)

        self._stacked = stacked_widget
        self._back_index = back_index
        self._on_back_cb = on_back

        self.table, self.columns = self._detect_sales_table()

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        root.addWidget(self._build_top(logo_path))
        root.addWidget(self._build_quick_ranges())
        root.addWidget(self._build_filters())
        root.addWidget(self._build_kpis())

        # ตารางสรุปแบบ Grouped
        self.table_widget = self._build_table(
            headers=["ช่วงเวลา", "จำนวนออเดอร์", "รายได้รวม (บาท)"]
        )
        root.addWidget(self.table_widget, 1)

        # หัวข้อรายละเอียด
        sub_title = QLabel("รายละเอียดรายการที่ขายสำเร็จ (Paid)")
        sub_title.setStyleSheet("font-weight:900; margin-top:6px;")
        root.addWidget(sub_title)

        # ตารางรายละเอียด (เวลา/สินค้า/ไอดี/ราคา/OrderID)
        self.detail_table = self._build_table(
            headers=["เวลา", "สินค้า", "ไอดี (account_user)", "ราคา (บาท)", "OrderID"]
        )
        root.addWidget(self.detail_table, 2)

        self.refresh()

    # ----- Background painter -----
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        rect = self.rect()

        if not self._bg_pix.isNull():
            pw, ph = self._bg_pix.width(), self._bg_pix.height()
            if pw > 0 and ph > 0:
                scale = max(rect.width() / pw, rect.height() / ph)
                dw, dh = int(pw * scale), int(ph * scale)
                x = rect.x() + (rect.width() - dw) // 2
                y = rect.y() + (rect.height() - dh) // 2
                p.drawPixmap(x, y, dw, dh, self._bg_pix)
        else:
            # ใช้ QPointF ให้ถูกกับ PyQt6
            grad = QLinearGradient(
                QPointF(rect.left(), rect.top()),
                QPointF(rect.right(), rect.top())
            )
            grad.setColorAt(0.0, QColor("#0E111B"))
            grad.setColorAt(1.0, QColor("#0C1020"))
            p.fillRect(rect, grad)

        p.fillRect(rect, QColor(5, 7, 12, 140))
        super().paintEvent(e)

    # ---------- UI ----------
    def _build_top(self, logo_path: str) -> QWidget:
        bar = QWidget()
        h = QHBoxLayout(bar); h.setContentsMargins(0,0,0,6); h.setSpacing(12)

        back_btn = QPushButton("← Back")
        back_btn.setStyleSheet(BTN_STYLE)
        back_btn.clicked.connect(self._do_back)
        h.addWidget(back_btn, 0, Qt.AlignmentFlag.AlignVCenter)

        logo = QLabel(); logo.setFixedSize(40,40)
        pm = QPixmap(logo_path)
        if pm.isNull() and os.path.exists("logo.png"): pm = QPixmap("logo.png")
        if not pm.isNull():
            logo.setPixmap(pm.scaled(40,40, Qt.AspectRatioMode.KeepAspectRatio,
                                     Qt.TransformationMode.SmoothTransformation))
        else:
            logo.setStyleSheet(f"background:{ACCENT}; border-radius:8px;")
        h.addWidget(logo, 0, Qt.AlignmentFlag.AlignVCenter)

        title = QLabel("SALES SUMMARY")
        title.setFont(QFont("Kanit", 24, QFont.Weight.Black))
        title.setStyleSheet("color:#C9B6FF; letter-spacing:1px;")
        h.addWidget(title, 0, Qt.AlignmentFlag.AlignVCenter)

        chip = QLabel("สรุปยอดขาย + ดูไอดีที่ขายแล้ว")
        chip.setStyleSheet(CHIP_STYLE)
        h.addWidget(chip, 0, Qt.AlignmentFlag.AlignVCenter)

        h.addStretch(1)

        btn_refresh = QPushButton("↻ รีเฟรช")
        btn_refresh.setStyleSheet(BTN_STYLE)
        btn_refresh.clicked.connect(self.refresh)
        h.addWidget(btn_refresh, 0, Qt.AlignmentFlag.AlignVCenter)
        return bar

    def _build_quick_ranges(self) -> QWidget:
        wrap = QFrame(); wrap.setObjectName("card"); wrap.setStyleSheet(CARD_STYLE)
        lay = QHBoxLayout(wrap); lay.setContentsMargins(12,10,12,10); lay.setSpacing(8)

        def qbtn(text, fn):
            b = QPushButton(text)
            b.setCheckable(True)
            b.setStyleSheet(BTN_GHOST)
            b.clicked.connect(fn)
            return b

        lay.addWidget(QLabel("เลือกเร็ว:"), 0, Qt.AlignmentFlag.AlignVCenter)
        self.q_today  = qbtn("วันนี้", self._qr_today);         lay.addWidget(self.q_today)
        self.q_yest   = qbtn("เมื่อวาน", self._qr_yesterday);   lay.addWidget(self.q_yest)
        self.q_7d     = qbtn("7 วันล่าสุด", self._qr_last7);    lay.addWidget(self.q_7d)
        self.q_mth    = qbtn("เดือนนี้", self._qr_this_month);  lay.addWidget(self.q_mth)
        self.q_lm     = qbtn("เดือนที่แล้ว", self._qr_last_month); lay.addWidget(self.q_lm)
        self.q_ytd    = qbtn("ปีนี้ (YTD)", self._qr_ytd);      lay.addWidget(self.q_ytd)
        lay.addStretch(1)
        return wrap

    def _do_back(self):
        try:
            if callable(self._on_back_cb):
                self._on_back_cb()
                return
            if self._stacked is not None:
                idx = 0 if self._back_index is None else self._back_index
                self._stacked.setCurrentIndex(idx)
                return
            self.close()
        except Exception:
            self.close()

    def _arabic_locale(self) -> QLocale:
        try:
            return QLocale(QLocale.Language.English, QLocale.Country.UnitedStates)
        except Exception:
            return QLocale("en_US")

    def _arabic_dateedit(self, editor: QDateEdit):
        loc = self._arabic_locale()
        editor.setLocale(loc)
        editor.setDisplayFormat("yyyy-MM-dd")
        editor.setCalendarPopup(True)
        cal = QCalendarWidget(editor)
        cal.setLocale(loc)
        editor.setCalendarWidget(cal)

    def _build_filters(self) -> QWidget:
        wrap = QFrame(); wrap.setObjectName("card"); wrap.setStyleSheet(CARD_STYLE)
        outer = QVBoxLayout(wrap); outer.setContentsMargins(12,12,12,12); outer.setSpacing(8)

        row1 = QHBoxLayout(); row1.setSpacing(12)
        row2 = QHBoxLayout(); row2.setSpacing(12)

        self.period = QComboBox()
        self.period.addItems(["รายวัน", "รายเดือน", "รายปี", "กำหนดช่วง"])
        self.period.currentIndexChanged.connect(self._on_filter_change)
        self.period.setStyleSheet("padding:8px 10px; font-weight:800;")
        row1.addWidget(QLabel("ช่วงเวลา:"), 0, Qt.AlignmentFlag.AlignVCenter)
        row1.addWidget(self.period, 0, Qt.AlignmentFlag.AlignVCenter)

        self.day_edit = QDateEdit()
        self._arabic_dateedit(self.day_edit)
        self.day_edit.setDate(QDate.currentDate())
        self.day_edit.dateChanged.connect(self._on_filter_change)
        row1.addWidget(QLabel("วัน:"), 0, Qt.AlignmentFlag.AlignVCenter)
        row1.addWidget(self.day_edit, 0, Qt.AlignmentFlag.AlignVCenter)
        row1.addStretch(1)

        self.month_combo = QComboBox()
        self.month_combo.addItems([f"{m:02d}" for m in range(1, 13)])
        self.month_combo.currentIndexChanged.connect(self._on_filter_change)
        self.month_combo.setStyleSheet("padding:6px 10px;")

        self.year_spin = QSpinBox()
        self.year_spin.setRange(2000, 2100)
        self.year_spin.setValue(QDate.currentDate().year())
        self.year_spin.setLocale(self._arabic_locale())
        self.year_spin.valueChanged.connect(self._on_filter_change)

        row2.addWidget(QLabel("เดือน:"), 0, Qt.AlignmentFlag.AlignVCenter)
        row2.addWidget(self.month_combo, 0, Qt.AlignmentFlag.AlignVCenter)
        row2.addWidget(QLabel("ปี:"), 0, Qt.AlignmentFlag.AlignVCenter)
        row2.addWidget(self.year_spin, 0, Qt.AlignmentFlag.AlignVCenter)

        self.start_edit = QDateEdit()
        self._arabic_dateedit(self.start_edit)
        self.start_edit.setDate(QDate.currentDate().addMonths(-1))
        self.start_edit.dateChanged.connect(self._on_filter_change)

        self.end_edit = QDateEdit()
        self._arabic_dateedit(self.end_edit)
        self.end_edit.setDate(QDate.currentDate())
        self.end_edit.dateChanged.connect(self._on_filter_change)

        row2.addSpacing(16)
        row2.addWidget(QLabel("จาก:"), 0, Qt.AlignmentFlag.AlignVCenter)
        row2.addWidget(self.start_edit, 0, Qt.AlignmentFlag.AlignVCenter)
        row2.addWidget(QLabel("ถึง:"), 0, Qt.AlignmentFlag.AlignVCenter)
        row2.addWidget(self.end_edit, 0, Qt.AlignmentFlag.AlignVCenter)
        row2.addStretch(1)

        outer.addLayout(row1)
        outer.addLayout(row2)

        self._toggle_filter_inputs()
        return wrap

    def _build_kpis(self) -> QWidget:
        wrap = QWidget()
        grid = QGridLayout(wrap)
        grid.setContentsMargins(0, 0, 0, 4)
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(8)

        def kcard(title:str, with_extra=False):
            card = QFrame(); card.setObjectName("card"); card.setStyleSheet(CARD_STYLE)
            lay = QVBoxLayout(card); lay.setContentsMargins(16, 14, 16, 12); lay.setSpacing(8)
            lb = QLabel(title); lb.setStyleSheet("color:#9CA3AF; font-weight:800;")
            val = QLabel("—"); val.setFont(QFont("Kanit", 26, QFont.Weight.Black))
            val.setStyleSheet(f"color:{ACCENT_HOVER}; letter-spacing:0.3px;")
            lay.addWidget(lb); lay.addWidget(val)

            extra_container = None
            if with_extra:
                self.orders_cat_scroll = QScrollArea()
                self.orders_cat_scroll.setWidgetResizable(True)
                self.orders_cat_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
                self.orders_cat_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
                self.orders_cat_scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
                self.orders_cat_wrap = QWidget()
                self.orders_cat_layout = QHBoxLayout(self.orders_cat_wrap)
                self.orders_cat_layout.setContentsMargins(0, 0, 0, 0)
                self.orders_cat_layout.setSpacing(6)
                self.orders_cat_scroll.setWidget(self.orders_cat_wrap)
                lay.addWidget(self.orders_cat_scroll)
                extra_container = self.orders_cat_layout

            return card, val, extra_container

        self.k_total_rev_card, self.k_total_rev, _ = kcard("รายได้รวม", with_extra=False)
        self.k_orders_card,    self.k_orders, self.k_orders_extra = kcard("จำนวนออเดอร์", with_extra=True)

        grid.addWidget(self.k_total_rev_card, 0, 0, 1, 2)
        grid.addWidget(self.k_orders_card,     0, 2, 1, 2)
        return wrap

    def _build_table(self, headers: List[str]) -> QTableWidget:
        t = QTableWidget(0, len(headers))
        t.setHorizontalHeaderLabels(headers)
        t.setStyleSheet(TABLE_STYLE)
        t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        t.horizontalHeader().setStretchLastSection(True)
        for i in range(len(headers)-1):
            t.horizontalHeader().setSectionResizeMode(i, QHeaderView.ResizeMode.Stretch)
        t.horizontalHeader().setSectionResizeMode(len(headers)-1, QHeaderView.ResizeMode.ResizeToContents)
        t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        t.setAlternatingRowColors(True)
        return t

    def _on_filter_change(self, *args):
        self._toggle_filter_inputs()
        self.refresh()

    def _toggle_filter_inputs(self):
        mode = self.period.currentText()
        self.day_edit.setVisible(mode == "รายวัน")
        mon_vis = (mode == "รายเดือน")
        self.month_combo.setVisible(mon_vis)
        self.year_spin.setVisible(mode in ("รายเดือน", "รายปี"))
        range_vis = (mode == "กำหนดช่วง")
        self.start_edit.setVisible(range_vis)
        self.end_edit.setVisible(range_vis)

    # ---------- Quick range handlers ----------
    def _clear_qchecks(self):
        for b in (self.q_today, self.q_yest, self.q_7d, self.q_mth, self.q_lm, self.q_ytd):
            b.setChecked(False)

    def _qr_today(self):
        self._clear_qchecks(); self.q_today.setChecked(True)
        self.period.setCurrentText("รายวัน")
        self.day_edit.setDate(QDate.currentDate())
        self.refresh()

    def _qr_yesterday(self):
        self._clear_qchecks(); self.q_yest.setChecked(True)
        self.period.setCurrentText("รายวัน")
        self.day_edit.setDate(QDate.currentDate().addDays(-1))
        self.refresh()

    def _qr_last7(self):
        self._clear_qchecks(); self.q_7d.setChecked(True)
        self.period.setCurrentText("กำหนดช่วง")
        self.start_edit.setDate(QDate.currentDate().addDays(-6))
        self.end_edit.setDate(QDate.currentDate())
        self.refresh()

    def _qr_this_month(self):
        self._clear_qchecks(); self.q_mth.setChecked(True)
        self.period.setCurrentText("รายเดือน")
        today = QDate.currentDate()
        self.year_spin.setValue(today.year())
        self.month_combo.setCurrentIndex(today.month()-1)
        self.refresh()

    def _qr_last_month(self):
        self._clear_qchecks(); self.q_lm.setChecked(True)
        self.period.setCurrentText("กำหนดช่วง")
        today = QDate.currentDate()
        first_this = QDate(today.year(), today.month(), 1)
        first_prev = first_this.addMonths(-1)
        last_prev  = first_this.addDays(-1)
        self.start_edit.setDate(first_prev)
        self.end_edit.setDate(last_prev)
        self.refresh()

    def _qr_ytd(self):
        self._clear_qchecks(); self.q_ytd.setChecked(True)
        self.period.setCurrentText("กำหนดช่วง")
        today = QDate.currentDate()
        self.start_edit.setDate(QDate(today.year(), 1, 1))
        self.end_edit.setDate(today)
        self.refresh()

    # ---------- DB detection ----------
    def _detect_sales_table(self) -> Tuple[str, Dict[str, str]]:
        cur = self.conn.cursor()
        names = [r[0] for r in cur.execute(
            "SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
        candidates = ["orders", "history", "purchase_history", "sales"]
        table = next((c for c in candidates if c in names), names[0] if names else "orders")

        cols = {c[1]: c for c in cur.execute(f"PRAGMA table_info({table})").fetchall()}
        colnames = {k.lower(): k for k in cols.keys()}

        def pick(possible, default):
            for p in possible:
                if p.lower() in colnames: return colnames[p.lower()]
            return default

        c_created = pick(["created_at","created","createdAt","timestamp","ts","datetime","date"],
                         next(iter(colnames.values()), "created_at"))
        c_status  = pick(["status","state"], None)
        c_price   = pick(["total_price","amount","product_price","price"], None)
        c_cat     = pick(["platform","category","type","game","service"], None)
        return table, {"created": c_created, "status": c_status, "price": c_price, "category": c_cat}

    # ---------- Query ----------
    def refresh(self):
        try:
            mode = self.period.currentText()
            if mode == "รายวัน":
                start = self.day_edit.date().toString("yyyy-MM-dd")
                end   = self.day_edit.date().addDays(1).toString("yyyy-MM-dd")
                fmt = "%Y-%m-%d"
            elif mode == "รายเดือน":
                y = self.year_spin.value(); m = int(self.month_combo.currentText())
                start = QDate(y, m, 1).toString("yyyy-MM-dd")
                end   = QDate(y, m, 1).addMonths(1).toString("yyyy-MM-dd")
                fmt = "%Y-%m-%d"
            elif mode == "รายปี":
                y = self.year_spin.value()
                start = QDate(y, 1, 1).toString("yyyy-MM-dd")
                end   = QDate(y+1, 1, 1).toString("yyyy-MM-dd")
                fmt = "%Y-%m"
            else:
                start = self.start_edit.date().toString("yyyy-MM-dd")
                end   = self.end_edit.date().addDays(1).toString("yyyy-MM-dd")
                fmt = "%Y-%m-%d"

            rows, kpi = self._query_grouped(start, end, fmt)
            self._render_table(self.table_widget, rows)
            self._render_kpis(kpi)

            cat_rows = self._query_by_category(start, end)
            self._render_orders_category_inline(cat_rows)

            # ตารางรายละเอียด
            details = self._query_sold_detail(start, end)
            self._render_detail(details)

        except Exception as e:
            QMessageBox.critical(self, "Error", f"{e}")

    def _status_clause(self) -> str:
        s = self.columns.get("status")
        if not s: return ""
        return f" AND lower(\"{s}\") IN ('paid','success','approved','complete','completed') "

    def _query_grouped(self, start: str, end: str, fmt: str) -> Tuple[List[Tuple], Dict]:
        t = self.table
        c_created = self.columns["created"]
        c_price   = self.columns["price"] or "price"

        if fmt == "%Y-%m":
            group_expr = f"strftime('%Y-%m', {c_created})"
        else:
            group_expr = f"date({c_created})"

        where = f" WHERE {c_created} >= ? AND {c_created} < ? " + self._status_clause()

        sql_rows = f"""
            SELECT {group_expr} AS g, COUNT(*) AS orders, SUM(COALESCE({c_price},0)) AS revenue
            FROM {t}
            {where}
            GROUP BY g
            ORDER BY g ASC
        """

        cur = self.conn.cursor()
        try:
            rows = cur.execute(sql_rows, (start, end)).fetchall()
        except sqlite3.OperationalError:
            sql_rows = sql_rows.replace(c_created, f"datetime({c_created})")
            rows = cur.execute(sql_rows, (start, end)).fetchall()

        sql_kpi = f"""
            SELECT COUNT(*) AS orders, SUM(COALESCE({c_price},0)) AS revenue
            FROM {t}
            {where}
        """
        krow = cur.execute(sql_kpi, (start, end)).fetchone()
        orders = int(krow[0] or 0)
        revenue = float(krow[1] or 0.0)

        return rows, {"orders": orders, "revenue": revenue}

    def _query_by_category(self, start: str, end: str) -> List[Tuple]:
        t = self.table
        c_created = self.columns["created"]
        c_price   = self.columns["price"] or "price"
        c_cat     = self.columns.get("category")

        if not c_cat:
            rows, _ = self._query_grouped(start, end, "%Y-%m-%d")
            return [("ไม่ระบุ", sum(int(o or 0) for _, o, _ in rows), 0.0)]

        where = f" WHERE {c_created} >= ? AND {c_created} < ? " + self._status_clause()
        sql = f"""
            SELECT COALESCE({c_cat}, 'ไม่ระบุ') AS cat,
                   COUNT(*) AS orders,
                   SUM(COALESCE({c_price},0)) AS revenue
            FROM {t}
            {where}
            GROUP BY cat
            ORDER BY orders DESC
        """
        cur = self.conn.cursor()
        try:
            rows = cur.execute(sql, (start, end)).fetchall()
        except sqlite3.OperationalError:
            sql = sql.replace(c_created, f"datetime({c_created})")
            rows = cur.execute(sql, (start, end)).fetchall()
        return rows

    # ===== NEW: รายละเอียดไอดีที่ขายแล้ว =====
    def _query_sold_detail(self, start: str, end: str) -> List[Tuple]:
        """
        คืน [(created_at, game_title, account_user, price, order_id), ...]
        เลือกเฉพาะ orders.status = paid (หรือคำที่เทียบเท่า) และ join inventory เพื่อดึง account_user
        """
        cur = self.conn.cursor()
        sql = """
            SELECT o.created_at,
                   o.game_title,
                   COALESCE(i.account_user, '') AS account_user,
                   o.price,
                   o.id AS order_id
            FROM orders o
            LEFT JOIN inventory i ON i.sold_order_id = o.id
            WHERE o.created_at >= ? AND o.created_at < ?
              AND lower(o.status) IN ('paid','success','approved','complete','completed')
            ORDER BY datetime(o.created_at) DESC, o.id DESC
        """
        rows = cur.execute(sql, (start, end)).fetchall()
        # ถ้าไม่มี account_user ให้แสดง "-" (ไม่พยายามแตกจาก legacy เพื่อให้ง่ายและเร็ว)
        out = []
        for r in rows:
            acc = (r["account_user"] or "").strip() if "account_user" in r.keys() else ""
            out.append((r["created_at"], r["game_title"], (acc or "-"), float(r["price"] or 0.0), int(r["order_id"])))
        return out

    def _render_table(self, table: QTableWidget, rows: List[Tuple]):
        table.setRowCount(0)
        for row in rows:
            r = table.rowCount(); table.insertRow(r)
            for c, val in enumerate(row):
                if isinstance(val, (int, float)) and c > 0:
                    if c == len(row)-1:
                        item = QTableWidgetItem(f"{float(val or 0.0):,.2f}")
                    else:
                        item = QTableWidgetItem(f"{int(val or 0):,}")
                else:
                    item = QTableWidgetItem(str(val))
                table.setItem(r, c, item)
        table.resizeRowsToContents()

    def _render_detail(self, rows: List[Tuple]):
        """แสดงตารางรายละเอียดไอดีที่ขายแล้ว"""
        t = self.detail_table
        t.setRowCount(0)
        for created_at, title, account_user, price, order_id in rows:
            r = t.rowCount(); t.insertRow(r)
            t.setItem(r, 0, QTableWidgetItem(str(created_at or "")))
            t.setItem(r, 1, QTableWidgetItem(str(title or "")))
            t.setItem(r, 2, QTableWidgetItem(str(account_user or "-")))
            t.setItem(r, 3, QTableWidgetItem(f"{float(price or 0.0):,.2f}"))
            t.setItem(r, 4, QTableWidgetItem(str(order_id)))
        t.resizeRowsToContents()

    def _render_kpis(self, k: Dict):
        self.k_total_rev.setText(f"{k['revenue']:,.2f} ฿")
        self.k_orders.setText(f"{k['orders']:,} ออเดอร์")

    def _render_orders_category_inline(self, rows: List[Tuple]):
        layout = getattr(self, "k_orders_extra", None)
        if layout is None:
            return
        while layout.count():
            item = layout.takeAt(0)
            w = item.widget()
            if w:
                w.setParent(None)
        for cat, orders, _ in rows:
            lb = QLabel(f"{cat}: {int(orders or 0):,}")
            lb.setStyleSheet(BADGE_STYLE)
            layout.addWidget(lb, 0, Qt.AlignmentFlag.AlignVCenter)
        if layout.count() == 0:
            lb = QLabel("No category data")
            lb.setStyleSheet(CHIP_STYLE)
            layout.addWidget(lb, 0, Qt.AlignmentFlag.AlignVCenter)


# ===== Standalone test =====
if __name__ == "__main__":
    try:
        QLocale.setDefault(QLocale(QLocale.Language.English, QLocale.Country.UnitedStates))
    except Exception:
        QLocale.setDefault(QLocale("en_US"))

    app = QApplication(sys.argv)
    app.setWindowIcon(QIcon())
    w = SalesSummary(db=StoreDB("folkgamestore.db"), bg_path="picapp/bg1.png")
    w.resize(1200, 820)
    w.show()
    sys.exit(app.exec())
