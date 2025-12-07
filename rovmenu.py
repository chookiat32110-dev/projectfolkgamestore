# ROVAccountMenu.py (Gold theme for ROV) — built-in items + append admin catalog (merge + dedupe) + per-item description

import sys
from typing import Optional, List, Tuple, Dict

from PyQt6.QtWidgets import (
    QApplication, QWidget, QLabel, QPushButton, QVBoxLayout,
    QHBoxLayout, QGridLayout, QFrame, QScrollArea, QGraphicsDropShadowEffect,
    QSizePolicy
)
from PyQt6.QtGui import (
    QFont, QPixmap, QColor, QKeyEvent, QPainter, QPainterPath, QImage,
)
from PyQt6.QtCore import Qt, QRect, QRectF

from db_helper import StoreDB
# ★ ใช้ให้ตรงกับไฟล์ checkout ของคุณ
from checkout import PaymentCheckout


# ---------- Theme (Gold) ----------
GOLD_1   = "#FBBF24"    # Amber-400
GOLD_2   = "#D97706"    # Amber-700
GOLD_TXT = "#FDE68A"    # Amber-200
GLOW_COL = QColor(253, 224, 71, 210)  # #FDE047 (alpha)

# Grid metrics
CARD_W        = 260
GUTTER        = 12
COLS_TARGET   = 6
OUTER_PAD_MIN = 16
OUTER_TOP     = 8
OUTER_BOTTOM  = 24
COVER_W       = 240
COVER_H       = 170


# ========================= TopBar (Back + Avatar) =========================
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

        # Left
        left = QHBoxLayout(); left.setSpacing(12)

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
            self.logo.setStyleSheet(f"background:{GOLD_1};border-radius:6px;")
        left.addWidget(self.logo, 0, Qt.AlignmentFlag.AlignVCenter)

        self.brand = QLabel("FOLKGAMESTORE")
        self.brand.setFont(QFont("Kanit", 18, QFont.Weight.ExtraBold))
        self.brand.setStyleSheet("color:#F8F7F2; letter-spacing:1px; padding:4px 8px;")
        glow = QGraphicsDropShadowEffect(self)
        glow.setBlurRadius(24); glow.setOffset(0, 0); glow.setColor(GLOW_COL)
        self.brand.setGraphicsEffect(glow)
        left.addWidget(self.brand, 0, Qt.AlignmentFlag.AlignVCenter)

        root.addLayout(left, 0)
        root.addStretch(1)

        # Right
        right = QHBoxLayout(); right.setSpacing(12)

        self.avatar_label = QLabel()
        self.avatar_label.setFixedSize(48, 48)
        self.avatar_label.setStyleSheet("border:none; background:transparent;")
        right.addWidget(self.avatar_label, 0, Qt.AlignmentFlag.AlignVCenter)

        self.user_chip = QLabel("Guest")
        self.user_chip.setMinimumWidth(120)
        self.user_chip.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.user_chip.setStyleSheet("""
            QLabel { color:#F9FAFB; background:rgba(30,30,50,0.7);
                     padding:8px 14px; border-radius:12px; font-weight:700; }
        """)
        right.addWidget(self.user_chip, 0, Qt.AlignmentFlag.AlignVCenter)

        root.addLayout(right, 0)

    # ---- helpers (avatar) ----
    def _circle_pix(self, pix: QPixmap, size: int) -> QPixmap:
        src = pix.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                         Qt.TransformationMode.SmoothTransformation)
        img = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied); img.fill(0)
        p = QPainter(img); p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        path = QPainterPath(); path.addEllipse(QRectF(0.0, 0.0, float(size), float(size)))
        p.setClipPath(path); p.drawPixmap(0, 0, src); p.end()
        return QPixmap.fromImage(img)

    def _placeholder(self, initials: str, size: int = 48) -> QPixmap:
        img = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied); img.fill(0)
        p = QPainter(img); p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setBrush(QColor(245, 158, 11))
        p.setPen(Qt.PenStyle.NoPen); p.drawEllipse(0, 0, size, size)
        p.setPen(QColor(17, 24, 39))
        p.setFont(QFont("Kanit", 13, QFont.Weight.Black))
        p.drawText(0, 0, size, size, Qt.AlignmentFlag.AlignCenter, initials.upper()); p.end()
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


