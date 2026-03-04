# データフロー詳細設計

## データモデル

### IED Simulator データモデル (IEC 61850準拠)

```
LogicalDevice: SUBSTATION_01
├─ LogicalNode: MMXU1 (Measurement)
│  ├─ TotW (Total Active Power)
│  │  ├─ mag.f (Magnitude, Float)
│  │  └─ q (Quality)
│  ├─ PhV (Phase Voltage)
│  │  ├─ phsA.cVal.mag.f (Phase A Voltage)
│  │  ├─ phsB.cVal.mag.f (Phase B Voltage)
│  │  └─ phsC.cVal.mag.f (Phase C Voltage)
│  └─ A (Current)
│     ├─ phsA.cVal.mag.f (Phase A Current)
│     ├─ phsB.cVal.mag.f (Phase B Current)
│     └─ phsC.cVal.mag.f (Phase C Current)
└─ LogicalNode: LLN0 (Logical Node Zero)
   └─ Beh (Behavior)
```

### データ生成仕様

#### 電圧データ (PhV - Phase Voltage)
- 定格: 6600V (配電線電圧)
- 変動範囲: ±5% (6270V ~ 6930V)
- 変動パターン: 正弦波ベース + ランダムノイズ
- 更新頻度: 1秒

```python
phsA_voltage = 6600 + sin(time * 0.1) * 300 + random(-50, 50)
phsB_voltage = 6600 + sin(time * 0.1 + 2π/3) * 300 + random(-50, 50)
phsC_voltage = 6600 + sin(time * 0.1 + 4π/3) * 300 + random(-50, 50)
```

#### 電流データ (A - Current)
- 定格: 100A
- 変動範囲: 50A ~ 150A
- 変動パターン: 時間帯による負荷変動
- 更新頻度: 1秒

```python
# 時間帯による負荷曲線（8:00-18:00がピーク）
hour = current_hour()
load_factor = 0.5 + 0.5 * sin((hour - 6) * π / 12)
base_current = 100 * load_factor

phsA_current = base_current + random(-10, 10)
phsB_current = base_current + random(-10, 10)
phsC_current = base_current + random(-10, 10)
```

#### 電力データ (TotW - Total Active Power)
- 計算式: P = √3 × V × I × cos(φ)
- 力率 (cos φ): 0.95
- 単位: kW

```python
total_power = sqrt(3) * avg_voltage * avg_current * 0.95 / 1000
```

## データフロー - ステージ別詳細

### Stage 1: IED Simulator → IEC 61850 MMS Server

**プロトコル**: IEC 61850 MMS over TCP/IP (Port 102)

**データ形式**: IEC 61850 Data Objects

**送信頻度**:
- レポート方式: Buffered Report (BR)
- トリガー: 周期送信 (1秒) + データ変化時

**サンプルデータ**:
```
IEDName: SUBSTATION_01
Timestamp: 2024-03-04T10:30:45.123Z
MMXU1.PhV.phsA.cVal.mag.f: 6650.5
MMXU1.PhV.phsB.cVal.mag.f: 6640.2
MMXU1.PhV.phsC.cVal.mag.f: 6655.8
MMXU1.A.phsA.cVal.mag.f: 105.3
MMXU1.A.phsB.cVal.mag.f: 103.7
MMXU1.A.phsC.cVal.mag.f: 106.1
MMXU1.TotW.mag.f: 1205.4
Quality: GOOD
```

### Stage 2: FledgePOWER South Plugin → 内部データ処理

**データ変換**: IEC 61850 → Fledge Reading Format

**Fledge Reading JSON**:
```json
{
  "asset": "SUBSTATION_01_MMXU1",
  "timestamp": "2024-03-04 10:30:45.123456+00",
  "readings": {
    "voltage_phsA": 6650.5,
    "voltage_phsB": 6640.2,
    "voltage_phsC": 6655.8,
    "current_phsA": 105.3,
    "current_phsB": 103.7,
    "current_phsC": 106.1,
    "power_total": 1205.4,
    "quality": "GOOD"
  }
}
```

**処理内容**:
1. データオブジェクト名の正規化
2. タイムスタンプの変換 (ISO 8601)
3. 品質フラグの確認
4. データバッファリング

### Stage 3: FledgePOWER Processing Filters

**Filter 1: データ検証**
- 範囲チェック: 電圧 5000-8000V, 電流 0-200A
- 品質チェック: GOOD/INVALID判定
- 異常値除外

