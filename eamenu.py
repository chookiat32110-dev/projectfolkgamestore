# EAAccountMenu.py — keep built-in items AND append admin catalog items (merge + dedupe) + pending checkout

import sys
from typing import Optional, List, Tuple, Dict

from PyQt6.QtWidgets import (
    QApplication, QWidget, QLabel, QPushButton, QVBoxLayout,
    QHBoxLayout, QGridLayout, QFrame, QScrollArea, QGraphicsDropShadowEffect,
    QSizePolicy, QMessageBox
)
from PyQt6.QtGui import (
    QFont, QPixmap, QColor, QKeyEvent, QPainter, QPainterPath, QImage
)
from PyQt6.QtCore import Qt, QRect, QRectF

from db_helper import StoreDB
from checkout import PaymentCheckout

# ---------- ค่าคงที่ ----------
CARD_W        = 260
GUTTER        = 12
COLS_TARGET   = 6
OUTER_PAD_MIN = 16
OUTER_TOP     = 8
OUTER_BOTTOM  = 24
COVER_W       = 240
COVER_H       = 170


# ========================= TopBar =========================
class TopBar(QWidget):
    def __init__(self, parent=None, logo_path="picapp/logo1.png", on_back=None):
        super().__init__(parent)
        self.on_back = on_back

        self.setFixedHeight(72)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet("""
            QWidget {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #0F1220, stop:1 #0E1020);
                border-bottom: 1px solid rgba(255,255,255,0.10);
            }
        """)

        root = QHBoxLayout(self)
        root.setContentsMargins(16, 10, 16, 10)
        root.setSpacing(16)

        left = QHBoxLayout()
        left.setSpacing(12)

        self.back_btn = QPushButton("Back")
        self.back_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.back_btn.setFixedHeight(40)
        self.back_btn.setStyleSheet("""
            QPushButton {
                background: rgba(255,255,255,0.92); color:#111;
                border:1px solid rgba(0,0,0,0.08); border-radius:10px;
                padding:6px 14px; font-weight:800;
            }
            QPushButton:hover { background: rgba(255,255,255,0.98); }
        """)
        if self.on_back:
            self.back_btn.clicked.connect(self.on_back)
        left.addWidget(self.back_btn, 0, Qt.AlignmentFlag.AlignVCenter)

        self.logo = QLabel()
        self.logo.setFixedSize(28, 28)
        self.logo.setScaledContents(True)
        pm = QPixmap(logo_path)
        if not pm.isNull():
            self.logo.setPixmap(pm.scaled(28, 28, Qt.AspectRatioMode.KeepAspectRatio,
                                          Qt.TransformationMode.SmoothTransformation))
        else:
            self.logo.setStyleSheet("background:#8B5CF6; border-radius:6px;")
        left.addWidget(self.logo, 0, Qt.AlignmentFlag.AlignVCenter)

        self.brand = QLabel("FOLKGAMESTORE")
        self.brand.setFont(QFont("Kanit", 18, QFont.Weight.ExtraBold))
        self.brand.setStyleSheet("color:#C9B6FF; letter-spacing:1px; padding:4px 8px;")
        glow = QGraphicsDropShadowEffect(self)
        glow.setBlurRadius(24)
        glow.setOffset(0, 0)
        glow.setColor(QColor(175, 140, 255, 180))
        self.brand.setGraphicsEffect(glow)
        left.addWidget(self.brand, 0, Qt.AlignmentFlag.AlignVCenter)

        root.addLayout(left, 0)
        root.addStretch(1)

        right = QHBoxLayout()
        right.setSpacing(12)

        self.avatar_label = QLabel()
        self.avatar_label.setFixedSize(48, 48)
        self.avatar_label.setStyleSheet("border:none; background:transparent;")
        right.addWidget(self.avatar_label, 0, Qt.AlignmentFlag.AlignVCenter)

        self.user_chip = QLabel("Guest")
        self.user_chip.setMinimumWidth(120)
        self.user_chip.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.user_chip.setStyleSheet("""
            QLabel { color:#E5E7EB; background:rgba(30,30,50,0.7);
                     padding:8px 14px; border-radius:12px; font-weight:700; }
        """)
        right.addWidget(self.user_chip, 0, Qt.AlignmentFlag.AlignVCenter)

        root.addLayout(right, 0)

    # avatar helpers
    def _circle_pix(self, pix: QPixmap, size: int) -> QPixmap:
        src = pix.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                         Qt.TransformationMode.SmoothTransformation)
        img = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(0)
        p = QPainter(img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        path = QPainterPath()
        path.addEllipse(QRectF(0.0, 0.0, float(size), float(size)))
        p.setClipPath(path)
        p.drawPixmap(0, 0, src)
        p.end()
        return QPixmap.fromImage(img)

    def _placeholder(self, initials: str, size: int = 48) -> QPixmap:
        img = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(0)
        p = QPainter(img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setBrush(QColor(99, 102, 241))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(0, 0, size, size)
        p.setPen(QColor(255, 255, 255))
        p.setFont(QFont("Kanit", 13, QFont.Weight.Black))
        p.drawText(0, 0, size, size, Qt.AlignmentFlag.AlignCenter, initials.upper())
        p.end()
        return QPixmap.fromImage(img)

    def set_user(self, username: str, db: Optional[object] = None):
        name = username or "Guest"
        self.user_chip.setText(name)
        pix = None
        if db is not None and username:
            try:
                info = db.get_user(username)
                if info and info.get("avatar"):
                    pm = QPixmap()
                    if pm.loadFromData(info["avatar"]):
                        pix = self._circle_pix(pm, 48)
            except Exception:
                pix = None
        if pix is None:
            pix = self._placeholder(name[:2] if name else "GU", 48)
        self.avatar_label.setPixmap(pix)


# ========================= Card =========================
class GameCard(QFrame):
    def __init__(self, title: str, price: float, image_path: str, stock_text: str = "เหลือทั้งหมด 0 ชิ้น"):
        super().__init__()
        self.setObjectName("card")
        self.setFixedWidth(CARD_W)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Minimum)

        self.setStyleSheet("""
            QFrame#card {
                background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #11131B, stop:1 #0B0D14);
                border-radius: 14px; border: 1px solid rgba(255,255,255,0.06);
            }
            QFrame#card:hover { border: 1px solid rgba(167,139,250,0.65); }
            QLabel[role="title"] { color: #E5E7EB; font-weight: 700; font-size: 13px; }
            QLabel[role="price"] { color: #67E8F9; font-weight: 900; font-size: 15px; }
            QPushButton[role="buy"] {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #8B5CF6, stop:1 #06B6D4);
                color:#fff; border-radius:10px; padding:10px 12px; font-weight:800;
                border:1px solid rgba(255,255,255,0.08);
            }
            QPushButton[role="buy"]:hover {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #A78BFA, stop:1 #22D3EE);
            }
            QPushButton[role="buy"]:pressed { background:#0E7490; }
            QLabel[role="stock"] { color:#9CA3AF; font-size:12px; }
        """)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 14, 14)
        root.setSpacing(8)

        # กล่องภาพ
        self.img_box = QFrame(self)
        self.img_box.setObjectName("imgbox")
        self.img_box.setStyleSheet("""
            QFrame#imgbox { background:#0F1420; border-top-left-radius:14px;
                            border-top-right-radius:14px; border-bottom:1px solid rgba(255,255,255,0.06); }
        """)
        self.img_box.setFixedHeight(190)
        img_layout = QVBoxLayout(self.img_box)
        img_layout.setContentsMargins(10, 10, 10, 10)

        self.cover = QLabel(self.img_box)
        self.cover.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cover.setFixedSize(COVER_W, COVER_H)
        self.cover.setStyleSheet("border:none; border-radius:8px; background:#0B0F18;")
        pm = QPixmap(image_path)
        if pm.isNull():
            self.cover.setText("No Image")
            self.cover.setStyleSheet("color:#667085; background:#0F1420; border-radius:8px;")
        else:
            fitted = self._center_crop(pm, self.cover.width(), self.cover.height())
            self.cover.setPixmap(fitted)
        img_layout.addWidget(self.cover, 0, Qt.AlignmentFlag.AlignCenter)

        # Ribbon
        self.ribbon = QLabel("EA ACCOUNT", self.img_box)
        self.ribbon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.ribbon.setStyleSheet("""
            QLabel { background:qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #67E8F9, stop:1 #22D3EE);
                     color:#0B1220; font-weight:900; font-size:11px; padding:4px 12px; border-radius:14px; }
        """)
        rib_glow = QGraphicsDropShadowEffect(self.ribbon)
        rib_glow.setBlurRadius(30)
        rib_glow.setOffset(0, 0)
        rib_glow.setColor(QColor(34, 211, 238, 180))
        self.ribbon.setGraphicsEffect(rib_glow)

        root.addWidget(self.img_box)

        self.title_lbl = QLabel(title)
        self.title_lbl.setProperty("role", "title")
        self.title_lbl.setWordWrap(True)
        self.title_lbl.setFixedHeight(38)
        root.addWidget(self.title_lbl)

        self.price_lbl = QLabel(f"{price:g} บาท")
        self.price_lbl.setProperty("role", "price")
        root.addWidget(self.price_lbl)

        self.buy_btn = QPushButton("ซื้อสินค้านี้")
        self.buy_btn.setProperty("role", "buy")
        self.buy_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        root.addWidget(self.buy_btn)

        stock_row = QHBoxLayout()
        stock_row.setContentsMargins(0, 0, 0, 0)
        stock_row.setSpacing(6)
        icon = QLabel("📦")
        icon.setStyleSheet("color:#9CA3AF;")
        stock_row.addWidget(icon, 0, Qt.AlignmentFlag.AlignLeft)
        self.stock_lbl = QLabel(stock_text)
        self.stock_lbl.setProperty("role", "stock")
        stock_row.addWidget(self.stock_lbl, 0, Qt.AlignmentFlag.AlignLeft)
        stock_row.addStretch(1)
        root.addLayout(stock_row)

    def _center_crop(self, pm: QPixmap, w: int, h: int) -> QPixmap:
        """สเกล (KeepAspectRatioByExpanding) แล้วครอปตรงกลางให้ได้ขนาด w×h"""
        if pm.isNull() or w <= 0 or h <= 0:
            return pm
        scaled = pm.scaled(w, h, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                           Qt.TransformationMode.SmoothTransformation)
        x = max(0, (scaled.width() - w) // 2)
        y = max(0, (scaled.height() - h) // 2)
        return scaled.copy(x, y, w, h)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        g = self.img_box.geometry()
        rb_w, rb_h = 140, 26
        x = g.x() + (g.width() - rb_w) // 2
        y = g.y() + 8
        self.ribbon.setGeometry(QRect(x, y, rb_w, rb_h))


# ========================= EA Menu =========================
class EAAccountMenu(QWidget):
    def __init__(self, stacked_widget=None, username: str = "Guest",
                 db: Optional[StoreDB] = None, background_path: str | None = "picapp/bg1.png"):
        super().__init__()
        self.stacked_widget = stacked_widget
        self.username = username
        self.db = db or StoreDB("folkgamestore.db")
        self._bg_path = background_path
        self._checkout_refs = []  # กัน GC เมื่อเปิดแบบหน้าลอย

        # BG
        self._bg_label = QLabel(self)
        self._bg_label.lower()
        self._bg_pix = None
        pm = QPixmap(self._bg_path) if self._bg_path else QPixmap()
        if not pm.isNull():
            self._bg_pix = pm

        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet("QWidget { background: transparent; }")

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(14)

        # Top bar
        self.topbar = TopBar(self, logo_path="picapp/logo1.png", on_back=self.back_to_category)
        self.topbar.set_user(self.username, self.db)
        root.addWidget(self.topbar)

        # Section header + Refresh
        section = QWidget()
        sh = QHBoxLayout(section)
        sh.setContentsMargins(8, 4, 8, 4)
        sh.setSpacing(12)

        icon_lbl = QLabel()
        icon_lbl.setFixedSize(36, 36)
        icon_pix = QPixmap("picapp/iconea.png")
        if not icon_pix.isNull():
            icon_lbl.setPixmap(icon_pix.scaled(36, 36, Qt.AspectRatioMode.KeepAspectRatio,
                                               Qt.TransformationMode.SmoothTransformation))
        sh.addWidget(icon_lbl, 0, Qt.AlignmentFlag.AlignVCenter)

        title_lbl = QLabel("EA ACCOUNT")
        title_lbl.setFont(QFont("Kanit", 26, QFont.Weight.Black))
        title_lbl.setStyleSheet("color:#67E8F9; letter-spacing:1px; padding:2px 6px;")
        glow = QGraphicsDropShadowEffect(self)
        glow.setBlurRadius(28)
        glow.setOffset(0, 0)
        glow.setColor(QColor(34, 211, 238, 220))
        title_lbl.setGraphicsEffect(glow)
        sh.addWidget(title_lbl, 0, Qt.AlignmentFlag.AlignVCenter)

        chip = QLabel("(หมวด EA)")
        chip.setStyleSheet("""
            QLabel { background:rgba(255,255,255,0.08); color:#E5E7EB;
                     border:1px solid rgba(255,255,255,0.15); border-radius:12px;
                     padding:6px 10px; font-weight:600; }
        """)
        sh.addWidget(chip, 0, Qt.AlignmentFlag.AlignVCenter)
        sh.addStretch(1)

        self.btn_refresh = QPushButton("↻ รีเฟรช")
        self.btn_refresh.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_refresh.setStyleSheet("""
            QPushButton {
                background: rgba(255,255,255,0.10); color:#E5E7EB;
                border:1px solid rgba(255,255,255,0.15); border-radius:10px;
                padding:8px 12px; font-weight:800;
            }
            QPushButton:hover { background: rgba(255,255,255,0.18); }
        """)
        self.btn_refresh.clicked.connect(self.reload_items)
        sh.addWidget(self.btn_refresh, 0, Qt.AlignmentFlag.AlignVCenter)

        root.addWidget(section)

        # Scroll + Grid
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setStyleSheet("""
            QScrollArea { background: transparent; border: none; }
            QScrollArea > QWidget, QScrollArea > viewport { background: transparent; }
        """)
        self.container = QWidget()
        self.container.setStyleSheet("background: transparent;")
        self.grid = QGridLayout(self.container)
        self.grid.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.grid.setHorizontalSpacing(GUTTER)
        self.grid.setVerticalSpacing(GUTTER)
        self.scroll.setWidget(self.container)
        root.addWidget(self.scroll, 1)

        # ---------- Static items (dict list) ----------
        self.static_items: List[Dict[str, object]] = [
            {
                "title": "EA SPORTS FC 24 (Ultimate Team)",
                "price": 579,
                "cover": "picapp/fc24.jpg",
                "stock": "เหลือทั้งหมด 7 ชิ้น",
                "desc": (
                    "• โหมด: Ultimate Team / Career / Kick-Off\n"
                    "• ภาษาเมนู: EN/TH\n"
                    "• เล่นผ่าน EA App (บัญชีร้าน)\n"
                    "• แนะนำ: ปิดแอนตี้ไวรัสก่อนติดตั้งเพื่อความราบรื่น"
                ),
            },
            {
                "title": "Battlefield 2042",
                "price": 59,
                "cover": "picapp/bat2042.jpg",
                "stock": "เหลือทั้งหมด 5 ชิ้น",
                "desc": (
                    "• โหมด: Solo/Co-op กับบอท\n"
                    "• Engine: Frostbite\n"
                    "• Windows 10/11 64-bit เท่านั้น\n"
                    "• มีคู่มือเข้าเกมในไฟล์แนบหลังชำระเงิน"
                ),
            },
            {
                "title": "STAR WARS Jedi: Survivor",
                "price": 99,
                "cover": "picapp/jedi.jpg",
                "stock": "เหลือทั้งหมด 3 ชิ้น",
                "desc": (
                    "• แนว: แอ็กชันผจญภัย (Souls-like)\n"
                    "• ภาษา: เสียง EN / ซับ EN\n"
                    "• ปรับกราฟิกได้ตามสเปกเครื่อง\n"
                    "• มีไฟล์เซฟเริ่มต้นให้เลือกใช้"
                ),
            },
            {
                "title": "Need for Speed Heat",
                "price": 39,
                "cover": "picapp/nfs.jpg",
                "stock": "เหลือทั้งหมด 10 ชิ้น",
                "desc": (
                    "• เกมแข่งรถ Open-world กลางวัน/กลางคืน\n"
                    "• รองรับจอย XInput\n"
                    "• ใช้บัญชีร้านผ่าน EA App\n"
                    "• เล่นโหมดออฟไลน์"
                ),
            },
            {
                "title": "EA SPORTS FC 25",
                "price": 1290,
                "cover": "picapp/fc25.jpg",
                "stock": "เหลือทั้งหมด 8 ชิ้น",
                "desc": (
                    "• ภาคล่าสุด ระบบแอนิเมชันปรับปรุง\n"
                    "• ภาษาเมนู EN/TH\n"
                    "• ต้องการพื้นที่ว่างสูง แนะนำ SSD\n"
                    "• เล่นโหมดออฟไลน์ด้วยบัญชีร้าน"
                ),
            },
            {
                "title": "The Sims 4 (Pack Bundle)",
                "price": 69,
                "cover": "picapp/sim4.jpg",
                "stock": "เหลือทั้งหมด 12 ชิ้น",
                "desc": (
                    "• รวมแพ็คเสริมยอดนิยม\n"
                    "• ภาษา EN (ชุมชนมี Mod TH)\n"
                    "• มีคู่มือการติดตั้งแพ็คเสริมให้\n"
                    "• ใช้บัญชีร้านผ่าน EA App"
                ),
            },
        ]

        self.items: List[Tuple[str, float, str, int, str]] = []
        self.cards: List[GameCard] = []

        self.reload_items()

    # ===== Helper: โหลดจาก DB (หมวด EA) =====
    def _load_from_db(self) -> List[Tuple[str, float, str, int, str]]:
        """
        เรียง 'เก่า -> ใหม่' เพื่อให้ของใหม่ที่แอดมินเพิ่ม 'ถูกต่อท้าย' จริง ๆ
        """
        rows = self.db.conn.execute(
            "SELECT title, price, COALESCE(image_path,''), stock, COALESCE(description,'') "
            "FROM catalog WHERE lower(category)=lower(?) "
            "ORDER BY datetime(created_at) ASC, id ASC",
            ("EA",)
        ).fetchall()
        out: List[Tuple[str, float, str, int, str]] = []
        for r in rows:
            title = (r[0] or "").strip()
            price = float(r[1] or 0.0)
            img   = (r[2] or "").strip()
            stock = int(r[3] or 0)
            desc  = (r[4] or "").strip()
            out.append((title, price, img, stock, desc))
        return out

    # ===== Merge: static + DB (ต่อท้าย, กันซ้ำตาม title) =====
    def _merge_items(self) -> List[Tuple[str, float, str, int, str]]:
        """
        - ใส่ static ก่อน (ตามลำดับในโค้ด)
        - ต่อท้ายรายการจาก DB ตามลำดับเวลา (เก่า->ใหม่)
        - กันชื่อซ้ำด้วย title.lower()
        - ไม่ sort ใหม่ เพื่อคงหลัก 'เพิ่มใหม่ไปท้ายสุด'
        """
        merged: List[Tuple[str, float, str, int, str]] = []
        seen_titles: set[str] = set()

        # 1) เติม static
        for it in self.static_items:
            t = str(it["title"]); p = float(it["price"]); img = str(it["cover"])
            stock_txt = str(it["stock"]); desc = str(it["desc"])
            stock = 0
            try:
                for s in stock_txt.split():
                    if s.isdigit():
                        stock = int(s); break
            except Exception:
                stock = 0
            merged.append((t, p, img, stock, desc))
            seen_titles.add(t.strip().lower())

        # 2) ต่อท้ายจากแอดมิน
        for (t, p, img, stock, desc) in self._load_from_db():
            key = (t or "").strip().lower()
            if not key or key in seen_titles:
                continue
            merged.append((t, p, img, stock, desc))
            seen_titles.add(key)

        return merged

    def reload_items(self):
        self.items = self._merge_items()
        self._rebuild_cards()

    def _rebuild_cards(self):
        # เคลียร์เก่า
        for i in reversed(range(self.grid.count())):
            it = self.grid.takeAt(i)
            w = it.widget()
            if w:
                w.setParent(None)
        self.cards = []

        for (title, price, img, stock, desc) in self.items:
            stock_text = f"เหลือทั้งหมด {stock} ชิ้น" if stock >= 0 else "จำนวนไม่ระบุ"
            card = GameCard(title, price, img, stock_text)
            card.buy_btn.clicked.connect(
                lambda _=False, t=title, p=price, cover=img, d=desc: self.open_checkout(t, p, cover, d)
            )
            self.cards.append(card)

        self._relayout()

    # ===== Helper: สร้างหน้า Checkout โดย "พยายาม" บังคับ pending =====
    def _spawn_checkout(self, **kwargs):
        """
        พยายามส่ง flag เพื่อให้คำสั่งซื้อเริ่มเป็น 'pending' เสมอ
        ถ้า PaymentCheckout เวอร์ชันปัจจุบันไม่รองรับพารามิเตอร์นั้น จะ fallback อัตโนมัติ
        """
        prefer_flags = dict(
            initial_status="pending",
            force_manual_review=True,
            require_slip_upload=True
        )
        try:
            return PaymentCheckout(**kwargs, **prefer_flags)
        except TypeError:
            try:
                return PaymentCheckout(**kwargs, initial_status="pending")
            except TypeError:
                try:
                    return PaymentCheckout(**kwargs, force_manual_review=True)
                except TypeError:
                    try:
                        return PaymentCheckout(**kwargs, require_slip_upload=True)
                    except TypeError:
                        return PaymentCheckout(**kwargs)

    # ===== ไปหน้า Payment =====
    def open_checkout(self, title: str, price: float, cover_path: str, desc: str):
        payload = dict(
            product_title=title,
            product_price=price,
            product_cover=cover_path,
            product_desc=desc,
            background_path="picapp/bg1.png",
            db=self.db,
            username=self.username,
            platform="EA",  # สำคัญ: ใช้ตรงกับ history
        )
        if self.stacked_widget is None:
            w = self._spawn_checkout(**payload)
            w.resize(1200, 720)
            w.show()
            self._checkout_refs.append(w)
            try:
                QMessageBox.information(self, "สั่งซื้อสำเร็จ",
                                        "บันทึกคำสั่งซื้อแล้ว (สถานะ: รอตรวจ)\nโปรดแนบสลิปและรอแอดมินยืนยัน")
            except Exception:
                pass
            return

        back_idx = self.stacked_widget.indexOf(self)
        checkout = self._spawn_checkout(stacked_widget=self.stacked_widget, back_index=back_idx, **payload)
        self.stacked_widget.addWidget(checkout)
        self.stacked_widget.setCurrentWidget(checkout)

    # ===== Navigation =====
    def back_to_category(self):
        if not self.stacked_widget:
            self.close()
            return
        for i in range(self.stacked_widget.count()):
            w = self.stacked_widget.widget(i)
            if w.__class__.__name__ == "Category":
                self.stacked_widget.setCurrentIndex(i)
                return
        self.stacked_widget.setCurrentIndex(0)

    def keyPressEvent(self, e: QKeyEvent):
        if e.key() == Qt.Key_Escape:
            self.back_to_category()
        else:
            super().keyPressEvent(e)

    # ===== Background =====
    def _apply_bg_cover(self):
        if self._bg_pix is None:
            self._bg_label.clear()
            self._bg_label.setGeometry(self.rect())
            return
        scaled = self._bg_pix.scaled(
            self.size(),
            Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            Qt.TransformationMode.SmoothTransformation
        )
        self._bg_label.setPixmap(scaled)
        self._bg_label.setGeometry(self.rect())

    # ===== Responsive grid =====
    def _relayout(self):
        while self.grid.count():
            it = self.grid.takeAt(0)
            w = it.widget()
            if w is not None:
                self.grid.removeWidget(w)

        view_w = self.scroll.viewport().width()
        cols_auto = max(1, (view_w + GUTTER) // (CARD_W + GUTTER))
        cols = min(COLS_TARGET, cols_auto)

        total_cards_w = cols * CARD_W + (cols - 1) * GUTTER
        leftover = max(0, view_w - total_cards_w)
        outer = max(OUTER_PAD_MIN, leftover // 2)
        self.grid.setContentsMargins(outer, OUTER_TOP, outer, OUTER_BOTTOM)

        for i, card in enumerate(self.cards):
            r = i // cols
            c = i % cols
            self.grid.addWidget(
                card, r, c,
                alignment=Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft
            )

        self.grid.setRowStretch(self.grid.rowCount(), 1)

    def showEvent(self, event):
        super().showEvent(event)
        self._apply_bg_cover()
        self._relayout()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._apply_bg_cover()
        self._relayout()


# ----- ทดสอบเดี่ยว -----
if __name__ == "__main__":
    app = QApplication(sys.argv)
    db = StoreDB("folkgamestore.db")
    w = EAAccountMenu(username="FolkDev", db=db, background_path="picapp/bg1.png")
    w.resize(1400, 900)
    w.show()
    sys.exit(app.exec())
