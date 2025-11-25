#!/bin/bash
# Setup script for PoC - prepares environment and provides instructions

set -e

echo "=== Vicidial Routing Switch - PoC Setup ==="
echo ""

# Check prerequisites
echo "Checking prerequisites..."

MISSING=0

if ! command -v docker > /dev/null 2>&1; then
    echo "✗ Docker not found. Please install Docker."
    MISSING=1
else
    echo "✓ Docker found: $(docker --version)"
fi

if ! command -v docker-compose > /dev/null 2>&1 && ! docker compose version > /dev/null 2>&1; then
    echo "✗ Docker Compose not found. Please install Docker Compose."
    MISSING=1
else
    echo "✓ Docker Compose found"
fi

if [ $MISSING -eq 1 ]; then
    echo ""
    echo "Please install missing prerequisites before continuing."
    exit 1
fi

echo ""
echo "Prerequisites check passed!"
echo ""

# Check if ports are available
echo "Checking port availability..."

PORTS=(5060 8000 8080 3000 3306 6379 5672 15672 9090)
OCCUPIED=()

for port in "${PORTS[@]}"; do
    if netstat -an 2>/dev/null | grep -q ":$port " || ss -an 2>/dev/null | grep -q ":$port "; then
        OCCUPIED+=($port)
    fi
done

if [ ${#OCCUPIED[@]} -gt 0 ]; then
    echo "⚠ Warning: The following ports are already in use:"
    for port in "${OCCUPIED[@]}"; do
        echo "  - Port $port"
    done
    echo ""
    echo "You may need to stop services using these ports or modify docker-compose.yml"
else
    echo "✓ All required ports are available"
fi

echo ""
echo "=== Setup Instructions ==="
echo ""
echo "1. Start all services:"
echo "   docker-compose up -d"
echo ""
echo "2. Wait for services to be healthy (30-60 seconds):"
echo "   docker-compose ps"
echo ""
echo "3. Verify database initialization:"
echo "   docker-compose exec mysql mysql -uroot -prootpass vicidial_routing -e 'SHOW TABLES;'"
echo ""
echo "4. Access Admin UI:"
echo "   http://localhost:8080"
echo ""
echo "5. View metrics in Grafana:"
echo "   http://localhost:3000 (admin/admin)"
echo ""
echo "6. Run acceptance tests:"
echo "   ./tests/acceptance_tests.sh"
echo ""
echo "7. Stop services:"
echo "   docker-compose down"
echo ""
echo "For more information, see:"
echo "  - docs/QUICKSTART.md"
echo "  - docs/DEPLOYMENT.md"
echo ""
