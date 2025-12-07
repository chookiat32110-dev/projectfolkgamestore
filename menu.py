# SteamAccountMenu.py
import sys
from typing import Optional
from PyQt6.QtWidgets import (
    QApplication, QWidget, QLabel, QPushButton, QVBoxLayout,
    QHBoxLayout, QGridLayout, QFrame, QScrollArea, QGraphicsDropShadowEffect,
)
from PyQt6.QtGui import (
    QFont, QPixmap, QColor, QKeyEvent, QPainter, QPainterPath, QImage
)
from PyQt6.QtCore import Qt, QRect, QSize, QRectF


# ========================= TopBar (มีปุ่ม Back ในตัว) =========================
class TopBar(QWidget):
    """
    แถบบน: [← Back] + โลโก้ + FOLKGAMESTORE (ซ้าย) | Avatar วงกลม + Username chip (ขวา)
    - on_back: callback เรียกเมื่อกด Back
    - set_user(username, db): จะดึง avatar จาก db.get_user(username)
    """
    def __init__(self, parent=None, logo_path="picapp/logo1.png", on_back=None):
        super().__init__(parent)
        self.on_back = on_back

        self.setFixedHeight(72)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet("""
            QWidget {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                            stop:0 #0F1220, stop:1 #0E1020);
                border-bottom: 1px solid rgba(255,255,255,0.10);
            }
        """)

        root = QHBoxLayout(self)
        root.setContentsMargins(16, 10, 16, 10)
        root.setSpacing(16)

        # ----- Back + Brand (ซ้าย)
        left = QHBoxLayout()
        left.setSpacing(12)

        self.back_btn = QPushButton("Back")
        self.back_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.back_btn.setFixedHeight(40)
        self.back_btn.setStyleSheet("""
            QPushButton {
                background: rgba(255,255,255,0.92);
                color: #111;
                border: 1px solid rgba(0,0,0,0.08);
                border-radius: 10px;
                padding: 6px 14px;
                font-weight: 800;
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

        # ----- Right (avatar + username chip)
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
            QLabel {
                color:#E5E7EB; background-color: rgba(30,30,50,0.7);
                padding:8px 14px; border-radius:12px; font-weight:700; letter-spacing:.3px;
            }
        """)
        right.addWidget(self.user_chip, 0, Qt.AlignmentFlag.AlignVCenter)

        root.addLayout(right, 0)

    # ---------- Helpers ----------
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
        p.setBrush(QColor(99,102,241))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(0, 0, size, size)
        p.setPen(QColor(255,255,255))
        p.setFont(QFont("Kanit", 13, QFont.Weight.Black))
        p.drawText(0, 0, size, size, Qt.AlignmentFlag.AlignCenter, initials.upper())
        p.end()
        return QPixmap.fromImage(img)

    def set_user(self, username: str, db: Optional[object] = None):
        """
        อัปเดตชื่อ + โหลด avatar จาก DB ถ้ามี
        - db: ต้องมีเมธอด get_user(username) -> dict รวม key 'avatar' = bytes
        """
        name = username or "Guest"
        self.user_chip.setText(name)

        avatar_pm: Optional[QPixmap] = None
        if db is not None and username:
            try:
                info = db.get_user(username)
                if info and info.get("avatar"):
                    pm = QPixmap()
                    if pm.loadFromData(info["avatar"]):
                        avatar_pm = self._circle_pix(pm, 48)
            except Exception:
                avatar_pm = None

        if avatar_pm is None:
            initials = (name[:2] if name else "GU")
            avatar_pm = self._placeholder(initials, 48)

        self.avatar_label.setPixmap(avatar_pm)


