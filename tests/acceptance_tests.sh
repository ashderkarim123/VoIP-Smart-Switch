#!/bin/bash
# Acceptance Test Suite for Vicidial Routing Switch

set -e

API_URL="http://localhost:8000"
KAMAILIO_HOST="localhost"
KAMAILIO_PORT="5060"

echo "=== Vicidial Routing Switch - Acceptance Tests ==="
echo ""

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

PASSED=0
FAILED=0

test_result() {
    if [ $1 -eq 0 ]; then
        echo -e "${GREEN}✓ PASSED${NC}: $2"
        ((PASSED++))
    else
        echo -e "${RED}✗ FAILED${NC}: $2"
        ((FAILED++))
    fi
}

# Test 1: Health Checks
echo "Test 1: Service Health Checks"
echo "----------------------------"

# Admin API health
if curl -s -f "${API_URL}/health" > /dev/null; then
    test_result 0 "Admin API is healthy"
else
    test_result 1 "Admin API is not healthy"
fi

# Scoring worker health (via API proxy or direct)
if curl -s -f "http://localhost:8001/health" > /dev/null 2>&1; then
    test_result 0 "Scoring worker is healthy"
else
    test_result 1 "Scoring worker is not healthy"
fi

# MySQL connectivity
if docker-compose exec -T mysql mysql -uroot -prootpass -e "SELECT 1" > /dev/null 2>&1; then
    test_result 0 "MySQL is accessible"
else
    test_result 1 "MySQL is not accessible"
fi

# Redis connectivity
if docker-compose exec -T redis redis-cli ping | grep -q PONG; then
    test_result 0 "Redis is accessible"
else
    test_result 1 "Redis is not accessible"
fi

echo ""

# Test 2: Carrier Management
echo "Test 2: Carrier Management API"
echo "-------------------------------"

# List carriers
CARRIERS=$(curl -s "${API_URL}/api/carriers")
if echo "$CARRIERS" | jq -e '. | length > 0' > /dev/null 2>&1; then
    test_result 0 "Carriers list endpoint works"
    CARRIER_COUNT=$(echo "$CARRIERS" | jq '. | length')
    echo "  Found $CARRIER_COUNT carriers"
else
    test_result 1 "Carriers list endpoint failed"
fi

# Get metrics
METRICS=$(curl -s "${API_URL}/api/metrics/carriers")
if echo "$METRICS" | jq -e '. | length > 0' > /dev/null 2>&1; then
    test_result 0 "Metrics endpoint works"
else
    test_result 1 "Metrics endpoint failed"
fi

echo ""

# Test 3: Database Schema
echo "Test 3: Database Schema Validation"
echo "-----------------------------------"

SCHEMA_CHECK=$(docker-compose exec -T mysql mysql -uroot -prootpass vicidial_routing -e "
    SELECT COUNT(*) as count FROM information_schema.tables 
    WHERE table_schema = 'vicidial_routing' 
    AND table_name IN ('carriers', 'dispatcher', 'call_events', 'carrier_metrics')
" 2>/dev/null | tail -n 1)

if [ "$SCHEMA_CHECK" -ge 4 ]; then
    test_result 0 "All required tables exist"
else
    test_result 1 "Missing required tables"
fi

echo ""

# Test 4: Redis Bucket Schema
echo "Test 4: Redis Bucket Operations"
echo "--------------------------------"

# Test Redis write/read
docker-compose exec -T redis redis-cli SET "test:bucket:123" "42" > /dev/null 2>&1
VALUE=$(docker-compose exec -T redis redis-cli GET "test:bucket:123" 2>/dev/null | tr -d '\r\n')

if [ "$VALUE" = "42" ]; then
    test_result 0 "Redis bucket operations work"
    docker-compose exec -T redis redis-cli DEL "test:bucket:123" > /dev/null 2>&1
else
    test_result 1 "Redis bucket operations failed"
fi

echo ""

# Test 5: Scoring Worker Functionality
echo "Test 5: Scoring Worker Functionality"
echo "------------------------------------"

# Check if scoring worker has computed scores
SCORES=$(curl -s "${API_URL}/api/metrics/carriers" | jq -r '.[] | select(.score != null) | .score' | head -1)

if [ -n "$SCORES" ]; then
    test_result 0 "Scoring worker has computed scores"
else
    echo -e "${YELLOW}⚠ WARNING${NC}: No scores computed yet (may need test calls)"
fi

echo ""

# Test 6: Dispatcher Flags Update
echo "Test 6: Dispatcher Flags Update"
echo "-------------------------------"

# Get dispatcher flags from database
FLAGS=$(docker-compose exec -T mysql mysql -uroot -prootpass vicidial_routing -e "
    SELECT flags FROM dispatcher WHERE carrier_id IS NOT NULL LIMIT 1
" 2>/dev/null | tail -n 1 | tr -d '\r\n ')

if [ -n "$FLAGS" ] && [ "$FLAGS" != "NULL" ]; then
    test_result 0 "Dispatcher flags are set"
    echo "  Sample flags value: $FLAGS"
else
    test_result 1 "Dispatcher flags not set"
fi

echo ""

# Test 7: SIP Routing (if SIPp available)
echo "Test 7: SIP Routing Test"
echo "------------------------"

if command -v sipp > /dev/null 2>&1; then
    echo "  Sending test INVITE..."
    if timeout 10 sipp -sn uac -s 1001 -m 1 -r 1 -d 1000 "${KAMAILIO_HOST}:${KAMAILIO_PORT}" > /tmp/sipp_test.log 2>&1; then
        test_result 0 "SIP routing test completed"
    else
        test_result 1 "SIP routing test failed (check logs)"
    fi
else
    echo -e "${YELLOW}⚠ SKIPPED${NC}: SIPp not installed"
fi

echo ""

# Summary
echo "=== Test Summary ==="
echo "-------------------"
echo -e "${GREEN}Passed: $PASSED${NC}"
echo -e "${RED}Failed: $FAILED${NC}"
echo ""

if [ $FAILED -eq 0 ]; then
    echo -e "${GREEN}All tests passed!${NC}"
    exit 0
else
    echo -e "${RED}Some tests failed. Please review the output above.${NC}"
    exit 1
fi