**Filter 2: データ集約**
- 平均値計算 (三相の平均)
- 最大/最小値記録
- 統計情報付加

**処理後データ例**:
```json
{
  "asset": "SUBSTATION_01_MMXU1",
  "timestamp": "2024-03-04 10:30:45.123456+00",
  "readings": {
    "voltage_avg": 6648.8,
    "voltage_max": 6655.8,
    "voltage_min": 6640.2,
    "current_avg": 105.0,
    "current_max": 106.1,
    "current_min": 103.7,
    "power_total": 1205.4,
    "quality": "GOOD",
    "validation": "PASSED"
  }
}
```

### Stage 4: FledgePOWER North Plugin → MQTT送信

**MQTT設定**:
- Broker: mosquitto (central-datacenter)
- Port: 1883 (非TLS) / 8883 (TLS)
- Topic: `fledge/substation/{asset_name}`
- QoS: 1 (At least once)
- Retain: false

**送信データ (MQTT Payload)**:
```json
{
  "timestamp": "2024-03-04T10:30:45.123456Z",
  "asset": "SUBSTATION_01_MMXU1",
  "location": "Substation_01",
  "measurements": {
    "voltage": {
      "avg": 6648.8,
      "max": 6655.8,
      "min": 6640.2,
      "unit": "V"
    },
    "current": {
      "avg": 105.0,
      "max": 106.1,
      "min": 103.7,
      "unit": "A"
    },
    "power": {
      "total": 1205.4,
      "unit": "kW"
    }
  },
  "quality": "GOOD"
}
```

### Stage 5: Central Data Center → データ蓄積・可視化

**MQTT Subscriber**:
- Mosquitto が受信
- Telegraf (MQTT Consumer Plugin) が購読
- InfluxDB Line Protocol に変換

**InfluxDB保存形式**:
```
measurement: substation_data
tags:
  - asset: SUBSTATION_01_MMXU1
  - location: Substation_01
fields:
  - voltage_avg: 6648.8
  - voltage_max: 6655.8
  - voltage_min: 6640.2
  - current_avg: 105.0
  - current_max: 106.1
  - current_min: 103.7
  - power_total: 1205.4
timestamp: 2024-03-04T10:30:45.123456Z
```

**Grafana可視化**:
- データソース: InfluxDB
- グラフ種類:
  1. 時系列グラフ: 電圧・電流・電力のトレンド
  2. ゲージ: リアルタイム値表示
  3. テーブル: 最新データ一覧

## データフロー図 (詳細)

```
┌────────────────────┐
│  IED Simulator     │
│  (Python)          │
│                    │
│  - データ生成      │
│  - MMS Server起動  │
│  - Port 102 待受   │
└─────────┬──────────┘
          │ IEC 61850 MMS
          │ (TCP/102)
          ▼
┌────────────────────┐
│ FledgePOWER        │
│ South Plugin       │
│ (iec61850)         │
│                    │
│ - MMS Client接続   │
│ - データ読取       │
│ - JSON変換         │
└─────────┬──────────┘
          │ Fledge Reading
          ▼
┌────────────────────┐
│ FledgePOWER        │
│ Processing         │
│                    │
│ - 検証Filter       │
│ - 集約Filter       │
└─────────┬──────────┘
          │ Processed Reading
          ▼
┌────────────────────┐
│ FledgePOWER        │
│ North Plugin       │
│ (MQTT)             │
│                    │
│ - JSON変換         │
│ - MQTT Publish     │
└─────────┬──────────┘
          │ MQTT
          │ (TCP/1883)
          ▼
┌────────────────────┐
│ Mosquitto Broker   │
│ (Central)          │
└─────────┬──────────┘
          │
          ├─────────────────┐
          │                 │
          ▼                 ▼
┌─────────────────┐  ┌──────────────┐
│ Telegraf        │  │ Grafana      │
│ (MQTT Consumer) │  │ (可視化)     │
│                 │  │              │
│ → InfluxDB      │  │ ← InfluxDB   │
└─────────────────┘  └──────────────┘
```

## パフォーマンス要件

- データレート: 1 reading/秒/asset
- レイテンシ: End-to-End < 2秒
- データ保持期間: 30日 (InfluxDB)
- 同時接続IED数: 最大10台（拡張可能）

## エラーハンドリング

1. **IED接続断**
   - 再接続リトライ (指数バックオフ)
   - ステータス通知

2. **データ品質不良**
   - フィルタで除外
   - アラート送信

3. **MQTT接続断**
   - ローカルバッファリング
   - 再送機構
