
import sys
import csv
import math
import random
from datetime import datetime

import pyqtgraph as pg

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QLabel, QPushButton,
    QVBoxLayout, QHBoxLayout, QGridLayout, QStackedWidget,
    QFileDialog, QMessageBox, QFrame, QTableWidget,
    QTableWidgetItem, QHeaderView
)

from communication.ble_worker import BLEWorker
from connection_dialog import ConnectionDialog

class PPGInterface(QMainWindow):

    def __init__(self):
        super().__init__()

        self.setWindowTitle("Estación PPG Multiespectral")
        self.setMinimumSize(1250, 800)

        self.running = False
        self.sample_number = 0
        self.max_points = 300

        self.time_data = []
        self.signal_data = {
            660: [], 730: [], 850: [], 940: []
        }

        self.sessions = []

        self.setStyleSheet("""
            QMainWindow, QWidget {
                background-color: #101820;
                color: #EAF0F6;
                font-family: Arial;
                font-size: 13px;
            }

            QLabel {
                background-color: transparent;
                color: #EAF0F6;
            }

            QFrame#sidebar {
                background-color: #17232E;
                border: none;
            }

            QFrame#panel {
                background-color: #1B2935;
                border: 1px solid #304354;
                border-radius: 10px;
            }

            QLabel#title {
                font-size: 23px;
                font-weight: bold;
                color: white;
            }

            QLabel#subtitle {
                color: #AAB9C7;
                font-size: 12px;
            }

            QLabel#metric {
                font-size: 22px;
                font-weight: bold;
                color: white;
            }

            QPushButton {
                background-color: #2379B9;
                color: white;
                border: none;
                border-radius: 6px;
                padding: 10px;
                font-weight: bold;
            }

            QPushButton:hover {
                background-color: #3195D8;
            }

            QPushButton:disabled {
                background-color: #46535D;
                color: #AAB2B8;
            }

            QPushButton#nav {
                background-color: transparent;
                color: #C6D2DC;
                text-align: left;
                padding: 13px;
                border-radius: 6px;
            }

            QPushButton#nav:hover,
            QPushButton#nav:checked {
                background-color: #28445A;
                color: white;
            }

            QPushButton#stop {
                background-color: #B83B43;
            }

            QTableWidget {
                background-color: #1B2935;
                gridline-color: #304354;
                border: 1px solid #304354;
            }

            QHeaderView::section {
                background-color: #243746;
                color: white;
                padding: 8px;
                border: none;
            }
        """)

        # Inicializar Bluetooth BLE
        self.ble_worker = BLEWorker()
        self.ble_worker.start()

        # Conectar señales Bluetooth
        self.ble_worker.connected.connect(self.on_ble_connected)
        self.ble_worker.disconnected.connect(self.on_ble_disconnected)
        self.ble_worker.connection_status.connect(self.update_ble_status)
        self.ble_worker.error.connect(self.show_ble_error)
        self.ble_worker.notification_received.connect(
            self.receive_ble_data
        )

        # Construir interfaz
        self.build_interface()

        # Temporizador para actualización de datos
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_data)

    def receive_ble_data(self, data):
        print("\n========== DATOS RECIBIDOS BLE ==========")
        print("Datos en bytes:", data)
        print("Datos en hexadecimal:", data.hex())
        print("Tamaño del paquete:", len(data), "bytes")
        print("=========================================")
        
    def build_interface(self):

        central = QWidget()
        self.setCentralWidget(central)

        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # MENU LATERAL
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(220)

        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(15, 22, 15, 20)
        side_layout.setSpacing(10)

        logo = QLabel("PPG\nMULTIESPECTRAL")
        logo.setStyleSheet(
            "font-size: 19px; font-weight: bold; color: #58A6E7;"
        )
        side_layout.addWidget(logo)

        side_layout.addSpacing(25)

        self.stack = QStackedWidget()

        self.nav_buttons = []

        sections = [
            ("Inicio", 0),
            ("Monitoreo", 1),
            ("Registros", 2),
            ("Configuración", 3)
        ]

        for name, index in sections:
            button = QPushButton(name)
            button.setObjectName("nav")
            button.setCheckable(True)
            button.clicked.connect(
                lambda checked, i=index: self.change_page(i)
            )
            side_layout.addWidget(button)
            self.nav_buttons.append(button)

        side_layout.addStretch()

        version = QLabel("Versión 1.0\nModo de prueba")
        version.setStyleSheet("color: #8293A2;")
        side_layout.addWidget(version)

        root.addWidget(sidebar)

        # CONTENIDO
        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(22, 20, 22, 20)

                # BARRA DE CONEXIÓN BLUETOOTH
        connection_layout = QHBoxLayout()

        self.connection_label = QLabel(
            "● ESP32-S3: NO CONECTADO"
        )

        self.connection_label.setStyleSheet(
            "color: #E5A34B; font-weight: bold;"
        )

        self.bluetooth_button = QPushButton(
            "BUSCAR / CONECTAR BLE"
        )

        self.bluetooth_button.clicked.connect(
            self.open_connection_dialog
        )

        self.disconnect_button = QPushButton(
            "DESCONECTAR"
        )

        self.disconnect_button.setObjectName("stop")
        self.disconnect_button.setEnabled(False)

        self.disconnect_button.clicked.connect(
            self.disconnect_ble
        )

        connection_layout.addWidget(self.connection_label)
        connection_layout.addStretch()
        connection_layout.addWidget(self.bluetooth_button)
        connection_layout.addWidget(self.disconnect_button)

        content_layout.addLayout(connection_layout)

        self.stack.addWidget(self.create_home_page())
        self.stack.addWidget(self.create_monitor_page())
        self.stack.addWidget(self.create_records_page())
        self.stack.addWidget(self.create_settings_page())

        content_layout.addWidget(self.stack)

        root.addWidget(content, 1)

        self.change_page(0)

    def create_heading(self, title, subtitle):

        layout = QVBoxLayout()

        heading = QLabel(title)
        heading.setStyleSheet(
            "font-size: 23px; font-weight: bold; color: white;"
        )

        description = QLabel(subtitle)
        description.setStyleSheet("color: #AAB9C7;")

        layout.addWidget(heading)
        layout.addWidget(description)

        return layout

    def create_panel(self, title, description):

        panel = QFrame()
        panel.setObjectName("panel")

        layout = QVBoxLayout(panel)

        name = QLabel(title)
        name.setStyleSheet(
            "font-size: 16px; font-weight: bold;"
        )

        detail = QLabel(description)
        detail.setWordWrap(True)
        detail.setStyleSheet("color: #AAB9C7;")

        layout.addWidget(name)
        layout.addWidget(detail)

        return panel

    def create_metric(self, layout, column, name, initial):

        panel = QFrame()
        panel.setObjectName("panel")

        panel_layout = QVBoxLayout(panel)

        title = QLabel(name)
        title.setStyleSheet("color: #AAB9C7; font-size: 11px;")

        value = QLabel(initial)
        value.setObjectName("metric")

        panel_layout.addWidget(title)
        panel_layout.addWidget(value)

        layout.addWidget(panel, 0, column)

        return value

    def create_home_page(self):

        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(18)

        layout.addLayout(self.create_heading(
            "Panel principal",
            "Resumen general de la Estación PPG Multiespectral"
        ))

        metrics = QGridLayout()
        metrics.setSpacing(12)

        self.home_connection = self.create_metric(
            metrics, 0, "CONEXIÓN", "Desconectado"
        )

        self.home_acquisition = self.create_metric(
            metrics, 1, "ADQUISICIÓN", "Detenida"
        )

        self.home_quality = self.create_metric(
            metrics, 2, "CALIDAD DE SEÑAL", "Sin datos"
        )

        layout.addLayout(metrics)

        layout.addWidget(self.create_panel(
            "Sistema de adquisición",
            "La aplicación está preparada para visualizar las señales "
            "PPG correspondientes a 660, 730, 850 y 940 nm."
        ))

        layout.addWidget(self.create_panel(
            "Estado del proyecto",
            "Actualmente se utiliza generación de datos simulados. "
            "La conexión Bluetooth con el ESP32-S3 se incorporará "
            "cuando estén definidos los parámetros de comunicación."
        ))

        layout.addWidget(self.create_panel(
            "Recomendación",
            "Antes de realizar una medición, se deberá verificar "
            "la conexión del dispositivo, la estabilidad de la señal "
            "y la correcta colocación del sensor."
        ))

        layout.addStretch()

        return page

    def create_monitor_page(self):

        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(12)

        layout.addLayout(self.create_heading(
            "Monitoreo de señales",
            "Visualización de las cuatro longitudes de onda"
        ))

        metrics = QGridLayout()
        metrics.setSpacing(10)

        self.quality_value = self.create_metric(
            metrics, 0, "CALIDAD", "SIN DATOS"
        )

        self.force_value = self.create_metric(
            metrics, 1, "FUERZA", "-- N"
        )

        self.temperature_value = self.create_metric(
            metrics, 2, "TEMPERATURA", "-- °C"
        )


        layout.addLayout(metrics)

        graph_layout = QGridLayout()
        graph_layout.setSpacing(10)

        self.curves = {}
        self.graphs = {}

        colors = {
            660: "#F05B5B",
            730: "#E6A23C",
            850: "#42B883",
            940: "#4A9EFF"
        }

        for index, wavelength in enumerate([660, 730, 850, 940]):

            plot = pg.PlotWidget()
            plot.setBackground("#1B2935")
            plot.showGrid(x=True, y=True, alpha=0.25)
            plot.setTitle(
                f"PPG - {wavelength} nm",
                color="white",
                size="11pt"
            )
            plot.setLabel("left", "Amplitud (u.a.)")
            plot.setLabel("bottom", "Tiempo (s)")
            plot.getAxis("left").setTextPen("#D8E1E8")
            plot.getAxis("bottom").setTextPen("#D8E1E8")

            self.curves[wavelength] = plot.plot(
                pen=pg.mkPen(colors[wavelength], width=2)
            )

            self.graphs[wavelength] = plot

            graph_layout.addWidget(
                plot, index // 2, index % 2
            )

        layout.addLayout(graph_layout, 1)

        controls = QHBoxLayout()

        self.start_button = QPushButton("INICIAR ADQUISICIÓN")
        self.start_button.clicked.connect(self.start_acquisition)

        self.stop_button = QPushButton("DETENER")
        self.stop_button.setObjectName("stop")
        self.stop_button.setEnabled(False)
        self.stop_button.clicked.connect(self.stop_acquisition)

        self.export_button = QPushButton("EXPORTAR CSV")
        self.export_button.clicked.connect(self.export_csv)

        controls.addWidget(self.start_button)
        controls.addWidget(self.stop_button)
        controls.addWidget(self.export_button)
        controls.addStretch()

        layout.addLayout(controls)

        self.simulation_label = QLabel(
            "MODO DE PRUEBA: datos simulados, no mediciones reales."
        )
        self.simulation_label.setStyleSheet("color: #E5A34B;")
        layout.addWidget(self.simulation_label)

        return page

    def create_records_page(self):

        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(15)

        layout.addLayout(self.create_heading(
            "Registros",
            "Historial de sesiones de adquisición"
        ))

        self.records_table = QTableWidget(0, 3)
        self.records_table.setHorizontalHeaderLabels([
            "Sesión", "Fecha y hora", "Origen de datos"
        ])

        self.records_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )

        layout.addWidget(self.records_table)

        note = QLabel(
            "Las sesiones aparecerán aquí cuando se guarden. "
            "En esta versión se registran sesiones de prueba."
        )
        note.setStyleSheet("color: #AAB9C7;")
        layout.addWidget(note)

        return page

    def create_settings_page(self):

        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(15)

        layout.addLayout(self.create_heading(
            "Configuración",
            "Información general y parámetros del sistema"
        ))

        layout.addWidget(self.create_panel(
            "Dispositivo",
            "Equipo previsto: ESP32-S3. "
            "Método de comunicación previsto: Bluetooth Low Energy (BLE)."
        ))

        layout.addWidget(self.create_panel(
            "Canales ópticos",
            "660 nm - 730 nm - 850 nm - 940 nm."
        ))

        layout.addWidget(self.create_panel(
            "Frecuencia de muestreo objetivo",
            "50 muestras por segundo por longitud de onda, "
            "como punto de partida de integración."
        ))

        layout.addWidget(self.create_panel(
            "Estado actual",
            "Sin conexión física con el ESP32-S3. "
            "La aplicación trabaja en modo de simulación."
        ))

        layout.addStretch()

        return page
    # ==========================================
    # FUNCIONES DE CONEXIÓN BLUETOOTH BLE
    # ==========================================

    def open_connection_dialog(self):

        dialog = ConnectionDialog(self.ble_worker, self)
        dialog.exec()


    def on_ble_connected(self, address):

        self.connection_label.setText(
            "● ESP32-S3: CONECTADO"
        )

        self.connection_label.setStyleSheet(
            "color: #42B883; font-weight: bold;"
        )

        self.disconnect_button.setEnabled(True)
        self.bluetooth_button.setEnabled(False)

        self.home_connection.setText("Conectado")


    def on_ble_disconnected(self):

        self.connection_label = QLabel(
        "● ESP32-S3: NO CONECTADO"
     )

        self.connection_label.setStyleSheet(
            "color: #E5A34B; font-weight: bold;"
        )

        self.disconnect_button.setEnabled(False)
        self.bluetooth_button.setEnabled(True)

        self.home_connection.setText("Desconectado")


    def update_ble_status(self, message):

        self.connection_label.setToolTip(message)


    def disconnect_ble(self):

        self.ble_worker.disconnect_device()


    def show_ble_error(self, message):

        QMessageBox.warning(
            self,
            "Error de Bluetooth",
            message
        )

    def change_page(self, index):

        self.stack.setCurrentIndex(index)

        for i, button in enumerate(self.nav_buttons):
            button.setChecked(i == index)

    def start_acquisition(self):

        if self.running:
            return

        self.running = True
        self.start_button.setEnabled(False)
        self.stop_button.setEnabled(True)

        self.status_text("Adquisición simulada en curso")

        self.home_acquisition.setText("En curso")

        self.timer.start(50)

    def stop_acquisition(self):

        if not self.running:
            return

        self.running = False
        self.timer.stop()

        self.start_button.setEnabled(True)
        self.stop_button.setEnabled(False)

        self.status_text("Adquisición detenida")
        self.home_acquisition.setText("Detenida")

        self.save_session_record()

    def status_text(self, message):

        self.simulation_label.setText(
            "MODO DE PRUEBA: " + message
        )

    def update_data(self):

        self.sample_number += 1
        current_time = self.sample_number * 0.05

        self.time_data.append(current_time)

        for wavelength in [660, 730, 850, 940]:

            frequency = 1.2
            amplitude = 0.4 + wavelength / 5000

            value = (
                amplitude * math.sin(
                    2 * math.pi * frequency * current_time
                )
                + 0.05 * random.uniform(-1, 1)
            )

            self.signal_data[wavelength].append(value)

            self.signal_data[wavelength] = (
                self.signal_data[wavelength][-self.max_points:]
            )

            self.curves[wavelength].setData(
                self.time_data[-self.max_points:],
                self.signal_data[wavelength]
            )

        self.time_data = self.time_data[-self.max_points:]

        quality = random.choice(["BUENA", "BUENA", "REGULAR"])

        self.quality_value.setText(quality)
        self.force_value.setText(
            f"{random.uniform(1, 3):.2f} N"
        )
        self.temperature_value.setText(
            f"{random.uniform(30, 34):.1f} °C"
        )

        self.home_quality.setText(quality)

    def save_session_record(self):
        if not self.time_data:
            return

        session = {
            "name": f"SIM-{len(self.sessions) + 1:03d}",
            "date": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
            "source": "SIMULADO"
        }

        self.sessions.append(session)

        row = self.records_table.rowCount()
        self.records_table.insertRow(row)

        self.records_table.setItem(
            row, 0, QTableWidgetItem(session["name"])
        )
        self.records_table.setItem(
            row, 1, QTableWidgetItem(session["date"])
        )
        self.records_table.setItem(
            row, 2, QTableWidgetItem(session["source"])
        )

    def export_csv(self):

        if not self.time_data:
            QMessageBox.warning(
                self, "Sin datos",
                "Primero debes iniciar la adquisición."
            )
            return

        filename, _ = QFileDialog.getSaveFileName(
            self,
            "Guardar datos",
            f"PPG_{datetime.now():%Y%m%d_%H%M%S}.csv",
            "Archivos CSV (*.csv)"
        )

        if not filename:
            return

        with open(
            filename, "w", newline="", encoding="utf-8"
        ) as file:

            writer = csv.writer(file)

            writer.writerow([
                "timestamp_s", "PPG_660", "PPG_730",
                "PPG_850", "PPG_940", "data_source"
            ])

            for i, timestamp in enumerate(self.time_data):

                writer.writerow([
                    timestamp,
                    self.signal_data[660][i],
                    self.signal_data[730][i],
                    self.signal_data[850][i],
                    self.signal_data[940][i],
                    "SIMULATED"
                ])

        QMessageBox.information(
            self, "Exportación completada",
            "El archivo CSV se guardó correctamente."
        )

    def closeEvent(self, event):

        self.timer.stop()

        if self.ble_worker.isRunning():
            self.ble_worker.stop_worker()

        event.accept()

if __name__ == "__main__":

    app = QApplication(sys.argv)

    window = PPGInterface()
    window.show()

    sys.exit(app.exec())
