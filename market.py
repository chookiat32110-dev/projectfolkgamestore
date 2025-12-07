# checkout.py
import sys
from typing import Callable, List, Dict, Optional

from PyQt6.QtWidgets import (
    QApplication, QWidget, QLabel, QPushButton, QVBoxLayout, QHBoxLayout,
    QFrame, QScrollArea, QSpinBox, QLineEdit, QComboBox, QRadioButton,
    QButtonGroup, QGraphicsDropShadowEffect, QSizePolicy, QMessageBox
)
from PyQt6.QtGui import QPixmap, QFont, QColor
from PyQt6.QtCore import Qt, QSize

# ถ้ามี TopBar ในโปรเจกต์อยู่แล้ว ให้ import ของคุณ
# from topbar import TopBar

# ----- สไตล์สีหลัก (โทนเดียวกับหน้าร้าน) -----
PRIMARY_GRADIENT = """
background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #8B5CF6, stop:1 #6D28D9);
"""
PANEL_STYLE = """
QFrame {
    background-color: rgba(12,14,22,0.75);
    border: 1px solid rgba(167,139,250,0.18);
    border-radius: 14px;
}
"""
TEXT_LIGHT = "color:#E5E7EB;"
TEXT_MUTED = "color:#9CA3AF;"
MONEY = "color:#C4B5FD; font-weight:900;"

# ===== แถวสินค้าในตะกร้า =====
class CartItemRow(QFrame):
    def __init__(self, item: Dict, on_change: Callable[[None], None], on_remove: Callable[[None], None]):
        super().__init__()
        self.item = item  # expects: title, price (int/float), qty, image
        self.on_change = on_change
        self.on_remove = on_remove

        self.setObjectName("cartrow")
        self.setStyleSheet("""
        QFrame#cartrow {
            background-color: rgba(255,255,255,0.03);
            border: 1px solid rgba(255,255,255,0.06);
            border-radius: 12px;
        }
        """)
        root = QHBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(10)

        # รูป
        cover = QLabel()
        cover.setFixedSize(64, 64)
        cover.setStyleSheet("border-radius:8px; background:#0F1420;")
        pm = QPixmap(str(item.get("image", "")))
        if not pm.isNull():
            cover.setPixmap(pm.scaled(64, 64, Qt.AspectRatioMode.KeepAspectRatio,
                                      Qt.TransformationMode.SmoothTransformation))
        root.addWidget(cover)

        # ชื่อ + ราคา/ชิ้น
        meta_box = QVBoxLayout()
        name = QLabel(item.get("title", ""))
        name.setStyleSheet(f"{TEXT_LIGHT}; font-weight:700;")
        meta_box.addWidget(name)

        unit = QLabel(f"ราคา/ชิ้น: {item.get('price', 0):,.2f} บาท")
        unit.setStyleSheet(f"{TEXT_MUTED}")
        meta_box.addWidget(unit)
        root.addLayout(meta_box, 1)

        # จำนวน
        qty_box = QHBoxLayout()
        qty_label = QLabel("จำนวน:")
        qty_label.setStyleSheet(TEXT_MUTED)
        self.qty = QSpinBox()
        self.qty.setRange(1, 999)
        self.qty.setValue(int(item.get("qty", 1)))
        self.qty.valueChanged.connect(self._qty_changed)
        self.qty.setFixedWidth(72)
        qty_box.addWidget(qty_label)
        qty_box.addWidget(self.qty)
        root.addLayout(qty_box)

        # ราคารวมต่อแถว
        self.line_total = QLabel()
        self.line_total.setStyleSheet(MONEY)
        root.addWidget(self.line_total)

        # ปุ่มลบ
        remove_btn = QPushButton("ลบ")
        remove_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        remove_btn.setStyleSheet(f"""
            QPushButton {{
                {PRIMARY_GRADIENT}
                color:white; border:1px solid rgba(255,255,255,0.15);
                border-radius:10px; padding:6px 12px; font-weight:800;
            }}
            QPushButton:hover {{ background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #A78BFA, stop:1 #7C3AED); }}
        """)
        remove_btn.clicked.connect(self._remove_clicked)
        root.addWidget(remove_btn)

        self._update_line_total()

    def _update_line_total(self):
        qty = self.qty.value()
        price = float(self.item.get("price", 0))
        self.line_total.setText(f"{qty * price:,.2f} บาท")
        # อัปเดต qty กลับไปที่ item ด้วย เพื่อให้ข้อมูลต้นทางเปลี่ยนตาม
        self.item["qty"] = qty

    def _qty_changed(self, _):
        self._update_line_total()
        if self.on_change:
            self.on_change()

    def _remove_clicked(self):
        if self.on_remove:
            self.on_remove()


