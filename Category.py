from PyQt6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QLabel, QGridLayout, QGraphicsDropShadowEffect
)
from PyQt6.QtGui import (
    QIcon, QFont, QPixmap, QColor, QPainter, QPainterPath, QImage
)
from PyQt6.QtCore import (
    Qt, QSize, QPropertyAnimation, QEasingCurve, QRect, QRectF
)
import sys

# ★ หน้าเมนู
from steammenu import SteamAccountMenu
from varomenu import VarorantAccountMenu
from eamenu import EAAccountMenu
from rovmenu import ROVAccountMenu
from db_helper import StoreDB

# ★ เชื่อมหน้าประวัติการซื้อ — ไฟล์ชื่อ history.py
# รองรับทั้งคลาส PurchaseHistory และ PurchaseHistoryPage
PurchaseHistory = None
try:
    from history import PurchaseHistory as _PH
    PurchaseHistory = _PH
except Exception:
    try:
        from history import PurchaseHistoryPage as _PHP
        PurchaseHistory = _PHP
    except Exception:
        PurchaseHistory = None  # ถ้าไม่มีไฟล์นี้ ปุ่มจะกดแล้วไม่ไป (ไม่พัง)

# ========================= TopBar =========================
class TopBar(QWidget):
    """
    โลโก้ + FOLKGAMESTORE (ซ้าย)
    | Avatar + Username + ปุ่ม 'ประวัติการซื้อ' + Logout (ขวา)
    """
    def __init__(self, parent=None, logo_path="picapp/logo1.png", on_logout=None, on_history=None):
        super().__init__(parent)
        self.on_logout = on_logout
        self.on_history = on_history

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
        root.setContentsMargins(24, 10, 24, 10)
        root.setSpacing(16)

        # Brand (left)
        brand_box = QHBoxLayout(); brand_box.setSpacing(12)

        self.logo = QLabel()
        self.logo.setFixedSize(28, 28)
        self.logo.setScaledContents(True)
        pm = QPixmap(logo_path)
        if not pm.isNull():
            self.logo.setPixmap(pm.scaled(28, 28, Qt.AspectRatioMode.KeepAspectRatio,
                                          Qt.TransformationMode.SmoothTransformation))
        else:
            self.logo.setStyleSheet("background:#8B5CF6; border-radius:6px;")
        brand_box.addWidget(self.logo, 0, Qt.AlignmentFlag.AlignVCenter)

        self.brand = QLabel("FOLKGAMESTORE")
        self.brand.setFont(QFont("Kanit", 18, QFont.Weight.ExtraBold))
        self.brand.setStyleSheet("color:#C9B6FF; letter-spacing:1px; padding:4px 8px;")
        glow = QGraphicsDropShadowEffect(self)
        glow.setBlurRadius(24); glow.setOffset(0, 0)
        glow.setColor(QColor(175, 140, 255, 180))
        self.brand.setGraphicsEffect(glow)
        brand_box.addWidget(self.brand, 0, Qt.AlignmentFlag.AlignVCenter)

        root.addLayout(brand_box, 0)
        root.addStretch(1)

        # Right
        right = QHBoxLayout(); right.setSpacing(12)

        self.avatar_label = QLabel()
        self.avatar_label.setFixedSize(48, 48)
        self.avatar_label.setStyleSheet("border:none; background:transparent;")
        right.addWidget(self.avatar_label, 0, Qt.AlignmentFlag.AlignVCenter)

        self.user_chip = QLabel()
        self.user_chip.setMinimumWidth(120)
        self.user_chip.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.user_chip.setStyleSheet("""
            QLabel {
                color:#E5E7EB; background-color: rgba(30,30,50,0.7);
                padding:8px 14px; border-radius:12px; font-weight:700; letter-spacing:.3px;
            }
        """)
        right.addWidget(self.user_chip, 0, Qt.AlignmentFlag.AlignVCenter)

        # ★ ปุ่มประวัติการซื้อ
        self.history_btn = QPushButton("ประวัติการซื้อ")
        self.history_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.history_btn.setFixedHeight(40)
        self.history_btn.setStyleSheet("""
            QPushButton {
                background: rgba(99,102,241,0.20);
                color: #E0E7FF;
                border-radius: 12px;
                padding: 8px 18px;
                font-weight: 800;
                border: 1px solid rgba(255,255,255,0.25);
            }
            QPushButton:hover { background: rgba(99,102,241,0.34); }
            QPushButton:pressed { background: rgba(79,70,229,0.45); }
        """)
        if self.on_history:
            self.history_btn.clicked.connect(self.on_history)
        right.addWidget(self.history_btn, 0, Qt.AlignmentFlag.AlignVCenter)

        self.logout_btn = QPushButton("Logout")
        self.logout_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.logout_btn.setFixedHeight(40)
        self.logout_btn.setStyleSheet("""
            QPushButton {
                background: rgba(139, 92, 246, 0.22);
                color: #F5F3FF;
                border-radius: 12px;
                padding: 8px 18px;
                font-weight: 800;
                border: 1px solid rgba(255,255,255,0.25);
            }
            QPushButton:hover { background: rgba(167, 139, 250, 0.35); }
            QPushButton:pressed { background: rgba(109,40,217,0.45); }
        """)
        if self.on_logout:
            self.logout_btn.clicked.connect(self.on_logout)
        right.addWidget(self.logout_btn, 0, Qt.AlignmentFlag.AlignVCenter)

        root.addLayout(right, 0)

    # ---------- Helpers ----------
    def _circle_pix(self, pix: QPixmap, size: int) -> QPixmap:
        src = pix.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                         Qt.TransformationMode.SmoothTransformation)
        img = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(0)
        p = QPainter(img); p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        path = QPainterPath(); path.addEllipse(QRectF(0.0, 0.0, float(size), float(size)))
        p.setClipPath(path); p.drawPixmap(0, 0, src); p.end()
        return QPixmap.fromImage(img)

    def _placeholder(self, initials: str, size: int = 48) -> QPixmap:
        img = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(0)
        p = QPainter(img); p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setBrush(QColor(99,102,241)); p.setPen(Qt.PenStyle.NoPen); p.drawEllipse(0, 0, size, size)
        p.setPen(QColor(255,255,255)); p.setFont(QFont("Kanit", 13, QFont.Weight.Black))
        p.drawText(0, 0, size, size, Qt.AlignmentFlag.AlignCenter, initials.upper())
        p.end()
        return QPixmap.fromImage(img)

    def set_user(self, username: str, avatar_bytes: bytes | None):
        self.user_chip.setText(username if username else "Guest")
        pix = None
        if avatar_bytes:
            pm = QPixmap()
            if pm.loadFromData(avatar_bytes):
                pix = self._circle_pix(pm, 48)
        if pix is None:
            initials = (username[:2] if username else "GU")
            pix = self._placeholder(initials, 48)
        self.avatar_label.setPixmap(pix)

    def set_history_visible(self, visible: bool):
        self.history_btn.setVisible(bool(visible))


