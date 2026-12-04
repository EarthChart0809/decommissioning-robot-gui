"""USBカメラ表示ウィジェット（QtMultimedia）
"""
import time

from PySide6.QtCore import Qt, QRect, QSize, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath
from PySide6.QtMultimedia import QCamera, QMediaCaptureSession, QMediaDevices, QVideoSink
from PySide6.QtWidgets import (
    QComboBox, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget
)

# 内蔵カメラっぽい名前（USBカメラを優先して自動選択するために使う）
BUILTIN_HINTS = ("integrated", "built-in", "builtin",
                 "internal", "facetime", "内蔵")


class VideoCanvas(QWidget):
    """フレームをアスペクト比維持で枠内に描画するだけのウィジェット。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._image = None
        self._message = "カメラ未接続"
        # sizeHintを無視して親レイアウトの割り当てに従う（はみ出し防止）
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.setMinimumSize(160, 120)

    def minimumSizeHint(self):
        return QSize(160, 120)

    def sizeHint(self):
        return QSize(640, 360)

    def set_image(self, image):
        self._image = image
        self.update()

    def show_message(self, text):
        self._image = None
        self._message = text
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        path = QPainterPath()
        path.addRoundedRect(self.rect(), 6, 6)
        p.setClipPath(path)
        p.fillRect(self.rect(), QColor("#000000"))

        if self._image is not None and not self._image.isNull():
            size = self._image.size().scaled(self.size(), Qt.KeepAspectRatio)
            x = (self.width() - size.width()) // 2
            y = (self.height() - size.height()) // 2
            p.drawImage(QRect(x, y, size.width(), size.height()), self._image)
        else:
            font = QFont(self.font())
            font.setPointSize(13)
            font.setBold(True)
            p.setFont(font)
            p.setPen(QColor("#cbd5e1"))
            p.drawText(self.rect(), Qt.AlignCenter |
                       Qt.TextWordWrap, self._message)


class CameraView(QWidget):
    """カメラ選択・接続/切断・映像表示・状態表示をまとめたウィジェット。"""

    message = Signal(str)  # 状態メッセージ（イベントログ連携用）

    def __init__(self, parent=None):
        super().__init__(parent)
        self.camera = None
        self._frames = 0
        self._last_fps_time = time.monotonic()
        self._resolution = ""

        self.session = QMediaCaptureSession(self)
        self.sink = QVideoSink(self)
        self.session.setVideoSink(self.sink)
        self.sink.videoFrameChanged.connect(self._on_frame)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        row = QHBoxLayout()
        row.setSpacing(8)
        self.combo = QComboBox()
        self.combo.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.toggle_btn = QPushButton("接続")
        self.toggle_btn.setObjectName("primary")
        self.toggle_btn.setFixedWidth(96)
        row.addWidget(self.combo, 1)
        row.addWidget(self.toggle_btn)
        layout.addLayout(row)

        self.canvas = VideoCanvas()
        layout.addWidget(self.canvas, 1)

        self.info = QLabel("カメラ未接続")
        self.info.setObjectName("muted")
        self.info.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        layout.addWidget(self.info)

        self.toggle_btn.clicked.connect(self.toggle)

        # 実測fps表示用（1秒ごと）
        self._fps_timer = QTimer(self)
        self._fps_timer.setInterval(1000)
        self._fps_timer.timeout.connect(self._update_info)

        self.media_devices = QMediaDevices(self)
        self.media_devices.videoInputsChanged.connect(self.refresh_devices)
        self.refresh_devices()

    # ---- デバイス管理 -------------------------------------------------
    @staticmethod
    def _is_builtin(device):
        name = device.description().lower()
        return any(h in name for h in BUILTIN_HINTS)

    def refresh_devices(self):
        previous = self.combo.currentData()
        devices = QMediaDevices.videoInputs()

        self.combo.blockSignals(True)
        self.combo.clear()
        for dev in devices:
            self.combo.addItem(dev.description(), dev)
        self.combo.blockSignals(False)

        if not devices:
            self.combo.addItem("カメラが見つかりません")
            self.toggle_btn.setEnabled(False)
            self.stop(message="USBカメラを接続してください")
            return

        self.toggle_btn.setEnabled(True)

        # 選択の優先順位：①直前に選んでいたもの ②USB（内蔵以外）③先頭
        index = -1
        if previous is not None:
            for i, dev in enumerate(devices):
                if dev.id() == previous.id():
                    index = i
                    break
        if index < 0:
            index = next((i for i, d in enumerate(devices)
                         if not self._is_builtin(d)), 0)
        self.combo.setCurrentIndex(index)

        if self.camera is None:
            self.start()

    # ---- 接続 / 切断 --------------------------------------------------
    def toggle(self):
        if self.camera is None:
            self.start()
        else:
            self.stop()

    def start(self):
        device = self.combo.currentData()
        if device is None:
            return
        self.stop(message=None)
        self._frames = 0
        self._last_fps_time = time.monotonic()
        self._resolution = ""

        self.camera = QCamera(device, self)
        self.camera.errorOccurred.connect(self._on_error)
        self.session.setCamera(self.camera)
        self.camera.start()

        self._set_button(connected=True)
        self.canvas.show_message("接続中...")
        self.info.setText(f"{device.description()} に接続中...")
        self._fps_timer.start()
        self.message.emit(f"カメラ接続開始：{device.description()}")

    def stop(self, message="カメラ停止中"):
        self._fps_timer.stop()
        if self.camera is not None:
            self.camera.stop()
            self.session.setCamera(None)
            self.camera.deleteLater()
            self.camera = None
            self.message.emit("カメラを切断しました")
        self._set_button(connected=False)
        if message is not None:
            self.canvas.show_message(message)
            self.info.setText(message)

    def _set_button(self, connected):
        self.toggle_btn.setText("切断" if connected else "接続")
        self.toggle_btn.setObjectName("" if connected else "primary")
        self.toggle_btn.style().unpolish(self.toggle_btn)
        self.toggle_btn.style().polish(self.toggle_btn)

    # ---- フレーム・状態 ------------------------------------------------
    def _on_frame(self, frame):
        if not frame.isValid():
            return
        image = frame.toImage()
        if image.isNull():
            return
        self._frames += 1
        self._resolution = f"{image.width()}x{image.height()}"
        self.canvas.set_image(image)

    def _update_info(self):
        if self.camera is None:
            return
        now = time.monotonic()
        fps = self._frames / max(now - self._last_fps_time, 1e-6)
        self._frames = 0
        self._last_fps_time = now
        name = self.camera.cameraDevice().description()
        if self._resolution:
            self.info.setText(
                f"{name}  |  {self._resolution}  |  {fps:.0f} fps")
        else:
            self.info.setText(f"{name}  |  フレーム待ち...")

    def _on_error(self, error, text):
        self.canvas.show_message(f"カメラを開けません\n{text}")
        self.info.setText(f"カメラエラー：{text}")
        self.message.emit(f"カメラエラー：{text}")
