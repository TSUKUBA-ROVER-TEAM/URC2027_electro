# URC2027_electro
URC2026で使用する回路の保管リポジトリです.

## 以下を基本理念としている
- 基板構成
  CANプロトコルを使用した分散設計
- 5x5cmを基本サイズとして基盤を設計
- 電源コネクタの統一化（XT30）
- 電源のデイジーチェーン化を一部採用
- 基板スタックv2の実践
- バッテリーユニット機構
- 一部スロット式を採用


## ディレクトリ構成

```text
./
├── boards/
│   │   ├── power_bord_V2/
│   │   ├── robomasboards_URC2027/
│   │   ├── exa/
│   │   └── exa/
│   └── libs/
├── software/
│   ├── layer1/
│   ├── layer2/
│   ├── layer3/
│   ├── layer4/
│   ├── 定義.md
│   └── specs/
│       ├── canfd-frames.yaml    # CAN-FDフレーム定義（ID/DLC/信号配置）
│       ├── canfd-network.yaml   # ネットワーク定義（ノード/ビットレート）
│       └── canfd-timeouts.yaml  # 監視周期・タイムアウト条件
├── tools/
├── test/
└── README.md
```