# ========================= GlowButton =========================
class GlowButton(QPushButton):
    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self._normal_geom = None
        self._anim = QPropertyAnimation(self, b"geometry", self)
        self._anim.setDuration(120)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._shadow = QGraphicsDropShadowEffect(self)
        self._shadow.setBlurRadius(0)
        self._shadow.setOffset(0, 0)
        self._shadow.setColor(QColor(167, 139, 250, 180))
        self.setGraphicsEffect(self._shadow)

    def enterEvent(self, event):
        self._shadow.setBlurRadius(36)
        self._shadow.setColor(QColor(167, 139, 250, 220))
        if self._normal_geom is None:
            self._normal_geom = self.geometry()
        g = self._normal_geom
        grown = QRect(g.x() - 2, g.y() - 2, g.width() + 4, g.height() + 4)
        self._anim.stop()
        self._anim.setStartValue(self.geometry())
        self._anim.setEndValue(grown)
        self._anim.start()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._shadow.setBlurRadius(0)
        self._shadow.setColor(QColor(167, 139, 250, 0))
        if self._normal_geom is not None:
            self._anim.stop()
            self._anim.setStartValue(self.geometry())
            self._anim.setEndValue(self._normal_geom)
            self._anim.start()
        super().leaveEvent(event)


# ========================= Category =========================
class Category(QWidget):
    def __init__(self, stacked_widget=None, username: str = "Guest", db: StoreDB | None = None):
        super().__init__()
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet("background: transparent;")
        self.setWindowTitle("FOLKGAMESTORE - Product Categories")

        self.stacked_widget = stacked_widget
        self.username = username
        self.db = db

        # ===== BG =====
        self.bg_label = QLabel(self)
        self.bg_pixmap = QPixmap("picapp/bg1.png")
        self._apply_bg_cover()
        self.bg_label.setGeometry(self.rect())
        self.bg_label.lower()

        # ===== Layout หลัก =====
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # ===== TopBar =====
        def _logout():
            if self.stacked_widget:
                self.stacked_widget.setCurrentIndex(0)
            else:
                self.close()

        self.topbar = TopBar(
            self,
            logo_path="picapp/logo1.png",
            on_logout=_logout,
            on_history=self.open_history
        )
        main_layout.addWidget(self.topbar)

        # ===== Content =====
        content_layout = QVBoxLayout()
        content_layout.setContentsMargins(40, 40, 40, 40)
        content_layout.setSpacing(30)

        title = QLabel("Product Categories")
        title.setFont(QFont("Orbitron", 32, QFont.Weight.Bold))
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("""
            color: #CBBEFF;
            background: transparent;
            font-weight: 800;
            text-shadow: 0 0 12px rgba(180,130,255,0.8),
                         0 0 24px rgba(120,90,255,0.5);
        """)
        content_layout.addWidget(title)

        logo = QLabel()
        pixmap = QPixmap("picapp/logo1.png")
        if not pixmap.isNull():
            pixmap = pixmap.scaled(320, 320, Qt.AspectRatioMode.KeepAspectRatio,
                                   Qt.TransformationMode.SmoothTransformation)
            logo.setPixmap(pixmap)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        content_layout.addWidget(logo)

        grid = QGridLayout()
        grid.setHorizontalSpacing(100)
        grid.setVerticalSpacing(40)

        categories = [
            ("Steam Account", "picapp/iconsteam.png", "icons/steam_bg.png"),
            ("ROV Account", "picapp/iconrov.png", "icons/rov_bg.png"),
            ("EA Account", "picapp/iconea.png", "icons/ea_bg.png"),
            ("Valorant Account", "picapp/iconvarorant.png", "icons/valorant_bg.png"),
        ]

        for i, (text, icon, bg_icon) in enumerate(categories):
            btn = GlowButton(text)
            btn.setIcon(QIcon(icon))
            btn.setIconSize(QSize(50, 50))
            btn.setFont(QFont("Orbitron", 14))
            btn.setFixedSize(400, 80)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: rgba(20, 20, 30, 0.72);
                    border-radius: 12px;
                    padding: 10px;
                    padding-left: 20px;
                    color: white;
                    text-align: left;
                    border: 2px solid rgba(255,255,255,0.2);
                    background-image: url({bg_icon});
                    background-repeat: no-repeat;
                    background-position: right center;
                }}
                QPushButton::icon {{ margin-right: 15px; }}
                QPushButton:hover {{
                    background-color: rgba(120, 0, 200, 0.80);
                    border: 2px solid rgba(255,255,255,0.5);
                }}
            """)
            grid.addWidget(btn, i // 2, i % 2)

            if text == "Steam Account":
                btn.clicked.connect(self.open_steam_menu)
            elif text == "Valorant Account":
                btn.clicked.connect(self.open_valorant_menu)
            elif text == "EA Account":
                btn.clicked.connect(self.open_ea_menu)
            elif text == "ROV Account":
                btn.clicked.connect(self.open_rov_menu)

        grid_box = QHBoxLayout()
        grid_box.addStretch(1)
        grid_box.addLayout(grid)
        grid_box.addStretch(1)
        content_layout.addStretch(1)
        content_layout.addLayout(grid_box)
        content_layout.addStretch(1)

        main_layout.addLayout(content_layout)

        # ตั้งค่าผู้ใช้ + avatar + แสดง/ซ่อนปุ่มประวัติ
        self.set_user(self.username)

    # ===== เปิดเมนูย่อย =====
    def open_steam_menu(self):
        if self.stacked_widget is None:
            return
        for i in range(self.stacked_widget.count()):
            w = self.stacked_widget.widget(i)
            if isinstance(w, SteamAccountMenu):
                if hasattr(w, "topbar"):
                    w.topbar.set_user(self.username, self.db)
                self.stacked_widget.setCurrentIndex(i)
                return
        page = SteamAccountMenu(self.stacked_widget, self.username, self.db, "picapp/bg1.png")
        self.stacked_widget.addWidget(page)
        self.stacked_widget.setCurrentWidget(page)

    def open_valorant_menu(self):
        if self.stacked_widget is None:
            return
        for i in range(self.stacked_widget.count()):
            w = self.stacked_widget.widget(i)
            if isinstance(w, VarorantAccountMenu):
                if hasattr(w, "topbar"):
                    w.topbar.set_user(self.username, self.db)
                self.stacked_widget.setCurrentIndex(i)
                return
        page = VarorantAccountMenu(self.stacked_widget, self.username, self.db, "picapp/bg1.png")
        self.stacked_widget.addWidget(page)
        self.stacked_widget.setCurrentWidget(page)

    def open_ea_menu(self):
        if self.stacked_widget is None:
            return
        for i in range(self.stacked_widget.count()):
            w = self.stacked_widget.widget(i)
            if isinstance(w, EAAccountMenu):
                if hasattr(w, "topbar"):
                    w.topbar.set_user(self.username, self.db)
                self.stacked_widget.setCurrentIndex(i)
                return
        page = EAAccountMenu(self.stacked_widget, self.username, self.db, "picapp/bg1.png")
        self.stacked_widget.addWidget(page)
        self.stacked_widget.setCurrentWidget(page)

    def open_rov_menu(self):
        if self.stacked_widget is None:
            return
        for i in range(self.stacked_widget.count()):
            w = self.stacked_widget.widget(i)
            if isinstance(w, ROVAccountMenu) or w.__class__.__name__ == "ROVAccountMenu":
                if hasattr(w, "topbar"):
                    w.topbar.set_user(self.username, self.db)
                self.stacked_widget.setCurrentIndex(i)
                return
        page = ROVAccountMenu(self.stacked_widget, self.username, self.db, "picapp/bg1.png")
        self.stacked_widget.addWidget(page)
        self.stacked_widget.setCurrentWidget(page)

    # ===== History =====
    def open_history(self):
        if self.stacked_widget is None or PurchaseHistory is None:
            return
        # ถ้ามีอยู่แล้ว → ไปหน้าเดิม
        for i in range(self.stacked_widget.count()):
            w = self.stacked_widget.widget(i)
            if isinstance(w, PurchaseHistory) or w.__class__.__name__ in ("PurchaseHistory", "PurchaseHistoryPage"):
                if hasattr(w, "set_user"):
                    w.set_user(self.username)
                self.stacked_widget.setCurrentIndex(i)
                return
        # ยังไม่มี → สร้างใหม่
        page = PurchaseHistory(self.stacked_widget, self.username, self.db, "picapp/bg1.png")
        self.stacked_widget.addWidget(page)
        self.stacked_widget.setCurrentWidget(page)

    # ===== Utilities =====
    def _apply_bg_cover(self):
        if self.bg_pixmap.isNull():
            return
        scaled = self.bg_pixmap.scaled(
            self.size(),
            Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            Qt.TransformationMode.SmoothTransformation
        )
        self.bg_label.setPixmap(scaled)

    def resizeEvent(self, event):
        self._apply_bg_cover()
        self.bg_label.setGeometry(self.rect())
        super().resizeEvent(event)

    def showEvent(self, event):
        """กลับมาหน้านี้เมื่อไหร่ ให้เช็คสิทธิ์แสดงปุ่มประวัติใหม่ทุกครั้ง"""
        super().showEvent(event)
        self._refresh_history_visibility()

    def set_user(self, username: str):
        """อัปเดตชื่อ + avatar และรีเฟรชปุ่มประวัติ"""
        self.username = username or "Guest"
        avatar_bytes = None
        if self.db is not None and self.username:
            try:
                info = self.db.get_user(self.username)
                if info and info.get("avatar"):
                    avatar_bytes = info["avatar"]
            except Exception:
                avatar_bytes = None
        self.topbar.set_user(self.username, avatar_bytes)
        self._refresh_history_visibility()

    def _refresh_history_visibility(self):
        """
        แสดงปุ่ม 'ประวัติการซื้อ' ตลอดเวลา
        (ไม่เช็คว่ามีออเดอร์ใน DB หรือไม่)
        """
        self.topbar.set_history_visible(True)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    # ทดสอบ UI แบบไม่มี DB — ปุ่มประวัติจะ 'แสดง' เสมอ
    window = Category(username="FolkDev", db=None)
    window.showMaximized()
    sys.exit(app.exec())