# ========================= Card (ธีมมืด) =========================
class GameCard(QFrame):
    def __init__(self, title: str, price: int, image_path: str, stock_text: str = "เหลือทั้งหมด 0 ชิ้น"):
        super().__init__()
        self.setObjectName("card")
        self.setStyleSheet("""
            QFrame#card {
                background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #11131B, stop:1 #0B0D14);
                border-radius: 14px;
                border: 1px solid rgba(255,255,255,0.06);
            }
            QFrame#card:hover {
                border: 1px solid rgba(167,139,250,0.65);
            }
            QLabel[role="title"] { color: #E5E7EB; font-weight: 700; font-size: 13px; }
            QLabel[role="price"] { color: #C4B5FD; font-weight: 900; font-size: 15px; }
            QPushButton[role="buy"] {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #8B5CF6, stop:1 #6D28D9);
                color: #fff; border-radius: 10px; padding: 10px 12px; font-weight: 800;
                border: 1px solid rgba(255,255,255,0.08);
            }
            QPushButton[role="buy"]:hover {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #A78BFA, stop:1 #7C3AED);
            }
            QPushButton[role="buy"]:pressed { background: #5B21B6; }
            QLabel[role="stock"] { color: #9CA3AF; font-size: 12px; }
        """)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 14, 14)
        root.setSpacing(8)

        # รูป
        self.img_box = QFrame(self)
        self.img_box.setObjectName("imgbox")
        self.img_box.setStyleSheet("""
            QFrame#imgbox {
                background: #0F1420;
                border-top-left-radius: 14px;
                border-top-right-radius: 14px;
                border-bottom: 1px solid rgba(255,255,255,0.06);
            }
        """)
        self.img_box.setFixedHeight(190)
        img_layout = QVBoxLayout(self.img_box)
        img_layout.setContentsMargins(10, 10, 10, 10)

        self.cover = QLabel(self.img_box)
        self.cover.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cover.setStyleSheet("border: none;")
        pm = QPixmap(image_path)
        if not pm.isNull():
            pm = pm.scaled(360, 360, Qt.AspectRatioMode.KeepAspectRatio,
                           Qt.TransformationMode.SmoothTransformation)
            self.cover.setPixmap(pm)
        img_layout.addWidget(self.cover)

        # แคปซูล “STEAM ACCOUNT”
        self.ribbon = QLabel("STEAM ACCOUNT", self.img_box)
        self.ribbon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.ribbon.setStyleSheet("""
            QLabel {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #A78BFA, stop:1 #7C3AED);
                color: #ffffff; font-weight: 900; font-size: 11px;
                padding: 4px 12px; border-radius: 14px; letter-spacing: .4px;
            }
        """)
        rib_glow = QGraphicsDropShadowEffect(self.ribbon)
        rib_glow.setBlurRadius(30)
        rib_glow.setOffset(0, 0)
        rib_glow.setColor(QColor(167, 139, 250, 200))
        self.ribbon.setGraphicsEffect(rib_glow)

        root.addWidget(self.img_box)

        # ชื่อ
        self.title_lbl = QLabel(title)
        self.title_lbl.setProperty("role", "title")
        self.title_lbl.setWordWrap(True)
        self.title_lbl.setFixedHeight(38)
        root.addWidget(self.title_lbl)

        # ราคา
        self.price_lbl = QLabel(f"{price} บาท")
        self.price_lbl.setProperty("role", "price")
        root.addWidget(self.price_lbl)

        # ปุ่มซื้อ
        self.buy_btn = QPushButton("ซื้อสินค้านี้")
        self.buy_btn.setProperty("role", "buy")
        self.buy_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        root.addWidget(self.buy_btn)

        # สต็อก
        stock_row = QHBoxLayout()
        stock_row.setContentsMargins(0, 0, 0, 0)
        stock_row.setSpacing(6)
        icon = QLabel("📦")
        icon.setStyleSheet("color: #9CA3AF;")
        stock_row.addWidget(icon, 0, Qt.AlignmentFlag.AlignLeft)
        self.stock_lbl = QLabel(stock_text)
        self.stock_lbl.setProperty("role", "stock")
        stock_row.addWidget(self.stock_lbl, 0, Qt.AlignmentFlag.AlignLeft)
        stock_row.addStretch(1)
        root.addLayout(stock_row)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        g = self.img_box.geometry()
        rb_w, rb_h = 168, 26
        x = g.x() + (g.width() - rb_w) // 2
        y = g.y() + 8
        self.ribbon.setGeometry(QRect(x, y, rb_w, rb_h))


