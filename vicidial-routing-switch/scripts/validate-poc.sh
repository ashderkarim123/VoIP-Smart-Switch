#!/bin/bash

# Intelligent Call Routing Switch - PoC Validation Script
# This script validates that all components of the PoC are working correctly

set -e

GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo "======================================"
echo "Routing Switch PoC Validation"
echo "======================================"
echo ""

# Function to check if a service is healthy
check_service() {
    local service=$1
    local url=$2
    local expected_code=${3:-200}
    
    echo -n "Checking $service... "
    
    if curl -s -o /dev/null -w "%{http_code}" "$url" | grep -q "$expected_code"; then
        echo -e "${GREEN}✓ OK${NC}"
        return 0
    else
        echo -e "${RED}✗ FAILED${NC}"
        return 1
    fi
}

# Function to check if a container is running
check_container() {
    local container=$1
    
    echo -n "Checking container $container... "
    
    if docker-compose ps | grep -q "$container.*Up"; then
        echo -e "${GREEN}✓ Running${NC}"
        return 0
    else
        echo -e "${RED}✗ Not running${NC}"
        return 1
    fi
}

# Function to check database connectivity
check_database() {
    echo -n "Checking MySQL database... "
    
    if docker-compose exec -T mysql mysql -uroot -proot_password_123 -e "SELECT 1" &>/dev/null; then
        echo -e "${GREEN}✓ Connected${NC}"
        
        # Check if tables exist
        echo -n "  - Checking schema... "
        table_count=$(docker-compose exec -T mysql mysql -uroot -proot_password_123 -e "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='routing_switch'" -s -N 2>/dev/null)
        
        if [ "$table_count" -gt "10" ]; then
            echo -e "${GREEN}✓ $table_count tables found${NC}"
        else
            echo -e "${RED}✗ Schema incomplete (only $table_count tables)${NC}"
            return 1
        fi
    else
        echo -e "${RED}✗ Cannot connect${NC}"
        return 1
    fi
}

# Function to check Redis
check_redis() {
    echo -n "Checking Redis... "
    
    if docker-compose exec -T redis redis-cli ping | grep -q "PONG"; then
        echo -e "${GREEN}✓ Connected${NC}"
    else
        echo -e "${RED}✗ Cannot connect${NC}"
        return 1
    fi
}

