# FledgePOWER Playground - アーキテクチャ設計

## 概要
OpenShift Local環境でFledgePOWERのゲートウェイ機能を体験するためのプレイグラウンド環境です。
デジタル変電所のデータ連携を擬似的に再現します。

## システム構成

### コンポーネント一覧

1. **IED Simulator（模擬変電所機器）**
   - 目的: IEC 61850準拠の変電所機器をシミュレート
   - プロトコル: IEC 61850 MMS (Manufacturing Message Specification)
   - 機能:
     - 電圧、電流、電力などの計測データ生成
     - BRCB (Buffered Report Control Block) レポート送信
     - データモデル: IEC 61850-7-4準拠

2. **FledgePOWER Gateway**
   - 目的: エッジでのデータ収集・処理・転送
   - ベース: Fledge IoTプラットフォーム
   - 主要機能:
     - South Plugin: IEC 61850クライアント（IEDからデータ収集）
     - Processing: データフィルタリング、変換、集約
     - North Plugin: MQTT/HTTP送信（中央への転送）

3. **中央データセンター**
   - 目的: データの最終受信・蓄積・可視化
   - 機能:
     - MQTTブローカー（Mosquitto）
     - 時系列データベース（InfluxDB）
     - 可視化ダッシュボード（Grafana）

## データフロー

```
IED Simulator → FledgePOWER Gateway → Central Data Center
    (MMS)              (MQTT/HTTP)
```

### ステップバイステップのデータフロー

1. **データ生成** (IED Simulator)
   ```
   - 電圧値: 6600V ± 変動
   - 電流値: 100A ± 変動
   - 周波数: 50Hz
   - 更新頻度: 1秒ごと
   ```

2. **データ収集** (FledgePOWER South Plugin)
   ```
   - IEC 61850 MMSクライアントとして接続
   - データオブジェクト読み取り
   - JSON形式に変換
   ```

3. **データ処理** (FledgePOWER Processing)
   ```
   - 異常値フィルタリング
   - データ集約（平均値計算など）
   - タイムスタンプ付与
   ```

4. **データ送信** (FledgePOWER North Plugin)
   ```
   - MQTT Topic: fledge/data/{asset_name}
   - Payload: JSON形式の計測データ
   ```

5. **データ蓄積・可視化** (Central Data Center)
   ```
   - MQTTブローカーで受信
   - InfluxDBに保存
   - Grafanaでリアルタイム表示
   ```

## 技術スタック

### IED Simulator
- 言語: Python 3.11+
- ライブラリ: `libiec61850` (Python binding)
- コンテナ: Docker

### FledgePOWER Gateway
- ベース: Fledge v2.x
- South Plugin: `fledge-south-iec61850`
- North Plugin: `fledge-north-mqtt`
- コンテナ: Docker

### Central Data Center
- MQTT Broker: Eclipse Mosquitto 2.x
- Database: InfluxDB 2.x
- Visualization: Grafana 10.x
- コンテナ: Docker Compose

## OpenShift Local デプロイ戦略

### デプロイメント構成

```yaml
Namespace: fledgepower-playground
├─ Deployment: ied-simulator
├─ Deployment: fledgepower-gateway
└─ Deployment: central-datacenter
   ├─ Container: mosquitto
   ├─ Container: influxdb
   └─ Container: grafana
```

### ネットワーク設計

- IED Simulator ←→ FledgePOWER: 内部Service (ClusterIP)
- FledgePOWER ←→ Central: 内部Service (ClusterIP)
- Grafana: Route (外部公開)

## セキュリティ考慮事項

- IEC 61850通信: 認証なし（実験環境のため）
- MQTT通信: TLS + 認証（オプション）
- Grafana: 基本認証

## 拡張性

将来的な拡張ポイント:
- 複数IEDシミュレータ（複数変電所）
- IEC 61850 GOOSE/SV対応
- IEC 104プロトコル対応
- 異常検知アルゴリズム追加
