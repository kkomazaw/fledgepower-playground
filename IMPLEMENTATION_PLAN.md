# 実装計画

## プロジェクト構造

```
fledgepower-playground/
├── CLAUDE.md                    # プロジェクト概要
├── ARCHITECTURE.md              # アーキテクチャ設計
├── DATA_FLOW.md                 # データフロー詳細
├── IMPLEMENTATION_PLAN.md       # 本ファイル
├── README.md                    # 使用方法
│
├── ied-simulator/               # IED Simulatorコンポーネント
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── src/
│   │   ├── main.py              # メインエントリポイント
│   │   ├── ied_server.py        # IEC 61850 MMSサーバー
│   │   ├── data_generator.py   # データ生成ロジック
│   │   └── config.py            # 設定管理
│   └── config/
│       └── ied_config.yaml      # IEDモデル定義
│
├── fledgepower-gateway/         # FledgePOWER設定
│   ├── Dockerfile
│   ├── plugins/                 # カスタムプラグイン（必要時）
│   └── config/
│       ├── south_iec61850.json  # South Plugin設定
│       ├── north_mqtt.json      # North Plugin設定
│       └── filters.json         # Processing Filter設定
│
├── central-datacenter/          # 中央データセンター
│   ├── mosquitto/
│   │   ├── Dockerfile
│   │   └── config/
│   │       └── mosquitto.conf
│   ├── telegraf/
│   │   ├── Dockerfile
│   │   └── config/
│   │       └── telegraf.conf
│   ├── influxdb/
│   │   └── init/
│   │       └── init.iql         # 初期化スクリプト
│   └── grafana/
│       ├── dashboards/
│       │   └── substation_dashboard.json
│       └── provisioning/
│           ├── datasources/
│           │   └── influxdb.yaml
│           └── dashboards/
│               └── default.yaml
│
├── podman-compose.yaml          # Podman Compose用定義
├── fledgepower-pod.yaml         # Kubernetes YAML (Podman Play Kube/OpenShift用)
├── openshift/                   # OpenShift Local用マニフェスト
│   ├── namespace.yaml
│   ├── ied-simulator/
│   │   ├── deployment.yaml
│   │   ├── service.yaml
│   │   └── configmap.yaml
│   ├── fledgepower-gateway/
│   │   ├── deployment.yaml
│   │   ├── service.yaml
│   │   └── configmap.yaml
│   └── central-datacenter/
│       ├── mosquitto-deployment.yaml
│       ├── mosquitto-service.yaml
│       ├── influxdb-deployment.yaml
│       ├── influxdb-service.yaml
│       ├── influxdb-pvc.yaml
│       ├── grafana-deployment.yaml
│       ├── grafana-service.yaml
│       ├── grafana-route.yaml
│       └── telegraf-deployment.yaml
│
└── scripts/                     # ヘルパースクリプト
    ├── setup-openshift.sh       # OpenShift環境セットアップ
    ├── deploy-local.sh          # Docker Compose起動
    └── cleanup.sh               # クリーンアップ
```

## 実装フェーズ

### Phase 1: IED Simulator実装
**目的**: IEC 61850 MMSサーバーとしてのIEDシミュレータを実装

**タスク**:
1. Pythonプロジェクトセットアップ
2. libiec61850 ライブラリ統合
3. データモデル定義 (SCL/ICD形式)
4. データ生成ロジック実装
5. MMSサーバー起動
6. Dockerfile作成

**技術スタック**:
- Python 3.11
- libiec61850 (C library with Python bindings)
- PyYAML (設定ファイル読込)

**主要ファイル**:
```python
# ied-simulator/src/main.py
import ied_server
import data_generator

def main():
    # IEDサーバー起動
    server = ied_server.IEDServer()
    server.start()

    # データ生成開始
    generator = data_generator.DataGenerator(server)
    generator.run()

if __name__ == "__main__":
    main()
```

**成果物**:
- 動作するIED Simulator コンテナ
- Port 102でMMS接続受付
- 1秒ごとにデータ更新

### Phase 2: FledgePOWER Gateway構築
**目的**: FledgeベースのゲートウェイをIEC 61850対応で構築

**タスク**:
1. Fledge公式イメージをベースにDockerfile作成
2. South Plugin (IEC 61850) インストール
3. North Plugin (MQTT) インストール
4. Filter Plugin設定
5. 設定ファイルのJSON定義

