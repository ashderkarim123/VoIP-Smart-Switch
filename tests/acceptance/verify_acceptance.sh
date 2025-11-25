#!/bin/bash
# Acceptance test verification for Intelligent Call Routing Switch

set -e

echo "======================================"
echo "  Acceptance Test Verification"
echo "======================================"
echo ""

PASS_COUNT=0
FAIL_COUNT=0
TOTAL_TESTS=0

# Color codes
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

function test_check() {
    local test_name=$1
    local test_result=$2
    local expected=$3
    
    TOTAL_TESTS=$((TOTAL_TESTS + 1))
    
    if [ "$test_result" == "$expected" ]; then
        echo -e "${GREEN}[PASS]${NC} $test_name"
        PASS_COUNT=$((PASS_COUNT + 1))
    else
        echo -e "${RED}[FAIL]${NC} $test_name"
        echo "  Expected: $expected, Got: $test_result"
        FAIL_COUNT=$((FAIL_COUNT + 1))
    fi
}

function test_check_range() {
    local test_name=$1
    local value=$2
    local min=$3
    local max=$4
    
    TOTAL_TESTS=$((TOTAL_TESTS + 1))
    
    if (( $(echo "$value >= $min && $value <= $max" | bc -l) )); then
        echo -e "${GREEN}[PASS]${NC} $test_name (value: $value, range: $min-$max)"
        PASS_COUNT=$((PASS_COUNT + 1))
    else
        echo -e "${RED}[FAIL]${NC} $test_name (value: $value, expected range: $min-$max)"
        FAIL_COUNT=$((FAIL_COUNT + 1))
    fi
}

echo "1. Infrastructure Tests"
echo "------------------------"

# Test MySQL
if docker-compose exec -T mysql mysql -uroot -prootpass123 -e "SELECT 1" > /dev/null 2>&1; then
    test_check "MySQL is accessible" "pass" "pass"
else
    test_check "MySQL is accessible" "fail" "pass"
fi

# Test Redis
if docker-compose exec -T redis redis-cli ping > /dev/null 2>&1; then
    test_check "Redis is accessible" "pass" "pass"
else
    test_check "Redis is accessible" "fail" "pass"
fi

# Test RabbitMQ
if curl -s -u routing:routingpass123 http://localhost:15672/api/overview > /dev/null 2>&1; then
    test_check "RabbitMQ is accessible" "pass" "pass"
else
    test_check "RabbitMQ is accessible" "fail" "pass"
fi

# Test Kamailio
if docker-compose exec -T kamailio kamctl moni | grep -q "Up"; then
    test_check "Kamailio is running" "pass" "pass"
else
    test_check "Kamailio is running" "fail" "pass"
fi

echo ""
echo "2. Database Schema Tests"
echo "------------------------"

# Check carriers table exists
if docker-compose exec -T mysql mysql -uroot -prootpass123 routing -e "DESCRIBE carriers" > /dev/null 2>&1; then
    test_check "carriers table exists" "pass" "pass"
else
    test_check "carriers table exists" "fail" "pass"
fi

# Check dispatcher table exists
if docker-compose exec -T mysql mysql -uroot -prootpass123 routing -e "DESCRIBE dispatcher" > /dev/null 2>&1; then
    test_check "dispatcher table exists" "pass" "pass"
else
    test_check "dispatcher table exists" "fail" "pass"
fi

# Check seed data
CARRIER_COUNT=$(docker-compose exec -T mysql mysql -uroot -prootpass123 routing -sN -e "SELECT COUNT(*) FROM carriers")
if [ "$CARRIER_COUNT" -ge 3 ]; then
    test_check "Seed carriers loaded (count: $CARRIER_COUNT)" "pass" "pass"
else
    test_check "Seed carriers loaded (count: $CARRIER_COUNT)" "fail" "pass"
fi

echo ""
echo "3. API Tests"
echo "------------"

