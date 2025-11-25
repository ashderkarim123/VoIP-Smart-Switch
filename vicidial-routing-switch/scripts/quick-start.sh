#!/bin/bash

# Intelligent Call Routing Switch - Quick Start Script
# This script quickly sets up and starts the entire PoC environment

set -e

GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}======================================"
echo "  Intelligent Call Routing Switch"
echo "        Quick Start Setup"
echo "======================================${NC}"
echo ""

# Function to print status
print_status() {
    echo -e "${YELLOW}▶ $1${NC}"
}

# Function to print success
print_success() {
    echo -e "${GREEN}✓ $1${NC}"
}

# Function to print error
print_error() {
    echo -e "${RED}✗ $1${NC}"
}

# Check Docker and Docker Compose
print_status "Checking prerequisites..."

if ! command -v docker &> /dev/null; then
    print_error "Docker is not installed. Please install Docker first."
    exit 1
fi

if ! command -v docker-compose &> /dev/null; then
    print_error "Docker Compose is not installed. Please install Docker Compose first."
    exit 1
fi

print_success "Docker and Docker Compose found"

# Check if .env file exists
if [ ! -f .env ]; then
    print_status "Creating .env file from template..."
    if [ -f .env.example ]; then
        cp .env.example .env
        print_success ".env file created"
    else
        print_error ".env.example not found. Creating minimal .env..."
        cat > .env <<EOL
ENVIRONMENT=development
MYSQL_ROOT_PASSWORD=root_password_123
MYSQL_PASSWORD=routing_pass_123
SECRET_KEY=dev_secret_key_change_in_production
EOL
        print_success "Minimal .env file created"
    fi
else
    print_success ".env file already exists"
fi

# Create necessary directories
print_status "Creating necessary directories..."
mkdir -p logs data
print_success "Directories created"

# Stop any existing containers
print_status "Stopping any existing containers..."
docker-compose down 2>/dev/null || true
print_success "Cleanup complete"

# Pull latest images
print_status "Pulling Docker images..."
docker-compose pull 2>/dev/null || true
print_success "Images ready"

# Build custom images
print_status "Building custom Docker images..."
docker-compose build --no-cache
print_success "Images built successfully"

# Start services
print_status "Starting all services..."
docker-compose up -d

# Wait for services to be ready
print_status "Waiting for services to initialize (30 seconds)..."
sleep 30

# Check service health
print_status "Checking service health..."

services_healthy=true

# Check MySQL
if docker-compose exec -T mysql mysql -uroot -proot_password_123 -e "SELECT 1" &>/dev/null; then
    print_success "MySQL is ready"
else
    print_error "MySQL is not ready"
    services_healthy=false
fi

# Check Redis
if docker-compose exec -T redis redis-cli ping | grep -q "PONG"; then
    print_success "Redis is ready"
else
    print_error "Redis is not ready"
    services_healthy=false
fi

# Check RabbitMQ
if curl -s -u admin:admin123 http://localhost:15672/api/overview &>/dev/null; then
    print_success "RabbitMQ is ready"
else
    print_error "RabbitMQ is not ready"
    services_healthy=false
fi

# Check Admin API
if curl -s http://localhost:8000/api/system/health | grep -q "healthy"; then
    print_success "Admin API is ready"
else
    print_error "Admin API is not ready"
    services_healthy=false
fi

# Check Scoring Worker
if curl -s http://localhost:8001/api/health | grep -q "healthy"; then
    print_success "Scoring Worker is ready"
else
    print_error "Scoring Worker is not ready"
    services_healthy=false
fi

echo ""
echo -e "${BLUE}======================================"
echo "        Setup Complete!"
echo "======================================${NC}"

if [ "$services_healthy" = true ]; then
    echo ""
    echo -e "${GREEN}All services are running successfully!${NC}"
    echo ""
    echo "Access Points:"
    echo "  • Admin UI:        http://localhost:3000"
    echo "    Login:           admin / admin123"
    echo ""
    echo "  • Grafana:         http://localhost:3001"
    echo "    Login:           admin / admin"
    echo ""
    echo "  • RabbitMQ:        http://localhost:15672"
    echo "    Login:           admin / admin123"
    echo ""
    echo "  • Prometheus:      http://localhost:9090"
    echo ""
    echo "  • API Docs:        http://localhost:8000/docs"
    echo ""
    echo "Next Steps:"
    echo "  1. Open Admin UI at http://localhost:3000"
    echo "  2. Configure carriers and routing rules"
    echo "  3. Generate test traffic: docker-compose run vicidial_mock sipp -sn uac -r 10 -m 100 kamailio:5060"
    echo "  4. Monitor metrics in Grafana"
    echo ""
    echo "To validate the setup:"
    echo "  ./scripts/validate-poc.sh"
    echo ""
    echo "To view logs:"
    echo "  docker-compose logs -f [service_name]"
    echo ""
    echo "To stop all services:"
    echo "  docker-compose down"
else
    echo ""
    echo -e "${YELLOW}⚠ Warning: Some services may not be fully ready.${NC}"
    echo ""
    echo "Check logs for details:"
    echo "  docker-compose logs [service_name]"
    echo ""
    echo "You can also check the status with:"
    echo "  docker-compose ps"
fi

echo ""
echo -e "${BLUE}Thank you for using the Intelligent Call Routing Switch!${NC}"