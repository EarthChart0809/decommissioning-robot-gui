import sys
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QLabel, QPushButton, QFrame,
    QVBoxLayout, QHBoxLayout, QMessageBox, QProgressBar, QDialog, QSizePolicy
)

from camera_view import CameraView

# 日本語が崩れにくいフォントを優先順に指定（Windows / Linux 両対応）
FONT_FAMILIES = ["Yu Gothic UI", "Meiryo UI",
                 "Noto Sans CJK JP", "Noto Sans", "DejaVu Sans"]
FONT_CSS = ", ".join(f'"{f}"' for f in FONT_FAMILIES) + ", sans-serif"

MARGIN = 12      # ウィンドウ外周の余白
GAP = 10         # パネル同士の間隔

APP_STYLE = f"""
QMainWindow, QWidget {{
    background: #0b1118;
    color: #e6edf3;
    font-family: {FONT_CSS};
    font-size: 13px;
}}
QLabel {{ background: transparent; color: #e6edf3; }}
QFrame#panel {{
    background: #151e28;
    border: 1px solid #344454;
    border-radius: 3px;
}}
QLabel#sectionTitle {{
    color: #7dd3fc;
    font-size: 14px;
    font-weight: 800;
    letter-spacing: 1px;
}}
QLabel#muted {{ color: #8da1b5; }}
QPushButton {{
    background: #263544;
    color: #dbeafe;
    border: 1px solid #466176;
    border-radius: 2px;
    padding: 7px 12px;
    font-weight: 800;
    min-height: 26px;
}}
QPushButton:hover {{ background: #31516a; border-color: #67e8f9; }}
QPushButton:pressed {{ background: #162431; }}
QPushButton#primary {{
    background: #075985;
    color: #cffafe;
    border-color: #22d3ee;
}}
QPushButton#primary:hover {{ background: #0e7490; }}
QPushButton#yellow {{
    background: #713f12;
    color: #fde68a;
    border-color: #f59e0b;
}}
QPushButton#danger {{
    background: #7f1d1d;
    color: #fee2e2;
    border: 1px solid #ef4444;
    border-radius: 2px;
    font-size: 16px;
    min-height: 30px;
}}
QPushButton#danger:hover {{ background: #991b1b; }}
QPushButton:disabled {{ background: #26313d; color: #68798a; }}
QComboBox {{
    background: #263544;
    color: #e0f2fe;
    border: 1px solid #466176;
    border-radius: 2px;
    padding: 5px 10px;
    min-height: 26px;
}}
QComboBox QAbstractItemView {{
    background: #151e28;
    color: #e0f2fe;
    selection-background-color: #075985;
}}
QProgressBar {{
    background: #0b1118;
    border: 1px solid #344454;
    border-radius: 1px;
    min-height: 10px;
    max-height: 10px;
}}
QProgressBar::chunk {{ background: #22d3ee; border-radius: 1px; }}
"""


def panel(title=None, v_policy=QSizePolicy.Preferred):
  """共通パネル。横幅はsizeHintを無視（Ignored）して、stretch比どおりに等分される。"""
  frame = QFrame()
  frame.setObjectName("panel")
  frame.setSizePolicy(QSizePolicy.Ignored, v_policy)
  layout = QVBoxLayout(frame)
  layout.setContentsMargins(12, 10, 12, 10)
  layout.setSpacing(8)
  if title:
    label = QLabel(title)
    label.setObjectName("sectionTitle")
    layout.addWidget(label)
  return frame, layout


