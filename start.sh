#!/bin/bash
# Quick start script for Intelligent Call Routing Switch PoC

set -e

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo -e "${GREEN}"
echo "================================================"
echo "  Intelligent Call Routing Switch - Quick Start"
echo "================================================"
echo -e "${NC}"

# Check prerequisites
echo -e "${YELLOW}Checking prerequisites...${NC}"

# Check Docker
if ! command -v docker &> /dev/null; then
    echo -e "${RED}Error: Docker is not installed${NC}"
    echo "Please install Docker: https://docs.docker.com/get-docker/"
    exit 1
fi
echo -e "${GREEN}✓ Docker installed${NC}"

# Check Docker Compose
if ! command -v docker-compose &> /dev/null; then
    echo -e "${RED}Error: Docker Compose is not installed${NC}"
    echo "Please install Docker Compose: https://docs.docker.com/compose/install/"
    exit 1
fi
echo -e "${GREEN}✓ Docker Compose installed${NC}"

# Check available memory
TOTAL_MEM=$(free -g | awk '/^Mem:/{print $2}')
if [ "$TOTAL_MEM" -lt 8 ]; then
    echo -e "${YELLOW}Warning: Less than 8GB RAM detected. System may run slow.${NC}"
    echo -e "${YELLOW}Recommended: 16GB+ RAM for optimal performance${NC}"
    read -p "Continue anyway? (y/N) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

# Check disk space
AVAILABLE_SPACE=$(df -BG . | awk 'NR==2 {print $4}' | sed 's/G//')
if [ "$AVAILABLE_SPACE" -lt 20 ]; then
    echo -e "${RED}Error: Less than 20GB disk space available${NC}"
    echo "Please free up disk space before continuing"
    exit 1
fi
echo -e "${GREEN}✓ Sufficient disk space available${NC}"

echo ""
echo -e "${YELLOW}Starting services...${NC}"

# Start Docker Compose
docker-compose up -d

echo ""
echo -e "${YELLOW}Waiting for services to initialize (60 seconds)...${NC}"
sleep 10

# Show progress
for i in {1..5}; do
    echo -ne "${YELLOW}[$i/5] Initializing...${NC}\r"
    sleep 10
done
echo ""

# Check service health
echo ""
echo -e "${YELLOW}Checking service health...${NC}"

# Check MySQL
if docker-compose exec -T mysql mysql -uroot -prootpass123 -e "SELECT 1" > /dev/null 2>&1; then
    echo -e "${GREEN}✓ MySQL is healthy${NC}"
else
    echo -e "${RED}✗ MySQL is not healthy${NC}"
fi

# Check Redis
if docker-compose exec -T redis redis-cli ping > /dev/null 2>&1; then
    echo -e "${GREEN}✓ Redis is healthy${NC}"
else
    echo -e "${RED}✗ Redis is not healthy${NC}"
fi

# Check RabbitMQ
if curl -s -u routing:routingpass123 http://localhost:15672/api/overview > /dev/null 2>&1; then
    echo -e "${GREEN}✓ RabbitMQ is healthy${NC}"
else
    echo -e "${RED}✗ RabbitMQ is not healthy (may still be starting)${NC}"
fi

# Check Admin API
sleep 5
if curl -s http://localhost:8000/health > /dev/null 2>&1; then
    echo -e "${GREEN}✓ Admin API is healthy${NC}"
else
    echo -e "${RED}✗ Admin API is not healthy (may still be starting)${NC}"
fi

# Check Scoring Worker
if curl -s http://localhost:8001/health > /dev/null 2>&1; then
    echo -e "${GREEN}✓ Scoring Worker is healthy${NC}"
else
    echo -e "${RED}✗ Scoring Worker is not healthy (may still be starting)${NC}"
fi

echo ""
echo -e "${GREEN}================================================"
echo "  Setup Complete!"
echo "================================================${NC}"
echo ""
echo "Access the system at:"
echo ""
echo -e "  ${YELLOW}Admin API:${NC}      http://localhost:8000/docs"
echo -e "  ${YELLOW}Grafana:${NC}        http://localhost:3001 (admin/admin)"
echo -e "  ${YELLOW}Prometheus:${NC}     http://localhost:9090"
echo -e "  ${YELLOW}RabbitMQ:${NC}       http://localhost:15672 (routing/routingpass123)"
echo ""
echo "Quick commands:"
echo ""
echo -e "  ${YELLOW}View logs:${NC}         docker-compose logs -f"
echo -e "  ${YELLOW}Check status:${NC}      docker-compose ps"
echo -e "  ${YELLOW}Stop services:${NC}     docker-compose down"
echo -e "  ${YELLOW}Run tests:${NC}         cd tests/acceptance && ./verify_acceptance.sh"
echo ""
echo "Next steps:"
echo ""
echo "  1. View carriers:    curl http://localhost:8000/api/v1/carriers | jq"
echo "  2. Check metrics:    curl http://localhost:8001/metrics/carriers | jq"
echo "  3. Open Grafana:     http://localhost:3001"
echo "  4. Run basic test:   cd tests/sipp && ./run_basic_test.sh"
echo ""
echo "Documentation: ./docs/"
echo ""
echo -e "${GREEN}Happy routing! 🚀${NC}"
