# IED Simulator

IEC 61850準拠のIED (Intelligent Electronic Device) シミュレータです。

## 概要

このシミュレータは、デジタル変電所で使用される電力設備の測定データを生成し、簡易的なIEC 61850 MMS-likeプロトコルで配信します。

## 機能

- **三相電圧測定**: 6600V ± 変動
- **三相電流測定**: 50-150A（負荷変動あり）
- **電力計算**: 三相電力の計算
- **時刻ベースの負荷変動**: 時間帯による負荷カーブ
- **JSON over TCP**: クライアント接続とデータ配信

## ディレクトリ構造

```
ied-simulator/
├── Dockerfile
├── requirements.txt
├── README.md
├── src/
│   ├── main.py              # メインエントリポイント
│   ├── config.py            # 設定管理
│   ├── data_generator.py   # データ生成
│   └── ied_server.py        # TCPサーバー
└── config/
    └── ied_config.yaml      # IEDデータモデル定義
```

## 使用方法

### ローカル実行

```bash
# 依存パッケージインストール
pip install -r requirements.txt

# 実行
python src/main.py

# テストモード（データ生成のみ）
python src/main.py --test
```

### Docker/Podman実行

```bash
# イメージビルド
podman build -t localhost/ied-simulator:latest .

# 実行
podman run -p 102:102 localhost/ied-simulator:latest

# 環境変数でカスタマイズ
podman run -p 102:102 \
  -e IED_NAME=SUBSTATION_02 \
  -e UPDATE_INTERVAL=2 \
  localhost/ied-simulator:latest
```

## 設定

### 環境変数

| 変数名 | デフォルト | 説明 |
|--------|-----------|------|
| `IED_NAME` | SUBSTATION_01 | IED名 |
| `SERVER_HOST` | 0.0.0.0 | サーバーホスト |
| `SERVER_PORT` | 102 | サーバーポート |
| `UPDATE_INTERVAL` | 1.0 | データ更新間隔（秒） |

### 設定ファイル

`config/ied_config.yaml` でIEDのデータモデルをカスタマイズできます。

```yaml
ied:
  name: "SUBSTATION_01"
  server:
    port: 102
  update:
    interval: 1.0
  logical_devices:
    - name: "LD0"
      logical_nodes:
        - name: "MMXU1"
          data_objects:
            - name: "PhV"
              type: "voltage"
              # ...
```

## プロトコル

### 接続

```bash
# TCP接続（JSON over TCP）
telnet localhost 102
```

### リクエスト/レスポンス

#### データ取得
```json
{"type": "get_data"}
```

レスポンス:
```json
{
  "type": "data",
  "data": {
    "timestamp": "2024-03-04T10:30:45.123Z",
    "ied_name": "SUBSTATION_01",
    "logical_devices": [...]
  }
}
```

#### データモデル取得
```json
{"type": "get_model"}
```

#### Ping
```json
{"type": "ping"}
```

### 自動ブロードキャスト

接続後、更新間隔ごとに自動的にデータがブロードキャストされます:

```json
{
  "type": "update",
  "data": {...}
}
```

## 生成されるデータ

### 電圧 (PhV)
- 定格: 6600V
- 変動範囲: ±300V（正弦波ベース）
- ノイズ: ±50V
- 三相: A, B, C（120度位相差）

### 電流 (A)
- ベース: 100A
- 範囲: 50-150A
- 時間帯による負荷変動
- ノイズ: ±10A

### 電力 (TotW)
- 計算式: P = √3 × V × I × cos(φ)
- 力率: 0.95

## テストクライアント例

### Python

```python
import socket
import json

sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
sock.connect(('localhost', 102))

# Welcome message
welcome = sock.recv(1024)
print(json.loads(welcome))

# Request data
request = json.dumps({'type': 'get_data'}) + '\n'
sock.sendall(request.encode())

# Receive response
response = sock.recv(4096)
data = json.loads(response)
print(json.dumps(data, indent=2))

sock.close()
```

## 制限事項

- **簡易実装**: 本格的なIEC 61850 MMSプロトコルではなく、JSON over TCPを使用
- **単一IED**: 1つのIEDのみをシミュレート
- **固定データモデル**: YAMLで定義されたモデルに基づく

## 今後の拡張

- [ ] 完全なIEC 61850 MMS対応（libiec61850使用）
- [ ] GOOSE/SVメッセージ対応
- [ ] 複数IEDシミュレーション
- [ ] イベント/アラーム生成
- [ ] 制御コマンド受信

## ライセンス

MIT License
