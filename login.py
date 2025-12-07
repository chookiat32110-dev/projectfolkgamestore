# app_login_theme.py
import sys
import os
import re
import sqlite3
import hashlib

from PyQt6.QtCore import Qt, QSize, QRectF, QBuffer, QIODevice, QRegularExpression
from PyQt6.QtGui import (
    QPixmap, QPainter, QColor, QImageReader, QImage, QPainterPath,
    QRegularExpressionValidator
)
from PyQt6.QtWidgets import (
    QApplication, QWidget, QLabel, QLineEdit, QPushButton,
    QVBoxLayout, QHBoxLayout, QMessageBox, QStackedWidget,
    QGraphicsDropShadowEffect, QFileDialog
)

# ---- หน้าหลัก/หมวดสินค้า + แอดมินแพเนล + DB สโตร์ ----
from Category import Category
from admin import AdminPanel
from db_helper import StoreDB


# ====================== Validators ======================
# กฎ: อังกฤษ/ตัวเลขเท่านั้น + ยาว >= 8 + ต้องมี 'ตัวพิมพ์ใหญ่' อย่างน้อย 1 ตัว + ต้องมี 'ตัวเลข' อย่างน้อย 1 ตัว + ห้ามมีอักษรไทย
_CRED_PATTERN = re.compile(r"^(?=.*[A-Z])(?=.*\d)[A-Za-z\d]{8,}$")

def contains_thai(text: str) -> bool:
    # Unicode ช่วงอักษรไทย \u0E00–\u0E7F
    return any('\u0E00' <= ch <= '\u0E7F' for ch in (text or ""))

def is_valid_credential(text: str) -> bool:
    if contains_thai(text):
        return False
    return bool(_CRED_PATTERN.match(text or ""))

def explain_credential_rules(field_name: str) -> str:
    return (
        f"{field_name} ต้องเป็นภาษาอังกฤษ/ตัวเลขเท่านั้น (A–Z, a–z, 0–9)\n"
        f"- ยาวอย่างน้อย 8 ตัวอักษร\n"
        f"- ต้องมีตัวพิมพ์ใหญ่อย่างน้อย 1 ตัว (A–Z)\n"
        f"- ต้องมีตัวเลขอย่างน้อย 1 ตัว\n"
        f"- ห้ามมีอักษรไทย"
    )


