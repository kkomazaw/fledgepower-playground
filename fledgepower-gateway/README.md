# FledgePOWER Gateway

FledgeベースのIoTゲートウェイで、IED SimulatorからMQTTブローカーへのデータブリッジとして機能します。

## 概要

FledgePOWER Gatewayは以下の機能を提供します:

- **South Plugin (IEC 61850)**: IED Simulatorからデータ収集
- **Processing**: データフィルタリングと変換
- **North Plugin (MQTT)**: 中央データセンターへのデータ送信

## アーキテクチャ

```
IED Simulator → South Plugin → Processing → North Plugin → MQTT Broker
   (TCP/102)      (Poll)        (Filter)     (Publish)     (1883)
```

## ディレクトリ構造

```
fledgepower-gateway/
├── Dockerfile
├── README.md
├── config/
│   ├── south_iec61850.json    # South Plugin設定
│   ├── north_mqtt.json         # North Plugin設定
│   └── filters.json            # Filter設定
└── plugins/
    └── south/
        └── iec61850/
            └── iec61850.py     # カスタムSouth Plugin
```

## 実装方式

このバージョンは、Fledgeの完全なインストールではなく、簡易的なブリッジサービスとして実装されています。

### 簡易ブリッジモード（現在の実装）

- IED Simulatorに接続（TCP Socket）
- データをポーリング（1秒間隔）
- MQTTブローカーへ転送

### 本格実装への移行（将来）

本番環境では、以下を推奨します:

1. 完全なFledgeインストール
2. 公式South/Northプラグイン使用
3. WebUI経由での管理

## 使用方法

### Docker/Podman実行

```bash
# イメージビルド
podman build -t localhost/fledgepower-gateway:latest .

# 実行
podman run \
  -e IED_ADDRESS=ied-simulator \
  -e IED_PORT=102 \
  -e MQTT_BROKER=mosquitto \
  -e MQTT_PORT=1883 \
  localhost/fledgepower-gateway:latest
```

### 環境変数

| 変数名 | デフォルト | 説明 |
|--------|-----------|------|
| `IED_ADDRESS` | ied-simulator | IED Simulatorホスト |
| `IED_PORT` | 102 | IED Simulatorポート |
| `MQTT_BROKER` | mosquitto | MQTTブローカーホスト |
| `MQTT_PORT` | 1883 | MQTTブローカーポート |

## データフロー

### 1. South Plugin (IEC 61850)

IED Simulatorから1秒ごとにデータをポーリング:

```python
request = {"type": "get_data"}
response = {
  "type": "data",
  "data": {
    "timestamp": "...",
    "ied_name": "SUBSTATION_01",
    "logical_devices": [...]
  }
}
```

### 2. Processing

データの変換と検証:
- データ品質チェック（GOOD/INVALID）
- データ型変換
- タイムスタンプ正規化

### 3. North Plugin (MQTT)

MQTTトピックにパブリッシュ:

```
Topic: fledge/substation/SUBSTATION_01
Payload: {JSON data}
QoS: 1
```

## South Plugin実装

カスタムSouth Plugin (`plugins/south/iec61850/iec61850.py`) は以下のFledge APIを実装:

- `plugin_info()`: プラグイン情報
- `plugin_init(config)`: 初期化
- `plugin_poll(handle)`: データポーリング
- `plugin_reconfigure()`: 再設定
- `plugin_shutdown()`: シャットダウン

### データ変換

IEDデータ → Fledge Reading形式:

```python
{
  'asset': 'IED_SUBSTATION_MMXU1',
  'timestamp': '2024-03-04T10:30:45.123Z',
  'readings': {
    'PhV_phsA': 6650.5,
    'PhV_phsB': 6640.2,
    'PhV_phsC': 6655.8,
    'A_phsA': 105.3,
    'A_phsB': 103.7,
    'A_phsC': 106.1,
    'TotW': 1205.4
  }
}
```

## 設定

### South Plugin設定 (south_iec61850.json)

```json
{
  "assetName": "IED_SUBSTATION",
  "address": "ied-simulator",
  "port": "102",
  "pollInterval": "1000"
}
```

### North Plugin設定 (north_mqtt.json)

```json
{
  "brokerHost": "mosquitto",
  "brokerPort": "1883",
  "topic": "fledge/substation",
  "QoS": "1"
}
```

### Filter設定 (filters.json)

データ品質フィルターと統計計算:

- **data_validation**: 品質チェック
- **statistics**: 統計値計算（min/max/avg）

## トラブルシューティング

### IED接続エラー

```bash
# ログ確認
podman logs fledgepower-gateway

# IED Simulator接続テスト
podman exec fledgepower-gateway ping ied-simulator
```

### MQTT接続エラー

```bash
# MQTT接続確認
podman exec fledgepower-gateway nc -zv mosquitto 1883
```

## 今後の拡張

- [ ] 完全なFledgeインストール
- [ ] WebUI統合
- [ ] データバッファリング
- [ ] 複数IED対応
- [ ] TLS/SSL対応

## 参考資料

- [Fledge Documentation](https://fledge-iot.readthedocs.io/)
- [FledgePOWER](https://github.com/fledge-power)
- [MQTT Protocol](https://mqtt.org/)

## ライセンス

Apache 2.0