**技術スタック**:
- Fledge v2.2+
- fledge-south-iec61850 plugin
- fledge-north-mqtt plugin
- fledge-filter-* (必要に応じて)

**設定例**:
```json
// fledgepower-gateway/config/south_iec61850.json
{
  "plugin": {
    "description": "IEC 61850 South Plugin",
    "type": "string",
    "default": "iec61850",
    "readonly": "true"
  },
  "asset": {
    "description": "Asset name",
    "type": "string",
    "default": "SUBSTATION_01_MMXU1"
  },
  "address": {
    "description": "IED Address",
    "type": "string",
    "default": "ied-simulator"
  },
  "port": {
    "description": "IED Port",
    "type": "integer",
    "default": "102"
  }
}
```

**成果物**:
- FledgePOWER Gateway コンテナ
- IED Simulatorからデータ収集
- MQTT経由でデータ送信

### Phase 3: Central Data Center構築
**目的**: データ受信・蓄積・可視化基盤の構築

**タスク**:
1. Mosquitto MQTT Broker設定
2. Telegraf MQTT Consumer設定
3. InfluxDB初期化
4. Grafanaダッシュボード作成
5. Docker Compose統合

**コンポーネント**:

**3-1. Mosquitto**
```conf
# central-datacenter/mosquitto/config/mosquitto.conf
listener 1883
allow_anonymous true
persistence true
persistence_location /mosquitto/data/
log_dest stdout
```

**3-2. Telegraf**
```toml
# central-datacenter/telegraf/config/telegraf.conf
[[inputs.mqtt_consumer]]
  servers = ["tcp://mosquitto:1883"]
  topics = ["fledge/substation/#"]
  data_format = "json"
  tag_keys = ["asset", "location"]

[[outputs.influxdb_v2]]
  urls = ["http://influxdb:8086"]
  token = "${INFLUXDB_TOKEN}"
  organization = "fledgepower"
  bucket = "substation_data"
```

**3-3. Grafana Dashboard**
```json
{
  "dashboard": {
    "title": "Substation Monitoring",
    "panels": [
      {
        "title": "Voltage Trend",
        "targets": [
          {
            "query": "from(bucket:\"substation_data\") |> range(start: -1h) |> filter(fn: (r) => r._measurement == \"substation_data\" and r._field == \"voltage_avg\")"
          }
        ]
      }
    ]
  }
}
```

**成果物**:
- 動作するMQTTブローカー
- データ蓄積パイプライン
- リアルタイムダッシュボード

### Phase 4: Podman統合
**目的**: ローカル開発環境での全コンポーネント統合

**podman-compose.yaml** (Podman Compose用):
```yaml
version: '3.8'

services:
  ied-simulator:
    build: ./ied-simulator
    container_name: ied-simulator
    ports:
      - "102:102"
    networks:
      - fledgepower-net
    environment:
      - IED_NAME=SUBSTATION_01
      - UPDATE_INTERVAL=1

  fledgepower-gateway:
    build: ./fledgepower-gateway
    container_name: fledgepower-gateway
    ports:
      - "8081:8081"  # Fledge GUI
    depends_on:
      - ied-simulator
      - mosquitto
    networks:
      - fledgepower-net
    volumes:
      - fledge-data:/usr/local/fledge/data

  mosquitto:
    image: docker.io/eclipse-mosquitto:2
    container_name: mosquitto
    ports:
      - "1883:1883"
    volumes:
      - ./central-datacenter/mosquitto/config:/mosquitto/config:Z
      - mosquitto-data:/mosquitto/data:Z
    networks:
      - fledgepower-net
    user: "1883:1883"

  influxdb:
    image: docker.io/influxdb:2.7
    container_name: influxdb
    ports:
      - "8086:8086"
    environment:
      - DOCKER_INFLUXDB_INIT_MODE=setup
      - DOCKER_INFLUXDB_INIT_USERNAME=admin
      - DOCKER_INFLUXDB_INIT_PASSWORD=admin123
      - DOCKER_INFLUXDB_INIT_ORG=fledgepower
      - DOCKER_INFLUXDB_INIT_BUCKET=substation_data
      - DOCKER_INFLUXDB_INIT_ADMIN_TOKEN=my-super-secret-token
    volumes:
      - influxdb-data:/var/lib/influxdb2:Z
    networks:
      - fledgepower-net

  telegraf:
    image: docker.io/telegraf:1.28
    container_name: telegraf
    depends_on:
      - mosquitto
      - influxdb
    volumes:
      - ./central-datacenter/telegraf/config/telegraf.conf:/etc/telegraf/telegraf.conf:ro,Z
    networks:
      - fledgepower-net
    environment:
      - INFLUXDB_TOKEN=my-super-secret-token

  grafana:
    image: docker.io/grafana/grafana:10.2.0
    container_name: grafana
    ports:
      - "3000:3000"
    depends_on:
      - influxdb
    volumes:
      - ./central-datacenter/grafana/provisioning:/etc/grafana/provisioning:Z
      - ./central-datacenter/grafana/dashboards:/var/lib/grafana/dashboards:Z
      - grafana-data:/var/lib/grafana:Z
    networks:
      - fledgepower-net
    environment:
      - GF_SECURITY_ADMIN_USER=admin
      - GF_SECURITY_ADMIN_PASSWORD=admin
      - GF_INSTALL_PLUGINS=
    user: "472:472"

networks:
  fledgepower-net:
    driver: bridge

volumes:
  fledge-data:
  mosquitto-data:
  influxdb-data:
  grafana-data:
```

