# checkout.py

import sys
import os
import random
import time
from dataclasses import dataclass
from typing import Optional

from PyQt6.QtWidgets import (
    QApplication, QWidget, QLabel, QPushButton, QVBoxLayout, QHBoxLayout,
    QFrame, QGraphicsDropShadowEffect, QSizePolicy, QButtonGroup,
    QCheckBox, QMessageBox, QSpacerItem, QScrollArea, QFileDialog, QLineEdit
)
from PyQt6.QtGui import QFont, QPixmap, QColor, QKeyEvent
from PyQt6.QtCore import Qt

from history import PurchaseHistory   # หน้าแสดงประวัติ
from db_helper import StoreDB         # ใช้งานจริงควรส่งอินสแตนซ์เข้ามา

# ---------- Static QR paths ----------
PROMPTPAY_QR_PATH_DEFAULT = "picapp/promptpay.jpg"
TRUEMONEY_QR_PATH_DEFAULT = "picapp/wallet.jpg"

SHOW_RECEIVE_WALLET_WHEN_TM = False
RECEIVE_WALLET_QR_PATH_DEFAULT = None
RECEIVE_WALLET_TEXT_DEFAULT  = None

# ---------- Theme ----------
PANEL           = "#151B28"
PANEL_BR        = "rgba(203,174,255,0.18)"
TEXT            = "#F3F4F6"
TEXT_MUTED      = "#C9D1E3"
ACCENT          = "#9D7BFF"
ACCENT_DARK     = "#7C4DFF"
ACCENT_SOFT     = "#B995FF"

APP_STYLES = f"""
* {{
    font-family: "Kanit", "Noto Sans Thai", "Segoe UI", system-ui, -apple-system, sans-serif;
    font-size: 14px;
}}
QWidget {{ background: transparent; color: {TEXT}; }}
QFrame[p="panel"] {{
    background: {PANEL};
    border: 1px solid {PANEL_BR};
    border-radius: 14px;
}}
QPushButton[p="primary"] {{
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 {ACCENT}, stop:1 {ACCENT_DARK});
    color: #fff; border-radius: 12px; border: 0; padding: 14px 18px;
    font-weight: 800; font-size: 15px;
}}
QPushButton[p="back"] {{
    background: rgba(255,255,255,0.10);
    color: #EDE9FE; border: 1px solid rgba(255,255,255,0.18);
    border-radius: 10px; padding: 10px 14px; font-weight: 800;
}}
QPushButton[p="back"]:hover {{ background: rgba(255,255,255,0.18); }}
QCheckBox::indicator {{ width: 18px; height: 18px; }}
QCheckBox::indicator:unchecked {{
    border: 2px solid rgba(255,255,255,0.35); border-radius: 4px; background: transparent;
}}
QCheckBox::indicator:checked {{
    border: 2px solid {ACCENT}; background: {ACCENT}; border-radius: 4px;
}}
"""

# ---------- Order model ----------
@dataclass
class OrderInfo:
    order_id: str
    method: str            # "PROMPTPAY" | "TRUEMONEY"
    amount: float
    reference: str


