# login_like_sample.py
import os, sys
from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QPixmap, QPainter, QColor, QFont
from PyQt6.QtWidgets import (
    QApplication, QWidget, QLabel, QVBoxLayout, QHBoxLayout, QLineEdit,
    QPushButton, QCheckBox, QFrame, QSizePolicy
)

# ---------------------- BaseForm (พื้นหลังเต็มจอ + การ์ดกลาง) ----------------------
class BaseForm(QWidget):
    def __init__(self, title_text="เข้าสู่ระบบ", input_width=520,
                 background_path=None, logo_path=None):
        super().__init__()
        self.input_width = input_width

        # BG (optional)
        self._bg_pix = QPixmap(os.path.abspath(background_path)) if background_path and os.path.exists(background_path) else QPixmap()

        main = QVBoxLayout(self)
        main.setContentsMargins(0, 0, 0, 0)
        main.setSpacing(0)

        # overlay โปร่งทั้งจอ
        self.overlay = QWidget(self)
        self.overlay.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.overlay.setStyleSheet("background: rgba(3, 8, 20, 120);")
        main.addWidget(self.overlay)

        # กล่องการ์ดตรงกลาง
        self.card = QWidget(self.overlay)
        self.card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.card.setStyleSheet("""
            QWidget#card {
                background: rgba(255,255,255,0.96);
                border-radius: 18px;
            }
        """)
        self.card.setObjectName("card")

        # จัด card กลางหน้าจอ
        ov = QVBoxLayout(self.overlay)
        ov.setContentsMargins(24, 32, 24, 32)
        ov.addStretch(1)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(self.card, 0, Qt.AlignmentFlag.AlignCenter)
        row.addStretch(1)
        ov.addLayout(row)
        ov.addStretch(2)

        # ฟอร์มบนการ์ด
        self.form = QVBoxLayout(self.card)
        self.form.setContentsMargins(36, 36, 36, 28)
        self.form.setSpacing(16)
        self.form.setAlignment(Qt.AlignmentFlag.AlignTop)

        # โลโก้ (ถ้ามี)
        if logo_path and os.path.exists(logo_path):
            logo = QLabel()
            p = QPixmap(logo_path).scaledToWidth(160, Qt.TransformationMode.SmoothTransformation)
            logo.setPixmap(p)
            logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.form.addWidget(logo)

        # หัวเรื่อง
        title = QLabel(title_text)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("color:#5b21b6; font-size:28px; font-weight:700;")
        self.form.addWidget(title)

        # ตัวคั่นบน-ล่างใช้ต่อในคลาสลูก
        self.separator = self._make_separator()

        self.setMinimumSize(1000, 640)
        self.showMaximized()

    def _make_separator(self, text="หรือ"):
        w = QWidget()
        hl = QHBoxLayout(w)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(12)
        line1 = QFrame(); line1.setFrameShape(QFrame.Shape.HLine); line1.setStyleSheet("color:#e5e7eb;")
        line2 = QFrame(); line2.setFrameShape(QFrame.Shape.HLine); line2.setStyleSheet("color:#e5e7eb;")
        lab = QLabel(text); lab.setStyleSheet("color:#9ca3af; font-weight:600;")
        hl.addWidget(line1); hl.addWidget(lab); hl.addWidget(line2)
        return w

    def create_line(self, ph, is_password=False):
        le = QLineEdit()
        le.setPlaceholderText(ph)
        le.setMaximumWidth(self.input_width)
        if is_password:
            le.setEchoMode(QLineEdit.EchoMode.Password)
        le.setStyleSheet("""
            QLineEdit{
                background:#f9fafb; border:1.6px solid #e5e7eb; border-radius:10px;
                padding:12px 14px; font-size:15px; color:#111827;
            }
            QLineEdit:focus{ border-color:#8b5cf6; background:#ffffff; }
        """)
        return le

    def create_button(self, text, kind="primary"):
        btn = QPushButton(text)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setMaximumWidth(self.input_width)
        if kind == "primary":
            btn.setStyleSheet("""
                QPushButton{
                    background:#8b5cf6; color:white; border:none; border-radius:12px;
                    padding:14px; font-size:16px; font-weight:700;
                }
                QPushButton:hover{ background:#7c3aed; }
                QPushButton:pressed{ background:#6d28d9; }
            """)
        elif kind == "outline":
            btn.setStyleSheet("""
                QPushButton{
                    background:transparent; color:#8b5cf6; border:2px solid #c4b5fd;
                    border-radius:12px; padding:12px; font-size:16px; font-weight:700;
                }
                QPushButton:hover{ background:rgba(139,92,246,0.06); }
            """)
        elif kind == "google":
            btn.setStyleSheet("""
                QPushButton{
                    background:#ffffff; color:#374151; border:1.6px solid #e5e7eb;
                    border-radius:10px; padding:12px; font-size:15px; font-weight:600;
                }
                QPushButton:hover{ background:#f9fafb; }
            """)
        return btn

    # BG วาดเต็มจอ (cover) + ลบขอบดำซ้ายขวา
    def paintEvent(self, e):
        super().paintEvent(e)
        painter = QPainter(self)
        # เติมสีพื้นก่อน เผื่อภาพไม่ครอบ
        painter.fillRect(self.rect(), QColor("#0b0f1a"))
        if not self._bg_pix.isNull():
            w, h = self.width(), self.height()
            img_w, img_h = self._bg_pix.width(), self._bg_pix.height()
            scale = max(w / img_w, h / img_h)
            draw_w, draw_h = int(img_w * scale), int(img_h * scale)
            x = (w - draw_w) // 2
            y = (h - draw_h) // 2
            painter.drawPixmap(x, y, draw_w, draw_h, self._bg_pix)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        # กำหนดความกว้าง card ตามหน้าจอ (เหมือนเว็บ)
        target_w = min(self.input_width + 120, int(self.width() * 0.4))
        self.card.setFixedWidth(max(420, target_w))


