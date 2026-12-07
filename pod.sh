#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
POD_FILE="${SCRIPT_DIR}/pod.yaml"
POD_NAME="sisifo-pod"

build_images() {
    echo "Construyendo imagen de Redis..."
    podman build -t localhost/sisifo-redis:latest -f "${SCRIPT_DIR}/redis/Dockerfile" "${SCRIPT_DIR}/redis"

    echo "Construyendo imagen de DuckDB..."
    podman build -t localhost/sisifo-duckdb:latest -f "${SCRIPT_DIR}/duckdb/Dockerfile" "${SCRIPT_DIR}/duckdb"

    echo "Construyendo imagen de Django..."
    podman build -t localhost/sisifo-django:latest -f "${SCRIPT_DIR}/Dockerfile" "${SCRIPT_DIR}"

    echo "Construyendo imagen de Express..."
    podman build -t localhost/sisifo-express:latest -f "${SCRIPT_DIR}/express-client/Dockerfile" "${SCRIPT_DIR}/express-client"

    echo "Construyendo imagen de React Admin..."
    podman build -t localhost/sisifo-react-admin:latest -f "${SCRIPT_DIR}/react-admin-app/Dockerfile" "${SCRIPT_DIR}/react-admin-app"
}

up() {
    build_images
    echo "Levantando el Pod ${POD_NAME}..."
    podman kube play "${POD_FILE}"
    echo "Pod iniciado. Django: http://localhost:8000 | Express: http://localhost:3000 | React Admin: http://localhost:8080"
}

down() {
    echo "Deteniendo y eliminando el Pod ${POD_NAME}..."
    podman kube down "${POD_FILE}"
}

status() {
    podman pod ps --filter "name=${POD_NAME}"
    podman ps -a --pod --filter "pod=${POD_NAME}"
}

logs() {
    local container="${1:-django}"
    podman logs -f "${POD_NAME}-${container}"
}

start() {
    podman pod start "${POD_NAME}"
}

stop() {
    podman pod stop "${POD_NAME}"
}

case "${1:-}" in
    build)
        build_images
        ;;
    up)
        up
        ;;
    down)
        down
        ;;
    status)
        status
        ;;
    logs)
        logs "${2:-django}"
        ;;
    start)
        start
        ;;
    stop)
        stop
        ;;
    *)
        echo "Uso: $0 {build|up|down|status|logs|start|stop [django|duckdb|redis|express|react-admin]}"
        exit 1
        ;;
esac
