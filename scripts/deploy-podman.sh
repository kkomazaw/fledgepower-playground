#!/bin/bash
# FledgePOWER Playground - Podman デプロイスクリプト
# Usage: ./scripts/deploy-podman.sh [start|stop|status|logs]

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
POD_NAME="fledgepower-playground"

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

check_podman() {
    if ! command -v podman &> /dev/null; then
        error "Podman is not installed. Please install Podman first."
        echo "Visit: https://podman.io/getting-started/installation"
        exit 1
    fi
    info "Podman version: $(podman --version)"
}

build_images() {
    info "Building container images..."

    # IED Simulator
    if [ -d "$PROJECT_ROOT/ied-simulator" ]; then
        info "Building IED Simulator image..."
        podman build -t localhost/ied-simulator:latest "$PROJECT_ROOT/ied-simulator"
    else
        warn "ied-simulator directory not found, skipping..."
    fi

    # FledgePOWER Gateway
    if [ -d "$PROJECT_ROOT/fledgepower-gateway" ]; then
        info "Building FledgePOWER Gateway image..."
        podman build -t localhost/fledgepower-gateway:latest "$PROJECT_ROOT/fledgepower-gateway"
    else
        warn "fledgepower-gateway directory not found, skipping..."
    fi
}

start_pod() {
    info "Starting FledgePOWER Playground with Podman Compose..."

    cd "$PROJECT_ROOT"

    # イメージビルド
    build_images

    # Check if podman-compose is available
    if command -v podman-compose &> /dev/null; then
        info "Using podman-compose..."
        podman-compose -f podman-compose.yaml up -d
    else
        warn "podman-compose not found, using podman run manually..."

        # Create network
        podman network create fledgepower-net 2>/dev/null || true

        # Start containers manually
        info "Starting Mosquitto..."
        podman run -d --name mosquitto \
            --network fledgepower-net \
            -p 1883:1883 \
            -v "$PROJECT_ROOT/central-datacenter/mosquitto/config:/mosquitto/config:Z" \
            docker.io/eclipse-mosquitto:2

        info "Starting InfluxDB..."
        podman run -d --name influxdb \
            --network fledgepower-net \
            -p 8086:8086 \
            -e DOCKER_INFLUXDB_INIT_MODE=setup \
            -e DOCKER_INFLUXDB_INIT_USERNAME=admin \
            -e DOCKER_INFLUXDB_INIT_PASSWORD=admin123 \
            -e DOCKER_INFLUXDB_INIT_ORG=fledgepower \
            -e DOCKER_INFLUXDB_INIT_BUCKET=substation_data \
            -e DOCKER_INFLUXDB_INIT_ADMIN_TOKEN=my-super-secret-token \
            docker.io/influxdb:2.7

        info "Waiting for InfluxDB to be ready..."
        sleep 10

        info "Starting Telegraf..."
        podman run -d --name telegraf \
            --network fledgepower-net \
            --user 0:0 \
            --entrypoint /usr/bin/telegraf \
            -v "$PROJECT_ROOT/central-datacenter/telegraf/config/telegraf.conf:/etc/telegraf/telegraf.conf:ro,Z" \
            -e INFLUXDB_TOKEN=my-super-secret-token \
            docker.io/telegraf:1.28 \
            --config /etc/telegraf/telegraf.conf

        info "Starting Grafana..."
        podman run -d --name grafana \
            --network fledgepower-net \
            -p 3000:3000 \
            -v "$PROJECT_ROOT/central-datacenter/grafana/provisioning:/etc/grafana/provisioning:Z" \
            -v "$PROJECT_ROOT/central-datacenter/grafana/dashboards:/var/lib/grafana/dashboards:Z" \
            -e GF_SECURITY_ADMIN_USER=admin \
            -e GF_SECURITY_ADMIN_PASSWORD=admin \
            docker.io/grafana/grafana:10.2.0

        info "Starting IED Simulator..."
        podman run -d --name ied-simulator \
            --network fledgepower-net \
            -p 10102:10102 \
            -e SERVER_PORT=10102 \
            localhost/ied-simulator:latest

        info "Waiting for IED Simulator to start..."
        sleep 5

        info "Starting FledgePOWER Gateway..."
        podman run -d --name fledgepower-gateway \
            --network fledgepower-net \
            -e IED_ADDRESS=ied-simulator \
            -e IED_PORT=10102 \
            -e MQTT_BROKER=mosquitto \
            localhost/fledgepower-gateway:latest
    fi

    info "Waiting for containers to be ready..."
    sleep 5

    info "FledgePOWER Playground started successfully!"
    info ""
    info "Access URLs:"
    info "  - Grafana:         http://localhost:3000 (admin/admin)"
    info "  - InfluxDB:        http://localhost:8086 (admin/admin123)"
    info ""
    info "Check status with: $0 status"
    info "View logs with:    $0 logs"
}