# ====================== Database Helper (users.db) ======================
class Database:
    def __init__(self, db_name="users.db"):
        self.conn = sqlite3.connect(db_name)
        self.c = self.conn.cursor()
        self._create_table_and_migrate()
        self.seed_default_admin()  # ★ สร้าง admin เริ่มต้นถ้ายังไม่มี

    def _create_table_and_migrate(self):
        # ตาราง users (เพิ่มคอลัมน์ is_admin + avatar)
        self.c.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                phone TEXT,
                email TEXT,
                avatar BLOB,
                is_admin INTEGER NOT NULL DEFAULT 0
            )
        """)
        self.conn.commit()

        # กรณีตารางเก่า → เพิ่มคอลัมน์ที่ขาด
        self.c.execute("PRAGMA table_info(users)")
        cols = [row[1] for row in self.c.fetchall()]
        altered = False
        if "avatar" not in cols:
            self.c.execute("ALTER TABLE users ADD COLUMN avatar BLOB")
            altered = True
        if "is_admin" not in cols:
            self.c.execute("ALTER TABLE users ADD COLUMN is_admin INTEGER NOT NULL DEFAULT 0")
            altered = True
        if altered:
            self.conn.commit()

    @staticmethod
    def _hash(password: str) -> str:
        return hashlib.sha256(password.encode()).hexdigest()

    # ★ สร้าง admin เริ่มต้น (ถ้ายังไม่มี) — ปรับค่าให้ผ่านกฎ credential ใหม่
    def seed_default_admin(self,
                           username: str = "Admin001",
                           password: str = "Admin1234",
                           phone: str = "",
                           email: str = ""):
        # ถ้าตั้งค่าอื่นเองแล้วไม่ผ่าน ก็ข้ามไปเฉย ๆ
        if not (is_valid_credential(username) and is_valid_credential(password)):
            return
        self.c.execute("SELECT 1 FROM users WHERE username=?", (username,))
        if self.c.fetchone() is None:
            try:
                self.c.execute(
                    "INSERT INTO users (username, password, phone, email, avatar, is_admin) VALUES (?, ?, ?, ?, ?, ?)",
                    (username, self._hash(password), phone, email, None, 1)
                )
                self.conn.commit()
                print(f"[users.db] seeded default admin: {username}/{password}")
            except Exception as e:
                print(f"[users.db] seed admin failed: {e}")

    def add_user(self, username: str, password: str, phone: str, email: str,
                 avatar_bytes: bytes | None, is_admin: int = 0) -> bool:
        try:
            self.c.execute(
                "INSERT INTO users (username, password, phone, email, avatar, is_admin) VALUES (?, ?, ?, ?, ?, ?)",
                (username, self._hash(password), phone, email, avatar_bytes, int(is_admin))
            )
            self.conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False

    def check_user(self, username: str, password: str) -> bool:
        self.c.execute(
            "SELECT 1 FROM users WHERE username=? AND password=?",
            (username, self._hash(password))
        )
        return self.c.fetchone() is not None

    def get_user(self, username: str):
        self.c.execute(
            "SELECT id, username, phone, email, avatar, is_admin FROM users WHERE username=?",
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
            "avatar": row[4],
            "is_admin": int(row[5] or 0)
        }

    # ====== ใช้เฉพาะ Forgot Password: ยืนยันด้วย Email เท่านั้น ======
    def verify_user_contact_email(self, username: str, email: str) -> bool:
        """ยืนยันตัวตนด้วย email เท่านั้น"""
        if not email:
            return False
        self.c.execute("SELECT email FROM users WHERE username=?", (username,))
        row = self.c.fetchone()
        if not row:
            return False
        return (row[0] or "").strip() == email.strip()

    def update_password(self, username: str, new_password: str) -> bool:
        try:
            self.c.execute(
                "UPDATE users SET password=? WHERE username=?",
                (self._hash(new_password), username)
            )
            self.conn.commit()
            return self.c.rowcount > 0
        except Exception:
            return False

    def update_avatar(self, username: str, avatar_bytes: bytes | None) -> bool:
        try:
            self.c.execute("UPDATE users SET avatar=? WHERE username=?", (avatar_bytes, username))
            self.conn.commit()
            return self.c.rowcount > 0
        except Exception:
            return False

    def close(self):
        try:
            self.conn.close()
        except Exception:
            pass


# ====================== Base UI (BG + Card) ======================
class BaseForm(QWidget):
    def __init__(self, title_text: str, input_width: int = 550,
                 background_path: str = "picapp/bg2.png"):
        super().__init__()
        self.input_width = input_width

        abs_bg = os.path.abspath(background_path)
        self._bg_pix = QPixmap(abs_bg) if os.path.exists(abs_bg) else QPixmap()

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.overlay = QWidget(self)
        self.overlay.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.overlay.setStyleSheet("background: rgba(5, 6, 12, 120);")
        root.addWidget(self.overlay)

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

        card_shadow = QGraphicsDropShadowEffect(self)
        card_shadow.setBlurRadius(40)
        card_shadow.setOffset(0, 12)
        card_shadow.setColor(QColor(0, 0, 0, 140))
        self.card.setGraphicsEffect(card_shadow)

        self.form_layout = QVBoxLayout(self.card)
        self.form_layout.setContentsMargins(48, 40, 48, 36)
        self.form_layout.setSpacing(16)
        self.form_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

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
        ttl_glow.setColor(QColor(139, 92, 246, 180))
        title.setGraphicsEffect(ttl_glow)

        self.setMinimumSize(1000, 640)

    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        p.fillRect(self.rect(), Qt.GlobalColor.black)
        if self._bg_pix.isNull():
            return
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        w, h = self.width(), self.height()
        img_w, img_h = self._bg_pix.width(), self._bg_pix.height()
        if img_w == 0 or img_h == 0:
            return
        scale = max(w / img_w, h / img_h)
        draw_w, draw_h = int(img_w * scale), int(img_h * scale)
        x = (w - draw_w) // 2
        y = (h - draw_h) // 2
        p.drawPixmap(x, y, draw_w, draw_h, self._bg_pix)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.overlay.setGeometry(0, 0, self.width(), self.height())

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
            QLineEdit::placeholder { color: rgba(229, 231, 235, 0.55); }
            QLineEdit:focus {
                border: 2px solid #8b5cf6;
                background: rgba(17, 24, 39, 0.94);
            }
        """)
        return le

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
        else:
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