# ---------- Payment Method Card ----------
class MethodTile(QPushButton):
    def __init__(self, logo_path: Optional[str], title: str, subtext: str, tooltip: str = "", parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(158)
        self.setMinimumWidth(320)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setToolTip(tooltip or title)

        self.setStyleSheet(f"""
            MethodTile {{
                background: #FFFFFF;
                border: 2px solid rgba(17,24,39,0.12);
                border-radius: 14px;
                padding: 0px;
                color: #0F172A;
            }}
            MethodTile:hover {{ border: 2px solid {ACCENT_SOFT}; }}
            MethodTile:focus  {{ border: 2px solid {ACCENT}; }}
            MethodTile:checked {{
                border: 3px solid {ACCENT};
                box-shadow: 0 0 0 3px rgba(157,123,255,0.18);
            }}
        """)
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(18)
        shadow.setOffset(0, 8)
        shadow.setColor(QColor(0, 0, 0, 40))
        self.setGraphicsEffect(shadow)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        logo_wrap = QFrame()
        logo_wrap.setStyleSheet("QFrame{background:#FFFFFF; border-top-left-radius:14px; border-top-right-radius:14px;}")
        lyt_logo = QHBoxLayout(logo_wrap); lyt_logo.setContentsMargins(14, 14, 14, 10)
        self.logo = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        if logo_path:
            pm = QPixmap(logo_path)
            if not pm.isNull():
                self.logo.setPixmap(pm.scaled(180, 54, Qt.AspectRatioMode.KeepAspectRatio,
                                              Qt.TransformationMode.SmoothTransformation))
            else:
                self.logo.setText("LOGO")
        lyt_logo.addWidget(self.logo, 1)
        root.addWidget(logo_wrap)

        root.addWidget(self._separator())

        title_wrap = QFrame(); title_wrap.setStyleSheet("QFrame{background:#FFFFFF;}")
        lyt_title = QHBoxLayout(title_wrap); lyt_title.setContentsMargins(16, 8, 16, 8)
        lbl_title = QLabel(title); lbl_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_title.setStyleSheet("font-weight:900; color:#111827; font-size:15px;")
        lyt_title.addWidget(lbl_title, 1)
        root.addWidget(title_wrap)

        root.addWidget(self._separator())

        sub_wrap = QFrame()
        sub_wrap.setStyleSheet("QFrame{background:#FFFFFF; border-bottom-left-radius:14px; border-bottom-right-radius:14px;}")
        lyt_sub = QHBoxLayout(sub_wrap); lyt_sub.setContentsMargins(16, 8, 16, 12)
        lbl_sub = QLabel(subtext); lbl_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_sub.setStyleSheet("color:#374151; font-size:13px;")
        lyt_sub.addWidget(lbl_sub, 1)
        root.addWidget(sub_wrap)

        self.badge = QLabel("✓", self)
        self.badge.setFixedSize(26, 26)
        self.badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.badge.setStyleSheet("QLabel { background: #22C55E; color:#FFFFFF; border-radius:13px; font-weight:900; }")
        self.badge.hide()
        self.toggled.connect(lambda on: self.badge.setVisible(on))

    def _separator(self):
        line = QFrame(); line.setFixedHeight(1)
        line.setStyleSheet("QFrame{background: rgba(17,24,39,0.08);}")
        return line

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.badge.move(self.width() - self.badge.width() - 10, 10)

    def keyPressEvent(self, e: QKeyEvent):
        if e.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.toggle(); e.accept(); return
        super().keyPressEvent(e)


# ---------- Checkout ----------
class PaymentCheckout(QWidget):
    def __init__(
        self,
        stacked_widget=None,
        back_index: Optional[int] = None,
        on_back: Optional[callable] = None,
        product_title: str = "สินค้า",
        product_price: int = 0,
        product_cover: Optional[str] = None,
        product_desc: Optional[str] = None,
        background_path: Optional[str] = "picapp/bg1.png",
        # QR defaults
        promptpay_qr_path: Optional[str] = PROMPTPAY_QR_PATH_DEFAULT,
        truemoney_qr_path: Optional[str] = TRUEMONEY_QR_PATH_DEFAULT,
        # optional: shop receive wallet QR
        show_receive_wallet_qr_when_truemoney: bool = SHOW_RECEIVE_WALLET_WHEN_TM,
        wallet_receive_qr_path: Optional[str] = RECEIVE_WALLET_QR_PATH_DEFAULT,
        wallet_receive_text: Optional[str] = RECEIVE_WALLET_TEXT_DEFAULT,
        # backend hooks
        create_order_cb=None,
        check_status_cb=None,
        mark_paid_cb=None,
        # DB & user context
        db: Optional[StoreDB] = None,
        username: str = "Guest",
        platform: str = "Steam",   # Steam | EA | ROV | Valorant
    ):
        super().__init__()
        self.stacked_widget = stacked_widget
        self.back_index = back_index
        self.on_back = on_back

        self._prod_title = product_title
        self._prod_price = product_price
        self._prod_cover = product_cover
        self._prod_desc  = product_desc
        self._bg_path = background_path

        self.promptpay_qr_path = promptpay_qr_path
        self.truemoney_qr_path = truemoney_qr_path
        self.show_receive_wallet_qr_when_truemoney = show_receive_wallet_qr_when_truemoney
        self.wallet_receive_qr_path = wallet_receive_qr_path
        self.wallet_receive_text = wallet_receive_text

        self.create_order_cb = create_order_cb
        self.check_status_cb = check_status_cb
        self.mark_paid_cb = mark_paid_cb

        self.db: Optional[StoreDB] = db
        self.username = username or "Guest"
        self.platform = platform or "Steam"

        self.current_order: Optional[OrderInfo] = None
        self._pending_logged = False
        self._db_order_id: Optional[int] = None       # ★ order_id ของแถวในตาราง orders

        self.setWindowTitle("FOLKGAMESTORE - Checkout")
        self.setStyleSheet(APP_STYLES)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        # ----- Background -----
        self._bg_label = QLabel(self); self._bg_label.lower()
        self._bg_pix = QPixmap(self._bg_path) if self._bg_path and os.path.exists(self._bg_path) else None

        # ----- Foreground layout -----
        root = QVBoxLayout(self); root.setContentsMargins(18, 18, 18, 18); root.setSpacing(16)

        # Header
        head = QHBoxLayout(); head.setSpacing(10)
        self.back_btn = QPushButton("← back"); self.back_btn.setProperty("p", "back"); self.back_btn.clicked.connect(self.go_back)
        head.addWidget(self.back_btn, 0, Qt.AlignmentFlag.AlignLeft)
        title = QLabel("ชำระเงิน"); title.setFont(QFont("Kanit", 28, QFont.Weight.Black)); title.setStyleSheet(f"color:{ACCENT_SOFT};")
        head.addWidget(title, 0, Qt.AlignmentFlag.AlignLeft); head.addStretch(1)
        root.addLayout(head)

        # Two columns
        two = QHBoxLayout(); two.setSpacing(18); root.addLayout(two, 1)

        # ===== Left (สินค้า + ช่องทางชำระ) =====
        left = QVBoxLayout(); left.setSpacing(16); two.addLayout(left, 2)
        prod = QFrame(); prod.setProperty("p", "panel")
        pl = QVBoxLayout(prod); pl.setContentsMargins(16, 16, 16, 16); pl.setSpacing(12)
        prod_t = QLabel("สินค้าที่เลือก"); prod_t.setStyleSheet("color:#E7EAF0; font-weight:900; font-size:15px;")
        pl.addWidget(prod_t)
        row = QHBoxLayout(); row.setSpacing(14)
        self.cover_lbl = QLabel(); self.cover_lbl.setFixedSize(84, 84); self.cover_lbl.setStyleSheet("border-radius:10px; background:#0F1422;")
        pm = QPixmap(self._prod_cover or "")
        if not pm.isNull():
            self.cover_lbl.setPixmap(pm.scaled(84, 84, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation))
        row.addWidget(self.cover_lbl)
        info = QVBoxLayout()
        self.name_lbl = QLabel(self._prod_title); self.name_lbl.setStyleSheet("font-weight:800; font-size:15px;")
        self.price_lbl = QLabel(f"{self._prod_price} บาท"); self.price_lbl.setStyleSheet("color:#D6CCFF; font-weight:900; font-size:15px;")
        info.addWidget(self.name_lbl); info.addWidget(self.price_lbl)
        row.addLayout(info, 1); pl.addLayout(row); left.addWidget(prod)

        method_panel = QFrame(); method_panel.setProperty("p", "panel")
        mp = QVBoxLayout(method_panel); mp.setContentsMargins(16, 16, 16, 16); mp.setSpacing(12)
        head_row = QHBoxLayout()
        mt = QLabel("เลือกช่องทางชำระเงิน"); mt.setStyleSheet("color:#E7EAF0; font-weight:900; font-size:15px;")
        hint = QLabel("แตะ/คลิกเพื่อเลือก 1 ช่องทาง"); hint.setStyleSheet(f"color:{TEXT_MUTED};")
        head_row.addWidget(mt); head_row.addStretch(1); head_row.addWidget(hint); mp.addLayout(head_row)
        tiles = QHBoxLayout(); tiles.setSpacing(16); mp.addLayout(tiles)
        self.tile_promptpay = MethodTile("picapp/promptpay.png", "PromptPay", "สแกนจ่าย พร้อมเพย์")
        self.tile_truemoney = MethodTile("picapp/wallet.png", "TrueMoney Wallet", "ชำระด้วยวอลเล็ท")
        tiles.addWidget(self.tile_promptpay, 1); tiles.addWidget(self.tile_truemoney, 1)
        self.methods = QButtonGroup(self); self.methods.setExclusive(True)
        self.methods.addButton(self.tile_promptpay, 1); self.methods.addButton(self.tile_truemoney, 2)
        self.tile_promptpay.setChecked(True)
        self.tile_promptpay.toggled.connect(lambda _: self._hide_payflow())
        self.tile_truemoney.toggled.connect(lambda _: self._hide_payflow())
        left.addWidget(method_panel)
        left.addItem(QSpacerItem(0, 0, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding))

        # ===== Right (รายละเอียด + เงื่อนไข/ยืนยัน) =====
        right = QVBoxLayout(); right.setSpacing(16); two.addLayout(right, 3)
        game_panel = QFrame(); game_panel.setProperty("p", "panel")
        gl = QVBoxLayout(game_panel); gl.setContentsMargins(18, 18, 18, 18); gl.setSpacing(10)
        gtitle = QLabel("รายละเอียดของเกม"); gtitle.setStyleSheet("color:#E7EAF0; font-weight:900; font-size:16px;"); gl.addWidget(gtitle, 0, Qt.AlignmentFlag.AlignTop)
        scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea{background:transparent;} QScrollArea>viewport{background:transparent;}")
        gd_container = QWidget(); gd_layout = QVBoxLayout(gd_container); gd_layout.setContentsMargins(0, 0, 0, 0); gd_layout.setSpacing(0)
        default_desc = ("• เล่นได้โหมดออฟไลน์เท่านั้น\n"
                        "• ใช้บัญชีที่ร้านเตรียมไว้ (อ่านขั้นตอนให้ครบถ้วนก่อนใช้งาน)\n"
                        "• ไม่รองรับการออนไลน์/มัลติเพลเยอร์/ปลดล็อก DLC เพิ่ม\n"
                        "• รองรับ Windows 10/11 64-bit ขึ้นไป\n"
                        "• แนะนำให้อ่านวิธีใช้งานที่หน้า Product ก่อนสั่งซื้อทุกครั้ง")
        self.game_desc_lbl = QLabel(self._prod_desc or default_desc)
        self.game_desc_lbl.setStyleSheet(f"color:{TEXT_MUTED}; font-size:16px; font-weight:500;")
        self.game_desc_lbl.setWordWrap(True); self.game_desc_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        gd_layout.addWidget(self.game_desc_lbl, 0, Qt.AlignmentFlag.AlignTop); gd_layout.addStretch(1)
        scroll.setWidget(gd_container); gl.addWidget(scroll, 1); right.addWidget(game_panel, 3)

        self.detail_panel = QFrame(); self.detail_panel.setProperty("p", "panel")
        dl = QVBoxLayout(self.detail_panel); dl.setContentsMargins(18, 18, 18, 18); dl.setSpacing(12)
        dt = QLabel("รายละเอียดการชำระเงิน"); dt.setStyleSheet("color:#E7EAF0; font-weight:900; font-size:15px;"); dl.addWidget(dt)
        bullet = QLabel("• หลังชำระเงินแล้ว ไม่สามารถขอคืนเงินได้\n"
                        "• โปรดโอนตามยอดที่แสดงในหน้าชำระเงิน ให้เศษทศนิยมตรงตามที่แจ้ง\n"
                        "• หากแนบสลิป/ลิงก์การจ่ายเงิน กรุณาชัดเจนเพื่อให้ตรวจสอบได้เร็วขึ้น\n"
                        "• ระบบจะส่งสินค้าให้ตามวิธี/เงื่อนไขในหน้าสินค้า")
        bullet.setStyleSheet(f"color:{TEXT_MUTED}; font-size:15px;"); bullet.setWordWrap(True); dl.addWidget(bullet)
        self.cb1 = QCheckBox("ฉันยอมรับเงื่อนไขการให้บริการของร้าน และยืนยันคำสั่งซื้อสินค้านี้")
        self.cb2 = QCheckBox("ฉันจะโอนตามยอดที่แสดงในหน้าชำระเงิน ให้เศษทศนิยมตรงตามที่แจ้ง")
        for cb in (self.cb1, self.cb2): cb.setStyleSheet("QCheckBox{color:#E7EAF0; font-size:14.5px;}")
        dl.addWidget(self.cb1); dl.addWidget(self.cb2)
        self.pay_btn = QPushButton("ยืนยันการชำระเงิน"); self.pay_btn.setProperty("p", "primary"); self.pay_btn.clicked.connect(self.confirm_pay)
        dl.addWidget(self.pay_btn)
        right.addWidget(self.detail_panel, 1)

        # ----- Order/QR area -----
        self.payflow_scroll = QScrollArea(); self.payflow_scroll.setWidgetResizable(True); self.payflow_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.payflow_scroll.setStyleSheet("QScrollArea{background:transparent;} QScrollArea>viewport{background:transparent;}"); self.payflow_scroll.hide()
        self.payflow_scroll.setMaximumHeight(360)
        self.payflow_panel = QFrame(); self.payflow_panel.setProperty("p", "panel")
        pf = QVBoxLayout(self.payflow_panel); pf.setContentsMargins(18, 18, 18, 18); pf.setSpacing(12)
        self.order_title = QLabel("คำสั่งซื้อ"); self.order_title.setStyleSheet("font-weight:900; font-size:15px;"); pf.addWidget(self.order_title)
        top_info = QHBoxLayout(); self.lbl_amount = QLabel("ยอดชำระ: -"); top_info.addWidget(self.lbl_amount); top_info.addStretch(1); self.lbl_ref = QLabel("อ้างอิง: -"); top_info.addWidget(self.lbl_ref); pf.addLayout(top_info)

        self.method_wrap = QVBoxLayout(); self.method_wrap.setSpacing(10); pf.addLayout(self.method_wrap)

        self.pp_box = QFrame(); self.pp_box.setProperty("p", "panel"); self.pp_box.hide()
        ppy = QVBoxLayout(self.pp_box); ppy.setContentsMargins(12, 12, 12, 12); ppy.setSpacing(10)
        ppy.addWidget(QLabel("PromptPay — สแกนจ่าย", styleSheet="font-weight:900;"))
        self.pp_qr = QLabel(alignment=Qt.AlignmentFlag.AlignCenter); self.pp_qr.setFixedSize(240, 240)
        self.pp_qr.setStyleSheet("background:rgba(255,255,255,0.06); border-radius:12px;"); ppy.addWidget(self.pp_qr)
        self.method_wrap.addWidget(self.pp_box)

        self.tm_box = QFrame(); self.tm_box.setProperty("p", "panel"); self.tm_box.hide()
        tmy = QVBoxLayout(self.tm_box); tmy.setContentsMargins(12, 12, 12, 12); tmy.setSpacing(10)
        tmy.addWidget(QLabel("TrueMoney Wallet — สแกนจ่าย", styleSheet="font-weight:900;"))
        self.tm_qr = QLabel(alignment=Qt.AlignmentFlag.AlignCenter); self.tm_qr.setFixedSize(240, 240)
        self.tm_qr.setStyleSheet("background:rgba(255,255,255,0.06); border-radius:12px;"); tmy.addWidget(self.tm_qr)
        self.method_wrap.addWidget(self.tm_box)

        self.recv_box = QFrame(); self.recv_box.setProperty("p", "panel"); self.recv_box.hide()
        rcv = QVBoxLayout(self.recv_box); rcv.setContentsMargins(12, 12, 12, 12); rcv.setSpacing(10)
        rcv.addWidget(QLabel("QR รับเงินวอลเล็ทร้าน (ตัวเลือก)", styleSheet="font-weight:900;"))
        self.qr_recv_lbl = QLabel(alignment=Qt.AlignmentFlag.AlignCenter); self.qr_recv_lbl.setFixedSize(200, 200)
        self.qr_recv_lbl.setStyleSheet("background:rgba(255,255,255,0.06); border-radius:12px;"); rcv.addWidget(self.qr_recv_lbl)
        if RECEIVE_WALLET_TEXT_DEFAULT:
            hint_recv = QLabel(RECEIVE_WALLET_TEXT_DEFAULT); hint_recv.setStyleSheet(f"color:{TEXT_MUTED};"); hint_recv.setWordWrap(True); rcv.addWidget(hint_recv)
        self.method_wrap.addWidget(self.recv_box)

        self.tips = QLabel(""); self.tips.setStyleSheet("color:#C9D1E3;"); pf.addWidget(self.tips)

        sl = QHBoxLayout()
        self.slip_path_edit = QLineEdit(); self.slip_path_edit.setReadOnly(True); sl.addWidget(self.slip_path_edit, 1)
        self.btn_pick_slip = QPushButton("อัปโหลดสลิป"); self.btn_pick_slip.setProperty("p", "back"); self.btn_pick_slip.clicked.connect(self.pick_slip); sl.addWidget(self.btn_pick_slip)
        pf.addLayout(sl)

        act = QHBoxLayout()
        self.btn_submit_slip = QPushButton("ส่งสลิปให้ตรวจสอบ"); self.btn_submit_slip.setProperty("p", "primary"); self.btn_submit_slip.clicked.connect(self.submit_slip); act.addWidget(self.btn_submit_slip)
        self.btn_check = QPushButton("ตรวจสถานะ"); self.btn_check.setProperty("p", "back"); self.btn_check.clicked.connect(self.check_status); act.addWidget(self.btn_check)
        pf.addLayout(act)

        self.payflow_scroll.setWidget(self.payflow_panel); right.addWidget(self.payflow_scroll, 3)

    # ----- public -----
    def set_product(self, title: str, price: int, cover_path: Optional[str], desc: Optional[str]):
        self._prod_title, self._prod_price, self._prod_cover, self._prod_desc = title, price, cover_path, desc
        self.name_lbl.setText(title); self.price_lbl.setText(f"{price} บาท")
        if cover_path:
            pm = QPixmap(cover_path)
            if not pm.isNull():
                self.cover_lbl.setPixmap(pm.scaled(84, 84, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation))
        if desc: self.game_desc_lbl.setText(desc)

    # ----- Background cover -----
    def _apply_bg_cover(self):
        if self._bg_pix is None:
            self._bg_label.clear(); self._bg_label.setGeometry(self.rect()); return
        scaled = self._bg_pix.scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
        self._bg_label.setPixmap(scaled); self._bg_label.setGeometry(self.rect())

    def showEvent(self, e): super().showEvent(e); self._apply_bg_cover()
    def resizeEvent(self, e): super().resizeEvent(e); self._apply_bg_cover()

    def _hide_payflow(self):
        self.payflow_scroll.hide(); self.pp_box.hide(); self.tm_box.hide(); self.recv_box.hide()
        self.pp_qr.clear(); self.tm_qr.clear(); self.qr_recv_lbl.clear(); self.tips.setText("")
        if hasattr(self, "detail_panel"): self.detail_panel.show()

    def _toggle_method_sections(self, method: str):
        self.pp_box.setVisible(method == "PROMPTPAY")
        self.tm_box.setVisible(method == "TRUEMONEY")
        show_recv = (method == "TRUEMONEY") and bool(self.show_receive_wallet_qr_when_truemoney) and bool(self.wallet_receive_qr_path)
        self.recv_box.setVisible(show_recv)

    def _set_qr_from_path(self, label: QLabel, path: Optional[str], size: int = 240) -> bool:
        if path:
            pm = QPixmap(path)
            if not pm.isNull():
                label.setPixmap(pm.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
                return True
        label.clear(); return False

    # --- Back logic ---
    def go_back(self):
        if callable(self.on_back): self.on_back(); return
        if self.stacked_widget is not None and self.back_index is not None:
            try: self.stacked_widget.setCurrentIndex(self.back_index); return
            except Exception: pass
        self.close()

    def keyPressEvent(self, e: QKeyEvent):
        if e.key() == Qt.Key.Key_Escape: self.go_back(); return
        super().keyPressEvent(e)

    # ----- helper: INSERT order & return order_id -----
    def _insert_order_and_get_id(self, status: str, extra_info: str = "") -> Optional[int]:
        """
        บันทึกออเดอร์ลง DB และคืนค่า rowid (order_id ในตาราง orders)
        ใช้ครั้งเดียวตอนยืนยัน เพื่อให้เรามี self._db_order_id สำหรับผูกสลิป/อัปเดตสถานะ
        """
        if not self.db or not hasattr(self.db, "add_order"): return None
        if not self.current_order: return None

        paid_amount = round(self.current_order.amount, 2)
        info_lines = [f"OrderID:{self.current_order.order_id}", f"Ref:{self.current_order.reference}", f"Method:{self.current_order.method}"]
        if extra_info: info_lines.append(extra_info)
        info_text = " | ".join(info_lines)
        try:
            rowid = self.db.add_order(self.username, self.platform, self._prod_title, paid_amount, status=status, info=info_text)
            return rowid
        except Exception as e:
            QMessageBox.warning(self, "บันทึกประวัติล้มเหลว", f"ไม่สามารถบันทึกประวัติลงฐานข้อมูลได้:\n{e}")
            return None

    # ----- Main confirm flow -----
    def confirm_pay(self):
        if not (self.cb1.isChecked() and self.cb2.isChecked()):
            QMessageBox.warning(self, "ยังดำเนินการไม่ครบ", "กรุณาติ๊กยอมรับเงื่อนไขก่อนดำเนินการชำระเงิน")
            return

        method_id = self.methods.checkedId() if hasattr(self, "methods") else 1
        method = "PROMPTPAY" if method_id == 1 else "TRUEMONEY"

        satang = random.randint(11, 89) / 100.0
        amount = float(self._prod_price) + satang

        # สร้างคำสั่งซื้อ (mock ถ้าไม่ส่ง callback)
        if callable(self.create_order_cb):
            try:
                order = self.create_order_cb(self._prod_title, amount, method, satang)
            except Exception as e:
                QMessageBox.critical(self, "สร้างคำสั่งซื้อไม่สำเร็จ", str(e)); return
        else:
            order = OrderInfo(order_id=f"DEMO-{random.randint(100000,999999)}",
                              method=method, amount=amount,
                              reference=f"REF-{random.randint(1000,9999)}")

        self.current_order = order
        self.order_title.setText(f"คำสั่งซื้อ #{order.order_id}")
        self.lbl_amount.setText(f"ยอดชำระ: {order.amount:.2f} บาท")
        self.lbl_ref.setText(f"อ้างอิง: {order.reference}")

        # INSERT 'pending' 1 ครั้ง แล้วจำ order_id ไว้
        if not self._pending_logged:
            rowid = self._insert_order_and_get_id(status="pending")
            if rowid:
                self._db_order_id = rowid
                self._pending_logged = True

        if hasattr(self, "detail_panel"): self.detail_panel.hide()
        self.payflow_scroll.show()
        self._toggle_method_sections(order.method)

        # Render QR
        if order.method == "PROMPTPAY":
            ok = self._set_qr_from_path(self.pp_qr, self.promptpay_qr_path, size=240)
            if not ok: QMessageBox.warning(self, "ไม่พบรูป QR", "ไม่พบไฟล์ PromptPay QR ที่กำหนดไว้")
            self.tips.setText("สแกน PromptPay แล้วโอนตามยอดให้ตรงทศนิยม จากนั้นอัปโหลดสลิป")
        else:
            ok = self._set_qr_from_path(self.tm_qr, self.truemoney_qr_path, size=240)
            if not ok: QMessageBox.warning(self, "ไม่พบรูป QR", "ไม่พบไฟล์ TrueMoney QR ที่กำหนดไว้")
            self.tips.setText("เปิดวอลเล็ท/สแกน QR แล้วชำระ จากนั้นอัปโหลดสลิป")
            if self.recv_box.isVisible() and self.wallet_receive_qr_path:
                _ = self._set_qr_from_path(self.qr_recv_lbl, self.wallet_receive_qr_path, size=200)

    # ----- Slip / Status -----
    def pick_slip(self):
        path, _ = QFileDialog.getOpenFileName(self, "เลือกสลิป", "", "Images (*.png *.jpg *.jpeg *.webp)")
        if path: self.slip_path_edit.setText(path)

    def submit_slip(self):
        if not self.current_order:
            QMessageBox.warning(self, "ยังไม่มีคำสั่งซื้อ", "กรุณากดยืนยันการชำระเงินเพื่อสร้างคำสั่งซื้อก่อน"); return
        if not self.slip_path_edit.text():
            QMessageBox.warning(self, "ยังไม่แนบสลิป", "กรุณาอัปโหลดสลิปก่อนส่งตรวจ"); return

        # กันพลาด: ยังไม่ insert orders? → insert และจำ order_id
        if not self._pending_logged or not self._db_order_id:
            rowid = self._insert_order_and_get_id(status="pending", extra_info=f"Slip:{self.slip_path_edit.text()}")
            if not rowid:
                self.tips.setText("บันทึกคำสั่งซื้อไม่สำเร็จ • กรุณาลองใหม่"); return
            self._db_order_id = rowid; self._pending_logged = True

        # คัดลอกไฟล์สลิปไป slips/
        try:
            os.makedirs("slips", exist_ok=True)
            src = self.slip_path_edit.text()
            ext = os.path.splitext(src)[1].lower() or ".png"
            safe_oid = str(self.current_order.order_id).replace(":", "_").replace("/", "_")
            dst = os.path.abspath(os.path.join("slips", f"{safe_oid}_{int(time.time())}{ext}"))
            from shutil import copyfile
            copyfile(src, dst)
        except Exception as e:
            QMessageBox.critical(self, "คัดลอกไฟล์สลิปล้มเหลว", str(e)); return

        # บันทึกพาธสลิปแบบผูก order_id โดยตรง
        try:
            if self.db and hasattr(self.db, "save_slip"):
                self.db.save_slip(self._db_order_id, dst)
            # แนบลง orders.info ด้วย (สะดวกตอนค้นยิบย่อย)
            if self.db and hasattr(self.db, "conn"):
                self.db.conn.execute("""
                    UPDATE orders SET info =
                        CASE WHEN info IS NULL OR info='' THEN ?
                             ELSE info || ' | ' || ?
                        END
                    WHERE id=?
                """, (f"Slip:{dst}", f"Slip:{dst}", self._db_order_id))
                self.db.conn.commit()
        except Exception as e:
            QMessageBox.critical(self, "บันทึกสลิปล้มเหลว", str(e)); return

        # แจ้งผล (ไม่ mark paid อัตโนมัติ)
        if callable(self.mark_paid_cb):
            try:
                ok = self.mark_paid_cb(self.current_order.order_id, dst)
            except Exception as e:
                self.tips.setText("ส่งสลิปไม่สำเร็จ • กรุณาลองใหม่"); QMessageBox.critical(self, "ส่งสลิปล้มเหลว", str(e)); return
            self.tips.setText("ส่งสลิปแล้ว • ระบบกำลังตรวจสอบ" if ok else "ส่งสลิปไม่สำเร็จ • กรุณาลองใหม่")
        else:
            self.tips.setText("อัปโหลดสลิปแล้ว (บันทึกในระบบเรียบร้อย)")

    # ----- เปิดหน้า History -----
    def open_history(self):
        if self.stacked_widget is None:
            page = PurchaseHistory(username=self.username, db=self.db, background_path=self._bg_path or "picapp/bg1.png")
            page.resize(1200, 720); page.show()
            if not hasattr(self, "_popups"): self._popups = []; self._popups.append(page); return
        page = PurchaseHistory(self.stacked_widget, self.username, self.db, self._bg_path or "picapp/bg1.png")
        self.stacked_widget.addWidget(page); self.stacked_widget.setCurrentWidget(page)

    def check_status(self):
        if not self.current_order:
            self.tips.setText("กรุณาสร้างคำสั่งซื้อก่อน"); return

        status = "pending"
        if callable(self.check_status_cb):
            try: status = self.check_status_cb(self.current_order.order_id)
            except Exception as e: self.tips.setText(f"ตรวจสถานะล้มเหลว: {e}"); self.open_history(); return
        else:
            # mock: อย่าให้เป็น paid ง่าย ๆ ถ้าไม่ต้องการ
            status = random.choice(["pending", "pending", "failed"])

        if status == "paid":
            # อัปเดตแถวเดิมเป็น paid (ไม่ INSERT ใหม่)
            if self.db and hasattr(self.db, "update_order_status") and self._db_order_id:
                try: self.db.update_order_status(self._db_order_id, "paid")
                except Exception: pass
            self.tips.setText("ชำระสำเร็จ • กำลังไปยังหน้าประวัติการซื้อ…")
            self.open_history()
        elif status == "failed":
            self.tips.setText("ชำระไม่สำเร็จ • กำลังไปยังหน้าประวัติการซื้อ…"); self.open_history()
        else:
            self.tips.setText("ยังรอตรวจสอบ • กำลังไปยังหน้าประวัติการซื้อ…"); self.open_history()

    def after_paid_success(self):
        # เผื่อเรียกใช้นอก flow นี้
        if self.db and self._db_order_id:
            try: self.db.update_order_status(self._db_order_id, "paid")
            except Exception: pass
        self.go_back()


# ---------- Standalone test ----------
if __name__ == "__main__":
    app = QApplication(sys.argv)
    # ทดสอบแบบสแตนด์อโลน ให้ชี้ DB จริงเวลารวมระบบ
    db = StoreDB("folkgamestore.db")
    w = PaymentCheckout(
        product_title="ตัวอย่างเกม",
        product_price=149,
        product_cover="covers/spidey.jpg",
        product_desc="• เขต: TH/SG\n• Rank: Gold 1\n• Login: พร้อมอีเมลสำรอง\n• เปลี่ยนรหัสได้",
        background_path="picapp/bg1.png",
        promptpay_qr_path=PROMPTPAY_QR_PATH_DEFAULT,
        truemoney_qr_path=TRUEMONEY_QR_PATH_DEFAULT,
        show_receive_wallet_qr_when_truemoney=SHOW_RECEIVE_WALLET_WHEN_TM,
        wallet_receive_qr_path=RECEIVE_WALLET_QR_PATH_DEFAULT,
        db=db,           # ★ ใช้งานจริงควรส่ง StoreDB ตัวเดียวกับ AdminPanel
        username="FolkDev",
        platform="Steam",
    )
    w.resize(1280, 780); w.show()
    sys.exit(app.exec())