# Test Admin API health
API_HEALTH=$(curl -s http://localhost:8000/health | grep -o '"status":"healthy"' || echo "")
if [ -n "$API_HEALTH" ]; then
    test_check "Admin API health check" "pass" "pass"
else
    test_check "Admin API health check" "fail" "pass"
fi

# Test Scoring Worker API
WORKER_HEALTH=$(curl -s http://localhost:8001/health | grep -o '"status":"healthy"' || echo "")
if [ -n "$WORKER_HEALTH" ]; then
    test_check "Scoring Worker health check" "pass" "pass"
else
    test_check "Scoring Worker health check" "fail" "pass"
fi

# Test carrier list endpoint
CARRIER_LIST=$(curl -s http://localhost:8000/api/v1/carriers)
if echo "$CARRIER_LIST" | grep -q "Mock Carrier"; then
    test_check "Admin API carrier list" "pass" "pass"
else
    test_check "Admin API carrier list" "fail" "pass"
fi

echo ""
echo "4. Scoring System Tests"
echo "------------------------"

# Check carrier metrics exist
METRICS_COUNT=$(docker-compose exec -T mysql mysql -uroot -prootpass123 routing -sN -e "SELECT COUNT(*) FROM carrier_metrics")
if [ "$METRICS_COUNT" -ge 3 ]; then
    test_check "Carrier metrics initialized (count: $METRICS_COUNT)" "pass" "pass"
else
    test_check "Carrier metrics initialized (count: $METRICS_COUNT)" "fail" "pass"
fi

# Check dispatcher flags
DISPATCHER_FLAGS=$(docker-compose exec -T mysql mysql -uroot -prootpass123 routing -sN -e "SELECT COUNT(*) FROM dispatcher WHERE flags > 0")
if [ "$DISPATCHER_FLAGS" -ge 1 ]; then
    test_check "Dispatcher flags set (count: $DISPATCHER_FLAGS)" "pass" "pass"
else
    test_check "Dispatcher flags set (count: $DISPATCHER_FLAGS)" "fail" "pass"
fi

echo ""
echo "5. Monitoring Tests"
echo "-------------------"

# Test Prometheus
if curl -s http://localhost:9090/-/healthy | grep -q "Prometheus is Healthy"; then
    test_check "Prometheus is healthy" "pass" "pass"
else
    test_check "Prometheus is healthy" "fail" "pass"
fi

# Test Grafana
if curl -s http://localhost:3001/api/health | grep -q "ok"; then
    test_check "Grafana is healthy" "pass" "pass"
else
    test_check "Grafana is healthy" "fail" "pass"
fi

echo ""
echo "6. Functional Tests"
echo "-------------------"

# Test carrier enable/disable
CARRIER_ID=1
curl -s -X POST http://localhost:8000/api/v1/carriers/$CARRIER_ID/disable > /dev/null
sleep 2
DISABLED=$(docker-compose exec -T mysql mysql -uroot -prootpass123 routing -sN -e "SELECT enabled FROM carriers WHERE id=$CARRIER_ID")
if [ "$DISABLED" == "0" ]; then
    test_check "Carrier disable functionality" "pass" "pass"
else
    test_check "Carrier disable functionality" "fail" "pass"
fi

curl -s -X POST http://localhost:8000/api/v1/carriers/$CARRIER_ID/enable > /dev/null
sleep 2
ENABLED=$(docker-compose exec -T mysql mysql -uroot -prootpass123 routing -sN -e "SELECT enabled FROM carriers WHERE id=$CARRIER_ID")
if [ "$ENABLED" == "1" ]; then
    test_check "Carrier enable functionality" "pass" "pass"
else
    test_check "Carrier enable functionality" "fail" "pass"
fi

echo ""
echo "======================================"
echo "  Test Summary"
echo "======================================"
echo "Total tests: $TOTAL_TESTS"
echo -e "${GREEN}Passed: $PASS_COUNT${NC}"
echo -e "${RED}Failed: $FAIL_COUNT${NC}"
echo ""

if [ $FAIL_COUNT -eq 0 ]; then
    echo -e "${GREEN}✓ All acceptance tests passed!${NC}"
    exit 0
else
    echo -e "${RED}✗ Some acceptance tests failed${NC}"
    exit 1
fi
