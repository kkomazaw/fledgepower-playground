#!/bin/bash
# FledgePOWER Playground - OpenShift Local デプロイスクリプト
# Usage: ./scripts/deploy-openshift.sh [deploy|undeploy|status|logs]

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
NAMESPACE="fledgepower-playground"

# カラー出力
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

check_oc() {
    if ! command -v oc &> /dev/null; then
        error "oc command not found. Please install OpenShift CLI."
        echo "Visit: https://docs.openshift.com/container-platform/latest/cli_reference/openshift_cli/getting-started-cli.html"
        exit 1
    fi
    info "OpenShift CLI version: $(oc version --client | head -n1)"
}

check_crc() {
    if ! command -v crc &> /dev/null; then
        warn "crc command not found. Make sure OpenShift Local is installed."
        echo "Visit: https://developers.redhat.com/products/openshift-local/overview"
    else
        info "OpenShift Local version: $(crc version | head -n1)"
    fi
}

check_login() {
    if ! oc whoami &> /dev/null; then
        error "Not logged into OpenShift. Please login first:"
        echo "  oc login -u developer https://api.crc.testing:6443"
        exit 1
    fi
    info "Logged in as: $(oc whoami)"
}

build_images() {
    info "Building and pushing container images to OpenShift registry..."

    # OpenShift内部レジストリにログイン
    local registry=$(oc get route default-route -n openshift-image-registry -o jsonpath='{.spec.host}' 2>/dev/null || echo "")

    if [ -z "$registry" ]; then
        warn "OpenShift image registry route not found. Using local builds."
        # ローカルビルド
        if [ -d "$PROJECT_ROOT/ied-simulator" ]; then
            info "Building IED Simulator..."
            podman build -t ied-simulator:latest "$PROJECT_ROOT/ied-simulator"
        fi

        if [ -d "$PROJECT_ROOT/fledgepower-gateway" ]; then
            info "Building FledgePOWER Gateway..."
            podman build -t fledgepower-gateway:latest "$PROJECT_ROOT/fledgepower-gateway"
        fi
    else
        info "Pushing images to OpenShift registry: $registry"
        # TODO: レジストリへのプッシュ実装
    fi
}

deploy() {
    info "Deploying FledgePOWER Playground to OpenShift..."

    check_login

    # Namespace作成
    if oc get namespace "$NAMESPACE" &> /dev/null; then
        info "Namespace $NAMESPACE already exists."
    else
        info "Creating namespace: $NAMESPACE"
        oc create namespace "$NAMESPACE"
    fi

    # 現在のプロジェクトを切り替え
    oc project "$NAMESPACE"

    # イメージビルド
    build_images

    # OpenShiftマニフェストが存在する場合
    if [ -d "$PROJECT_ROOT/openshift" ]; then
        info "Deploying from OpenShift manifests..."
        oc apply -f "$PROJECT_ROOT/openshift/" -R
    elif [ -f "$PROJECT_ROOT/fledgepower-pod.yaml" ]; then
        # Kubernetes YAML（Podマニフェスト）を使用
        info "Deploying from fledgepower-pod.yaml..."
        warn "Note: Using pod manifest directly. For production, use Deployments."
        oc apply -f "$PROJECT_ROOT/fledgepower-pod.yaml"
    else
        error "No deployment manifests found!"
        exit 1
    fi

    info ""
    info "Deployment initiated. Checking status..."
    sleep 5
    show_status

    info ""
    info "Access Grafana via:"
    local grafana_route=$(oc get route grafana -o jsonpath='{.spec.host}' 2>/dev/null || echo "")
    if [ -n "$grafana_route" ]; then
        info "  http://$grafana_route"
    else
        warn "Grafana route not found. You may need to create it manually."
    fi
}

undeploy() {
    info "Removing FledgePOWER Playground from OpenShift..."

    check_login

    if ! oc get namespace "$NAMESPACE" &> /dev/null; then
        warn "Namespace $NAMESPACE does not exist."
        return
    fi

    oc project "$NAMESPACE"

    # 全リソース削除
    if [ -d "$PROJECT_ROOT/openshift" ]; then
        oc delete -f "$PROJECT_ROOT/openshift/" -R --ignore-not-found=true
    elif [ -f "$PROJECT_ROOT/fledgepower-pod.yaml" ]; then
        oc delete -f "$PROJECT_ROOT/fledgepower-pod.yaml" --ignore-not-found=true
    fi

    # Namespace削除（オプション）
    read -p "Do you want to delete the namespace $NAMESPACE? [y/N] " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        oc delete namespace "$NAMESPACE"
        info "Namespace deleted."
    fi

    info "Undeployment completed!"
}

show_status() {
    info "Checking deployment status in namespace: $NAMESPACE"

    check_login

    if ! oc get namespace "$NAMESPACE" &> /dev/null; then
        warn "Namespace $NAMESPACE does not exist."
        return
    fi

    oc project "$NAMESPACE"

    echo ""
    info "Pods:"
    oc get pods

    echo ""
    info "Services:"
    oc get services

    echo ""
    info "Routes:"
    oc get routes

    echo ""
    info "PVCs:"
    oc get pvc
}

show_logs() {
    check_login

    if ! oc get namespace "$NAMESPACE" &> /dev/null; then
        error "Namespace $NAMESPACE does not exist."
        exit 1
    fi

    oc project "$NAMESPACE"

    if [ -n "$2" ]; then
        # 特定のPod/Containerのログ
        info "Fetching logs for: $2"
        oc logs -f "$2"
    else
        # 全Podのログ
        info "Available pods:"
        oc get pods -o name
        echo ""
        warn "Specify a pod name: $0 logs <pod-name>"
    fi
}

port_forward() {
    check_login

    if ! oc get namespace "$NAMESPACE" &> /dev/null; then
        error "Namespace $NAMESPACE does not exist."
        exit 1
    fi

    oc project "$NAMESPACE"

    info "Setting up port forwarding..."
    info "Grafana will be available at http://localhost:3000"

    # Grafana Podを検索
    local grafana_pod=$(oc get pods -l app=grafana -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")

    if [ -n "$grafana_pod" ]; then
        info "Port forwarding to $grafana_pod..."
        oc port-forward "$grafana_pod" 3000:3000
    else
        error "Grafana pod not found!"
        exit 1
    fi
}

# メイン処理
main() {
    check_oc
    check_crc

    case "${1:-deploy}" in
        deploy)
            deploy
            ;;
        undeploy)
            undeploy
            ;;
        status)
            show_status
            ;;
        logs)
            show_logs "$@"
            ;;
        port-forward)
            port_forward
            ;;
        *)
            echo "Usage: $0 {deploy|undeploy|status|logs|port-forward}"
            echo ""
            echo "Commands:"
            echo "  deploy       - Deploy to OpenShift Local"
            echo "  undeploy     - Remove from OpenShift Local"
            echo "  status       - Show deployment status"
            echo "  logs         - Show logs (use 'logs <pod-name>' for specific pod)"
            echo "  port-forward - Forward Grafana port to localhost:3000"
            exit 1
            ;;
    esac
}

main "$@"