class EmergencyDialog(QDialog):
  def __init__(self, parent=None):
    super().__init__(parent)
    self.setWindowTitle("非常停止")
    self.setModal(True)
    self.setMinimumWidth(440)
    self.setStyleSheet("""
            QDialog { background: #171717; color: white; }
            QLabel { color: white; }
            QLabel#warning { background: #facc15; color: #111827;
                             font-size: 21px; font-weight: 900; padding: 14px; }
            QPushButton { background: #374151; color: white; padding: 10px; }
            QPushButton#restart { background: #b45309; font-weight: 800; }
        """)
    layout = QVBoxLayout(self)
    banner = QLabel("⚠  非常停止中  ⚠")
    banner.setObjectName("warning")
    banner.setAlignment(Qt.AlignCenter)
    layout.addWidget(banner)

    title = QLabel("EMERGENCY STOP")
    title.setAlignment(Qt.AlignCenter)
    title.setStyleSheet("font-size: 24px; font-weight: 900;")
    layout.addWidget(title)

    msg = QLabel(
        "これはUIモックアップです。実機への停止指令は送信していません。\n"
        "実機版では、ロボット側の停止状態を確認してから再起動を許可します。"
    )
    msg.setWordWrap(True)
    msg.setStyleSheet("color: #fde68a; padding: 8px;")
    layout.addWidget(msg)

    self.status = QLabel("停止状態：未確認（モック）")
    self.status.setStyleSheet(
        "background: #374151; padding: 10px; border-radius: 5px;")
    layout.addWidget(self.status)

    self.restart_button = QPushButton("制御プログラム再起動（モック）")
    self.restart_button.setObjectName("restart")
    self.restart_button.clicked.connect(self.restart_mock)
    layout.addWidget(self.restart_button)

    close_btn = QPushButton("警告画面を閉じる（UI確認用）")
    close_btn.clicked.connect(self.reject)
    layout.addWidget(close_btn)

  def restart_mock(self):
    answer = QMessageBox.warning(
        self,
        "再起動の確認",
        "これはモック操作です。実際の制御プログラムは再起動されません。\n"
        "実機では安全確認と制御ノードの状態確認が必要です。\n\n"
        "デモとして再起動フローを表示しますか？",
        QMessageBox.Yes | QMessageBox.No,
        QMessageBox.No,
    )
    if answer == QMessageBox.Yes:
      self.status.setText("再起動フロー：デモ表示（実機操作なし）")
      self.restart_button.setEnabled(False)
      self.restart_button.setText("デモ処理済み")