stop_pod() {
    info "Stopping FledgePOWER Playground..."

    cd "$PROJECT_ROOT"

    # Check if podman-compose is available
    if command -v podman-compose &> /dev/null && [ -f "podman-compose.yaml" ]; then
        info "Using podman-compose..."
        podman-compose -f podman-compose.yaml down
    else
        info "Stopping containers manually..."
        podman stop fledgepower-gateway ied-simulator grafana telegraf influxdb mosquitto 2>/dev/null || true
        podman rm fledgepower-gateway ied-simulator grafana telegraf influxdb mosquitto 2>/dev/null || true
        info "Containers stopped and removed"
    fi
}

status_pod() {
    info "Checking container status..."
    echo ""

    # Show all FledgePOWER containers
    podman ps -a --filter name=ied-simulator --filter name=fledgepower-gateway \
        --filter name=mosquitto --filter name=influxdb --filter name=telegraf \
        --filter name=grafana --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
}

logs_pod() {
    info "Fetching logs..."

    # 特定のコンテナを指定する場合
    if [ -n "$2" ]; then
        podman logs -f "$2"
    else
        # 全コンテナのログを表示
        warn "Specify a container name: $0 logs <container-name>"
        info "Available containers:"
        podman ps --filter name=ied-simulator --filter name=fledgepower-gateway \
            --filter name=mosquitto --filter name=influxdb --filter name=telegraf \
            --filter name=grafana --format "  - {{.Names}}"
    fi
}

cleanup() {
    info "Cleaning up resources..."

    # Stop and remove containers
    stop_pod

    # Remove network
    podman network rm fledgepower-net 2>/dev/null || true

    # ボリューム削除（オプション）
    read -p "Do you want to delete volumes (data will be lost)? [y/N] " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        podman volume ls --filter name=fledge --quiet | xargs -r podman volume rm
        podman volume ls --filter name=mosquitto --quiet | xargs -r podman volume rm
        podman volume ls --filter name=influxdb --quiet | xargs -r podman volume rm
        podman volume ls --filter name=grafana --quiet | xargs -r podman volume rm
        info "Volumes deleted."
    fi

    info "Cleanup completed!"
}

# メイン処理
main() {
    check_podman

    case "${1:-start}" in
        start)
            start_pod
            ;;
        stop)
            stop_pod
            ;;
        restart)
            stop_pod
            sleep 2
            start_pod
            ;;
        status)
            status_pod
            ;;
        logs)
            logs_pod "$@"
            ;;
        build)
            build_images
            ;;
        cleanup)
            cleanup
            ;;
        *)
            echo "Usage: $0 {start|stop|restart|status|logs|build|cleanup}"
            echo ""
            echo "Commands:"
            echo "  start   - Start the FledgePOWER playground"
            echo "  stop    - Stop the FledgePOWER playground"
            echo "  restart - Restart the FledgePOWER playground"
            echo "  status  - Show pod and container status"
            echo "  logs    - Show logs (use 'logs <container-name>' for specific container)"
            echo "  build   - Build container images"
            echo "  cleanup - Remove pod and optionally volumes"
            exit 1
            ;;
    esac
}

main "$@"