# ========================= Steam Menu =========================
class SteamAccountMenu(QWidget):
    def __init__(self, stacked_widget=None, username: str = "Guest",
                 db: Optional[object] = None, background_path: str | None = "picapp/bg1.png"):
        super().__init__()
        self.stacked_widget = stacked_widget
        self.username = username
        self.db = db
        self._bg_path = background_path

        # BG cover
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

        # ===== TopBar (รวม Back อยู่ในนี้) =====
        self.topbar = TopBar(self, logo_path="picapp/logo1.png", on_back=self.back_to_category)
        self.topbar.set_user(self.username, self.db)   # ★ ดึง avatar จาก DB ที่นี่
        root.addWidget(self.topbar)

        # ===== Banner =====
        banner = QFrame()
        banner.setStyleSheet("""
            QFrame {
                background-color: rgba(12,14,22,0.75);
                border-radius: 14px;
                border: 1px solid rgba(167,139,250,0.18);
            }
        """)
        bl = QHBoxLayout(banner)
        bl.setContentsMargins(16, 12, 16, 12)
        bl.setSpacing(10)
        t = QLabel("หมวดหมู่: Steam Account (บัญชี Steam สำหรับเล่นเกม)")
        t.setFont(QFont("Kanit", 12, QFont.Weight.Medium))
        t.setStyleSheet("color: #E5E7EB;")
        bl.addWidget(t)
        bl.addStretch(1)
        root.addWidget(banner)

        # ===== Scroll + Grid =====
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setStyleSheet("""
            QScrollArea { background: transparent; border: none; }
            QScrollArea > QWidget { background: transparent; }
            QScrollArea > viewport { background: transparent; }
        """)
        self.container = QWidget()
        self.container.setStyleSheet("background: transparent;")
        self.grid = QGridLayout(self.container)
        self.grid.setContentsMargins(2, 2, 2, 2)
        self.grid.setHorizontalSpacing(12)
        self.grid.setVerticalSpacing(12)
        self.scroll.setWidget(self.container)
        root.addWidget(self.scroll, 1)

        # ===== Items =====
        self.items = [
            ("MARVEL'S SPIDER-MAN 2", 139, "covers/spidey.jpg",  "เหลือทั้งหมด 16 ชิ้น"),
            ("THE WITCHER 3 : COMPLETE EDITION", 49, "covers/witcher3.jpg", "เหลือทั้งหมด 4 ชิ้น"),
            ("THE LAST OF US PART I", 65, "covers/tlou1.jpg", "เหลือทั้งหมด 10 ชิ้น"),
            ("ATTACK ON TITAN 2 : FINAL BATTLE", 39, "covers/aot2.jpg", "เหลือทั้งหมด 2 ชิ้น"),
            ("METAL GEAR RISING: REVENGEANCE", 39, "covers/mgr.jpg", "เหลือทั้งหมด 9 ชิ้น"),
            ("HOGWARTS LEGACY: DELUXE", 59, "covers/hogwarts.jpg", "เหลือทั้งหมด 8 ชิ้น"),
            ("DEMON SLAYER YAIBA", 70, "covers/kimetsu.jpg", "เหลือทั้งหมด 3 ชิ้น"),
            ("ONE PIECE PIRATE WARRIORS 4", 69, "covers/oppw4.jpg", "เหลือทั้งหมด 6 ชิ้น"),
            ("MORTAL KOMBAT 10 & 11 ULTIMATE", 49, "covers/mk11.jpg", "เหลือทั้งหมด 15 ชิ้น"),
        ]
        self.cards = [GameCard(t, p, img, st) for (t, p, img, st) in self.items]
        self._relayout()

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
        if e.key() == Qt.Key.Key_Escape:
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
        card_w = 260
        cols = max(1, view_w // card_w)

        for i, card in enumerate(self.cards):
            r = i // cols
            c = i % cols
            self.grid.addWidget(card, r, c)
        self.grid.setRowStretch(self.grid.rowCount(), 1)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._apply_bg_cover()
        self._relayout()


# ===== ทดสอบเดี่ยว =====
if __name__ == "__main__":
    app = QApplication(sys.argv)
    # ส่ง username + db=None (ถ้าเทสต์เดี่ยว) → จะใช้ placeholder avatar
    w = SteamAccountMenu(username="FolkDev", db=None, background_path="picapp/bg1.png")
    w.resize(1400, 900)
    w.show()
    sys.exit(app.exec())