class MainWindow(QMainWindow):
  def __init__(self):
    super().__init__()
    self.setWindowTitle("廃炉ロボコン | 統合操作GUI")
    self.resize(1280, 860)
    self.setMinimumSize(960, 680)
    self.remaining_seconds = 10 * 60
    self.timer_running = False
    self.mode = "通常走行"
    self.emergency_active = False
    self.sequence_step = 0

    root = QWidget()
    self.setCentralWidget(root)
    main = QVBoxLayout(root)
    main.setContentsMargins(MARGIN, MARGIN, MARGIN, MARGIN)
    main.setSpacing(GAP)

    # ---- Header -------------------------------------------------
    header = QHBoxLayout()
    title = QLabel("▣  廃炉ロボコン  |  ROBOT CONTROL CONSOLE")
    title.setStyleSheet("font-size: 18px; font-weight: 900;")
    header.addWidget(title)
    header.addStretch()

    self.connection_label = QLabel("● SIMULATION / OFFLINE")
    self.connection_label.setStyleSheet(
        "color: #fbbf24; font-weight: 800; letter-spacing: 1px;")
    header.addWidget(self.connection_label)

    self.clock_label = QLabel("残り 10:00")
    self.clock_label.setAlignment(Qt.AlignCenter)
    self.clock_label.setFixedWidth(150)  # 桁数が変わっても幅がぶれない
    self.update_clock()
    header.addWidget(self.clock_label)
    main.addLayout(header)

    # ---- Camera / LiDAR（余った高さを全部使う）-----------------------
    media_row = QHBoxLayout()
    media_row.setSpacing(GAP)

    camera, camera_l = panel("カメラ映像", QSizePolicy.Expanding)
    self.camera_view = CameraView()
    self.camera_view.message.connect(self.log)
    camera_l.addWidget(self.camera_view, 1)
    media_row.addWidget(camera, 1)

    lidar, lidar_l = panel("3D LiDAR・マッピング", QSizePolicy.Expanding)
    self.lidar_view = self.placeholder("LIDAR / POINT CLOUD\nAWAITING DATA")
    lidar_l.addWidget(self.lidar_view, 1)
    info = QLabel("点群・地図・受信状態  //  LINK NOT ESTABLISHED")
    info.setObjectName("muted")
    info.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
    lidar_l.addWidget(info)
    media_row.addWidget(lidar, 1)
    main.addLayout(media_row, 1)

    # ---- 中段：動作モード | 方位・姿勢 | シーケンス（3等分）------------
    mid_row = QHBoxLayout()
    mid_row.setSpacing(GAP)

    # 動作モード
    mode_panel, mode_l = panel()
    mode_header = QHBoxLayout()
    mode_title = QLabel("動作モード")
    mode_title.setObjectName("sectionTitle")
    mode_header.addWidget(mode_title)
    mode_header.addStretch()
    self.mode_badge = QLabel("現在：通常走行")
    self.mode_badge.setStyleSheet("color: #93c5fd; font-weight: 800;")
    mode_header.addWidget(self.mode_badge)
    mode_l.addLayout(mode_header)
    mode_buttons = QHBoxLayout()
    self.normal_btn = QPushButton("通常走行")
    self.normal_btn.setObjectName("primary")
    self.normal_btn.clicked.connect(lambda: self.set_mode("通常走行"))
    self.stairs_btn = QPushButton("階段昇降")
    self.stairs_btn.clicked.connect(lambda: self.set_mode("階段昇降"))
    mode_buttons.addWidget(self.normal_btn, 1)
    mode_buttons.addWidget(self.stairs_btn, 1)
    mode_l.addLayout(mode_buttons)
    note = self.muted("※現段階では画面表示のみ。\n実機のモード切替は行いません。")
    note.setWordWrap(True)
    mode_l.addWidget(note)
    mode_l.addStretch()
    mid_row.addWidget(mode_panel, 1)

    # 方位・姿勢（文字サイズは固定。モード切替で高さが変わらないようにする）
    posture, posture_l = panel("方位・姿勢推定")
    self.posture_hint = QLabel("通常走行：コンパクト表示")
    self.posture_hint.setObjectName("muted")
    posture_l.addWidget(self.posture_hint)
    self.attitude_values = QLabel("方位角：---°\nロール：---°    ピッチ：---°\nヨー：---°")
    self.attitude_values.setStyleSheet("font-size: 15px;")
    posture_l.addWidget(self.attitude_values)
    posture_l.addStretch()
    mid_row.addWidget(posture, 1)

    # シーケンス
    seq, seq_l = panel("自動シーケンス状態")
    self.sequence_status = QLabel("動作状態：待機中（モック）\n現在のステップ：—")
    seq_l.addWidget(self.sequence_status)
    self.progress = QProgressBar()
    self.progress.setRange(0, 6)
    self.progress.setValue(0)
    self.progress.setTextVisible(False)
    seq_l.addWidget(self.progress)
    self.step_btn = QPushButton("デモ：次のステップへ")
    self.step_btn.clicked.connect(self.advance_step)
    seq_l.addWidget(self.step_btn)
    seq_l.addStretch()
    mid_row.addWidget(seq, 1)

    main.addLayout(mid_row, 0)

    # ---- 操作パネル（3等分）------------------------------------------
    ops, ops_l = panel()
    buttons = QHBoxLayout()
    buttons.setSpacing(GAP)
    self.start_btn = QPushButton("試合タイマー開始")
    self.start_btn.setObjectName("primary")
    self.start_btn.clicked.connect(self.toggle_timer)
    self.reset_timer_btn = QPushButton("タイマーリセット")
    self.reset_timer_btn.clicked.connect(self.reset_timer)
    self.light_btn = QPushButton("ライト OFF（モック）")
    self.light_btn.setObjectName("yellow")
    self.light_on = False
    self.light_btn.clicked.connect(self.toggle_light)
    for b in (self.start_btn, self.reset_timer_btn, self.light_btn):
      b.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)  # 幅を完全に等分
      buttons.addWidget(b, 1)
    ops_l.addLayout(buttons)
    main.addWidget(ops, 0)

    # ---- 非常停止 -----------------------------------------------------
    self.emergency_btn = QPushButton("非常停止（警告画面のデモ）")
    self.emergency_btn.setObjectName("danger")
    self.emergency_btn.clicked.connect(self.show_emergency)
    main.addWidget(self.emergency_btn, 0)

    # ---- ログ（1行）---------------------------------------------------
    log_panel, log_l = panel()
    log_row = QHBoxLayout()
    log_title = QLabel("警告・イベントログ")
    log_title.setObjectName("sectionTitle")
    self.log_label = QLabel("UIモックアップ起動。ROS 2・実機制御には未接続です。")
    self.log_label.setObjectName("muted")
    self.log_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
    log_row.addWidget(log_title)
    log_row.addSpacing(12)
    log_row.addWidget(self.log_label, 1)
    log_l.addLayout(log_row)
    main.addWidget(log_panel, 0)

    self.countdown = QTimer(self)
    self.countdown.setInterval(1000)
    self.countdown.timeout.connect(self.tick)

    self.setStyleSheet(APP_STYLE)

  # ---- 部品 ---------------------------------------------------------
  def placeholder(self, text):
    label = QLabel(text)
    label.setAlignment(Qt.AlignCenter)
    label.setMinimumSize(160, 120)
    label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
    label.setStyleSheet(
        "background: #0f2633; color: #67e8f9; "
        "border: 1px solid #155e75; border-radius: 2px; "
        "font-size: 18px; font-weight: 800; letter-spacing: 1px;"
    )
    return label

  def muted(self, text):
    label = QLabel(text)
    label.setObjectName("muted")
    return label

  def log(self, text):
    self.log_label.setText(text)

  # ---- 動作 ---------------------------------------------------------
  def set_mode(self, mode):
    self.mode = mode
    self.mode_badge.setText(f"現在：{mode}")
    self.normal_btn.setObjectName("primary" if mode == "通常走行" else "")
    self.stairs_btn.setObjectName("primary" if mode == "階段昇降" else "")
    for button in (self.normal_btn, self.stairs_btn):
      button.style().unpolish(button)
      button.style().polish(button)
    if mode == "階段昇降":
      self.posture_hint.setText("階段昇降：姿勢表示を強調（デモ）")
      # サイズは変えず太さと色だけ変える（レイアウトがずれない）
      self.attitude_values.setStyleSheet(
          "font-size: 15px; font-weight: 800; color: #93c5fd;")
      self.log("モック：階段昇降モードが選択されました。実機制御は行っていません。")
    else:
      self.posture_hint.setText("通常走行：コンパクト表示")
      self.attitude_values.setStyleSheet("font-size: 15px;")
      self.log("モック：通常走行モードが選択されました。実機制御は行っていません。")

  def toggle_timer(self):
    if self.timer_running:
      self.countdown.stop()
      self.timer_running = False
      self.start_btn.setText("タイマー再開")
      self.log("試合タイマーを一時停止しました（ローカルデモ）。")
    else:
      self.countdown.start()
      self.timer_running = True
      self.start_btn.setText("タイマー一時停止")
      self.log("試合タイマーを開始しました（ローカルデモ）。")

  def reset_timer(self):
    self.countdown.stop()
    self.timer_running = False
    self.remaining_seconds = 10 * 60
    self.update_clock()
    self.start_btn.setText("試合タイマー開始")
    self.log("試合タイマーを10:00にリセットしました（ローカルデモ）。")

  def tick(self):
    if self.remaining_seconds > 0:
      self.remaining_seconds -= 1
      self.update_clock()
    if self.remaining_seconds == 0:
      self.countdown.stop()
      self.timer_running = False
      self.start_btn.setText("タイマー終了")
      self.log("試合時間が終了しました（ローカルデモ）。")

  def update_clock(self):
    minutes, seconds = divmod(self.remaining_seconds, 60)
    self.clock_label.setText(f"残り {minutes:02d}:{seconds:02d}")
    bg = "#b91c1c" if self.remaining_seconds <= 30 else "#7f1d1d"
    self.clock_label.setStyleSheet(
        f"background: {bg}; color: white; font-size: 20px; "
        "font-weight: 900; padding: 7px 12px; border-radius: 6px;"
    )

  def toggle_light(self):
    self.light_on = not self.light_on
    self.light_btn.setText(
        "ライト ON（モック）" if self.light_on else "ライト OFF（モック）")
    self.log("ライト状態を画面上で切り替えました。実機には指令していません。")

  def advance_step(self):
    self.sequence_step = (self.sequence_step + 1) % 7
    self.progress.setValue(self.sequence_step)
    if self.sequence_step == 0:
      self.sequence_status.setText("動作状態：待機中（モック）\n現在のステップ：—")
    else:
      self.sequence_status.setText(
          f"動作状態：デモ進行中\n現在のステップ：{self.sequence_step} / 6（仮）"
      )
    self.log("シーケンス進捗を画面上で変更しました。実機動作は行っていません。")

  def show_emergency(self):
    self.emergency_active = True
    self.log("非常停止画面のデモを表示しました。実機への停止指令は送信していません。")
    dialog = EmergencyDialog(self)
    dialog.exec()
    self.emergency_active = False

  def closeEvent(self, event):
    self.camera_view.stop(message=None)
    super().closeEvent(event)


def main():
  app = QApplication(sys.argv)
  font = QFont()
  font.setFamilies(FONT_FAMILIES)
  font.setPointSize(10)
  app.setFont(font)
  window = MainWindow()
  window.show()
  sys.exit(app.exec())


if __name__ == "__main__":
  main()
