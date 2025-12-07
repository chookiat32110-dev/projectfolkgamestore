# admin.py — Admin essentials: Orders, Inventory, Catalog, Maintenance (refined UI + Logout + Image picker + BG + Sales window)

import os
import shutil
import sys
from typing import Optional, List

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont, QPixmap, QColor, QImageReader
from PyQt6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTabWidget, QTableWidget, QTableWidgetItem, QHeaderView, QLineEdit,
    QComboBox, QMessageBox, QFrame, QDialog, QVBoxLayout as QV,
    QHBoxLayout as QH, QSizePolicy, QInputDialog, QSpacerItem, QStackedWidget,
    QFileDialog, QTextEdit, QSpinBox, QDoubleSpinBox, QGridLayout, QAbstractItemView
)

from db_helper import StoreDB

# ===== hook sales summary if available =====
try:
    from salehistory import SalesSummary
except Exception:
    SalesSummary = None

# -------------------------- theme --------------------------
ACCENT = "#8B5CF6"
ACCENT_SOFT = "rgba(139,92,246,0.25)"
TEXT_MUTED = "#9CA3AF"

ADMIN_STYLES = f"""
* {{
  font-family: "Kanit","Noto Sans Thai","Segoe UI",system-ui,-apple-system,sans-serif;
  font-size: 14px;
}}
QWidget {{ background: #0B1020; color: #E5E7EB; }}
QFrame[card="1"] {{
  background: rgba(18, 23, 42, 0.86);
  border: 1px solid rgba(255,255,255,0.08);
  border-radius: 14px;
}}
QPushButton[btn="primary"] {{
  background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 {ACCENT}, stop:1 #06B6D4);
  color:#fff; border: none; border-radius: 12px; padding: 10px 14px; font-weight: 800;
}}
QPushButton[btn="ghost"] {{
  background: rgba(255,255,255,0.08); color:#EDE9FE; border:1px solid rgba(255,255,255,0.14);
  border-radius: 10px; padding: 8px 12px; font-weight: 800;
}}
QPushButton[btn="danger"] {{
  background: rgba(248,113,113,0.18); color:#fecaca; border:1px solid rgba(248,113,113,0.35);
  border-radius: 10px; padding: 8px 12px; font-weight: 800;
}}
QTabWidget::pane {{ border:1px solid rgba(255,255,255,0.08); border-radius:12px; top:-1px; }}
QTabBar::tab {{
  background: #10162A; color:#CBD5E1; padding:10px 14px; margin:4px; border-radius:10px;
}}
QTabBar::tab:selected {{ color:#fff; background: {ACCENT_SOFT}; }}
QHeaderView::section {{
  background:#0E1426; color:#CBD5E1; border:none; padding:8px; font-weight:700;
  border-bottom:1px solid rgba(255,255,255,0.08);
}}
QTableWidget {{
  gridline-color: rgba(255,255,255,0.06);
  selection-background-color: rgba(139,92,246,0.25);
  selection-color: #fff;
  alternate-background-color: rgba(255,255,255,0.02);
}}
"""

# ---------- helpers / schema guards ----------
def _has_column(conn, table: str, col: str) -> bool:
    try:
        cur = conn.execute(f"PRAGMA table_info({table})")
        return any(str(r[1]).lower() == col.lower() for r in cur.fetchall())
    except Exception:
        return False

def ensure_extra_schema(db: StoreDB):
    # inventory
    db.conn.execute("""
        CREATE TABLE IF NOT EXISTS inventory(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            platform   TEXT NOT NULL,
            title      TEXT NOT NULL,
            account    TEXT,
            account_user TEXT,
            account_pass TEXT,
            note       TEXT,
            is_sold    INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
            sold_at    TEXT,
            sold_order_id INTEGER
        )
    """)
    try:
        if not _has_column(db.conn, "inventory", "account_user"):
            db.conn.execute("ALTER TABLE inventory ADD COLUMN account_user TEXT;")
        if not _has_column(db.conn, "inventory", "account_pass"):
            db.conn.execute("ALTER TABLE inventory ADD COLUMN account_pass TEXT;")
    except Exception:
        pass

    db.conn.execute("CREATE INDEX IF NOT EXISTS idx_inv_platform  ON inventory(platform);")
    db.conn.execute("CREATE INDEX IF NOT EXISTS idx_inv_available ON inventory(platform,is_sold);")

    # order_slips
    db.conn.execute("""
        CREATE TABLE IF NOT EXISTS order_slips(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            path TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
        )
    """)
    # order_deliveries
    db.conn.execute("""
        CREATE TABLE IF NOT EXISTS order_deliveries(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            username TEXT NOT NULL,
            payload  TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
        )
    """)

    # catalog
    db.conn.execute("""
        CREATE TABLE IF NOT EXISTS catalog(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category    TEXT NOT NULL,
            title       TEXT NOT NULL,
            price       REAL NOT NULL DEFAULT 0,
            image_path  TEXT,
            stock       INTEGER NOT NULL DEFAULT 0,
            description TEXT,
            created_at  TEXT NOT NULL DEFAULT (datetime('now','localtime'))
        )
    """)
    db.conn.execute("CREATE INDEX IF NOT EXISTS idx_catalog_cat ON catalog(category);")
    db.conn.execute("CREATE INDEX IF NOT EXISTS idx_catalog_title ON catalog(title);")

    db.conn.commit()

def normalize_platform(name: str) -> str:
    n = (name or "").strip().lower()
    if n in ("steam",):                        return "Steam"
    if n in ("ea", "origin"):                  return "EA"
    if n in ("rov", "arena of valor", "aov"):  return "ROV"
    if n in ("valorant", "riot", "riot games"):return "Valorant"
    return (name or "").strip()

# -------------------------- TopBar --------------------------
class TopBar(QWidget):
    def __init__(self, parent=None, logo_path: str | None = None,
                 on_logout=None, db_path_text: str = "",
                 on_open_sales=None):
        super().__init__(parent)
        self.on_logout = on_logout
        self.on_open_sales = on_open_sales
        self.setProperty("card", "1")
        root = QHBoxLayout(self)
        root.setContentsMargins(14, 10, 14, 10)
        root.setSpacing(12)

        left = QHBoxLayout(); left.setSpacing(10)
        logo = QLabel()
        logo.setFixedSize(30, 30)
        if logo_path:
            pm = QPixmap(logo_path)
            if not pm.isNull():
                logo.setPixmap(pm.scaled(30, 30, Qt.AspectRatioMode.KeepAspectRatio,
                                         Qt.TransformationMode.SmoothTransformation))
        left.addWidget(logo, 0, Qt.AlignmentFlag.AlignVCenter)

        title = QLabel("FOLKGAMESTORE — Admin")
        title.setFont(QFont("Kanit", 20, QFont.Weight.Black))
        left.addWidget(title, 0, Qt.AlignmentFlag.AlignVCenter)

        chip = QLabel(db_path_text or "")
        chip.setStyleSheet("color:#C4B5FD; background:rgba(139,92,246,0.12);"
                           "border:1px solid rgba(139,92,246,0.35);"
                           "padding:6px 10px; border-radius:10px; font-weight:700;")
        left.addWidget(chip, 0, Qt.AlignmentFlag.AlignVCenter)

        root.addLayout(left, 0)
        root.addStretch(1)

        # เปิด salehistory เป็นหน้าต่างแยก
        btn_sales = QPushButton("📈 ดูยอดขาย")
        btn_sales.setProperty("btn", "ghost")
        btn_sales.clicked.connect(self._on_open_sales_click)
        root.addWidget(btn_sales, 0, Qt.AlignmentFlag.AlignVCenter)

        logout = QPushButton("Logout")
        logout.setProperty("btn", "ghost")
        logout.clicked.connect(self._do_logout)
        root.addWidget(logout, 0, Qt.AlignmentFlag.AlignVCenter)

    def _on_open_sales_click(self):
        if callable(self.on_open_sales):
            self.on_open_sales()

    def _do_logout(self):
        if callable(self.on_logout):
            self.on_logout()

