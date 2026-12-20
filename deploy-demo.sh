#!/usr/bin/env bash
# OM-1 Immich Bridge - Demo Deployment Script
# Einfaches Deployment für Demo-Zwecke

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "=========================================="
echo "  OM-1 Immich Bridge - Demo Deployment"
echo "=========================================="
echo ""

# Check if Docker is available
if ! command -v docker &> /dev/null; then
    echo "❌ Docker ist nicht installiert oder nicht im PATH."
    exit 1
fi

# Check if docker compose is available
if ! docker compose version &> /dev/null; then
    echo "❌ Docker Compose ist nicht verfügbar."
    exit 1
fi

echo "📦 Baue und starte Container..."
docker compose -f docker-compose.demo.yml up -d --build

echo ""
echo "⏳ Warte auf Healthcheck..."
sleep 5

# Check if container is running
if docker compose -f docker-compose.demo.yml ps | grep -q "running\|Up"; then
    echo ""
    echo "✅ Demo erfolgreich gestartet!"
    echo ""
    echo "🌐 Webinterface: http://localhost:8080"
    echo "📖 API-Docs:     http://localhost:8080/docs"
    echo ""
    echo "Mit folgenden Befehlen verwalten:"
    echo "  Logs anzeigen:  docker compose -f docker-compose.demo.yml logs -f"
    echo "  Stoppen:        docker compose -f docker-compose.demo.yml down"
    echo "  Neu starten:    docker compose -f docker-compose.demo.yml restart"
else
    echo "❌ Container konnte nicht gestartet werden."
    echo "   Logs prüfen: docker compose -f docker-compose.demo.yml logs"
    exit 1
fi
