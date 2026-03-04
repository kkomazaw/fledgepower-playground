# Podman利用ガイド

このドキュメントでは、FledgePOWER PlaygroundでPodmanを使用する方法について説明します。

## なぜPodmanを使用するのか

### Podmanの利点

1. **Daemonless アーキテクチャ**
   - Dockerのようなデーモンプロセスが不要
   - より軽量で安全

2. **Rootlessコンテナ**
   - root権限なしでコンテナ実行可能
   - セキュリティリスクを低減

3. **Kubernetes互換性**
   - `podman play kube`でKubernetes YAMLを直接実行
   - OpenShift Localへのスムーズな移行

4. **OpenShift Localとの親和性**
   - Red Hat製品ファミリー
   - 同じコンテナランタイム（CRI-O）を使用

5. **Docker互換**
   - `alias docker=podman`で既存のDockerワークフロー継続可能

## インストール

### macOS

```bash
# Homebrewでインストール
brew install podman

# Podman マシン初期化
podman machine init

# Podman マシン起動
podman machine start

# 確認
podman --version
```

### Linux (RHEL/Fedora/CentOS)

```bash
# Podmanインストール（通常プリインストール済み）
sudo dnf install podman

# 確認
podman --version
```

### Podman Compose (オプション)

```bash
# pipでインストール
pip3 install podman-compose

# または
brew install podman-compose
```

## 使用方法

### 方法1: Podman Play Kube（推奨）

Kubernetes YAMLフォーマットを使用してPodとして実行します。

#### 自動デプロイ（スクリプト使用）

```bash
# 起動
./scripts/deploy-podman.sh start

# 停止
./scripts/deploy-podman.sh stop

# ステータス確認
./scripts/deploy-podman.sh status

# ログ確認
./scripts/deploy-podman.sh logs
```

#### 手動デプロイ

```bash
# Podとして起動
podman play kube fledgepower-pod.yaml

# 状態確認
podman pod ps
podman ps --pod

# ログ確認
podman pod logs fledgepower-playground

# 停止・削除
podman play kube --down fledgepower-pod.yaml
```

#### 利点
- OpenShift Localと同じYAMLフォーマット
- 単一Podで全コンポーネントを管理
- ネットワーク設定が簡単（Pod内でlocalhost通信）

### 方法2: Podman Compose

Docker Composeと同じワークフローを使用します。

```bash
# 起動
podman-compose -f podman-compose.yaml up -d

# ログ確認
podman-compose -f podman-compose.yaml logs -f

# 停止
podman-compose -f podman-compose.yaml down
```

## Podman特有の設定

### SELinuxボリュームマウント（Linux）

RHEL/Fedora/CentOSでは、ボリュームマウント時にSELinuxコンテキストが必要です。

```yaml
volumes:
  - ./config:/app/config:Z    # プライベートラベル
  - ./data:/app/data:z        # 共有ラベル
```

- `:Z` - プライベートラベル（単一コンテナ専用）
- `:z` - 共有ラベル（複数コンテナで共有）

### Rootlessモード

Podmanはデフォルトでrootlessモードで動作します。

```bash
# 現在のユーザーで実行（rootless）
podman ps

# rootで実行（必要な場合のみ）
sudo podman ps
```

### ポート1024未満の使用

rootlessモードでポート1024未満を使用する場合：

```bash
# ポートマッピング許可（IEC 61850のポート102など）
sudo sysctl net.ipv4.ip_unprivileged_port_start=0

# 永続化
echo 'net.ipv4.ip_unprivileged_port_start=0' | sudo tee -a /etc/sysctl.conf
```

## トラブルシューティング

### Podman Machineが起動しない（macOS）

```bash
# 既存のマシン削除
podman machine rm podman-machine-default

# 再作成
podman machine init
podman machine start
```

### SELinux拒否エラー

```bash
# SELinuxコンテキスト確認
ls -lZ ./central-datacenter/

# 一時的に無効化（開発時のみ）
sudo setenforce 0

# 永続的に無効化（推奨しない）
sudo sed -i 's/SELINUX=enforcing/SELINUX=permissive/' /etc/selinux/config
```

### イメージPullエラー

```bash
# レジストリの完全パスを指定
podman pull docker.io/library/eclipse-mosquitto:2

# または検索順序を設定
# /etc/containers/registries.conf
[registries.search]
registries = ['docker.io', 'quay.io']
```

### ネットワーク接続の問題

```bash
# Podネットワーク確認
podman pod inspect fledgepower-playground

# コンテナ間通信テスト
podman exec fledgepower-gateway ping -c 3 localhost
```

## Podman vs Docker コマンド比較

| Docker | Podman | 説明 |
|--------|--------|------|
| `docker run` | `podman run` | コンテナ実行 |
| `docker ps` | `podman ps` | コンテナ一覧 |
| `docker images` | `podman images` | イメージ一覧 |
| `docker-compose up` | `podman-compose up` | Compose起動 |
| N/A | `podman pod` | Pod管理 |
| N/A | `podman play kube` | K8s YAML実行 |

## OpenShift Localへの移行

Podman Play Kubeで使用しているYAMLは、最小限の変更でOpenShift Localにデプロイできます。

```bash
# OpenShift Localデプロイ
./scripts/deploy-openshift.sh deploy

# または手動で
oc apply -f fledgepower-pod.yaml
```

### 移行時の変更点

1. **イメージレジストリ**
   ```yaml
   # Podman
   image: localhost/ied-simulator:latest

   # OpenShift
   image: image-registry.openshift-image-registry.svc:5000/fledgepower/ied-simulator:latest
   ```

2. **PersistentVolumeClaim**
   - Podmanでは自動的にローカルボリューム作成
   - OpenShiftではPVCを明示的に定義（既に fledgepower-pod.yaml に含まれています）

3. **Route（外部公開）**
   - OpenShiftでは追加のRouteリソースが必要
   - `openshift/` ディレクトリにマニフェスト配置

## ベストプラクティス

### 開発フロー

1. **ローカル開発**: Podman Play Kube
   ```bash
   podman play kube fledgepower-pod.yaml
   ```

2. **テスト**: OpenShift Local
   ```bash
   ./scripts/deploy-openshift.sh deploy
   ```

3. **本番**: OpenShift Container Platform
   ```bash
   oc apply -f openshift/ -R
   ```

### イメージ管理

```bash
# イメージビルド
podman build -t localhost/ied-simulator:latest ./ied-simulator

# イメージ一覧
podman images

# 未使用イメージ削除
podman image prune

# 全リソースクリーンアップ
podman system prune --all --volumes
```

### Pod管理

```bash
# Pod一覧
podman pod ps

# Pod詳細
podman pod inspect fledgepower-playground

# Pod内の全コンテナ停止
podman pod stop fledgepower-playground

# Pod削除
podman pod rm fledgepower-playground
```

## 参考資料

- [Podman公式ドキュメント](https://docs.podman.io/)
- [Podman Desktop](https://podman-desktop.io/) - GUIツール
- [OpenShift Local](https://developers.redhat.com/products/openshift-local/overview)
- [Podman vs Docker比較](https://www.redhat.com/ja/topics/containers/what-is-podman)
