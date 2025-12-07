from PyQt6.QtWidgets import QApplication, QLabel
from PyQt6.QtGui import QPixmap
import sys

app = QApplication(sys.argv)
label = QLabel()
pixmap = QPixmap("picapp/logo.png")
print("โหลดรูปสำเร็จไหม:", not pixmap.isNull())
label.setPixmap(pixmap)
label.show()
sys.exit(app.exec())