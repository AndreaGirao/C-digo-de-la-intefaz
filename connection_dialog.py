
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QComboBox,
    QMessageBox
)

from PyQt6.QtCore import Qt

from communication.ble_worker import BLEWorker


class ConnectionDialog(QDialog):

    def __init__(self, ble_worker, parent=None):
        super().__init__(parent)

        self.ble_worker = ble_worker
        self.selected_address = None

        self.setWindowTitle("Conexión Bluetooth BLE")
        self.setFixedSize(480, 300)

        self.setStyleSheet("""
            QDialog {
                background-color: #101820;
                color: #EAF0F6;
            }

            QLabel {
                background-color: transparent;
                color: #EAF0F6;
                font-size: 13px;
            }

            QComboBox {
                background-color: #1B2935;
                color: #EAF0F6;
                padding: 9px;
                border: 1px solid #34495E;
                border-radius: 5px;
            }

            QPushButton {
                background-color: #2471A3;
                color: white;
                padding: 9px;
                border: none;
                border-radius: 5px;
            }

            QPushButton:hover {
                background-color: #3498DB;
            }
        """)

        self.create_interface()
        self.connect_signals()

    def create_interface(self):

        layout = QVBoxLayout(self)

        title = QLabel("DISPOSITIVOS BLUETOOTH")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.status_label = QLabel("Estado: Bluetooth preparado")

        self.device_combo = QComboBox()
        self.device_combo.addItem(
            "Selecciona un dispositivo BLE"
        )

        buttons_layout = QHBoxLayout()

        self.scan_button = QPushButton("Buscar dispositivos")
        self.connect_button = QPushButton("Conectar")

        buttons_layout.addWidget(self.scan_button)
        buttons_layout.addWidget(self.connect_button)

        layout.addWidget(title)
        layout.addWidget(self.status_label)
        layout.addWidget(self.device_combo)
        layout.addLayout(buttons_layout)

    def connect_signals(self):

        self.scan_button.clicked.connect(
            self.ble_worker.scan_devices
        )

        self.connect_button.clicked.connect(
            self.connect_selected_device
        )

        self.ble_worker.devices_found.connect(
            self.show_devices
        )

        self.ble_worker.connection_status.connect(
            self.status_label.setText
        )

        self.ble_worker.connected.connect(
            self.on_connected
        )

        self.ble_worker.error.connect(
            self.show_error
        )

    def show_devices(self, devices):

        self.device_combo.clear()

        for device in devices:

            text = (
                f"{device['name']} | "
                f"{device['address']} | "
                f"RSSI: {device['rssi']} dBm"
            )

            self.device_combo.addItem(
                text,
                device["address"]
            )

        if not devices:
            self.device_combo.addItem(
                "No se encontraron dispositivos"
            )

    def connect_selected_device(self):

        address = self.device_combo.currentData()

        if not address:
            QMessageBox.warning(
                self,
                "Aviso",
                "Primero selecciona un dispositivo BLE."
            )
            return

        self.ble_worker.connect_device(address)

    def on_connected(self, address):

        self.selected_address = address

        QMessageBox.information(
            self,
            "Conexión exitosa",
            f"Dispositivo conectado:\n{address}"
        )

        self.accept()

    def show_error(self, message):

        QMessageBox.warning(
            self,
            "Error Bluetooth",
            message
        )