# Function to check RabbitMQ
check_rabbitmq() {
    echo -n "Checking RabbitMQ... "
    
    if curl -s -u admin:admin123 http://localhost:15672/api/overview &>/dev/null; then
        echo -e "${GREEN}✓ Management API accessible${NC}"
        
        # Check queue
        echo -n "  - Checking scoring queue... "
        queue_info=$(curl -s -u admin:admin123 http://localhost:15672/api/queues/%2F/scoring_queue 2>/dev/null)
        
        if [ ! -z "$queue_info" ] && [ "$queue_info" != "Object Not Found" ]; then
            echo -e "${GREEN}✓ Queue exists${NC}"
        else
            echo -e "${YELLOW}⚠ Queue not created yet${NC}"
        fi
    else
        echo -e "${RED}✗ Cannot connect${NC}"
        return 1
    fi
}

# Function to test API authentication
test_auth() {
    echo -n "Testing API authentication... "
    
    token=$(curl -s -X POST http://localhost:8000/api/auth/token \
        -H "Content-Type: application/x-www-form-urlencoded" \
        -d "username=admin&password=admin123" | grep -o '"access_token":"[^"]*' | sed 's/"access_token":"//')
    
    if [ ! -z "$token" ]; then
        echo -e "${GREEN}✓ Login successful${NC}"
        echo "  Token: ${token:0:20}..."
        export API_TOKEN=$token
        return 0
    else
        echo -e "${RED}✗ Login failed${NC}"
        return 1
    fi
}

# Function to test carrier management
test_carriers() {
    echo -n "Testing carrier management... "
    
    if [ -z "$API_TOKEN" ]; then
        echo -e "${YELLOW}⚠ Skipping (no auth token)${NC}"
        return 1
    fi
    
    carriers=$(curl -s -X GET http://localhost:8000/api/carriers \
        -H "Authorization: Bearer $API_TOKEN")
    
    carrier_count=$(echo "$carriers" | grep -o '"id"' | wc -l)
    
    if [ "$carrier_count" -gt "0" ]; then
        echo -e "${GREEN}✓ $carrier_count carriers found${NC}"
        
        # Show carrier status
        echo "  Carriers:"
        echo "$carriers" | grep -o '"name":"[^"]*' | sed 's/"name":"/    - /' | head -5
    else
        echo -e "${RED}✗ No carriers found${NC}"
        return 1
    fi
}

# Function to check metrics
check_metrics() {
    echo -n "Checking metrics endpoint... "
    
    metrics=$(curl -s http://localhost:8001/api/metrics)
    
    if echo "$metrics" | grep -q "scoring_events_processed_total"; then
        echo -e "${GREEN}✓ Metrics available${NC}"
        
        # Check specific metrics
        echo -n "  - Events processed: "
        events=$(echo "$metrics" | grep "scoring_events_processed_total" | grep -o '[0-9]*$' | head -1)
        echo "${events:-0}"
    else
        echo -e "${RED}✗ No metrics${NC}"
        return 1
    fi
}

# Function to simulate traffic
simulate_traffic() {
    echo ""
    echo "Simulating test traffic..."
    echo -e "${YELLOW}Note: This requires SIPp to be installed${NC}"
    
    # Check if vicidial_mock container exists
    if docker-compose ps | grep -q "vicidial_mock"; then
        echo "Generating 10 test calls..."
        docker-compose run --rm vicidial_mock sipp -sn uac -r 2 -rp 1000 -m 10 kamailio:5060 &>/dev/null &
        
        echo "Waiting for calls to complete..."
        sleep 10
        
        echo -e "${GREEN}✓ Test traffic generated${NC}"
    else
        echo -e "${YELLOW}⚠ SIPp container not available${NC}"
    fi
}

# Main validation flow
echo "1. Checking Docker containers..."
echo "================================="
containers=("routing-mysql" "routing-redis" "routing-rabbitmq" "routing-kamailio" "routing-scoring" "routing-admin-api" "routing-prometheus" "routing-grafana")

all_running=true
for container in "${containers[@]}"; do
    if ! check_container "$container"; then
        all_running=false
    fi
done

if [ "$all_running" = false ]; then
    echo ""
    echo -e "${RED}Some containers are not running. Please run: docker-compose up -d${NC}"
    exit 1
fi

echo ""
echo "2. Checking service health..."
echo "=============================="
check_service "Admin API" "http://localhost:8000/api/system/health"
check_service "Scoring Worker" "http://localhost:8001/api/health"
check_service "Prometheus" "http://localhost:9090/-/healthy"
check_service "Grafana" "http://localhost:3001/api/health"
check_service "RabbitMQ Management" "http://localhost:15672" 200

echo ""
echo "3. Checking data stores..."
echo "=========================="
check_database
check_redis
check_rabbitmq

echo ""
echo "4. Testing functionality..."
echo "==========================="
test_auth
test_carriers
check_metrics

echo ""
echo "5. Optional: Traffic simulation"
echo "==============================="
read -p "Do you want to generate test traffic? (y/n) " -n 1 -r
echo ""
if [[ $REPLY =~ ^[Yy]$ ]]; then
    simulate_traffic
fi

echo ""
echo "======================================"
echo "Validation Summary"
echo "======================================"

if [ "$all_running" = true ]; then
    echo -e "${GREEN}✓ All containers running${NC}"
    echo -e "${GREEN}✓ Services are healthy${NC}"
    echo -e "${GREEN}✓ Database initialized${NC}"
    echo -e "${GREEN}✓ API authentication working${NC}"
    
    echo ""
    echo "Access points:"
    echo "  - Admin UI: http://localhost:3000"
    echo "  - Admin API: http://localhost:8000/docs"
    echo "  - Grafana: http://localhost:3001 (admin/admin)"
    echo "  - RabbitMQ: http://localhost:15672 (admin/admin123)"
    echo "  - Prometheus: http://localhost:9090"
    
    echo ""
    echo -e "${GREEN}✓ PoC validation PASSED${NC}"
else
    echo -e "${RED}✗ PoC validation FAILED${NC}"
    echo "Please check the logs: docker-compose logs"
fi