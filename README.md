# FledgePOWER Playground

FledgePOWERの機能を体験できるプレイグラウンド環境です。OpenShift Local環境内でデジタル変電所のデータ連携の仕組みを擬似的に作成し、FledgePOWERのゲートウェイとしての有効性を体験できます。

## 概要

このプロジェクトは、電力業界で使用されるIEC 61850プロトコルを用いたデータ収集から、中央データセンターでの可視化までの一連のデータフローを実現します。

### 主要コンポーネント

1. **IED Simulator**: IEC 61850準拠の変電所機器シミュレータ
2. **FledgePOWER Gateway**: エッジでのデータ収集・処理ゲートウェイ
3. **Central Data Center**: データの蓄積・可視化基盤

### データフロー

```
IED Simulator → FledgePOWER Gateway → Central Data Center
  (IEC 61850)        (MQTT/HTTP)         (InfluxDB/Grafana)
```

## アーキテクチャ

詳細なアーキテクチャは以下のドキュメントを参照してください:

- [ARCHITECTURE.md](./ARCHITECTURE.md) - システム全体のアーキテクチャ設計
- [DATA_FLOW.md](./DATA_FLOW.md) - データフローの詳細仕様
- [IMPLEMENTATION_PLAN.md](./IMPLEMENTATION_PLAN.md) - 実装計画とフェーズ

## クイックスタート

### 前提条件

- Podman 4.0+ (rootlessコンテナ対応)
- podman-compose または Podman Play Kube
- (オプション) OpenShift Local (CRC)

### ローカル環境での起動

#### 方法1: Podman Composeを使用

```bash
# リポジトリクローン
git clone <repository-url>
cd fledgepower-playground

# Podman Composeで全コンポーネント起動
podman-compose -f podman-compose.yaml up -d

# ログ確認
podman-compose -f podman-compose.yaml logs -f

# 停止
podman-compose -f podman-compose.yaml down
```

#### 方法2: Podman Play Kube を使用（推奨）

```bash
# Kubernetes YAML形式でPodとして起動
podman play kube fledgepower-pod.yaml

# 状態確認
podman pod ps
podman ps --pod

# ログ確認
podman pod logs fledgepower-playground

# 停止・削除
podman play kube --down fledgepower-pod.yaml
```

**Podman Play Kubeの利点**:
- OpenShift Localと同じKubernetes YAMLフォーマット
- 単一Podで複数コンテナ管理
- OpenShift Localへの移行が容易

### アクセス

起動後、以下のURLでサービスにアクセスできます:

- **Grafana**: http://localhost:3000
  - ユーザー名: `admin`
  - パスワード: `admin`

- **FledgePOWER GUI**: http://localhost:8081

- **InfluxDB**: http://localhost:8086
  - ユーザー名: `admin`
  - パスワード: `admin123`

### 動作確認

1. Grafanaにログイン
2. "Substation Monitoring" ダッシュボードを開く
3. リアルタイムで更新される電圧・電流・電力のグラフを確認

## OpenShift Localでの起動

### 前提条件

```bash
# OpenShift Localインストール確認
crc version

# OpenShift Local起動
crc start

# oc コマンド設定
eval $(crc oc-env)

# ログイン
oc login -u developer https://api.crc.testing:6443
```

### デプロイ

```bash
# Namespaceとリソース作成
oc create namespace fledgepower-playground

# イメージビルド（初回のみ）
./scripts/build-images.sh

# 全コンポーネントデプロイ
oc apply -f openshift/ -R

# デプロイ状況確認
oc get pods -n fledgepower-playground

# Grafana URLを取得
oc get route grafana -n fledgepower-playground -o jsonpath='{.spec.host}'
```

### アクセス

```bash
# Grafana URL確認
echo "http://$(oc get route grafana -n fledgepower-playground -o jsonpath='{.spec.host}')"
```

## プロジェクト構造