**Podman Play Kube用のKubernetes YAML** (fledgepower-pod.yaml):
- 全コンポーネントを単一Pod内で実行
- OpenShift Localと同じフォーマット
- PersistentVolumeClaim対応

**起動コマンド**:
```bash
# Podman Composeを使用
podman-compose -f podman-compose.yaml up -d

# または Podman Play Kube を使用（推奨）
podman play kube fledgepower-pod.yaml
```

**成果物**:
- 1コマンドで起動する統合環境（Podman対応）
- rootlessコンテナ実行可能
- OpenShift Localへのスムーズな移行パス

### Phase 5: OpenShift Local対応
**目的**: OpenShift Localへのデプロイ

**タスク**:
1. Kubernetesマニフェスト作成
2. ConfigMap/Secret定義
3. PersistentVolumeClaim設定
4. Route (Ingress) 設定
5. デプロイスクリプト作成

**デプロイ例**:
```yaml
# openshift/ied-simulator/deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: ied-simulator
  namespace: fledgepower-playground
spec:
  replicas: 1
  selector:
    matchLabels:
      app: ied-simulator
  template:
    metadata:
      labels:
        app: ied-simulator
    spec:
      containers:
      - name: ied-simulator
        image: ied-simulator:latest
        ports:
        - containerPort: 102
          protocol: TCP
        env:
        - name: IED_NAME
          value: "SUBSTATION_01"
```

**デプロイコマンド**:
```bash
# Namespace作成
oc create namespace fledgepower-playground

# 全コンポーネントデプロイ
oc apply -f openshift/ -R

# Grafana URLを取得
oc get route grafana -n fledgepower-playground
```

**成果物**:
- OpenShift Localで動作する環境
- 外部からGrafanaアクセス可能

## 開発順序

1. **IED Simulator単体開発** (2-3日)
   - Pythonコード実装
   - Dockerコンテナ化
   - 単体テスト

2. **FledgePOWER Gateway構築** (2-3日)
   - Plugin設定
   - IED Simulatorと接続テスト
   - データフロー確認

3. **Central Data Center構築** (1-2日)
   - Mosquitto/InfluxDB/Grafana構築
   - Telegraf設定
   - ダッシュボード作成

4. **Docker Compose統合** (1日)
   - 全コンポーネント統合
   - End-to-Endテスト

5. **OpenShift対応** (2-3日)
   - マニフェスト作成
   - デプロイテスト
   - ドキュメント整備

**合計期間**: 約1-2週間

## 必要なスキル・知識

- Python開発
- Docker/コンテナ技術
- IEC 61850プロトコル基礎
- MQTT/時系列データベース
- Kubernetes/OpenShift基本

## 次のステップ

実装を開始するには、以下の順序で進めることを推奨します:

1. **開発環境準備**
   ```bash
   # Dockerインストール確認
   docker --version

   # OpenShift Local (CRC)インストール確認
   crc version
   ```

2. **IED Simulator実装開始**
   - `ied-simulator/`ディレクトリ作成
   - Python仮想環境セットアップ
   - libiec61850調査・検証

3. **プロトタイプ作成**
   - 最小構成で動作確認
   - データフロー検証

準備ができたら、Phase 1から順次実装を進めてください。
