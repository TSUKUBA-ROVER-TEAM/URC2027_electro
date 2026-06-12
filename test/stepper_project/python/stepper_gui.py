"""
2軸ステッピングモーター キーボード操作GUI
(Arduino Uno + A4988 x2 用)

必要なライブラリ:
    pip install pyserial

操作方法:
    モータ1 (左モータ)
        ↑ キー : 正転で回転（押している間）
        ↓ キー : 逆転で回転（押している間）
        → キー : 速度を上げる (+50 step/s)
        ← キー : 速度を下げる (-50 step/s)

    モータ2 (右モータ)
        w キー : 正転で回転（押している間）
        s キー : 逆転で回転（押している間）
        d キー : 速度を上げる (+50 step/s)
        a キー : 速度を下げる (-50 step/s)

    どちらもキーを離すとモータは停止します。

シリアル通信プロトコル (Arduino側 main.cpp と対応):
    "M1,<dir>,<speed>\n"
    "M2,<dir>,<speed>\n"
    dir   : 0 or 1 (回転方向)
    speed : 0以上の整数 [step/s]  (0で停止)
"""

import tkinter as tk
from tkinter import ttk, messagebox
import serial
import serial.tools.list_ports
import threading
import time


class StepperGUI:
    SPEED_MIN = 0
    SPEED_MAX = 4000
    SPEED_STEP = 50
    SPEED_DEFAULT = 500

    def __init__(self, root):
        self.root = root
        self.root.title("ステッピングモーター キーボード操作GUI")
        self.root.resizable(False, False)

        self.ser = None
        self.connected = False

        # モータの状態
        self.speed1 = self.SPEED_DEFAULT
        self.speed2 = self.SPEED_DEFAULT
        self.dir1_active = None   # None / 0(逆転) / 1(正転)
        self.dir2_active = None

        self._build_ui()
        self._bind_keys()

        # 一定周期でArduinoへ状態を送信(キー押下中は同じ値でも定期送信)
        self._tx_running = True
        self._tx_thread = threading.Thread(target=self._tx_loop, daemon=True)
        self._tx_thread.start()

    # ---------------------------------------------------------- UI構築 ----
    def _build_ui(self):
        pad = {"padx": 8, "pady": 4}

        # --- 接続設定 ---
        conn_frame = ttk.LabelFrame(self.root, text="シリアル接続")
        conn_frame.grid(row=0, column=0, columnspan=2, sticky="ew", **pad)

        ttk.Label(conn_frame, text="ポート:").grid(row=0, column=0, padx=4, pady=4)

        self.port_combo = ttk.Combobox(conn_frame, width=15, state="readonly")
        self.port_combo.grid(row=0, column=1, padx=4, pady=4)
        self._refresh_ports()

        ttk.Button(conn_frame, text="更新", command=self._refresh_ports).grid(
            row=0, column=2, padx=4, pady=4
        )

        self.connect_btn = ttk.Button(
            conn_frame, text="接続", command=self._toggle_connect
        )
        self.connect_btn.grid(row=0, column=3, padx=4, pady=4)

        self.status_label = ttk.Label(conn_frame, text="未接続", foreground="red")
        self.status_label.grid(row=0, column=4, padx=8, pady=4)

        # --- モータ1 ---
        m1_frame = ttk.LabelFrame(self.root, text="モータ1 (矢印キー)")
        m1_frame.grid(row=1, column=0, sticky="nsew", **pad)

        ttk.Label(m1_frame, text="操作: ↑正転 / ↓逆転 / →速度+ / ←速度-").grid(
            row=0, column=0, columnspan=2, padx=4, pady=4
        )

        ttk.Label(m1_frame, text="速度 [step/s]:").grid(row=1, column=0, padx=4, pady=4)
        self.speed1_var = tk.IntVar(value=self.speed1)
        ttk.Label(m1_frame, textvariable=self.speed1_var, width=6).grid(
            row=1, column=1, padx=4, pady=4
        )

        ttk.Label(m1_frame, text="状態:").grid(row=2, column=0, padx=4, pady=4)
        self.state1_var = tk.StringVar(value="停止")
        ttk.Label(m1_frame, textvariable=self.state1_var, width=6).grid(
            row=2, column=1, padx=4, pady=4
        )

        # --- モータ2 ---
        m2_frame = ttk.LabelFrame(self.root, text="モータ2 (WASDキー)")
        m2_frame.grid(row=1, column=1, sticky="nsew", **pad)

        ttk.Label(m2_frame, text="操作: w正転 / s逆転 / d速度+ / a速度-").grid(
            row=0, column=0, columnspan=2, padx=4, pady=4
        )

        ttk.Label(m2_frame, text="速度 [step/s]:").grid(row=1, column=0, padx=4, pady=4)
        self.speed2_var = tk.IntVar(value=self.speed2)
        ttk.Label(m2_frame, textvariable=self.speed2_var, width=6).grid(
            row=1, column=1, padx=4, pady=4
        )

        ttk.Label(m2_frame, text="状態:").grid(row=2, column=0, padx=4, pady=4)
        self.state2_var = tk.StringVar(value="停止")
        ttk.Label(m2_frame, textvariable=self.state2_var, width=6).grid(
            row=2, column=1, padx=4, pady=4
        )

        # --- 全停止ボタン ---
        ttk.Button(self.root, text="全モータ停止 (Space)", command=self._stop_all).grid(
            row=2, column=0, columnspan=2, sticky="ew", **pad
        )

        info = ttk.Label(
            self.root,
            text="※ ウィンドウにフォーカスがある状態でキー操作してください",
            foreground="gray",
        )
        info.grid(row=3, column=0, columnspan=2, padx=8, pady=(0, 8))

    # ---------------------------------------------------------- 接続処理 ----
    def _refresh_ports(self):
        ports = [p.device for p in serial.tools.list_ports.comports()]
        self.port_combo["values"] = ports
        if ports:
            self.port_combo.current(0)

    def _toggle_connect(self):
        if not self.connected:
            port = self.port_combo.get()
            if not port:
                messagebox.showerror("エラー", "ポートを選択してください")
                return
            try:
                self.ser = serial.Serial(port, 115200, timeout=0.1)
                time.sleep(2)  # Arduino起動待ち
                self.connected = True
                self.status_label.config(text="接続済み", foreground="green")
                self.connect_btn.config(text="切断")
            except Exception as e:
                messagebox.showerror("接続エラー", str(e))
        else:
            self._stop_all()
            time.sleep(0.1)
            if self.ser:
                self.ser.close()
            self.connected = False
            self.status_label.config(text="未接続", foreground="red")
            self.connect_btn.config(text="接続")

    # ---------------------------------------------------------- キー操作 ----
    def _bind_keys(self):
        # モータ1: 矢印キー
        self.root.bind("<KeyPress-Up>", lambda e: self._set_dir(1, 1))
        self.root.bind("<KeyRelease-Up>", lambda e: self._clear_dir(1, 1))
        self.root.bind("<KeyPress-Down>", lambda e: self._set_dir(1, 0))
        self.root.bind("<KeyRelease-Down>", lambda e: self._clear_dir(1, 0))
        self.root.bind("<KeyPress-Right>", lambda e: self._adjust_speed(1, +1))
        self.root.bind("<KeyPress-Left>", lambda e: self._adjust_speed(1, -1))

        # モータ2: WASD
        self.root.bind("<KeyPress-w>", lambda e: self._set_dir(2, 1))
        self.root.bind("<KeyRelease-w>", lambda e: self._clear_dir(2, 1))
        self.root.bind("<KeyPress-s>", lambda e: self._set_dir(2, 0))
        self.root.bind("<KeyRelease-s>", lambda e: self._clear_dir(2, 0))
        self.root.bind("<KeyPress-d>", lambda e: self._adjust_speed(2, +1))
        self.root.bind("<KeyPress-a>", lambda e: self._adjust_speed(2, -1))

        # 全停止
        self.root.bind("<KeyPress-space>", lambda e: self._stop_all())

    def _set_dir(self, motor, direction):
        if motor == 1:
            self.dir1_active = direction
            self.state1_var.set("正転" if direction == 1 else "逆転")
        else:
            self.dir2_active = direction
            self.state2_var.set("正転" if direction == 1 else "逆転")

    def _clear_dir(self, motor, direction):
        # 該当方向キーが離されたときだけ停止扱いにする
        if motor == 1 and self.dir1_active == direction:
            self.dir1_active = None
            self.state1_var.set("停止")
        elif motor == 2 and self.dir2_active == direction:
            self.dir2_active = None
            self.state2_var.set("停止")

    def _adjust_speed(self, motor, sign):
        delta = sign * self.SPEED_STEP
        if motor == 1:
            self.speed1 = max(self.SPEED_MIN, min(self.SPEED_MAX, self.speed1 + delta))
            self.speed1_var.set(self.speed1)
        else:
            self.speed2 = max(self.SPEED_MIN, min(self.SPEED_MAX, self.speed2 + delta))
            self.speed2_var.set(self.speed2)

    def _stop_all(self):
        self.dir1_active = None
        self.dir2_active = None
        self.state1_var.set("停止")
        self.state2_var.set("停止")
        self._send("M1,0,0")
        self._send("M2,0,0")

    # ---------------------------------------------------------- 送信処理 ----
    def _send(self, line: str):
        if self.connected and self.ser and self.ser.is_open:
            try:
                self.ser.write((line + "\n").encode("ascii"))
            except Exception:
                pass

    def _tx_loop(self):
        # 約50ms周期で現在の状態をArduinoへ送信
        while self._tx_running:
            if self.connected:
                if self.dir1_active is None:
                    self._send("M1,0,0")
                else:
                    self._send(f"M1,{self.dir1_active},{self.speed1}")

                if self.dir2_active is None:
                    self._send("M2,0,0")
                else:
                    self._send(f"M2,{self.dir2_active},{self.speed2}")

            time.sleep(0.05)

    def on_close(self):
        self._tx_running = False
        self._stop_all()
        time.sleep(0.1)
        if self.ser and self.ser.is_open:
            self.ser.close()
        self.root.destroy()


def main():
    root = tk.Tk()
    app = StepperGUI(root)
    root.protocol("WM_DELETE_WINDOW", app.on_close)
    root.mainloop()


if __name__ == "__main__":
    main()