# ===== หน้า Checkout =====
class CheckoutPage(QWidget):
    """
    CheckoutPage(
        cart_items=[{title, price, qty, image}, ...],
        username="FolkDev",
        db=Database(),
        on_confirm=lambda payload: ...,
        on_cancel=lambda: ...,
        stacked_widget=...
    )
    """
    def __init__(
        self,
        cart_items: List[Dict],
        username: str = "Guest",
        db: Optional[object] = None,
        on_confirm: Optional[Callable[[Dict], None]] = None,
        on_cancel: Optional[Callable[[], None]] = None,
        stacked_widget=None,
        background_path: str = "picapp/bg1.png"
    ):
        super().__init__()
        self.cart_items = [dict(x) for x in cart_items]  # copy เผื่อแก้ qty
        self.username = username
        self.db = db
        self.on_confirm = on_confirm
        self.on_cancel = on_cancel
        self.stacked_widget = stacked_widget

        # BG cover
        self._bg_label = QLabel(self); self._bg_label.lower()
        self._bg_pix = QPixmap(background_path) if background_path else QPixmap()

        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet("QWidget { background: transparent; }")

        # ---------- Layout หลัก: 2 คอลัมน์ ----------
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(14)

        # Top title แทนการใช้ TopBar (เพื่อพกไปใช้ได้ทุกที่)
        title_row = QHBoxLayout()
        back_btn = QPushButton("Back")
        back_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        back_btn.setFixedHeight(40)
        back_btn.setStyleSheet("""
            QPushButton {
                background: rgba(255,255,255,0.92); color:#111;
                border:1px solid rgba(0,0,0,0.08);
                border-radius:10px; padding:6px 14px; font-weight:800;
            }
            QPushButton:hover { background: rgba(255,255,255,0.98); }
        """)
        back_btn.clicked.connect(self._go_back)
        title_row.addWidget(back_btn, 0, Qt.AlignmentFlag.AlignLeft)

        title = QLabel("ชำระเงิน (Checkout)")
        title.setStyleSheet("color:#C9B6FF; font-size:22px; font-weight:900; letter-spacing:.5px;")
        glow = QGraphicsDropShadowEffect(self); glow.setBlurRadius(26); glow.setOffset(0, 0)
        glow.setColor(QColor(175, 140, 255, 180)); title.setGraphicsEffect(glow)
        title_row.addWidget(title, 0, Qt.AlignmentFlag.AlignLeft)
        title_row.addStretch(1)
        root.addLayout(title_row)

        main_row = QHBoxLayout()
        main_row.setSpacing(14)
        root.addLayout(main_row, 1)

        # ---------- ซ้าย: รายการสินค้า ----------
        left_panel = QFrame(); left_panel.setStyleSheet(PANEL_STYLE)
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(14, 14, 14, 14)
        left_layout.setSpacing(10)

        cap_left = QLabel("รายการสินค้าในตะกร้า")
        cap_left.setStyleSheet(f"{TEXT_LIGHT}; font-weight:800;")
        left_layout.addWidget(cap_left)

        self.scroll = QScrollArea(); self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        self.rows_container = QWidget()
        self.rows_layout = QVBoxLayout(self.rows_container)
        self.rows_layout.setContentsMargins(0, 0, 0, 0)
        self.rows_layout.setSpacing(8)
        self.scroll.setWidget(self.rows_container)
        left_layout.addWidget(self.scroll, 1)

        # คูปอง/โค้ดส่วนลด
        coupon_row = QHBoxLayout()
        self.coupon = QLineEdit(); self.coupon.setPlaceholderText("โค้ดส่วนลด (เช่น FOLK10)")
        self.coupon.setStyleSheet("""
            QLineEdit { background: rgba(255,255,255,0.06); border:1px solid rgba(255,255,255,0.12);
                        color:#E5E7EB; border-radius:10px; padding:8px 10px; }
        """)
        apply_btn = QPushButton("ใช้โค้ด")
        apply_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        apply_btn.setStyleSheet(f"""
            QPushButton {{
                {PRIMARY_GRADIENT}
                color:white; border-radius:10px; padding:8px 12px; font-weight:800;
                border:1px solid rgba(255,255,255,0.15);
            }}
            QPushButton:hover {{ background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #A78BFA, stop:1 #7C3AED); }}
        """)
        apply_btn.clicked.connect(self.apply_coupon)
        coupon_row.addWidget(self.coupon, 1)
        coupon_row.addWidget(apply_btn)
        left_layout.addLayout(coupon_row)

        main_row.addWidget(left_panel, 2)

        # ---------- ขวา: ข้อมููลผู้ซื้อ + วิธีชำระ + สรุปยอด ----------
        right_col = QVBoxLayout(); right_col.setSpacing(14)
        main_row.addLayout(right_col, 1)

        # ผู้ซื้อ/จัดส่ง
        buyer_panel = QFrame(); buyer_panel.setStyleSheet(PANEL_STYLE)
        b = QVBoxLayout(buyer_panel); b.setContentsMargins(14,14,14,14); b.setSpacing(10)
        b.addWidget(self._caption("ข้อมูลผู้ซื้อ / ช่องทางติดต่อ"))

        self.name_edit = QLineEdit(); self.name_edit.setPlaceholderText("ชื่อ - สกุล")
        self.phone_edit = QLineEdit(); self.phone_edit.setPlaceholderText("เบอร์โทรศัพท์")
        self.email_edit = QLineEdit(); self.email_edit.setPlaceholderText("อีเมล (ถ้ามี)")
        for w in (self.name_edit, self.phone_edit, self.email_edit):
            w.setStyleSheet("""
                QLineEdit {
                    background: rgba(255,255,255,0.06); border:1px solid rgba(255,255,255,0.12);
                    color:#E5E7EB; border-radius:10px; padding:8px 10px;
                }
            """)
            b.addWidget(w)
        right_col.addWidget(buyer_panel)

        # วิธีชำระเงิน
        pay_panel = QFrame(); pay_panel.setStyleSheet(PANEL_STYLE)
        p = QVBoxLayout(pay_panel); p.setContentsMargins(14,14,14,14); p.setSpacing(10)
        p.addWidget(self._caption("วิธีชำระเงิน"))

        self.pay_group = QButtonGroup(self)
        rb1 = QRadioButton("โอนเงิน/แนบสลิป")
        rb2 = QRadioButton("สแกน QR พร้อมเพย์")
        rb3 = QRadioButton("บัตรเครดิต / เดบิต")
        rb1.setChecked(True)
        for rb in (rb1, rb2, rb3):
            rb.setStyleSheet(TEXT_LIGHT)
            self.pay_group.addButton(rb)
            p.addWidget(rb)
        right_col.addWidget(pay_panel)

        # สรุปยอด
        summary_panel = QFrame(); summary_panel.setStyleSheet(PANEL_STYLE)
        s = QVBoxLayout(summary_panel); s.setContentsMargins(14,14,14,14); s.setSpacing(8)
        s.addWidget(self._caption("สรุปยอดชำระ"))

        self.subtotal_lbl = QLabel(); self.subtotal_lbl.setStyleSheet(TEXT_LIGHT)
        self.discount_lbl = QLabel("ส่วนลด: 0.00 บาท"); self.discount_lbl.setStyleSheet(TEXT_LIGHT)
        self.total_lbl = QLabel(); self.total_lbl.setStyleSheet("font-size:18px; font-weight:900; color:#FFFFFF;")
        s.addWidget(self.subtotal_lbl)
        s.addWidget(self.discount_lbl)
        s.addWidget(self._divider())
        s.addWidget(self.total_lbl)

        btns = QHBoxLayout()
        cancel = QPushButton("ยกเลิก")
        cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel.setStyleSheet("""
            QPushButton { background: rgba(255,255,255,0.08); color:#E5E7EB;
                          border:1px solid rgba(255,255,255,0.12);
                          border-radius:10px; padding:10px 14px; font-weight:800; }
            QPushButton:hover { background: rgba(255,255,255,0.14); }
        """)
        cancel.clicked.connect(self._go_back)

        confirm = QPushButton("ยืนยันคำสั่งซื้อ")
        confirm.setCursor(Qt.CursorShape.PointingHandCursor)
        confirm.setStyleSheet(f"""
            QPushButton {{
                {PRIMARY_GRADIENT}
                color:white; border-radius:10px; padding:10px 14px; font-weight:900;
                border:1px solid rgba(255,255,255,0.18);
            }}
            QPushButton:hover {{ background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #A78BFA, stop:1 #7C3AED); }}
        """)
        confirm.clicked.connect(self._confirm_order)

        btns.addWidget(cancel)
        btns.addStretch(1)
        btns.addWidget(confirm)
        s.addLayout(btns)

        right_col.addWidget(summary_panel)

        # เติมรายการสินค้าเป็นแถว ๆ
        self._rows: List[CartItemRow] = []
        self._build_rows()

        # คำนวณยอดรวมครั้งแรก
        self._recalc_totals()

    # ---------- UI helpers ----------
    def _caption(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setStyleSheet(f"{TEXT_LIGHT}; font-weight:800;")
        return lbl

    def _divider(self) -> QFrame:
        div = QFrame()
        div.setFrameShape(QFrame.Shape.HLine)
        div.setStyleSheet("color: rgba(255,255,255,0.12);")
        return div

    def _build_rows(self):
        # ล้างเดิม
        while self.rows_layout.count():
            item = self.rows_layout.takeAt(0)
            w = item.widget()
            if w:
                w.setParent(None)
        self._rows.clear()

        for item in self.cart_items:
            row = CartItemRow(
                item=item,
                on_change=self._recalc_totals,
                on_remove=lambda it=item: self._remove_item(it)
            )
            self._rows.append(row)
            self.rows_layout.addWidget(row)
        self.rows_layout.addStretch(1)

    # ---------- การคำนวณ ----------
    def _current_subtotal(self) -> float:
        total = 0.0
        for it in self.cart_items:
            total += float(it.get("price", 0)) * int(it.get("qty", 1))
        return total

    def _recalc_totals(self):
        sub = self._current_subtotal()
        disc = getattr(self, "_discount_value", 0.0)
        total = max(0.0, sub - disc)
        self.subtotal_lbl.setText(f"ยอดรวมสินค้า: {sub:,.2f} บาท")
        self.discount_lbl.setText(f"ส่วนลด: {disc:,.2f} บาท")
        self.total_lbl.setText(f"ยอดที่ต้องชำระ: {total:,.2f} บาท")

    def apply_coupon(self):
        code = (self.coupon.text() or "").strip().upper()
        # ตัวอย่างตรรกะโค้ดส่วนลด
        disc = 0.0
        if code == "FOLK10":
            disc = self._current_subtotal() * 0.10
        elif code == "FOLK50":
            disc = 50.0
        else:
            QMessageBox.information(self, "โค้ดไม่ถูกต้อง", "ไม่พบโค้ดส่วนลดนี้")
        self._discount_value = disc
        self._recalc_totals()

    def _remove_item(self, item: Dict):
        self.cart_items = [x for x in self.cart_items if x is not item]
        self._build_rows()
        self._recalc_totals()

    # ---------- การยืนยัน ----------
    def _confirm_order(self):
        # ตรวจสอบฟิลด์จำเป็น
        if not self.name_edit.text().strip() or not self.phone_edit.text().strip():
            QMessageBox.warning(self, "กรอกข้อมูลไม่ครบ", "กรุณากรอกชื่อและเบอร์โทรศัพท์")
            return

        payload = {
            "username": self.username,
            "buyer": {
                "name": self.name_edit.text().strip(),
                "phone": self.phone_edit.text().strip(),
                "email": self.email_edit.text().strip(),
            },
            "items": self.cart_items,
            "subtotal": self._current_subtotal(),
            "discount": getattr(self, "_discount_value", 0.0),
            "total": max(0.0, self._current_subtotal() - getattr(self, "_discount_value", 0.0)),
            "payment_method": self._payment_text(),
        }
        # ส่งงานให้ฝั่งระบบของคุณ
        if self.on_confirm:
            self.on_confirm(payload)
        else:
            QMessageBox.information(self, "สั่งซื้อสำเร็จ", "บันทึกคำสั่งซื้อเรียบร้อย!")

    def _payment_text(self) -> str:
        for b in self.findChildren(QRadioButton):
            if b.isChecked():
                return b.text()
        return "Unknown"

    def _go_back(self):
        if self.on_cancel:
            self.on_cancel()
        elif self.stacked_widget is not None:
            # กลับหน้า Category ตามค่าเริ่มต้น
            for i in range(self.stacked_widget.count()):
                w = self.stacked_widget.widget(i)
                if w.__class__.__name__ == "Category":
                    self.stacked_widget.setCurrentIndex(i)
                    return
            self.stacked_widget.setCurrentIndex(0)
        else:
            self.close()

    # ---------- BG cover ----------
    def _apply_bg_cover(self):
        if self._bg_pix.isNull():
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

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._apply_bg_cover()

    def showEvent(self, event):
        super().showEvent(event)
        self._apply_bg_cover()


# -------- ทดสอบเดี่ยว --------
if __name__ == "__main__":
    demo_items = [
        {"title": "MARVEL'S SPIDER-MAN 2", "price": 139, "qty": 1, "image": "covers/spidey.jpg"},
        {"title": "THE WITCHER 3 : COMPLETE EDITION", "price": 49, "qty": 2, "image": "covers/witcher3.jpg"},
        {"title": "HOGWARTS LEGACY: DELUXE", "price": 59, "qty": 1, "image": "covers/hogwarts.jpg"},
    ]

    def _confirm(payload):
        print("CONFIRM:", payload)

    app = QApplication(sys.argv)
    w = CheckoutPage(demo_items, username="FolkDev", on_confirm=_confirm)
    w.resize(1280, 800)
    w.show()
    sys.exit(app.exec())