# ---------------------- หน้า Login แบบภาพตัวอย่าง ----------------------
class LoginLikeSample(BaseForm):
    def __init__(self, background_path=None, logo_path=None):
        super().__init__("เข้าสู่ระบบ", input_width=520,
                         background_path=background_path, logo_path=logo_path)

        # ปุ่ม Google
        google_btn = self.create_button("เข้าสู่ระบบด้วย Google", kind="google")
        self.form.addWidget(google_btn, alignment=Qt.AlignmentFlag.AlignCenter)

        self.form.addWidget(self._make_separator("หรือ"))

        # ช่องกรอก
        self.user = self.create_line("ชื่อผู้ใช้งานหรืออีเมล")
        self.passw = self.create_line("รหัสผ่าน", is_password=True)
        self.form.addWidget(self.user, alignment=Qt.AlignmentFlag.AlignCenter)
        self.form.addWidget(self.passw, alignment=Qt.AlignmentFlag.AlignCenter)

        # Remember + ลืมรหัสผ่าน
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(12)
        self.remember = QCheckBox("จดจำฉัน")
        self.remember.setStyleSheet("QCheckBox{color:#6b7280; font-size:13px;}")
        forgot = QPushButton("ลืมรหัสผ่าน ?")
        forgot.setCursor(Qt.CursorShape.PointingHandCursor)
        forgot.setStyleSheet("QPushButton{color:#8b5cf6; background:transparent; border:none; font-weight:600;}")
        row.addWidget(self.remember)
        row.addStretch(1)
        row.addWidget(forgot)
        wrap = QWidget(); wrap.setLayout(row); wrap.setMaximumWidth(self.input_width)
        self.form.addWidget(wrap, alignment=Qt.AlignmentFlag.AlignCenter)

        # ปุ่มหลัก + ปุ่มสมัคร
        login_btn = self.create_button("เข้าสู่ระบบ", "primary")
        signup_btn = self.create_button("สมัครสมาชิก", "outline")
        self.form.addWidget(login_btn, alignment=Qt.AlignmentFlag.AlignCenter)
        self.form.addWidget(signup_btn, alignment=Qt.AlignmentFlag.AlignCenter)

        # แถบประกาศด้านล่าง (สไตล์เหมือนตัวอย่าง)
        notice = QWidget(self)
        notice.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        notice.setStyleSheet("""
            QWidget{
                background:rgba(255,255,255,0.06);
                border:1.4px solid rgba(255,255,255,0.12);
                color:#e5e7eb; border-radius:12px;
            }
            QLabel{ color:#e5e7eb; }
        """)
        nlay = QHBoxLayout(notice)
        nlay.setContentsMargins(18, 12, 18, 12)
        tag = QLabel("ประกาศ")
        tag.setStyleSheet("background:#111827; color:#f9fafb; padding:6px 12px; border-radius:8px; font-weight:700;")
        txt = QLabel("ติดต่อแอดมินผ่าน Discord หรือเพจ • เวลา 13.00–00.00 น.")
        txt.setWordWrap(True)
        nlay.addWidget(tag)
        nlay.addSpacing(12)
        nlay.addWidget(txt, 1)
        self.layout().addWidget(notice)  # ใต้การ์ด

        # ตัวอย่างการเชื่อมปุ่ม (ไว้ต่อ DB/logic)
        login_btn.clicked.connect(self._on_login_clicked)
        signup_btn.clicked.connect(lambda: print("ไปหน้าสมัครสมาชิก"))
        google_btn.clicked.connect(lambda: print("Google OAuth flow..."))
        forgot.clicked.connect(lambda: print("ไปหน้ากู้รหัสผ่าน"))

    def _on_login_clicked(self):
        print("login:", self.user.text(), "(remember:", self.remember.isChecked(), ")")
        # TODO: เรียกฟังก์ชันเช็คผู้ใช้/รหัสผ่านที่คุณมีอยู่


if __name__ == "__main__":
    app = QApplication(sys.argv)
    # ถ้ามีไฟล์ภาพพื้นหลัง 1920x1080 โทนม่วงมินิมอลให้ใส่พาธตรงนี้
    BG = None  # เช่น "picapp/bg_purple_16x9.png"
    LOGO = None  # เช่น "picapp/logo.png"
    w = LoginLikeSample(background_path=BG, logo_path=LOGO)
    w.setWindowTitle("FOLKGAMESTORE • Login")
    w.show()
    sys.exit(app.exec())
