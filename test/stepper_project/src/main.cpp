/*
  2軸ステッピングモーター制御（A4988 x2, Arduino Uno R3）

  ピンアサイン:
    Motor1  STEP = D2,  DIR = D3
    Motor2  STEP = D4,  DIR = D5

  ※ A4988のENピンは未使用（接続しない）。
     モジュールによってはENを開放にすると内部プルアップ等で
     ドライバが無効(disable)になる場合があります。
     その場合はEN端子をGNDに接続してください。
  ※ MS1/MS2/MS3（マイクロステップ設定）も未使用（フルステップ動作）。
     必要に応じてGND/VCCに接続して設定してください。

  シリアル通信プロトコル (PCのPythonアプリから送信):
    "M1,<dir>,<speed>\n"
    "M2,<dir>,<speed>\n"

    <dir>   : 0 または 1  (回転方向)
    <speed> : 0以上の整数 (ステップ/秒)。0で停止。

  例:
    "M1,1,500\n"  -> モータ1を方向1で500step/秒で回転
    "M2,0,0\n"    -> モータ2を停止
*/

#include <Arduino.h>

struct Motor {
  uint8_t stepPin;
  uint8_t dirPin;
  unsigned long stepIntervalUs; // 1ステップあたりの時間[us]。0なら停止
  unsigned long lastStepTime;   // 直前にステップを出した時刻[us]
};

Motor motor1 = {2, 3, 0, 0};
Motor motor2 = {4, 5, 0, 0};

// 安全のための最大速度制限 [step/s]
const long MAX_SPEED = 4000;

void setMotor(Motor &m, int dir, long speed) {
  digitalWrite(m.dirPin, dir ? HIGH : LOW);

  if (speed <= 0) {
    m.stepIntervalUs = 0; // 停止
  } else {
    if (speed > MAX_SPEED) speed = MAX_SPEED;
    m.stepIntervalUs = 1000000UL / (unsigned long)speed;
  }
}

void updateMotor(Motor &m) {
  if (m.stepIntervalUs == 0) return; // 停止中

  unsigned long now = micros();
  if (now - m.lastStepTime >= m.stepIntervalUs) {
    m.lastStepTime = now;
    digitalWrite(m.stepPin, HIGH);
    delayMicroseconds(3); // A4988の最小パルス幅(約1us)を確保
    digitalWrite(m.stepPin, LOW);
  }
}

String inputLine = "";

void processCommand(const String &cmd) {
  // 形式: M1,dir,speed  または  M2,dir,speed
  int c1 = cmd.indexOf(',');
  int c2 = cmd.indexOf(',', c1 + 1);
  if (c1 < 0 || c2 < 0) return;

  String motorId = cmd.substring(0, c1);
  int dir = cmd.substring(c1 + 1, c2).toInt();
  long speed = cmd.substring(c2 + 1).toInt();

  if (motorId == "M1") {
    setMotor(motor1, dir, speed);
  } else if (motorId == "M2") {
    setMotor(motor2, dir, speed);
  }
}

void setup() {
  pinMode(motor1.stepPin, OUTPUT);
  pinMode(motor1.dirPin, OUTPUT);
  pinMode(motor2.stepPin, OUTPUT);
  pinMode(motor2.dirPin, OUTPUT);

  digitalWrite(motor1.stepPin, LOW);
  digitalWrite(motor2.stepPin, LOW);

  Serial.begin(115200);
  Serial.println("READY");
}

void loop() {
  // シリアル受信処理（1行ごとにコマンド処理）
  while (Serial.available() > 0) {
    char c = (char)Serial.read();
    if (c == '\n') {
      inputLine.trim();
      if (inputLine.length() > 0) {
        processCommand(inputLine);
      }
      inputLine = "";
    } else if (c != '\r') {
      inputLine += c;
    }
  }

  // 各モータのステップ更新（ノンブロッキング）
  updateMotor(motor1);
  updateMotor(motor2);
}