# ====================== Login Page ======================
class LoginWindow(BaseForm):
    def __init__(self, stacked_widget: QStackedWidget, db: Database):
        super().__init__("Login", input_width=520, background_path="picapp/bg1.png")
        self.stacked_widget = stacked_widget
        self.db = db

        # Brand
        brand_bar = QHBoxLayout(); brand_bar.setSpacing(14)
        logo_lbl = QLabel(); logo_size = 100
        logo_lbl.setFixedSize(logo_size, logo_size)
        logo_lbl.setScaledContents(True)
        logo_lbl.setStyleSheet("border-radius: 20px; background: transparent;")
        logo_path = "picapp/logo.png"
        pix = QPixmap(logo_path)
        if not pix.isNull():
            pix = pix.scaled(logo_size, logo_size,
                             Qt.AspectRatioMode.KeepAspectRatio,
                             Qt.TransformationMode.SmoothTransformation)
            logo_lbl.setPixmap(pix)
        else:
            logo_lbl.setStyleSheet("""
                border-radius: 20px;
                background: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 #9b5cff, stop:1 #6f4cff);
            """)
        store_label = QLabel("FOLKGAMESTORE")
        store_label.setAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
        store_label.setStyleSheet("""
            QLabel { background: transparent; border: none; color: #C9B6FF;
                     font-size: 38px; font-weight: 900; letter-spacing: 3px; }
        """)
        glow = QGraphicsDropShadowEffect(self); glow.setBlurRadius(40); glow.setOffset(0, 0)
        glow.setColor(QColor(175, 140, 255, 230)); store_label.setGraphicsEffect(glow)
        brand_bar.addStretch(1); brand_bar.addWidget(logo_lbl); brand_bar.addWidget(store_label); brand_bar.addStretch(1)
        self.form_layout.insertLayout(0, brand_bar)

        # Inputs
        self.username_input = self.create_line_edit("Username")
        self.username_input.setFixedWidth(250)
        self.password_input = self.create_line_edit("Password", is_password=True)
        self.password_input.setFixedWidth(250)
        self.form_layout.addWidget(self.username_input, alignment=Qt.AlignmentFlag.AlignCenter)
        self.form_layout.addWidget(self.password_input, alignment=Qt.AlignmentFlag.AlignCenter)

        # >>> ลิงก์ "ลืมรหัสผ่าน ?" ล่างขวา <<<
        link_row = QHBoxLayout()
        link_row.addStretch(1)  # ดันไปชิดขวา
        self.forgot_btn = QPushButton("Forgot password?")
        self.forgot_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.forgot_btn.setFlat(True)
        self.forgot_btn.setStyleSheet("""
            QPushButton {
                background: transparent; border: none;
                color: #9DB2FF; font-size: 13px; padding: 2px 0px;
            }
            QPushButton:hover { color: #BBD0FF; text-decoration: underline; }
        """)
        self.forgot_btn.clicked.connect(self.goto_forgot)
        link_row.addWidget(self.forgot_btn, 0, Qt.AlignmentFlag.AlignRight)
        self.form_layout.addLayout(link_row)

        # Buttons
        self.login_btn = self.create_button("Login", "primary")
        self.register_btn = self.create_button("Register", "outline")
        self.form_layout.addWidget(self.login_btn, alignment=Qt.AlignmentFlag.AlignCenter)
        self.form_layout.addWidget(self.register_btn, alignment=Qt.AlignmentFlag.AlignCenter)

        self.login_btn.clicked.connect(self.check_login)
        self.register_btn.clicked.connect(self.goto_register)

        # ใช้ DB สโตร์ร่วมกับหน้าอื่น
        self.store_db = StoreDB("folkgamestore.db")

    def _validate_inputs(self, username: str, password: str) -> bool:
        if not is_valid_credential(username):
            QMessageBox.warning(self, "Invalid Username", explain_credential_rules("Username"))
            return False
        if not is_valid_credential(password):
            QMessageBox.warning(self, "Invalid Password", explain_credential_rules("Password"))
            return False
        return True

    def check_login(self):
        username = self.username_input.text().strip()
        password = self.password_input.text().strip()

        if not username or not password:
            QMessageBox.warning(self, "Warning", "Please enter username and password.")
            return

        if not self._validate_inputs(username, password):
            return

        if not self.db.check_user(username, password):
            QMessageBox.warning(self, "Error", "Invalid username or password!")
            return

        u = self.db.get_user(username)
        is_admin = bool(u and u.get("is_admin"))

        self.username_input.clear()
        self.password_input.clear()

        if is_admin:
            self.goto_admin_panel(username)
        else:
            self.goto_category(username)

    def goto_category(self, username: str):
        for i in range(self.stacked_widget.count()):
            w = self.stacked_widget.widget(i)
            if isinstance(w, Category):
                if hasattr(w, "set_user"):
                    w.set_user(username)
                self.stacked_widget.setCurrentIndex(i)
                return
        cat = Category(self.stacked_widget, username, self.store_db)
        self.stacked_widget.addWidget(cat)
        self.stacked_widget.setCurrentWidget(cat)

    def goto_admin_panel(self, username: str):
        """
        เปิดหน้า AdminPanel ถ้ามีอยู่แล้วก็สลับไปเลย,
        ถ้ายังไม่มีให้สร้างใหม่ + ผูก logout handler ให้เด้งกลับหน้า Login (index 0)
        """
        for i in range(self.stacked_widget.count()):
            w = self.stacked_widget.widget(i)
            if isinstance(w, AdminPanel):
                self.stacked_widget.setCurrentIndex(i)
                return

        admin = AdminPanel(self.store_db)
        # ★ ผูก handler ให้ปุ่ม Logout กลับไปหน้า Login แบบไม่ค้าง
        if hasattr(admin, "set_logout_handler"):
            admin.set_logout_handler(lambda: self.stacked_widget.setCurrentIndex(0))

        self.stacked_widget.addWidget(admin)
        self.stacked_widget.setCurrentWidget(admin)

    def goto_register(self):
        self.stacked_widget.setCurrentIndex(1)

    # >>> ไปหน้า “ลืมรหัสผ่าน”
    def goto_forgot(self):
        for i in range(self.stacked_widget.count()):
            w = self.stacked_widget.widget(i)
            if isinstance(w, ForgotPasswordWindow):
                self.stacked_widget.setCurrentIndex(i)
                return
        forgot = ForgotPasswordWindow(self.stacked_widget, self.db)
        self.stacked_widget.addWidget(forgot)
        self.stacked_widget.setCurrentWidget(forgot)


