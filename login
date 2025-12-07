# app_login_theme.py
import sys
import os
import sqlite3
import hashlib

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap, QPainter, QColor
from PyQt6.QtWidgets import (
    QApplication, QWidget, QLabel, QLineEdit, QPushButton,
    QVBoxLayout, QHBoxLayout, QMessageBox, QStackedWidget, QGraphicsDropShadowEffect
)

# ถ้ามีหน้า Category ของคุณอยู่แล้ว ให้ตรวจ path ให้ถูกต้อง
from Category import Category


# ---------------------- Database Helper ----------------------
class Database:
    def __init__(self, db_name="users.db"):
        self.conn = sqlite3.connect(db_name)
        self.c = self.conn.cursor()
        self._create_table_and_migrate()

    # === ตรวจสอบและสร้างตาราง ===
    def _create_table_and_migrate(self):
        # ✅ สร้างตาราง users ถ้ายังไม่มี (รวมคอลัมน์ avatar BLOB)
        self.c.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                phone TEXT,
                email TEXT,
                avatar BLOB
            )
        """)
        self.conn.commit()

        # ✅ กรณีตารางเก่าไม่มีคอลัมน์ avatar → เพิ่มอัตโนมัติ
        self.c.execute("PRAGMA table_info(users)")
        cols = [row[1] for row in self.c.fetchall()]
        if "avatar" not in cols:
            self.c.execute("ALTER TABLE users ADD COLUMN avatar BLOB")
            self.conn.commit()

    # === ฟังก์ชันเข้ารหัสรหัสผ่าน ===
    @staticmethod
    def _hash(password: str) -> str:
        return hashlib.sha256(password.encode()).hexdigest()

    # === เพิ่มผู้ใช้ใหม่ (รองรับ avatar) ===
    def add_user(self, username: str, password: str, phone: str, email: str, avatar_bytes: bytes | None) -> bool:
        try:
            self.c.execute(
                "INSERT INTO users (username, password, phone, email, avatar) VALUES (?, ?, ?, ?, ?)",
                (username, self._hash(password), phone, email, avatar_bytes)
            )
            self.conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False

    # === ตรวจสอบผู้ใช้และรหัสผ่าน ===
    def check_user(self, username: str, password: str) -> bool:
        self.c.execute(
            "SELECT 1 FROM users WHERE username=? AND password=?",
            (username, self._hash(password))
        )
        return self.c.fetchone() is not None

    # === ดึงข้อมูลผู้ใช้ (รวม avatar) ===
    def get_user(self, username: str):
        self.c.execute(
            "SELECT id, username, phone, email, avatar FROM users WHERE username=?",
            (username,)
        )
        row = self.c.fetchone()
        if not row:
            return None
        return {
            "id": row[0],
            "username": row[1],
            "phone": row[2],
            "email": row[3],
            "avatar": row[4]
        }

    # === อัปเดตรูปโปรไฟล์ ===
    def update_avatar(self, username: str, avatar_bytes: bytes | None) -> bool:
        try:
            self.c.execute("UPDATE users SET avatar=? WHERE username=?", (avatar_bytes, username))
            self.conn.commit()
            return self.c.rowcount > 0
        except Exception:
            return False

    # === ปิดฐานข้อมูล ===
    def close(self):
        try:
            self.conn.close()
        except Exception:
            pass


# ---------------------- Base Form (BG cover + Card + Theme) ----------------------
class BaseForm(QWidget):
    def __init__(self, title_text: str, input_width: int = 550,
                 background_path: str = "picapp/bg2.png"):
        super().__init__()
        self.input_width = input_width

        # โหลดภาพพื้นหลังครั้งเดียว
        abs_bg = os.path.abspath(background_path)
        self._bg_pix = QPixmap(abs_bg) if os.path.exists(abs_bg) else QPixmap()

        # ---------- Layout หลัก ----------
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ---------- Overlay โปร่งใสเต็มจอ ----------
        self.overlay = QWidget(self)
        self.overlay.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.overlay.setStyleSheet("background: rgba(5, 6, 12, 120);")  # ปรับความทึบได้
        root.addWidget(self.overlay)

        # ---------- Card ตรงกลาง ----------
        self.card = QWidget(self.overlay)
        self.card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.card.setStyleSheet("""
            QWidget {
                background: rgba(8, 12, 20, 0.80);
                border: 1px solid rgba(196,181,253,0.22);
                border-radius: 18px;
            }
        """)

        ov = QHBoxLayout(self.overlay)
        ov.setContentsMargins(32, 32, 32, 32)
        ov.addStretch(1)
        ov.addWidget(self.card, 0, Qt.AlignmentFlag.AlignCenter)
        ov.addStretch(1)

        # เงานุ่มให้การ์ด
        card_shadow = QGraphicsDropShadowEffect(self)
        card_shadow.setBlurRadius(40)
        card_shadow.setOffset(0, 12)
        card_shadow.setColor(QColor(0, 0, 0, 140))
        self.card.setGraphicsEffect(card_shadow)

        # ---------- ฟอร์มบนการ์ด ----------
        self.form_layout = QVBoxLayout(self.card)
        self.form_layout.setContentsMargins(48, 40, 48, 36)
        self.form_layout.setSpacing(16)
        self.form_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        # หัวเรื่อง
        title = QLabel(title_text)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("""
            QLabel {
                color: #D6CCFF;
                font-size: 32px;
                font-weight: 800;
                letter-spacing: 0.5px;
            }
        """)
        self.form_layout.addWidget(title)

        ttl_glow = QGraphicsDropShadowEffect(self)
        ttl_glow.setBlurRadius(28)
        ttl_glow.setOffset(0, 0)
        ttl_glow.setColor(QColor(139, 92, 246, 180))  # #8b5cf6
        title.setGraphicsEffect(ttl_glow)

        self.setMinimumSize(1000, 640)

    # BG 16:9 แบบ cover (ไม่มีแถบดำ)
    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.fillRect(self.rect(), Qt.GlobalColor.black)  # สีรองพื้น

        if self._bg_pix.isNull():
            return

        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        w, h = self.width(), self.height()
        img_w, img_h = self._bg_pix.width(), self._bg_pix.height()
        if img_w == 0 or img_h == 0:
            return
        scale = max(w / img_w, h / img_h)  # cover
        draw_w, draw_h = int(img_w * scale), int(img_h * scale)
        x = (w - draw_w) // 2
        y = (h - draw_h) // 2
        painter.drawPixmap(x, y, draw_w, draw_h, self._bg_pix)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.overlay.setGeometry(0, 0, self.width(), self.height())

    # ช่องกรอกสไตล์ดาร์ก
    def create_line_edit(self, placeholder: str, is_password: bool = False) -> QLineEdit:
        le = QLineEdit()
        le.setPlaceholderText(placeholder)
        le.setMaximumWidth(self.input_width)
        if is_password:
            le.setEchoMode(QLineEdit.EchoMode.Password)
        le.setStyleSheet("""
            QLineEdit {
                background: rgba(17, 24, 39, 0.82);
                border: 1.8px solid rgba(229, 231, 235, 0.16);
                border-radius: 12px;
                padding: 12px 14px;
                font-size: 16px;
                color: #E5E7EB;
            }
            QLineEdit::placeholder {
                color: rgba(229, 231, 235, 0.55);
            }
            QLineEdit:focus {
                border: 2px solid #8b5cf6;
                background: rgba(17, 24, 39, 0.94);
            }
        """)
        return le

    # ปุ่มธีมม่วง (primary/outline)
    def create_button(self, text: str, kind: str = "primary") -> QPushButton:
        btn = QPushButton(text)
        btn.setFixedWidth(self.input_width)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        if kind == "primary":
            btn.setStyleSheet("""
                QPushButton {
                    background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                        stop:0 #8b5cf6, stop:1 #a78bfa);
                    color: white;
                    border: none;
                    border-radius: 12px;
                    padding: 14px;
                    font-size: 17px;
                    font-weight: 800;
                    letter-spacing: 0.3px;
                }
                QPushButton:hover {
                    background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                        stop:0 #7c3aed, stop:1 #8b5cf6);
                }
                QPushButton:pressed { background: #6d28d9; }
                QPushButton:disabled { background: #4c1d95; color: #c7bdfc; }
            """)
        else:  # outline
            btn.setStyleSheet("""
                QPushButton {
                    background: transparent;
                    color: #c4b5fd;
                    border: 2px solid #c4b5fd;
                    border-radius: 12px;
                    padding: 12px;
                    font-size: 17px;
                    font-weight: 700;
                }
                QPushButton:hover { background: rgba(139,92,246,0.10); }
                QPushButton:pressed { background: rgba(139,92,246,0.18); }
            """)
        return btn
# ---------------------- Login ----------------------
from PyQt6.QtWidgets import QGraphicsDropShadowEffect, QHBoxLayout, QLabel
from PyQt6.QtGui import QPixmap, QColor
from PyQt6.QtCore import Qt

class LoginWindow(BaseForm):
    def __init__(self, stacked_widget: QStackedWidget, db: Database):
        super().__init__("Login", input_width=520, background_path="picapp/bg1.png")
        self.stacked_widget = stacked_widget
        self.db = db

        # ===== 🔷 โลโก้ + ชื่อร้าน (อยู่ "ในกรอบ" ฟอร์ม) =====
        brand_bar = QHBoxLayout()
        brand_bar.setSpacing(14)

        # โลโก้ (ขยายใหญ่ขึ้น)
        logo_lbl = QLabel()
        logo_size = 100  # ✅ ปรับขนาดใหญ่ขึ้น
        logo_lbl.setFixedSize(logo_size, logo_size)
        logo_lbl.setScaledContents(True)
        logo_lbl.setStyleSheet("border-radius: 20px; background: transparent;")
        logo_path = "picapp/logo.png"

        pix = QPixmap(logo_path)
        if not pix.isNull():
            pix = pix.scaled(
                logo_size, logo_size,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )
            logo_lbl.setPixmap(pix)
        else:
            logo_lbl.setStyleSheet("""
                border-radius: 20px;
                background: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 #9b5cff, stop:1 #6f4cff);
            """)

        # ชื่อร้าน
        store_label = QLabel("FOLKGAMESTORE")
        store_label.setAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
        store_label.setStyleSheet("""
            QLabel {
                background: transparent;
                border: none;
                color: #C9B6FF;
                font-size: 38px;  /* ปรับให้สมดุลกับโลโก้ใหญ่ */
                font-weight: 900;
                letter-spacing: 3px;
            }
        """)
        glow = QGraphicsDropShadowEffect(self)
        glow.setBlurRadius(40)
        glow.setOffset(0, 0)
        glow.setColor(QColor(175, 140, 255, 230))
        store_label.setGraphicsEffect(glow)

        brand_bar.addStretch(1)
        brand_bar.addWidget(logo_lbl, 0, Qt.AlignmentFlag.AlignVCenter)
        brand_bar.addWidget(store_label, 0, Qt.AlignmentFlag.AlignVCenter)
        brand_bar.addStretch(1)

        # ★ วางโลโก้ + ชื่อร้านไว้ "บนสุด" ภายในการ์ด login
        self.form_layout.insertLayout(0, brand_bar)

        # ===== ช่องกรอก =====
        self.username_input = self.create_line_edit("Username")
        self.password_input = self.create_line_edit("Password", is_password=True)
        self.form_layout.addWidget(self.username_input, alignment=Qt.AlignmentFlag.AlignCenter)
        self.form_layout.addWidget(self.password_input, alignment=Qt.AlignmentFlag.AlignCenter)

        # ===== ปุ่ม =====
        self.login_btn = self.create_button("Login", "primary")
        self.register_btn = self.create_button("Register", "outline")
        self.form_layout.addWidget(self.login_btn, alignment=Qt.AlignmentFlag.AlignCenter)
        self.form_layout.addWidget(self.register_btn, alignment=Qt.AlignmentFlag.AlignCenter)

        self.login_btn.clicked.connect(self.check_login)
        self.register_btn.clicked.connect(self.goto_register)

    # ===== ตรวจสอบการเข้าสู่ระบบ =====
    def check_login(self):
        username = self.username_input.text().strip()
        password = self.password_input.text().strip()

        if not username or not password:
            QMessageBox.warning(self, "Warning", "Please enter username and password.")
            return

        if self.db.check_user(username, password):
            self.goto_category(username)
            self.username_input.clear()
            self.password_input.clear()
        else:
            QMessageBox.warning(self, "Error", "Invalid username or password!")

    # ===== ไปหน้า Category =====
    def goto_category(self, username: str | None = None):
        if username is None:
            username = self.username_input.text().strip()

        for i in range(self.stacked_widget.count()):
            w = self.stacked_widget.widget(i)
            if isinstance(w, Category):
                if hasattr(w, "set_user"):
                    w.set_user(username)
                self.stacked_widget.setCurrentIndex(i)
                return

        cat = Category(self.stacked_widget, username, self.db)
        self.stacked_widget.addWidget(cat)
        self.stacked_widget.setCurrentWidget(cat)

    # ===== ไปหน้า Register =====
    def goto_register(self):
        self.stacked_widget.setCurrentIndex(1)


# ---------------------- Register (match Login style) ----------------------
from PyQt6.QtWidgets import QFileDialog, QMessageBox
from PyQt6.QtGui import QImageReader, QImage, QPainter, QPainterPath, QPixmap
from PyQt6.QtCore import Qt, QSize, QRect, QBuffer, QIODevice
from PyQt6.QtCore import QRectF, QBuffer, QIODevice


class RegisterWindow(BaseForm):
    def __init__(self, stacked_widget: QStackedWidget, db: Database):
        # ใช้พื้นหลัง/ขนาดเดียวกับ Login
        super().__init__("Register", input_width=520, background_path="picapp/bg1.png")
        self.stacked_widget = stacked_widget
        self.db = db
        self.avatar_bytes: bytes | None = None

        # ===== พรีวิวโปรไฟล์ (วงกลม) + ปุ่มอัปโหลด =====
        self.avatar_preview = QLabel()
        self.avatar_preview.setFixedSize(150, 150)
        self.avatar_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.avatar_preview.setStyleSheet("""
            QLabel {
                background: rgba(255,255,255,0.07);
                border: 2px dashed rgba(255,255,255,0.25);
                border-radius: 75px;
                color: #c4b5fd;
                font-weight: 700;
            }
        """)
        self.avatar_preview.setText("Profile\nPhoto")

        self.upload_btn = self.create_button("Upload Profile Photo", kind="outline")
        self.upload_btn.clicked.connect(self.choose_avatar)

        self.form_layout.addWidget(self.avatar_preview, alignment=Qt.AlignmentFlag.AlignCenter)
        self.form_layout.addWidget(self.upload_btn, alignment=Qt.AlignmentFlag.AlignCenter)

        # ===== ช่องกรอกข้อมูล (ใช้สไตล์เดียวกับ Login) =====
        self.username_input = self.create_line_edit("Username")
        self.password_input = self.create_line_edit("Password", is_password=True)
        self.confirm_input  = self.create_line_edit("Confirm Password", is_password=True)
        self.phone_input    = self.create_line_edit("Phone")
        self.email_input    = self.create_line_edit("Email")

        for w in [self.username_input, self.password_input, self.confirm_input, self.phone_input, self.email_input]:
            self.form_layout.addWidget(w, alignment=Qt.AlignmentFlag.AlignCenter)

        # ===== ปุ่ม (ใช้ตัวเดียวกับ Login) =====
        self.register_btn = self.create_button("Register", "primary")
        self.back_btn     = self.create_button("Back to Login", "outline")
        self.form_layout.addWidget(self.register_btn, alignment=Qt.AlignmentFlag.AlignCenter)
        self.form_layout.addWidget(self.back_btn, alignment=Qt.AlignmentFlag.AlignCenter)

        self.register_btn.clicked.connect(self.do_register)
        self.back_btn.clicked.connect(self.goto_login)

    # === เลือกไฟล์รูป + แสดงพรีวิววงกลม + เก็บเป็น bytes ===
    def choose_avatar(self):
        try:
            options = QFileDialog.Option.DontUseNativeDialog
            file_path, _ = QFileDialog.getOpenFileName(
                self, "Select Profile Photo", "",
                "Images (*.png *.jpg *.jpeg *.bmp *.gif *.webp *.tif *.tiff *.heic *.heif);;All Files (*)",
                options=options
            )
            if not file_path:
                return

            reader = QImageReader(file_path)
            reader.setAutoTransform(True)
            img = reader.read()
            if img.isNull():
                QMessageBox.warning(self, "Error", f"Cannot read image:\n{reader.errorString()}")
                return

            # ย่อเพื่อไม่ให้ BLOB ใหญ่เกิน
            max_side = 512
            if img.width() > max_side or img.height() > max_side:
                img = img.scaled(max_side, max_side,
                                 Qt.AspectRatioMode.KeepAspectRatio,
                                 Qt.TransformationMode.SmoothTransformation)

            # แปลงเป็น PNG bytes
            buffer = QBuffer()
            buffer.open(QIODevice.OpenModeFlag.WriteOnly)
            ok = img.save(buffer, b"PNG")
            buffer.close()
            if not ok:
                QMessageBox.warning(self, "Error", "Failed to encode image as PNG.")
                return
            self.avatar_bytes = bytes(buffer.data())

            # พรีวิววงกลม
            circ = self._to_circle(QPixmap.fromImage(img), self.avatar_preview.size())
            self.avatar_preview.setPixmap(circ)

        except Exception as e:
            QMessageBox.critical(self, "Error", f"Unexpected error while loading image:\n{e}")
            self.avatar_bytes = None

    # === ทำรูปให้เป็นวงกลม ===
    # + from PyQt6.QtCore import QRectF   # เพิ่ม import นี้ด้วย
    def _make_circle_pixmap(self, pix: QPixmap, size: int) -> QPixmap:
        from PyQt6.QtCore import QRectF
        src = pix.scaled(size, size,
                         Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                         Qt.TransformationMode.SmoothTransformation)
        img = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(0)
        p = QPainter(img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        path = QPainterPath()
        path.addEllipse(QRectF(0.0, 0.0, float(size), float(size)))  # ✅ ใช้ QRectF
        p.setClipPath(path)
        p.drawPixmap(0, 0, src)
        p.end()
        return QPixmap.fromImage(img)

    def _to_circle(self, pix: QPixmap, target_size: QSize) -> QPixmap:
     size = min(target_size.width(), target_size.height())
     src = pix.scaled(
        size, size,
        Qt.AspectRatioMode.KeepAspectRatioByExpanding,
        Qt.TransformationMode.SmoothTransformation
     )
     out_img = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
     out_img.fill(0)
     p = QPainter(out_img)
     p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

     path = QPainterPath()
     # ★ ใช้ QRectF หรือส่ง float
     path.addEllipse(QRectF(0.0, 0.0, float(size), float(size)))
     # หรือ: path.addEllipse(0.0, 0.0, float(size), float(size))

     p.setClipPath(path)
     p.drawPixmap(0, 0, src)
     p.end()
     return QPixmap.fromImage(out_img)

    # === บันทึกผู้ใช้ ===
    def do_register(self):
        username = self.username_input.text().strip()
        password = self.password_input.text().strip()
        confirm  = self.confirm_input.text().strip()
        phone    = self.phone_input.text().strip()
        email    = self.email_input.text().strip()

        if not (username and password and confirm and phone and email):
            QMessageBox.warning(self, "Error", "Please fill in all fields!")
            return
        if password != confirm:
            QMessageBox.warning(self, "Error", "Passwords do not match!")
            return

        try:
            success = self.db.add_user(username, password, phone, email, self.avatar_bytes)
        except TypeError:
            QMessageBox.critical(self, "Error",
                "Database.add_user() ยังไม่รองรับ avatar.\n"
                "กรุณาอัปเดตคลาส Database ให้มีคอลัมน์ avatar BLOB และรับพารามิเตอร์ avatar_bytes."
            )
            return

        if success:
            QMessageBox.information(self, "Success", f"User {username} registered successfully!")
            self.goto_login()
        else:
            QMessageBox.warning(self, "Error", "Username already exists!")

    def goto_login(self):
        self.stacked_widget.setCurrentIndex(0)

# ---------------------- Main ----------------------
if __name__ == "__main__":
    app = QApplication(sys.argv)

    # ฟอนต์/สีรวมของแอป (ไม่ตั้ง background-image เพื่อไม่ชน paintEvent)
    app.setStyleSheet("""
        * { font-family: 'Kanit', 'Segoe UI', 'Poppins', sans-serif; }
        QLabel { color: #E5E7EB; }
    """)

    db = Database()
    stack = QStackedWidget()
    stack.setContentsMargins(0, 0, 0, 0)

    login_page = LoginWindow(stack, db)
    register_page = RegisterWindow(stack, db)

    stack.addWidget(login_page)
    stack.addWidget(register_page)

    stack.setCurrentIndex(0)
    stack.showMaximized()
    sys.exit(app.exec())