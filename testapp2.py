from PyQt6.QtCore import QCoreApplication
from PyQt6.QtWidgets import QApplication, QWidget, QPushButton, QVBoxLayout


class MainWindow(QWidget):  # ออกแบบหน้าต่าง
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ร้านขายเกม")

        # layout
        vbox = QVBoxLayout(self)
        self.setLayout(vbox)

        # button widget
        btn1 = QPushButton("เกมที่ 1")
        btn2 = QPushButton("เกมที่ 2")
        btn3 = QPushButton("เกมที่ 3")

        # เพิ่มปุ่มลง layout
        vbox.addWidget(btn1)
        vbox.addWidget(btn2)
        vbox.addWidget(btn3)


# ตรวจสอบ instance ของแอป
app = QCoreApplication.instance()
if app is None:
    app = QApplication([])

window = MainWindow()
window.show()
app.exec()