# ====================== Register Page ======================
class RegisterWindow(BaseForm):
    def __init__(self, stacked_widget: QStackedWidget, db: Database):
        super().__init__("Register", input_width=520, background_path="picapp/bg1.png")
        self.stacked_widget = stacked_widget
        self.db = db
        self.avatar_bytes: bytes | None = None

        # Avatar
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

        # Inputs
        self.username_input = self.create_line_edit("Username")
        self.password_input = self.create_line_edit("Password", is_password=True)
        self.confirm_input  = self.create_line_edit("Confirm Password", is_password=True)
        self.phone_input    = self.create_line_edit("Phone")
        self.email_input    = self.create_line_edit("Email")
        for w in [self.username_input, self.password_input, self.confirm_input, self.phone_input, self.email_input]:
            self.form_layout.addWidget(w, alignment=Qt.AlignmentFlag.AlignCenter)
            w.setFixedWidth(250)

        # Phone: รับเฉพาะตัวเลข 0–15 หลัก (สามารถปรับได้)
        phone_re = QRegularExpression(r"^\d{0,15}$")
        self.phone_input.setValidator(QRegularExpressionValidator(phone_re))
        self.phone_input.setMaxLength(15)

        # Buttons
        self.register_btn = self.create_button("Register", "primary")
        self.back_btn     = self.create_button("Back to Login", "outline")
        self.form_layout.addWidget(self.register_btn, alignment=Qt.AlignmentFlag.AlignCenter)
        self.form_layout.addWidget(self.back_btn, alignment=Qt.AlignmentFlag.AlignCenter)

        self.register_btn.clicked.connect(self.do_register)
        self.back_btn.clicked.connect(self.goto_login)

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

            max_side = 512
            if img.width() > max_side or img.height() > max_side:
                img = img.scaled(max_side, max_side,
                                 Qt.AspectRatioMode.KeepAspectRatio,
                                 Qt.TransformationMode.SmoothTransformation)

            buffer = QBuffer()
            buffer.open(QIODevice.OpenModeFlag.WriteOnly)
            ok = img.save(buffer, b"PNG")
            buffer.close()
            if not ok:
                QMessageBox.warning(self, "Error", "Failed to encode image as PNG.")
                return
            self.avatar_bytes = bytes(buffer.data())

            circ = self._to_circle(QPixmap.fromImage(img), self.avatar_preview.size())
            self.avatar_preview.setPixmap(circ)

        except Exception as e:
            QMessageBox.critical(self, "Error", f"Unexpected error while loading image:\n{e}")
            self.avatar_bytes = None

    def _to_circle(self, pix: QPixmap, target_size: QSize) -> QPixmap:
        size = min(target_size.width(), target_size.height())
        src = pix.scaled(size, size,
                         Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                         Qt.TransformationMode.SmoothTransformation)
        out_img = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
        out_img.fill(0)
        p = QPainter(out_img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        path = QPainterPath()
        path.addEllipse(QRectF(0.0, 0.0, float(size), float(size)))
        p.setClipPath(path)
        p.drawPixmap(0, 0, src)
        p.end()
        return QPixmap.fromImage(out_img)

    def do_register(self):
        username = self.username_input.text().strip()
        password = self.password_input.text().strip()
        confirm  = self.confirm_input.text().strip()
        phone    = self.phone_input.text().strip()
        email    = self.email_input.text().strip()

        if not (username and password and confirm and phone and email):
            QMessageBox.warning(self, "Error", "Please fill in all fields!")
            return

        # Username / Password ตามเงื่อนไขใหม่ (มี A-Z อย่างน้อย 1, มีตัวเลข, ≥8, ไม่มีไทย)
        if not is_valid_credential(username):
            QMessageBox.warning(self, "Invalid Username", explain_credential_rules("Username"))
            return
        if not is_valid_credential(password):
            QMessageBox.warning(self, "Invalid Password", explain_credential_rules("Password"))
            return
        if password != confirm:
            QMessageBox.warning(self, "Error", "Passwords do not match!")
            return

        # Phone: รับเฉพาะตัวเลข (ตรวจซ้ำที่ฝั่งโค้ด)
        if not re.fullmatch(r"\d{6,15}", phone or ""):
            QMessageBox.warning(self, "Invalid Phone", "Phone ต้องเป็นตัวเลขล้วน 6–15 หลัก")
            return

        try:
            success = self.db.add_user(username, password, phone, email, self.avatar_bytes, is_admin=0)
        except TypeError:
            QMessageBox.critical(
                self, "Error",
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


# ====================== Forgot Password Page (Email only) ======================
class ForgotPasswordWindow(BaseForm):
    """
    ขั้นตอน:
      Step1: กรอก Username + Email
      Step2: ตั้งรหัสใหม่ (ผ่านตัวตรวจรูปแบบด้วย)
    """
    def __init__(self, stacked_widget: QStackedWidget, db: Database):
        super().__init__("Forgot Password", input_width=520, background_path="picapp/bg1.png")
        self.stacked_widget = stacked_widget
        self.db = db
        self._verified_user: str | None = None

        # Step 1 — verify (Username + Email)
        self.step1_user  = self.create_line_edit("Username")
        self.step1_user.setFixedWidth(250)
        self.step1_email = self.create_line_edit("Email")
        self.step1_email.setFixedWidth(250)
        self.verify_btn  = self.create_button("Verify", "primary")

        self.form_layout.addWidget(self.step1_user,  alignment=Qt.AlignmentFlag.AlignCenter)
        self.form_layout.addWidget(self.step1_email, alignment=Qt.AlignmentFlag.AlignCenter)
        self.form_layout.addWidget(self.verify_btn,  alignment=Qt.AlignmentFlag.AlignCenter)

        # ✅ ข้อความเล็กใต้ฟอร์ม Step 1
        self.hint_step1 = QLabel(
            "โปรดใส่อีเมลที่ใช้สมัคร ระบบจะตรวจสอบกับบัญชีของคุณ\n"
            "เมื่อยืนยันสำเร็จ จะสามารถตั้งรหัสผ่านใหม่ได้"
        )
        self.hint_step1.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.hint_step1.setStyleSheet("color: rgba(229,231,235,0.65); font-size: 12px;")
        self.form_layout.addWidget(self.hint_step1, alignment=Qt.AlignmentFlag.AlignCenter)

        # Step 2 — set new password (ซ่อนก่อนจนกว่าจะ verify ผ่าน)
        self.step2_newpass = self.create_line_edit("New Password", is_password=True)
        self.step2_newpass.setFixedWidth(250)
        self.step2_conf    = self.create_line_edit("Confirm New Password", is_password=True)
        self.step2_conf.setFixedWidth(250)
        self.reset_btn     = self.create_button("Set New Password", "primary")
        self.reset_btn.setFixedWidth(250)
        self.back_btn      = self.create_button("Back to Login", "outline")

        self.step2_newpass.hide()
        self.step2_conf.hide()
        self.reset_btn.hide()

        self.form_layout.addWidget(self.step2_newpass, alignment=Qt.AlignmentFlag.AlignCenter)
        self.form_layout.addWidget(self.step2_conf,    alignment=Qt.AlignmentFlag.AlignCenter)
        self.form_layout.addWidget(self.reset_btn,     alignment=Qt.AlignmentFlag.AlignCenter)

        # ✅ ข้อความเล็กใต้ฟอร์ม Step 2 (ซ่อนไว้ก่อน)
        self.hint_step2 = QLabel(
            "รหัสผ่านต้องเป็น A–Z, a–z, 0–9 เท่านั้น และต้องมีทั้งตัวอักษรและตัวเลข\n"
            "ความยาวอย่างน้อย 8 ตัวอักษร"
        )
        self.hint_step2.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.hint_step2.setStyleSheet("color: rgba(229,231,235,0.65); font-size: 12px;")
        self.hint_step2.hide()
        self.form_layout.addWidget(self.hint_step2, alignment=Qt.AlignmentFlag.AlignCenter)

        self.form_layout.addWidget(self.back_btn,      alignment=Qt.AlignmentFlag.AlignCenter)

        self.verify_btn.clicked.connect(self.do_verify)
        self.reset_btn.clicked.connect(self.do_reset)
        self.back_btn.clicked.connect(self.goto_login)

    def do_verify(self):
        username = self.step1_user.text().strip()
        email    = self.step1_email.text().strip()

        if not username:
            QMessageBox.warning(self, "Warning", "Please enter Username.")
            return
        if not email:
            QMessageBox.warning(self, "Warning", "Please enter Email.")
            return

        # ยืนยันตัวตน: ใช้ Email เท่านั้น
        if not self.db.verify_user_contact_email(username, email):
            QMessageBox.warning(self, "Error", "Username and Email do not match.")
            return

        self._verified_user = username
        QMessageBox.information(self, "Verified", "Identity verified. Please set your new password.")

        # โชว์ step2 + hint step2 / ซ่อน hint step1
        self.step2_newpass.show()
        self.step2_conf.show()
        self.reset_btn.show()
        self.hint_step2.show()
        self.hint_step1.hide()

    def do_reset(self):
        if not self._verified_user:
            QMessageBox.warning(self, "Error", "Please complete verification first.")
            return

        p1 = self.step2_newpass.text().strip()
        p2 = self.step2_conf.text().strip()

        if not p1 or not p2:
            QMessageBox.warning(self, "Warning", "Please fill new password fields.")
            return
        if p1 != p2:
            QMessageBox.warning(self, "Error", "Passwords do not match.")
            return
        if not is_valid_credential(p1):
            QMessageBox.warning(self, "Invalid Password", explain_credential_rules("Password"))
            return

        ok = self.db.update_password(self._verified_user, p1)
        if not ok:
            QMessageBox.critical(self, "Error", "Failed to update password.")
            return

        QMessageBox.information(self, "Success", "Password updated. You can login now.")
        self.goto_login()

    def goto_login(self):
        # เคลียร์สถานะฟอร์มเมื่อกลับ
        self._verified_user = None
        self.step1_user.clear(); self.step1_email.clear()
        self.step2_newpass.clear(); self.step2_conf.clear()

        # Reset การมองเห็นของ hint/fields
        self.step2_newpass.hide(); self.step2_conf.hide(); self.reset_btn.hide()
        self.hint_step2.hide()
        self.hint_step1.show()

        self.stacked_widget.setCurrentIndex(0)


# ====================== Main ======================
if __name__ == "__main__":
    app = QApplication(sys.argv)

    app.setStyleSheet("""
        * { font-family: 'Kanit', 'Segoe UI', 'Poppins', sans-serif; }
        QLabel { color: #E5E7EB; }
    """)

    db = Database()  # users.db (มี seed Admin001/Admin1234)

    stack = QStackedWidget()
    stack.setContentsMargins(0, 0, 0, 0)

    login_page    = LoginWindow(stack, db)        # index 0
    register_page = RegisterWindow(stack, db)     # index 1
    forgot_page   = ForgotPasswordWindow(stack, db)  # index 2

    stack.addWidget(login_page)
    stack.addWidget(register_page)
    stack.addWidget(forgot_page)

    stack.setCurrentIndex(0)
    stack.showMaximized()
    sys.exit(app.exec())