# -------------------------- Admin Panel --------------------------
class AdminPanel(QWidget):
    def __init__(self,
                 db: Optional[StoreDB] = None,
                 stacked_widget=None,
                 login_index: int = 0,
                 logo_path: str | None = "picapp/logo1.png",
                 on_logout=None,
                 bg_path: str | None = "picapp/bg.png"):
        super().__init__()
        self.db = db or StoreDB("folkgamestore.db")
        ensure_extra_schema(self.db)

        # navigation back to login
        self.stacked_widget = stacked_widget
        self.login_index = login_index
        self._external_logout_cb = on_logout

        self._inv_has_userpass = (
            _has_column(self.db.conn, "inventory", "account_user")
            and _has_column(self.db.conn, "inventory", "account_pass")
        )

        self.setWindowTitle("FOLKGAMESTORE — Admin")
        self.setMinimumSize(1200, 820)
        self.setStyleSheet(ADMIN_STYLES)

        # --- Background layer (image) ---
        self._bg_path = bg_path
        self._bg_label = QLabel(self)  # ชั้นพื้นหลัง
        self._bg_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._bg_label.lower()

        self._bg_pix = None
        if self._bg_path and os.path.exists(self._bg_path):
            pix = QPixmap(self._bg_path)
            if not pix.isNull():
                self._bg_pix = pix

        def _update_bg():
            if not self._bg_pix:
                self._bg_label.clear()
                self._bg_label.setGeometry(0, 0, self.width(), self.height())
                return
            self._bg_label.setGeometry(0, 0, self.width(), self.height())
            scaled = self._bg_pix.scaled(self.size(),
                                         Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                                         Qt.TransformationMode.SmoothTransformation)
            self._bg_label.setPixmap(scaled)

        self._update_bg = _update_bg
        self._update_bg()

        # sales separate window
        self._sales_window: Optional[QWidget] = None

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        # Header (TopBar)
        self.topbar = TopBar(self, logo_path=logo_path,
                             on_logout=self._logout,
                             db_path_text=f"DB: {self.db.path}",
                             on_open_sales=self._open_sales_window)
        root.addWidget(self.topbar)

        # Tabs (ไม่มีแท็บ Sales แล้ว)
        self.tabs = QTabWidget()
        root.addWidget(self.tabs, 1)

        self._init_orders_tab()
        self._init_inventory_tab()
        self._init_catalog_tab()
        self._init_maintenance_tab()

        self.reload_orders()
        self.reload_inventory()
        self._load_catalog()

    # ===== Sales window (no tab) =====
    def _open_sales_window(self):
        if SalesSummary is None:
            QMessageBox.warning(self, "ยังไม่พร้อม",
                                "ไม่พบคลาส SalesSummary ใน salehistory.py\nกรุณาตรวจสอบไฟล์ salehistory.py")
            return
        try:
            # สร้างครั้งเดียวแล้ว reuse
            if self._sales_window is None or not isinstance(self._sales_window, QWidget):
                self._sales_window = SalesSummary(db=self.db, logo_path="picapp/logo1.png")
            self._sales_window.setWindowModality(Qt.WindowModality.NonModal)
            self._sales_window.show()
            self._sales_window.raise_()
            self._sales_window.activateWindow()
        except Exception as e:
            QMessageBox.critical(self, "เปิดยอดขายไม่สำเร็จ", str(e))

    def set_background(self, path: str | None):
        """เปลี่ยนภาพพื้นหลังระหว่างรันได้"""
        self._bg_path = path
        self._bg_pix = None
        if self._bg_path and os.path.exists(self._bg_path):
            pix = QPixmap(self._bg_path)
            if not pix.isNull():
                self._bg_pix = pix
        if hasattr(self, "_update_bg"):
            self._update_bg()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "_update_bg"):
            self._update_bg()

    def set_logout_handler(self, fn):
        self._external_logout_cb = fn

    def _logout(self):
        if callable(self._external_logout_cb):
            self._external_logout_cb(); return
        if self.stacked_widget is not None:
            try:
                self.stacked_widget.setCurrentIndex(self.login_index); return
            except Exception:
                pass
        p = self.parent()
        while p and not isinstance(p, QStackedWidget):
            p = p.parent()
        if isinstance(p, QStackedWidget):
            p.setCurrentIndex(0)
        else:
            self.hide()

    # ---------------- ORDERS ----------------
    def _init_orders_tab(self):
        wrap = QFrame(); wrap.setProperty("card","1")
        l = QVBoxLayout(wrap); l.setContentsMargins(12,12,12,12); l.setSpacing(10)

        filt = QFrame(); filt.setProperty("card","1")
        fl = QH(filt); fl.setContentsMargins(10,10,10,10); fl.setSpacing(8)
        title = QLabel("Orders"); title.setFont(QFont("Kanit", 16, QFont.Weight.Bold))
        fl.addWidget(title)
        fl.addItem(QSpacerItem(20,0, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum))
        fl.addWidget(QLabel("ค้นหา:"))
        self.order_q = QLineEdit(); self.order_q.setPlaceholderText("username / title / info"); fl.addWidget(self.order_q, 2)
        self.order_platform = QComboBox(); self.order_platform.addItems(["(ทั้งหมด)", "Steam", "EA", "ROV", "Valorant"]); fl.addWidget(self.order_platform)
        self.order_status = QComboBox(); self.order_status.addItems(["(ทั้งหมด)", "pending", "paid"]); fl.addWidget(self.order_status)
        btn_search = QPushButton("ค้นหา"); btn_search.setProperty("btn","ghost"); btn_search.clicked.connect(self.reload_orders); fl.addWidget(btn_search)
        btn_clear  = QPushButton("ล้าง");   btn_clear.setProperty("btn","ghost"); btn_clear.clicked.connect(self._clear_order_filters); fl.addWidget(btn_clear)
        l.addWidget(filt)

        table_card = QFrame(); table_card.setProperty("card","1")
        tl = QVBoxLayout(table_card); tl.setContentsMargins(8,8,8,8); tl.setSpacing(6)
        self.tbl_orders = QTableWidget(0, 9)
        self.tbl_orders.setHorizontalHeaderLabels(["ID","Created","User","Platform","Title","Price","Status","Info","Slip"])
        self.tbl_orders.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.tbl_orders.horizontalHeader().setStretchLastSection(True)
        self.tbl_orders.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tbl_orders.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tbl_orders.setAlternatingRowColors(True)
        self.tbl_orders.verticalHeader().setVisible(False)
        self.tbl_orders.setColumnWidth(0, 60); self.tbl_orders.setColumnWidth(1, 150)
        self.tbl_orders.setColumnWidth(2, 110); self.tbl_orders.setColumnWidth(3, 90)
        self.tbl_orders.setColumnWidth(5, 70);  self.tbl_orders.setColumnWidth(6, 90)
        self.tbl_orders.setColumnWidth(8, 70)
        tl.addWidget(self.tbl_orders, 1)
        l.addWidget(table_card, 1)

        act_card = QFrame(); act_card.setProperty("card","1")
        act = QH(act_card); act.setContentsMargins(10,10,10,10); act.setSpacing(8)
        self.btn_mark_paid = QPushButton("✅ ยืนยันชำระ (auto-match stock) → ส่งไอดีให้ลูกค้า"); self.btn_mark_paid.setProperty("btn","primary"); self.btn_mark_paid.clicked.connect(self._mark_selected_order_paid); act.addWidget(self.btn_mark_paid)
        self.btn_assign = QPushButton("🧩 จับคู่สต็อก (เลือกเอง) → ส่งไอดีให้ลูกค้า"); self.btn_assign.setProperty("btn","ghost"); self.btn_assign.clicked.connect(self._assign_stock_manual); act.addWidget(self.btn_assign)
        self.btn_undo = QPushButton("↩️ คืนสต็อก/ยกเลิกการขาย"); self.btn_undo.setProperty("btn","ghost"); self.btn_undo.clicked.connect(self._undo_sale_for_selected); act.addWidget(self.btn_undo)
        self.btn_preview_slip = QPushButton("🖼️ พรีวิวสลิป"); self.btn_preview_slip.setProperty("btn","ghost"); self.btn_preview_slip.clicked.connect(self._open_slip_preview_for_selected); act.addWidget(self.btn_preview_slip)
        self.btn_refresh_orders = QPushButton("↻ รีเฟรช"); self.btn_refresh_orders.setProperty("btn","ghost"); self.btn_refresh_orders.clicked.connect(self.reload_orders); act.addWidget(self.btn_refresh_orders)
        act.addStretch(1)
        l.addWidget(act_card)
        self.tabs.addTab(wrap, "Orders")

    def _clear_order_filters(self):
        self.order_q.clear(); self.order_platform.setCurrentIndex(0); self.order_status.setCurrentIndex(0); self.reload_orders()

    def _paint_status_cell(self, item: QTableWidgetItem):
        txt = (item.text() or "").lower()
        if txt == "paid": item.setForeground(QColor("#34D399"))
        elif txt == "pending": item.setForeground(QColor("#FBBF24"))

    def reload_orders(self):
        q = self.order_q.text().strip()
        platform = self.order_platform.currentText()
        status = self.order_status.currentText()
        sql = ("SELECT id, created_at, username, platform, game_title, price, status, COALESCE(info,'') info "
               "FROM orders WHERE 1=1 ")
        params: List = []
        if platform != "(ทั้งหมด)": sql += " AND lower(platform)=lower(?) "; params.append(platform)
        if status != "(ทั้งหมด)":   sql += " AND status=? "; params.append(status)
        if q:
            like = f"%{q}%"; sql += " AND (username LIKE ? OR game_title LIKE ? OR info LIKE ?) "; params.extend([like, like, like])
        sql += " ORDER BY datetime(created_at) DESC, id DESC"
        rows = self.db.conn.execute(sql, params).fetchall()

        self.tbl_orders.setRowCount(0)
        for r in rows:
            row = self.tbl_orders.rowCount(); self.tbl_orders.insertRow(row)
            self.tbl_orders.setItem(row, 0, QTableWidgetItem(str(r["id"])))
            self.tbl_orders.setItem(row, 1, QTableWidgetItem(str(r["created_at"])))
            self.tbl_orders.setItem(row, 2, QTableWidgetItem(r["username"]))
            self.tbl_orders.setItem(row, 3, QTableWidgetItem(r["platform"]))
            self.tbl_orders.setItem(row, 4, QTableWidgetItem(r["game_title"]))
            self.tbl_orders.setItem(row, 5, QTableWidgetItem(str(r["price"])))
            st = QTableWidgetItem(r["status"]); self._paint_status_cell(st); self.tbl_orders.setItem(row, 6, st)
            self.tbl_orders.setItem(row, 7, QTableWidgetItem(r["info"]))
            slip = self.db.conn.execute("SELECT path FROM order_slips WHERE order_id=? ORDER BY id DESC LIMIT 1", (r["id"],)).fetchone()
            self.tbl_orders.setItem(row, 8, QTableWidgetItem("มี" if (slip and slip["path"]) else "-"))

    # ----- Orders helpers / actions -----
    def _get_selected_order_id(self) -> Optional[int]:
        sel = self.tbl_orders.selectedIndexes()
        if not sel: return None
        row = sel[0].row()
        try:
            return int(self.tbl_orders.item(row, 0).text())
        except Exception:
            return None

    def _open_slip_preview_for_selected(self):
        oid = self._get_selected_order_id()
        if not oid:
            QMessageBox.information(self, "เลือกก่อน", "กรุณาเลือกออเดอร์ 1 รายการ"); return
        self._open_slip_preview(oid)

    def _open_slip_preview(self, order_id: int):
        rows = self.db.conn.execute("SELECT path FROM order_slips WHERE order_id=? ORDER BY id ASC", (order_id,)).fetchall()
        if not rows:
            QMessageBox.information(self, "ไม่มีสลิป", "ออเดอร์นี้ยังไม่มีสลิป"); return
        paths = [r["path"] for r in rows if r["path"]]
        if not paths:
            QMessageBox.information(self, "ไม่มีสลิป", "ไม่พบไฟล์สลิปที่บันทึกไว้"); return

        dlg = QDialog(self); dlg.setWindowTitle(f"Slip Preview #{order_id}")
        v = QV(dlg); v.setContentsMargins(10,10,10,10); v.setSpacing(8)
        img = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        img.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        v.addWidget(img, 1)
        nav = QH(); btn_prev = QPushButton("◀ ก่อนหน้า"); btn_next = QPushButton("ถัดไป ▶")
        nav.addStretch(1); nav.addWidget(btn_prev); nav.addWidget(btn_next); nav.addStretch(1); v.addLayout(nav)
        idx = {"i": 0}
        def render():
            p = paths[idx["i"]]; pm = QPixmap(p)
            if pm.isNull(): img.setText(f"ไม่สามารถเปิดรูป:\n{p}")
            else:
                scaled = pm.scaled(dlg.width()-40, dlg.height()-120,
                                   Qt.AspectRatioMode.KeepAspectRatio,
                                   Qt.TransformationMode.SmoothTransformation)
                img.setPixmap(scaled)
        btn_prev.clicked.connect(lambda: (idx.update(i=(idx["i"]-1) % len(paths)), render()))
        btn_next.clicked.connect(lambda: (idx.update(i=(idx["i"]+1) % len(paths)), render()))
        dlg.resize(820, 860); render(); dlg.exec()

    def _find_best_stock(self, platform: str, title: str):
        rows = self.db.conn.execute(
            "SELECT id, title FROM inventory WHERE lower(platform)=lower(?) AND is_sold=0 ORDER BY datetime(created_at) ASC, id ASC",
            (platform,)
        ).fetchall()
        if not rows: return None
        exact = [r for r in rows if (r["title"] or "").strip().lower() == (title or "").strip().lower()]
        if exact: return exact[0]
        t = (title or "").strip().lower()
        contains = [r for r in rows if t and (t in (r["title"] or "").strip().lower())]
        if contains: return contains[0]
        return rows[0]

    def _mark_selected_order_paid(self):
        oid = self._get_selected_order_id()
        if not oid:
            QMessageBox.information(self, "เลือกก่อน", "กรุณาเลือกออเดอร์ 1 รายการ"); return
        r = self.db.conn.execute(
            "SELECT id, username, platform, game_title, price, status FROM orders WHERE id=?",
            (oid,)
        ).fetchone()
        if not r:
            QMessageBox.warning(self, "ไม่พบออเดอร์", f"ID {oid} ไม่พบในระบบ"); return
        platform = normalize_platform(r["platform"]); title = (r["game_title"] or "").strip()
        inv = self._find_best_stock(platform, title)
        if not inv:
            QMessageBox.warning(self, "ไม่พบสต็อก",
                "ไม่พบสต็อกว่างที่แพลตฟอร์มตรงกับออเดอร์นี้\n- ตรวจว่าเพิ่มสต็อกแล้วหรือยัง\n- Platform ต้องสะกดให้ตรง (Steam/EA/ROV/Valorant)\n- ตรวจว่า is_sold=0")
            return
        inv_id = inv["id"]
        if QMessageBox.question(
            self, "ยืนยัน",
            f"ทำเครื่องหมายออเดอร์ #{oid} เป็น 'paid' และหักสต็อก #{inv_id} พร้อมส่งข้อมูลให้ลูกค้า?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        ) != QMessageBox.StandardButton.Yes:
            return
        ok, username, payload = self.db.finalize_paid_and_deliver(oid, inv_id)
        if not ok:
            reason = payload if isinstance(payload, str) and payload else "ไม่สามารถยืนยันชำระและส่งข้อมูลให้ลูกค้าได้"
            QMessageBox.critical(self, "บันทึกล้มเหลว", reason); return
        QMessageBox.information(self, "สำเร็จ",
            f"ยืนยันชำระแล้ว • ส่งข้อมูลให้ลูกค้าในหน้า History\nUser: {username}\nOrder: #{oid}")
        self.reload_orders(); self.reload_inventory()

    def _assign_stock_manual(self):
        oid = self._get_selected_order_id()
        if not oid:
            QMessageBox.information(self, "เลือกก่อน", "กรุณาเลือกออเดอร์ 1 รายการ"); return
        r = self.db.conn.execute("SELECT platform FROM orders WHERE id=?", (oid,)).fetchone()
        if not r: return
        platform = normalize_platform(r["platform"])
        rows = self.db.conn.execute(
            "SELECT id, title FROM inventory WHERE lower(platform)=lower(?) AND is_sold=0 ORDER BY created_at ASC, id ASC",
            (platform,)
        ).fetchall()
        if not rows:
            QMessageBox.information(self, "ไม่มีสต็อก", "ยังไม่มีสต็อกว่างในแพลตฟอร์มนี้"); return
        items = [f'#{x["id"]}  —  {x["title"]}' for x in rows]
        choice, ok = QInputDialog.getItem(self, "เลือกสต็อก", "Available:", items, 0, False)
        if not ok: return
        try:
            inv_id = int(choice.split()[0].replace("#",""))
        except Exception:
            QMessageBox.warning(self, "ผิดรูปแบบ", "ไม่สามารถอ่านหมายเลขสต็อก"); return
        if QMessageBox.question(
            self, "ยืนยัน",
            f"ทำเครื่องหมายออเดอร์ #{oid} เป็น 'paid' และหักสต็อก #{inv_id} พร้อมส่งข้อมูลให้ลูกค้า?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        ) != QMessageBox.StandardButton.Yes:
            return
        ok2, username, payload = self.db.finalize_paid_and_deliver(oid, inv_id)
        if not ok2:
            reason = payload if isinstance(payload, str) and payload else "ไม่สามารถยืนยันชำระและส่งข้อมูลให้ลูกค้าได้"
            QMessageBox.critical(self, "บันทึกล้มเหลว", reason); return
        QMessageBox.information(self, "สำเร็จ", f"จับคู่สต็อก #{inv_id} → ออเดอร์ #{oid} แล้ว")
        self.reload_orders(); self.reload_inventory()

    def _undo_sale_for_selected(self):
        oid = self._get_selected_order_id()
        if not oid:
            QMessageBox.information(self, "เลือกก่อน", "กรุณาเลือกออเดอร์ 1 รายการ"); return
        inv = self.db.conn.execute("SELECT id FROM inventory WHERE sold_order_id=?", (oid,)).fetchone()
        if not inv:
            QMessageBox.information(self, "ไม่พบการจับคู่", "ออเดอร์นี้ยังไม่ได้จับคู่สต็อก หรือถูกคืนแล้ว"); return
        if QMessageBox.question(
            self, "ยืนยัน",
            f"คืนสต็อก #{inv['id']} และเปลี่ยนสถานะออเดอร์ #{oid} เป็น 'pending' ?\n(จะลบ payload การส่งของด้วย)",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        ) != QMessageBox.StandardButton.Yes:
            return
        try:
            self.db.conn.execute("UPDATE inventory SET is_sold=0, sold_at=NULL, sold_order_id=NULL WHERE id=?", (inv["id"],))
            self.db.conn.execute("UPDATE orders SET status='pending' WHERE id=?", (oid,))
            self.db.conn.execute("DELETE FROM order_deliveries WHERE order_id=?", (oid,))
            self.db.conn.commit()
        except Exception as e:
            QMessageBox.critical(self, "ยกเลิกล้มเหลว", str(e)); return
        QMessageBox.information(self, "สำเร็จ", "คืนสต็อกและตั้งออเดอร์กลับเป็น 'pending' แล้ว")
        self.reload_orders(); self.reload_inventory()

    # ---------------- INVENTORY ----------------
    def _init_inventory_tab(self):
        wrap = QFrame(); wrap.setProperty("card","1")
        l = QVBoxLayout(wrap); l.setContentsMargins(12,12,12,12); l.setSpacing(10)

        form = QFrame(); form.setProperty("card","1")
        fl = QH(form); fl.setContentsMargins(10,10,10,10); fl.setSpacing(8)
        title = QLabel("Inventory"); title.setFont(QFont("Kanit", 16, QFont.Weight.Bold))
        fl.addWidget(title)
        fl.addItem(QSpacerItem(10,0, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum))

        self.inv_platform = QComboBox(); self.inv_platform.addItems(["Steam", "EA", "ROV", "Valorant"])
        self.inv_title = QLineEdit();  self.inv_title.setPlaceholderText("Title (ให้ตรงกับชื่อเกมใน orders เพื่อจับคู่)")
        self.inv_user  = QLineEdit(); self.inv_user.setPlaceholderText("Login ID / Username")
        self.inv_pass  = QLineEdit(); self.inv_pass.setPlaceholderText("Password"); self.inv_pass.setEchoMode(QLineEdit.EchoMode.Password)
        self.inv_note  = QLineEdit(); self.inv_note.setPlaceholderText("Note")
        btn_add = QPushButton("➕ เพิ่มสต็อก"); btn_add.setProperty("btn","primary"); btn_add.clicked.connect(self._add_inventory)

        for w in (self.inv_platform, self.inv_title, self.inv_user, self.inv_pass, self.inv_note, btn_add):
            fl.addWidget(w)
        l.addWidget(form)

        ctrl = QFrame(); ctrl.setProperty("card","1")
        cl = QH(ctrl); cl.setContentsMargins(10,10,10,10); cl.setSpacing(8)
        self.inv_filter_platform = QComboBox(); self.inv_filter_platform.addItems(["(ทั้งหมด)", "Steam", "EA", "ROV", "Valorant"])
        cl.addWidget(QLabel("แสดงแพลตฟอร์ม:")); cl.addWidget(self.inv_filter_platform, 0)
        btn_reload = QPushButton("↻ รีเฟรช"); btn_reload.setProperty("btn","ghost"); btn_reload.clicked.connect(self.reload_inventory); cl.addWidget(btn_reload)
        cl.addStretch(1); l.addWidget(ctrl)

        table_card = QFrame(); table_card.setProperty("card","1")
        tl = QVBoxLayout(table_card); tl.setContentsMargins(8,8,8,8); tl.setSpacing(6)
        self.tbl_inv = QTableWidget(0, 9)
        self.tbl_inv.setHorizontalHeaderLabels(["ID","Created","Platform","Title","Login ID","Password","Note","Sold?","SoldOrderID"])
        self.tbl_inv.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.tbl_inv.horizontalHeader().setStretchLastSection(True)
        self.tbl_inv.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tbl_inv.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tbl_inv.setAlternatingRowColors(True)
        self.tbl_inv.verticalHeader().setVisible(False)
        self.tbl_inv.setColumnWidth(0, 60); self.tbl_inv.setColumnWidth(1, 150)
        self.tbl_inv.setColumnWidth(2, 90); self.tbl_inv.setColumnWidth(6, 140)
        self.tbl_inv.setColumnWidth(7, 70); self.tbl_inv.setColumnWidth(8, 110)
        tl.addWidget(self.tbl_inv, 1)
        l.addWidget(table_card, 1)
        self.tabs.addTab(wrap, "Inventory")

    def _add_inventory(self):
        platform = normalize_platform(self.inv_platform.currentText())
        title = (self.inv_title.text() or "").strip()
        acc_user = (self.inv_user.text() or "").strip()
        acc_pass = (self.inv_pass.text() or "").strip()
        note = (self.inv_note.text() or "").strip()
        if not title:
            QMessageBox.warning(self, "กรอกไม่ครบ", "กรุณากรอก Title อย่างน้อย 1 ช่อง"); return
        try:
            legacy = f"{acc_user}:{acc_pass}" if (acc_user or acc_pass) else ""
            self.db.conn.execute(
                "INSERT INTO inventory (platform, title, account_user, account_pass, note, account) VALUES (?, ?, ?, ?, ?, ?)",
                (platform, title, acc_user, acc_pass, note, legacy)
            ); self.db.conn.commit()
        except Exception as e:
            QMessageBox.critical(self, "เพิ่มสต็อกไม่สำเร็จ", str(e)); return
        self.inv_title.clear(); self.inv_user.clear(); self.inv_pass.clear(); self.inv_note.clear()
        self.reload_inventory()

    def reload_inventory(self):
        plat = self.inv_filter_platform.currentText()
        base_sql = ("SELECT id, created_at, platform, title, "
                    "COALESCE(account_user,''), COALESCE(account_pass,''), "
                    "note, is_sold, sold_order_id FROM inventory ")
        if plat == "(ทั้งหมด)":
            rows = self.db.conn.execute(base_sql + "ORDER BY datetime(created_at) DESC, id DESC").fetchall()
        else:
            rows = self.db.conn.execute(base_sql + "WHERE lower(platform)=lower(?) ORDER BY datetime(created_at) DESC, id DESC",(plat,)).fetchall()
        self.tbl_inv.setRowCount(0)
        for r in rows:
            row = self.tbl_inv.rowCount(); self.tbl_inv.insertRow(row)
            self.tbl_inv.setItem(row, 0, QTableWidgetItem(str(r[0])))
            self.tbl_inv.setItem(row, 1, QTableWidgetItem(str(r[1])))
            self.tbl_inv.setItem(row, 2, QTableWidgetItem(r[2]))
            self.tbl_inv.setItem(row, 3, QTableWidgetItem(r[3]))
            self.tbl_inv.setItem(row, 4, QTableWidgetItem(r[4] or ""))
            self.tbl_inv.setItem(row, 5, QTableWidgetItem(r[5] or ""))
            self.tbl_inv.setItem(row, 6, QTableWidgetItem(r[6] or ""))
            sold_item = QTableWidgetItem("Yes" if r[7] else "No")
            sold_item.setForeground(QColor("#F87171" if r[7] else "#34D399"))
            self.tbl_inv.setItem(row, 7, sold_item)
            self.tbl_inv.setItem(row, 8, QTableWidgetItem("" if r[8] is None else str(r[8])))

    # ---------------- CATALOG ----------------
    def _init_catalog_tab(self):
        wrap = QFrame(); wrap.setProperty("card","1")
        l = QVBoxLayout(wrap); l.setContentsMargins(12,12,12,12); l.setSpacing(10)

        title = QLabel("Catalog"); title.setFont(QFont("Kanit", 16, QFont.Weight.Bold))
        l.addWidget(title)

        top = QFrame(); top.setProperty("card","1")
        topL = QH(top); topL.setContentsMargins(14,14,14,14); topL.setSpacing(16)

        # preview image 16:9 320x180
        self._preview_w, self._preview_h = 320, 180
        leftBox = QVBoxLayout(); leftBox.setSpacing(10)
        self.cat_img_preview = QLabel("Upload image"); self.cat_img_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cat_img_preview.setFixedSize(self._preview_w, self._preview_h)
        self.cat_img_preview.setStyleSheet(
            "background: rgba(255,255,255,0.05); border: 1px dashed rgba(255,255,255,0.22);"
            "border-radius: 12px; color: #9CA3AF; font-weight: 800;"
        )
        leftBox.addWidget(self.cat_img_preview, 0, Qt.AlignmentFlag.AlignTop)
        rowUpload = QH(); rowUpload.addStretch(1)
        btn_upload = QPushButton("⬆  Upload Image"); btn_upload.setProperty("btn","ghost"); btn_upload.clicked.connect(self._pick_catalog_image)
        rowUpload.addWidget(btn_upload); rowUpload.addStretch(1)
        self.cat_img_path = QLineEdit(); self.cat_img_path.setReadOnly(True); self.cat_img_path.setVisible(False)
        leftBox.addLayout(rowUpload); leftBox.addWidget(self.cat_img_path)
        topL.addLayout(leftBox, 0)

        # form
        form = QFrame()
        g = QGridLayout(form); g.setContentsMargins(0,0,0,0); g.setHorizontalSpacing(14); g.setVerticalSpacing(10)

        self.cat_category = QComboBox(); self.cat_category.setEditable(True)
        self.cat_category.addItems(["Steam","EA","ROV","Valorant"])
        self.cat_title = QLineEdit(); self.cat_title.setPlaceholderText("ชื่อเกม")
        self.cat_price = QDoubleSpinBox(); self.cat_price.setRange(0, 9999999); self.cat_price.setDecimals(2); self.cat_price.setPrefix("฿ "); self.cat_price.setSingleStep(10.0)
        self.cat_desc = QTextEdit(); self.cat_desc.setPlaceholderText("รายละเอียดเกม…"); self.cat_desc.setFixedHeight(110)
        self.cat_stock = QSpinBox(); self.cat_stock.setRange(0, 999999)

        self.cat_volume = QLineEdit(); self.cat_writer = QLineEdit(); self.cat_rated = QLineEdit(); self.cat_isbn = QLineEdit()

        r = 0
        g.addWidget(QLabel("หมวดหมู่สินค้า :"), r, 0); g.addWidget(self.cat_category, r, 1); r += 1
        g.addWidget(QLabel("ชื่อเกม :"),        r, 0); g.addWidget(self.cat_title,    r, 1); r += 1
        g.addWidget(QLabel("ราคา :"),          r, 0); g.addWidget(self.cat_price,    r, 1); r += 1
        g.addWidget(QLabel("รายละเอียดเกม :"), r, 0); g.addWidget(self.cat_desc,     r, 1); r += 1
        g.addWidget(QLabel("จำนวนสินค้า :"),    r, 0); g.addWidget(self.cat_stock,    r, 1); r += 1

        act = QH(); act.addStretch(1)
        btn_add    = QPushButton("Add Product"); btn_add.setProperty("btn","primary"); btn_add.clicked.connect(self._add_catalog_item)
        btn_update = QPushButton("✏️ Update Selected"); btn_update.setProperty("btn","ghost"); btn_update.clicked.connect(self._update_catalog_selected)
        btn_delete = QPushButton("🗑️ Delete Selected"); btn_delete.setProperty("btn","danger"); btn_delete.clicked.connect(self._delete_catalog_selected)
        act.addWidget(btn_update); act.addWidget(btn_delete); act.addWidget(btn_add)
        g.addLayout(act, r, 0, 1, 2)

        topL.addWidget(form, 1)
        l.addWidget(top)

        # table
        table_card = QFrame(); table_card.setProperty("card","1")
        tl = QVBoxLayout(table_card); tl.setContentsMargins(8,8,8,8); tl.setSpacing(6)
        self.tbl_catalog = QTableWidget(0, 8)
        self.tbl_catalog.setHorizontalHeaderLabels(["ID","Created","Category","Title","Price","Stock","ImagePath","Description"])
        self.tbl_catalog.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.tbl_catalog.horizontalHeader().setStretchLastSection(True)
        self.tbl_catalog.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tbl_catalog.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tbl_catalog.setAlternatingRowColors(True)
        self.tbl_catalog.verticalHeader().setVisible(False)
        self.tbl_catalog.setColumnWidth(0, 60); self.tbl_catalog.setColumnWidth(1, 150)
        self.tbl_catalog.setColumnWidth(2, 110); self.tbl_catalog.setColumnWidth(3, 240)
        self.tbl_catalog.setColumnWidth(4, 90);  self.tbl_catalog.setColumnWidth(5, 90)
        self.tbl_catalog.setColumnWidth(6, 260)

        self.tbl_catalog.itemSelectionChanged.connect(self._on_catalog_row_selected)

        btn_refresh = QPushButton("↻ รีเฟรช"); btn_refresh.setProperty("btn","ghost"); btn_refresh.clicked.connect(self._load_catalog)
        tl.addWidget(self.tbl_catalog, 1); tl.addWidget(btn_refresh, 0, Qt.AlignmentFlag.AlignRight)
        l.addWidget(table_card, 1)
        self.tabs.addTab(wrap, "Catalog")

    # ---------- catalog helpers ----------
    def _pick_catalog_image(self):
        path, _ = QFileDialog.getOpenFileName(self, "เลือกรูปภาพ", "",
                    "Images (*.png *.jpg *.jpeg *.bmp *.gif *.webp *.tif *.tiff *.heic *.heif);;All files (*)",
                    options=QFileDialog.Option.DontUseNativeDialog)
        if not path: return
        reader = QImageReader(path); reader.setAutoTransform(True)
        img = reader.read()
        if img.isNull():
            QMessageBox.warning(self, "เปิดรูปไม่สำเร็จ", f"ไม่สามารถอ่านรูปนี้ได้:\n{reader.errorString()}"); return
        pw, ph = getattr(self, "_preview_w", 320), getattr(self, "_preview_h", 180)
        preview = img.scaled(pw, ph, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        self.cat_img_preview.setPixmap(QPixmap.fromImage(preview))
        self.cat_img_preview.setText("")
        self.cat_img_path.setText(os.path.abspath(path))

    def _catalog_image_store(self, src_path: str) -> str:
        if not src_path: return ""
        src_path = os.path.abspath(src_path)
        if not os.path.exists(src_path): return ""
        dst_dir = os.path.join(os.getcwd(), "catalog_images"); os.makedirs(dst_dir, exist_ok=True)
        try:
            if os.path.commonpath([dst_dir, os.path.dirname(src_path)]) == dst_dir:
                return src_path
        except Exception:
            pass
        reader = QImageReader(src_path); reader.setAutoTransform(True)
        img = reader.read()
        if img.isNull():
            name, ext = os.path.splitext(os.path.basename(src_path)); safe = name.strip().replace(" ","_")
            dst = os.path.join(dst_dir, f"{safe}{ext or '.png'}"); i=1
            while os.path.exists(dst): dst = os.path.join(dst_dir, f"{safe}_{i}{ext or '.png'}"); i+=1
            shutil.copy2(src_path, dst); return os.path.abspath(dst)
        name, _ = os.path.splitext(os.path.basename(src_path)); safe = name.strip().replace(" ","_")
        dst = os.path.join(dst_dir, f"{safe}.png"); i=1
        while os.path.exists(dst): dst = os.path.join(dst_dir, f"{safe}_{i}.png"); i+=1
        ok = img.save(dst, "PNG")
        if not ok: shutil.copy2(src_path, dst)
        return os.path.abspath(dst)

    def _add_catalog_item(self):
        cat = (self.cat_category.currentText() or "").strip()
        title = (self.cat_title.text() or "").strip()
        price = float(self.cat_price.value())
        stock = int(self.cat_stock.value())
        img_src = (self.cat_img_path.text() or "").strip()
        if not cat or not title:
            QMessageBox.warning(self, "กรอกไม่ครบ", "กรุณากรอก หมวดหมู่ และ ชื่อเกม"); return
        base_desc = (self.cat_desc.toPlainText() or "").strip()
        meta = []
        if self.cat_volume.text().strip(): meta.append(f"Volume/Issue: {self.cat_volume.text().strip()}")
        if self.cat_writer.text().strip(): meta.append(f"Writer: {self.cat_writer.text().strip()}")
        if self.cat_rated.text().strip():  meta.append(f"Rated: {self.cat_rated.text().strip()}")
        if self.cat_isbn.text().strip():   meta.append(f"ISBN: {self.cat_isbn.text().strip()}")
        desc = base_desc if not meta else (base_desc + ("\n\n— Meta —\n" + "\n".join(meta)))
        img_db = self._catalog_image_store(img_src) if img_src else ""
        try:
            self.db.conn.execute("INSERT INTO catalog (category,title,price,image_path,stock,description) VALUES (?,?,?,?,?,?)",
                                 (cat, title, price, img_db, stock, desc))
            self.db.conn.commit()
        except Exception as e:
            QMessageBox.critical(self, "เพิ่มสินค้าไม่สำเร็จ", str(e)); return
        self.cat_title.clear(); self.cat_price.setValue(0.0); self.cat_stock.setValue(0)
        self.cat_img_path.clear(); self.cat_desc.clear(); self.cat_img_preview.clear(); self.cat_img_preview.setText("Upload image")
        self.cat_volume.clear(); self.cat_writer.clear(); self.cat_rated.clear(); self.cat_isbn.clear()
        self._load_catalog()

    def _load_catalog(self):
        rows = self.db.conn.execute(
            "SELECT id, created_at, category, title, price, stock, COALESCE(image_path,''), COALESCE(description,'') "
            "FROM catalog ORDER BY datetime(created_at) DESC, id DESC").fetchall()
        self.tbl_catalog.setRowCount(0)
        for r in rows:
            row = self.tbl_catalog.rowCount(); self.tbl_catalog.insertRow(row)
            self.tbl_catalog.setItem(row, 0, QTableWidgetItem(str(r[0])))
            self.tbl_catalog.setItem(row, 1, QTableWidgetItem(str(r[1])))
            self.tbl_catalog.setItem(row, 2, QTableWidgetItem(r[2]))
            self.tbl_catalog.setItem(row, 3, QTableWidgetItem(r[3]))
            self.tbl_catalog.setItem(row, 4, QTableWidgetItem(f"{float(r[4]):.2f}"))
            self.tbl_catalog.setItem(row, 5, QTableWidgetItem(str(r[5])))
            self.tbl_catalog.setItem(row, 6, QTableWidgetItem(r[6] or ""))
            self.tbl_catalog.setItem(row, 7, QTableWidgetItem(r[7] or ""))

    def _on_catalog_row_selected(self):
        sel = self.tbl_catalog.selectedIndexes()
        if not sel: return
        row = sel[0].row()
        self.cat_category.setCurrentText(self.tbl_catalog.item(row, 2).text())
        self.cat_title.setText(self.tbl_catalog.item(row, 3).text())
        try: self.cat_price.setValue(float(self.tbl_catalog.item(row, 4).text()))
        except Exception: pass
        try: self.cat_stock.setValue(int(self.tbl_catalog.item(row, 5).text()))
        except Exception: pass
        img_path = self.tbl_catalog.item(row, 6).text() if self.tbl_catalog.item(row, 6) else ""
        self.cat_img_path.setText(img_path)
        self.cat_img_preview.clear()
        if img_path and os.path.exists(img_path):
            reader = QImageReader(img_path); reader.setAutoTransform(True)
            img = reader.read()
            if not img.isNull():
                pw, ph = getattr(self, "_preview_w", 320), getattr(self, "_preview_h", 180)
                preview = img.scaled(pw, ph, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                self.cat_img_preview.setPixmap(QPixmap.fromImage(preview))
        else:
            self.cat_img_preview.setText("Upload image")
        self.cat_desc.setPlainText(self.tbl_catalog.item(row, 7).text() if self.tbl_catalog.item(row, 7) else "")
        self.cat_volume.clear(); self.cat_writer.clear(); self.cat_rated.clear(); self.cat_isbn.clear()

    def _update_catalog_selected(self):
        sel = self.tbl_catalog.selectedIndexes()
        if not sel:
            QMessageBox.information(self, "เลือกก่อน", "กรุณาเลือกสินค้าที่ต้องการอัปเดตจากตาราง"); return
        row = sel[0].row()
        try: cid = int(self.tbl_catalog.item(row, 0).text())
        except Exception: QMessageBox.warning(self, "ผิดรูปแบบ", "ไม่สามารถอ่านรหัสสินค้า"); return

        cat = (self.cat_category.currentText() or "").strip()
        title = (self.cat_title.text() or "").strip()
        price = float(self.cat_price.value())
        stock = int(self.cat_stock.value())
        img_src = (self.cat_img_path.text() or "").strip()
        if not cat or not title:
            QMessageBox.warning(self, "กรอกไม่ครบ", "กรุณากรอก หมวดหมู่ และ ชื่อเกม"); return

        base_desc = (self.cat_desc.toPlainText() or "").strip()
        meta = []
        if self.cat_volume.text().strip(): meta.append(f"Volume/Issue: {self.cat_volume.text().strip()}")
        if self.cat_writer.text().strip(): meta.append(f"Writer: {self.cat_writer.text().strip()}")
        if self.cat_rated.text().strip():  meta.append(f"Rated: {self.cat_rated.text().strip()}")
        if self.cat_isbn.text().strip():   meta.append(f"ISBN: {self.cat_isbn.text().strip()}")
        desc = base_desc if not meta else (base_desc + ("\n\n— Meta —\n" + "\n".join(meta)))

        img_db = None
        old_path = self.tbl_catalog.item(row, 6).text() if self.tbl_catalog.item(row, 6) else ""
        try: same = (os.path.abspath(img_src) == os.path.abspath(old_path)) if img_src else True
        except Exception: same = False
        if img_src and not same:
            img_db = self._catalog_image_store(img_src)

        try:
            if img_db is None:
                self.db.conn.execute("UPDATE catalog SET category=?, title=?, price=?, stock=?, description=? WHERE id=?",
                                     (cat, title, price, stock, desc, cid))
            else:
                self.db.conn.execute("UPDATE catalog SET category=?, title=?, price=?, image_path=?, stock=?, description=? WHERE id=?",
                                     (cat, title, price, img_db, stock, desc, cid))
            self.db.conn.commit()
        except Exception as e:
            QMessageBox.critical(self, "อัปเดตไม่สำเร็จ", str(e)); return
        self._load_catalog()

    def _delete_catalog_selected(self):
        sel = self.tbl_catalog.selectedIndexes()
        if not sel:
            QMessageBox.information(self, "เลือกก่อน", "กรุณาเลือกสินค้าที่ต้องการลบจากตาราง"); return
        row = sel[0].row()
        try: cid = int(self.tbl_catalog.item(row, 0).text())
        except Exception: QMessageBox.warning(self, "ผิดรูปแบบ", "ไม่สามารถอ่านรหัสสินค้า"); return
        if QMessageBox.question(self, "ยืนยัน", f"ต้องการลบสินค้า #{cid} ใช่หรือไม่?",
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes: return
        try:
            self.db.conn.execute("DELETE FROM catalog WHERE id=?", (cid,)); self.db.conn.commit()
        except Exception as e:
            QMessageBox.critical(self, "ลบไม่สำเร็จ", str(e)); return
        self._load_catalog()

    # ---------------- MAINTENANCE ----------------
    def _init_maintenance_tab(self):
        wrap = QFrame(); wrap.setProperty("card","1")
        l = QVBoxLayout(wrap); l.setContentsMargins(12,12,12,12); l.setSpacing(12)

        box_user = QFrame(); box_user.setProperty("card","1")
        bu = QV(box_user); bu.setContentsMargins(10,10,10,10); bu.setSpacing(8)
        t1 = QLabel("ลบประวัติผู้ใช้รายเดียว"); t1.setFont(QFont("Kanit", 16, QFont.Weight.Bold)); bu.addWidget(t1)
        row = QH(); self.wipe_user_edit = QLineEdit(); self.wipe_user_edit.setPlaceholderText("พิมพ์ username ที่ต้องการลบประวัติ")
        row.addWidget(self.wipe_user_edit, 2)
        btn_wipe_user = QPushButton("🗑️ ลบประวัติผู้ใช้นี้"); btn_wipe_user.setProperty("btn","danger"); btn_wipe_user.clicked.connect(self._on_wipe_user)
        row.addWidget(btn_wipe_user, 0); bu.addLayout(row)
        tip = QLabel("จะลบ orders + slips + deliveries ของผู้ใช้นี้ และคืนสต็อกให้"); tip.setStyleSheet(f"color:{TEXT_MUTED};"); bu.addWidget(tip)

        box_all = QFrame(); box_all.setProperty("card","1")
        ba = QV(box_all); ba.setContentsMargins(10,10,10,10); ba.setSpacing(8)
        t2 = QLabel("ล้างทุกอย่าง (Danger Zone)"); t2.setFont(QFont("Kanit", 16, QFont.Weight.Bold)); ba.addWidget(t2)
        desc = QLabel("จะลบ: orders, inventory, order_slips, order_deliveries ทั้งหมด และรีเลขไอดี • ใช้เฉพาะตอนเริ่มระบบใหม่/ทดสอบ")
        desc.setStyleSheet("color:#F59E0B;"); ba.addWidget(desc)
        btn_wipe_all = QPushButton("💣 ล้างฐานประวัติทั้งหมด (รวมสลิปไฟล์)"); btn_wipe_all.setProperty("btn","danger"); btn_wipe_all.clicked.connect(self._on_wipe_all); ba.addWidget(btn_wipe_all)

        l.addWidget(box_user); l.addWidget(box_all); l.addStretch(1)
        self.tabs.addTab(wrap, "Maintenance")

    def _on_wipe_user(self):
        username = (self.wipe_user_edit.text() or "").strip()
        if not username: QMessageBox.information(self, "กรอกชื่อก่อน", "กรุณาพิมพ์ username ที่ต้องการลบประวัติ"); return
        if QMessageBox.question(self, "ยืนยัน", f"ต้องการลบประวัติทั้งหมดของผู้ใช้ “{username}” ใช่หรือไม่?",
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes: return
        try:
            self.db.wipe_user_data(username, delete_slip_files=True)
        except Exception as e:
            QMessageBox.critical(self, "ลบไม่สำเร็จ", str(e)); return
        QMessageBox.information(self, "สำเร็จ", f"ลบประวัติของ “{username}” เรียบร้อย")
        self.reload_orders(); self.reload_inventory(); self._load_catalog()

    def _on_wipe_all(self):
        if QMessageBox.question(self, "ยืนยันการล้างทั้งหมด",
            "แน่ใจหรือไม่ว่าจะล้างข้อมูลทั้งหมด (orders, inventory, order_slips, order_deliveries, catalog) และลบไฟล์สลิป?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes: return
        try:
            self.db.conn.execute("DELETE FROM catalog")
            self.db.wipe_all_data(delete_slip_files=True, slip_dir="slips")
            self.db.conn.commit()
        except Exception as e:
            QMessageBox.critical(self, "ล้างไม่สำเร็จ", str(e)); return
        QMessageBox.information(self, "สำเร็จ", "ล้างข้อมูลทุกอย่างเรียบร้อย")
        self.reload_orders(); self.reload_inventory(); self._load_catalog()

# --------------- Standalone run ---------------
if __name__ == "__main__":
    app = QApplication(sys.argv)
    w = AdminPanel(StoreDB("folkgamestore.db"),
                   logo_path="picapp/logo1.png",
                   bg_path="picapp/bg1.png")  # ตั้งรูปพื้นหลังที่นี่
    w.resize(1280, 860)
    w.show()
    sys.exit(app.exec())