```
fledgepower-playground/
├── ARCHITECTURE.md              # アーキテクチャ設計
├── DATA_FLOW.md                 # データフロー詳細
├── IMPLEMENTATION_PLAN.md       # 実装計画
├── README.md                    # 本ファイル
├── podman-compose.yaml          # Podman Compose定義
├── fledgepower-pod.yaml         # Kubernetes YAML (Podman Play Kube用)
├── ied-simulator/               # IEDシミュレータ
├── fledgepower-gateway/         # FledgePOWERゲートウェイ
├── central-datacenter/          # 中央データセンター
├── openshift/                   # OpenShiftマニフェスト
└── scripts/                     # ヘルパースクリプト
```

## 技術スタック

### IED Simulator
- Python 3.11+
- libiec61850 (IEC 61850 MMS実装)

### FledgePOWER Gateway
- Fledge IoTプラットフォーム v2.x
- South Plugin: IEC 61850
- North Plugin: MQTT

### Central Data Center
- MQTT Broker: Eclipse Mosquitto 2.x
- Database: InfluxDB 2.x
- Visualization: Grafana 10.x
- Data Pipeline: Telegraf 1.28+

## 開発

### IED Simulatorの開発

```bash
cd ied-simulator

# 仮想環境作成
python3 -m venv venv
source venv/bin/activate

# 依存パッケージインストール
pip install -r requirements.txt

# 開発モードで起動
python src/main.py
```

### カスタマイズ

#### IEDデータモデルの変更

`ied-simulator/config/ied_config.yaml` を編集してデータモデルをカスタマイズできます。

```yaml
ied:
  name: SUBSTATION_01
  logical_devices:
    - name: LD0
      logical_nodes:
        - name: MMXU1
          data_objects:
            - name: PhV
              type: voltage
              phases: [A, B, C]
```

#### Grafanaダッシュボードのカスタマイズ

`central-datacenter/grafana/dashboards/` にJSON形式のダッシュボード定義を追加できます。

## トラブルシューティング

### Podmanのインストール確認

```bash
# Podmanバージョン確認
podman --version

# Podman Composeインストール確認（オプション）
podman-compose --version

# Podman情報確認
podman info
```

### IED Simulatorが起動しない

```bash
# ログ確認
podman logs ied-simulator

# Pod内のコンテナ一覧確認
podman ps --pod --filter pod=fledgepower-playground

# ポート競合確認
lsof -i :102
```

### FledgePOWERがIEDに接続できない

```bash
# ネットワーク接続確認（同一Pod内のため localhost で通信可能）
podman exec fledgepower-gateway ping localhost

# FledgePOWER South Plugin設定確認
podman exec fledgepower-gateway fledge status

# Pod内のコンテナ間通信確認
podman pod inspect fledgepower-playground
```

### データがGrafanaに表示されない

```bash
# Mosquitto接続確認
podman exec -it mosquitto mosquitto_sub -t "fledge/#" -v

# InfluxDB データ確認
podman exec -it influxdb influx query 'from(bucket:"substation_data") |> range(start: -5m)'

# Telegraf ログ確認
podman logs telegraf

# Pod全体のログ確認
podman pod logs fledgepower-playground
```

### SELinux関連の問題（RHEL/Fedora/CentOS）

```bash
# SELinuxコンテキスト確認
ls -lZ central-datacenter/

# ボリュームマウントにZフラグが必要
# podman-compose.yamlでは既に設定済み（:Z）

# SELinuxを一時的に無効化（トラブルシューティング用）
sudo setenforce 0
```

## ライセンス

このプロジェクトはMITライセンスの下で公開されています。

## 参考資料

- [FledgePOWER公式サイト](https://github.com/fledge-power)
- [IEC 61850 規格](https://webstore.iec.ch/publication/6028)
- [libiec61850](https://github.com/mz-automation/libiec61850)
- [Fledge Documentation](https://fledge-iot.readthedocs.io/)

## 今後の拡張

- [ ] IEC 61850 GOOSE/SV対応
- [ ] 複数IEDシミュレーション
- [ ] IEC 104プロトコル対応
- [ ] 異常検知機能
- [ ] アラート通知機能
- [ ] データアーカイブ機能

## お問い合わせ

Issues: <repository-issues-url>