# ========================= Card (Gold theme) =========================
class GameCard(QFrame):
    def __init__(self, title: str, price: float, image_path: str, stock_text: str = "เหลือทั้งหมด 0 ชิ้น"):
        super().__init__()
        self.setObjectName("card")
        self.setFixedWidth(CARD_W)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Minimum)

        self.setStyleSheet(f"""
            QFrame#card {{
                background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #11131B, stop:1 #0B0D14);
                border-radius: 14px; border: 1px solid rgba(255,255,255,0.06);
            }}
            QFrame#card:hover {{ border: 1px solid rgba(253, 224, 71, 0.60); }}
            QLabel[role="title"] {{ color: #E5E7EB; font-weight: 700; font-size: 13px; }}
            QLabel[role="price"] {{ color: {GOLD_TXT}; font-weight: 900; font-size: 15px; }}
            QPushButton[role="buy"] {{
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 {GOLD_1}, stop:1 {GOLD_2});
                color:#111; border-radius:10px; padding:10px 12px; font-weight:900;
                border:1px solid rgba(0,0,0,0.20);
            }}
            QPushButton[role="buy"]:hover {{
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #FDE68A, stop:1 {GOLD_1});
            }}
            QPushButton[role="buy"]:pressed {{ background:#B45309; color:#FFF; }}
            QLabel[role="stock"] {{ color:#9CA3AF; font-size:12px; }}
        """)

        root = QVBoxLayout(self); root.setContentsMargins(0, 0, 14, 14); root.setSpacing(8)

        # ภาพ
        self.img_box = QFrame(self)
        self.img_box.setObjectName("imgbox")
        self.img_box.setStyleSheet("""
            QFrame#imgbox {
                background:#0F1420; border-top-left-radius:14px; border-top-right-radius:14px;
                border-bottom:1px solid rgba(255,255,255,0.06);
            }
        """)
        self.img_box.setFixedHeight(190)
        img_layout = QVBoxLayout(self.img_box); img_layout.setContentsMargins(10, 10, 10, 10)

        self.cover = QLabel(self.img_box)
        self.cover.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cover.setFixedSize(COVER_W, COVER_H)
        self.cover.setStyleSheet("border:none; border-radius:10px; background:#0B0F18;")
        img_layout.addWidget(self.cover, 0, Qt.AlignmentFlag.AlignCenter)

        self._set_cover(image_path)

        # Ribbon สีทอง
        self.ribbon = QLabel("ROV ACCOUNT", self.img_box)
        self.ribbon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.ribbon.setStyleSheet(f"""
            QLabel {{
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 {GOLD_1}, stop:1 {GOLD_2});
                color:#111; font-weight:900; font-size:11px; padding:4px 12px; border-radius:14px;
                border:1px solid rgba(0,0,0,0.22);
            }}
        """)
        rib_glow = QGraphicsDropShadowEffect(self.ribbon)
        rib_glow.setBlurRadius(30); rib_glow.setOffset(0, 0); rib_glow.setColor(GLOW_COL)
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

        stock_row = QHBoxLayout(); stock_row.setContentsMargins(0, 0, 0, 0); stock_row.setSpacing(6)
        icon = QLabel("📦"); icon.setStyleSheet("color:#9CA3AF;")
        stock_row.addWidget(icon, 0, Qt.AlignmentFlag.AlignLeft)
        self.stock_lbl = QLabel(stock_text)
        self.stock_lbl.setProperty("role", "stock")
        stock_row.addWidget(self.stock_lbl, 0, Qt.AlignmentFlag.AlignLeft)
        stock_row.addStretch(1)
        root.addLayout(stock_row)

    # image helpers
    def _center_crop(self, pm: QPixmap, w: int, h: int) -> QPixmap:
        if pm.isNull() or w <= 0 or h <= 0: return pm
        scaled = pm.scaled(w, h, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                           Qt.TransformationMode.SmoothTransformation)
        x = max(0, (scaled.width() - w) // 2); y = max(0, (scaled.height() - h) // 2)
        return scaled.copy(x, y, w, h)

    def _set_cover(self, path: str):
        pm = QPixmap(path)
        if pm.isNull():
            self.cover.setText("No Image")
            self.cover.setStyleSheet("color:#667085; background:#0F1420; border-radius:10px;")
            return
        fitted = self._center_crop(pm, self.cover.width(), self.cover.height())
        self.cover.setPixmap(fitted)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        g = self.img_box.geometry()
        rb_w, rb_h = 168, 26
        x = g.x() + (g.width() - rb_w) // 2
        y = g.y() + 8
        self.ribbon.setGeometry(QRect(x, y, rb_w, rb_h))


# ========================= ROV Menu (Gold) =========================
class ROVAccountMenu(QWidget):
    def __init__(self, stacked_widget=None, username: str = "Guest",
                 db: Optional[StoreDB] = None, background_path: str | None = "picapp/bg1.png"):
        super().__init__()
        self.stacked_widget = stacked_widget
        self.username = username
        self.db = db or StoreDB("folkgamestore.db")
        self._bg_path = background_path
        self._checkout_refs = []  # กัน GC เมื่อเปิดหน้าลอย

        # BG
        self._bg_label = QLabel(self); self._bg_label.lower()
        self._bg_pix = None
        pm = QPixmap(self._bg_path) if self._bg_path else QPixmap()
        if not pm.isNull():
            self._bg_pix = pm

        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet("QWidget { background: transparent; }")

        root = QVBoxLayout(self); root.setContentsMargins(16, 16, 16, 16); root.setSpacing(14)

        # TopBar
        self.topbar = TopBar(self, logo_path="picapp/logo1.png", on_back=self.back_to_category)
        self.topbar.set_user(self.username, self.db)
        root.addWidget(self.topbar)

        # Section header + Refresh
        section = QWidget(); sh = QHBoxLayout(section)
        sh.setContentsMargins(8, 4, 8, 4); sh.setSpacing(12)

        icon_lbl = QLabel(); icon_lbl.setFixedSize(36, 36)
        icon_pix = QPixmap("picapp/iconrov.png")
        if not icon_pix.isNull():
            icon_lbl.setPixmap(icon_pix.scaled(36, 36, Qt.AspectRatioMode.KeepAspectRatio,
                                               Qt.TransformationMode.SmoothTransformation))
        sh.addWidget(icon_lbl, 0, Qt.AlignmentFlag.AlignVCenter)

        title_lbl = QLabel("ROV ACCOUNT")
        title_lbl.setFont(QFont("Kanit", 26, QFont.Weight.Black))
        title_lbl.setStyleSheet(f"color:{GOLD_TXT}; letter-spacing:1px; padding:2px 6px;")
        glow = QGraphicsDropShadowEffect(self); glow.setBlurRadius(28); glow.setOffset(0, 0); glow.setColor(GLOW_COL)
        title_lbl.setGraphicsEffect(glow)
        sh.addWidget(title_lbl, 0, Qt.AlignmentFlag.AlignVCenter)

        chip = QLabel("(หมวด ROV)")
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
        self.container = QWidget(); self.container.setStyleSheet("background: transparent;")
        self.grid = QGridLayout(self.container)
        self.grid.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.grid.setHorizontalSpacing(GUTTER)
        self.grid.setVerticalSpacing(GUTTER)
        self.scroll.setWidget(self.container)
        root.addWidget(self.scroll, 1)

        # ---------- Built-in Items: (title, price, cover, stock_text, desc) ----------
        self.static_items: List[Tuple[str, float, str, str, str]] = [
            ("ROV – Acc A", 3500, "picapp/r1.jpg", "เหลือทั้งหมด 1 ชิ้น",
             "• ฮีโร่หลัก: Airi, Hayate, Violet\n• สกินหายาก: 3 ชิ้น (รวม Evo)\n• Rank ปัจจุบัน: Diamond\n• ผูกอีเมล/เบอร์แล้ว (เปลี่ยนได้)"),
            ("ROV – Acc B", 4500, "picapp/r2.jpg", "เหลือทั้งหมด 1 ชิ้น",
             "• ฮีโร่เปิดครบ 60+\n• สกินระดับ Legend 1 ชิ้น\n• Win rate รวม ~55%\n• ปลอดภัย ไม่ผ่านโปรแกรมเสริม"),
            ("ROV – Acc C", 3500, "picapp/r3.jpg", "เหลือทั้งหมด 1 ชิ้น",
             "• เมน: Mid/Lane\n• สกินรวม ~25 ชิ้น\n• Rank: Platinum สูงสุดเคย Diamond\n• มีชิ้นส่วนปั้นรูนพร้อม"),
            ("ROV – Acc D", 3500, "picapp/r4.jpg", "เหลือทั้งหมด 1 ชิ้น",
             "• ฮีโร่สายป่าเด่น: Wukong, Kriknak\n• สกิน Collector 2 ชิ้น\n• ประวัติดี ไม่โดนแบน\n• Login พร้อมยืนยันอุปกรณ์"),
            ("ROV – Acc E", 3200, "picapp/r5.jpg", "เหลือทั้งหมด 1 ชิ้น",
             "• ฮีโร่เปิด 45+\n• สกิน Epic หลายตัว\n• Rank: Gold+ (เล่นไต่ได้)\n• เปลี่ยนอีเมล/รหัสผ่านได้"),
            ("ROV – Acc F", 2500, "picapp/r6.jpg", "เหลือทั้งหมด 1 ชิ้น",
             "• ไอดีสำรอง/ฝึกเล่น\n• ฮีโร่ยอดนิยมมีครบพอควร\n• สกินรวม ~10 ชิ้น\n• เหมาะสำหรับผู้เริ่มต้น"),
            ("ROV – Acc G", 4500, "picapp/r7.jpg", "เหลือทั้งหมด 1 ชิ้น",
             "• เมน: ADC/Assassin\n• สกิน Limited บางชุด\n• Rank: Diamond 3\n• ความปลอดภัยสูง ผูก 2 ชั้น"),
            ("ROV – Acc H", 1390, "picapp/r8.jpg", "เหลือทั้งหมด 1 ชิ้น",
             "• ไอดีใหม่ Unrank\n• ฮีโร่เปิดพื้นฐานครบ\n• ไม่มีสกินหายาก\n• พร้อมผูกยืนยันเอง"),
            ("ROV – Acc I", 2600, "picapp/r9.jpg", "เหลือทั้งหมด 1 ชิ้น",
             "• ฮีโร่ Meta ครบชุด\n• BP/Ruby คงเหลือเล็กน้อย\n• Rank: Gold 4\n• เปลี่ยนเบอร์/อีเมลได้"),
        ]

        self.items: List[Tuple[str, float, str, int, str]] = []   # (title, price, image, stock, desc)
        self.cards: List[GameCard] = []

        self.reload_items()

    # ===== Load admin catalog (category='ROV'), order old->new so new truly goes to tail =====
    def _load_from_db(self) -> List[Tuple[str, float, str, int, str]]:
        rows = self.db.conn.execute(
            "SELECT title, price, COALESCE(image_path,''), stock, COALESCE(description,'') "
            "FROM catalog WHERE lower(category)=lower(?) "
            "ORDER BY datetime(created_at) ASC, id ASC",
            ("ROV",)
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

    # ===== Merge: keep built-in order, then append DB; dedupe by title.lower() =====
    def _merge_items(self) -> List[Tuple[str, float, str, int, str]]:
        merged: List[Tuple[str, float, str, int, str]] = []
        seen: set[str] = set()

        # 1) built-in (preserve order)
        for (t, p, img, stock_txt, desc) in self.static_items:
            stock = 0
            try:
                for s in stock_txt.split():
                    if s.isdigit():
                        stock = int(s); break
            except Exception:
                stock = 0
            merged.append((t, float(p), img, stock, desc))
            seen.add(t.strip().lower())

        # 2) admin catalog append (skip if duplicated by title)
        for (t, p, img, stock, desc) in self._load_from_db():
            key = (t or "").strip().lower()
            if not key or key in seen:
                continue
            merged.append((t, p, img, stock, desc))
            seen.add(key)

        return merged

    def reload_items(self):
        self.items = self._merge_items()
        self._rebuild_cards()

    def _rebuild_cards(self):
        # clear grid
        for i in reversed(range(self.grid.count())):
            it = self.grid.takeAt(i)
            w = it.widget()
            if w:
                w.setParent(None)
        self.cards = []

        for (title, price, img, stock, desc) in self.items:
            stock_text = f"เหลือทั้งหมด {stock} ชิ้น" if stock >= 0 else "จำนวนไม่ระบุ"
            card = GameCard(title, price, img, stock_text)
            # ★ bind checkout with per-item desc
            card.buy_btn.clicked.connect(
                lambda _=False, t=title, p=price, c=img, d=desc: self.open_checkout(t, p, c, d)
            )
            self.cards.append(card)

        self._relayout()

    # ===== Navigation =====
    def back_to_category(self):
        if not self.stacked_widget:
            self.close(); return
        for i in range(self.stacked_widget.count()):
            w = self.stacked_widget.widget(i)
            if w.__class__.__name__ == "Category":
                self.stacked_widget.setCurrentIndex(i); return
        self.stacked_widget.setCurrentIndex(0)

    # ===== เปิดหน้า Payment =====
    def open_checkout(self, title: str, price: float, cover_path: str, desc: str):
        """
        เปิด PaymentCheckout พร้อมส่งข้อมูลสินค้า (รวมรายละเอียด)
        - ส่ง db, username, และ platform='ROV' เพื่อบันทึกประวัติให้ถูกแท็บใน history
        """
        payload = dict(
            product_title=title,
            product_price=price,
            product_cover=cover_path,
            product_desc=desc,
            background_path=self._bg_path or "picapp/bg1.png",
            db=self.db,
            username=self.username,
            platform="ROV",  # ★ สำคัญ: ต้องตรงกับแท็บใน history
        )
        if self.stacked_widget is None:
            # โหมดรันเดี่ยว
            page = PaymentCheckout(**payload)
            page.resize(1200, 720)
            page.show()
            self._checkout_refs.append(page)  # กัน GC
            return

        # โหมด stacked widget
        back_idx = self.stacked_widget.indexOf(self)
        page = PaymentCheckout(stacked_widget=self.stacked_widget, back_index=back_idx, **payload)
        self.stacked_widget.addWidget(page)
        self.stacked_widget.setCurrentWidget(page)

    def keyPressEvent(self, e: QKeyEvent):
        if e.key() == Qt.Key.Key_Escape:
            self.back_to_category()
        else:
            super().keyPressEvent(e)

    # ===== Background =====
    def _apply_bg_cover(self):
        if self._bg_pix is None:
            self._bg_label.clear(); self._bg_label.setGeometry(self.rect()); return
        scaled = self._bg_pix.scaled(self.size(),
                                     Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                                     Qt.TransformationMode.SmoothTransformation)
        self._bg_label.setPixmap(scaled); self._bg_label.setGeometry(self.rect())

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
            self.grid.addWidget(card, r, c,
                                alignment=Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)

        self.grid.setRowStretch(self.grid.rowCount(), 1)

    def showEvent(self, event):
        super().showEvent(event)
        self._apply_bg_cover()
        self._relayout()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._apply_bg_cover()
        self._relayout()


# ===== ทดสอบเดี่ยว =====
if __name__ == "__main__":
    app = QApplication(sys.argv)
    db = StoreDB("folkgamestore.db")
    w = ROVAccountMenu(username="FolkDev", db=db, background_path="picapp/bg1.png")
    w.resize(1400, 900)
    w.show()
    sys.exit(app.exec())
    