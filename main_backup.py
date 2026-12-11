
import sys
import csv
import math
import random
from datetime import datetime

import numpy as np
import pyqtgraph as pg

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QLabel,
    QPushButton, QVBoxLayout, QHBoxLayout,
    QGridLayout, QFileDialog, QMessageBox,
    QFrame
)


class PPGInterface(QMainWindow):

    def __init__(self):
        super().__init__()

        self.setWindowTitle("Estación PPG Multiespectral")
        self.setMinimumSize(1150, 750)

        self.setStyleSheet("""
            QMainWindow, QWidget {
                background-color: #101820;
                color: #EAF0F6;
                font-family: Arial;
                font-size: 13px;
            }

            QFrame#panel {
                background-color: #1B2935;
                border: 1px solid #304354;
                border-radius: 10px;
            }

            QLabel#title {
                font-size: 24px;
                font-weight: bold;
                color: #FFFFFF;
            }

            QLabel#subtitle {
                color: #AAB9C7;
                font-size: 12px;
            }

            QLabel#metric {
                font-size: 23px;
                font-weight: bold;
                color: #FFFFFF;
            }

            QPushButton {
                background-color: #2379B9;
                color: white;
                border: none;
                border-radius: 6px;
                padding: 10px 18px;
                font-weight: bold;
            }

            QPushButton:hover {
                background-color: #3195D8;
            }

            QPushButton:disabled {
                background-color: #46535D;
                color: #AAB2B8;
            }

            QPushButton#stop {
                background-color: #B83B43;
            }

            QPushButton#stop:hover {
                background-color: #D34A53;
            }
        """)

        self.running = False
        self.sample_number = 0
        self.max_points = 300

        self.time_data = []
        self.signal_data = {
            660: [],
            730: [],
            850: [],
            940: []
        }

        self.build_interface()

        self.timer = QTimer()
        self.timer.timeout.connect(self.update_data)

    def build_interface(self):

        central = QWidget()
        self.setCentralWidget(central)

        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(20, 18, 20, 18)
        main_layout.setSpacing(14)

        # ENCABEZADO
        header = QHBoxLayout()

        title_layout = QVBoxLayout()

        title = QLabel("ESTACIÓN PPG MULTIESPECTRAL")
        title.setObjectName("title")

        subtitle = QLabel(
            "Sistema de adquisición y visualización de señales ópticas"
        )
        subtitle.setObjectName("subtitle")

        title_layout.addWidget(title)
        title_layout.addWidget(subtitle)

        header.addLayout(title_layout)
        header.addStretch()

        self.connection_label = QLabel("● ESP32-S3: NO CONECTADO")
        self.connection_label.setStyleSheet(
            "color: #E5A34B; font-weight: bold;"
        )
        header.addWidget(self.connection_label)

        main_layout.addLayout(header)

        # INDICADORES
        metrics_layout = QGridLayout()
        metrics_layout.setSpacing(12)

        self.quality_value = self.create_metric(
            metrics_layout, 0, 0, "CALIDAD DE SEÑAL", "SIN DATOS"
        )

        self.force_value = self.create_metric(
            metrics_layout, 0, 1, "FUERZA", "-- N"
        )

        self.temperature_value = self.create_metric(
            metrics_layout, 0, 2, "TEMPERATURA", "-- °C"
        )

        self.hr_value = self.create_metric(
            metrics_layout, 0, 3, "FRECUENCIA CARDÍACA", "-- BPM"
        )

        main_layout.addLayout(metrics_layout)

        # GRÁFICOS
        graph_title = QLabel("MONITOREO DE SEÑALES PPG")
        graph_title.setStyleSheet(
            "font-size: 16px; font-weight: bold; padding-top: 5px;"
        )
        main_layout.addWidget(graph_title)

        graphs_layout = QGridLayout()
        graphs_layout.setSpacing(12)

        wavelengths = [660, 730, 850, 940]
        self.graphs = {}
        self.curves = {}

        graph_colors = {
            660: "#F05B5B",
            730: "#E6A23C",
            850: "#42B883",
            940: "#4A9EFF"
        }

        for index, wavelength in enumerate(wavelengths):

            plot = pg.PlotWidget()
            plot.setBackground("#1B2935")
            plot.showGrid(x=True, y=True, alpha=0.25)

            plot.setTitle(
                f"Longitud de onda: {wavelength} nm",
                color="white",
                size="11pt"
            )

            plot.setLabel("left", "Amplitud (u.a.)")
            plot.setLabel("bottom", "Tiempo (s)")

            plot.getAxis("left").setTextPen("#D8E1E8")
            plot.getAxis("bottom").setTextPen("#D8E1E8")

            curve = plot.plot(
                pen=pg.mkPen(graph_colors[wavelength], width=2)
            )

            self.graphs[wavelength] = plot
            self.curves[wavelength] = curve

            graphs_layout.addWidget(
                plot, index // 2, index % 2
            )

        main_layout.addLayout(graphs_layout, stretch=1)

        # CONTROLES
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

        self.status_label = QLabel("Estado: esperando inicio")
        self.status_label.setStyleSheet("color: #AAB9C7;")
        controls.addWidget(self.status_label)

        main_layout.addLayout(controls)

        # AVISO DE DATOS SIMULADOS
        self.simulation_label = QLabel(
            "MODO DE PRUEBA: los datos mostrados son simulados, "
            "no provienen de sensores reales."
        )
        self.simulation_label.setStyleSheet(
            "color: #E5A34B; padding: 5px;"
        )
        main_layout.addWidget(self.simulation_label)

    def create_metric(self, layout, row, column, name, initial_value):

        panel = QFrame()
        panel.setObjectName("panel")

        panel_layout = QVBoxLayout(panel)

        name_label = QLabel(name)
        name_label.setStyleSheet(
            "color: #AAB9C7; font-size: 11px; font-weight: bold;"
        )

        value_label = QLabel(initial_value)
        value_label.setObjectName("metric")

        panel_layout.addWidget(name_label)
        panel_layout.addWidget(value_label)

        layout.addWidget(panel, row, column)

        return value_label

    def start_acquisition(self):

        if self.running:
            return

        self.running = True
        self.start_button.setEnabled(False)
        self.stop_button.setEnabled(True)

        self.status_label.setText("Estado: adquisición en curso")
        self.status_label.setStyleSheet("color: #42B883;")

        # Actualiza la interfaz cada 50 milisegundos
        self.timer.start(50)

    def stop_acquisition(self):

        self.running = False
        self.timer.stop()

        self.start_button.setEnabled(True)
        self.stop_button.setEnabled(False)

        self.status_label.setText("Estado: adquisición detenida")
        self.status_label.setStyleSheet("color: #E5A34B;")

    def update_data(self):

        self.sample_number += 1
        current_time = self.sample_number * 0.05

        self.time_data.append(current_time)

        for wavelength in [660, 730, 850, 940]:

            # Señal simulada con forma periódica y ruido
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

        # Valores auxiliares simulados
        self.quality_value.setText(
            random.choice(["BUENA", "BUENA", "REGULAR"])
        )

        self.force_value.setText(
            f"{random.uniform(1.0, 3.0):.2f} N"
        )

        self.temperature_value.setText(
            f"{random.uniform(30.0, 34.0):.1f} °C"
        )

        self.hr_value.setText(
            f"{random.randint(68, 85)} BPM"
        )

    def export_csv(self):

        if not self.time_data:
            QMessageBox.warning(
                self,
                "Sin datos",
                "Primero debes iniciar la adquisición."
            )
            return

        filename, _ = QFileDialog.getSaveFileName(
            self,
            "Guardar datos de adquisición",
            f"PPG_sesion_{datetime.now():%Y%m%d_%H%M%S}.csv",
            "Archivos CSV (*.csv)"
        )

        if not filename:
            return

        with open(
            filename, "w", newline="", encoding="utf-8"
        ) as file:

            writer = csv.writer(file)

            writer.writerow([
                "timestamp_s",
                "PPG_660",
                "PPG_730",
                "PPG_850",
                "PPG_940",
                "data_source"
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
            self,
            "Exportación completada",
            "Los datos se guardaron correctamente."
        )


if __name__ == "__main__":

    app = QApplication(sys.argv)

    window = PPGInterface()
    window.show()

    sys.exit(app.exec())
