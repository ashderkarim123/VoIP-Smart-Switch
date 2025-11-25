#!/bin/bash
# Validation script for Vicidial Routing Switch setup

set -e

echo "=== Validating Vicidial Routing Switch Setup ==="
echo ""

ERRORS=0
WARNINGS=0

# Check required files exist
echo "1. Checking required files..."
REQUIRED_FILES=(
    "docker-compose.yml"
    "docker/init.sql"
    "docker/kamailio/Dockerfile"
    "docker/kamailio/kamailio.cfg"
    "scoring-worker/main.py"
    "scoring-worker/Dockerfile"
    "admin-api/main.py"
    "admin-api/Dockerfile"
    "admin-ui/Dockerfile"
    "config/scoring_config.yaml"
)

for file in "${REQUIRED_FILES[@]}"; do
    if [ -f "$file" ]; then
        echo "  ✓ $file"
    else
        echo "  ✗ MISSING: $file"
        ((ERRORS++))
    fi
done

echo ""

# Check Docker Compose syntax
echo "2. Validating Docker Compose syntax..."
if command -v docker-compose > /dev/null 2>&1; then
    if docker-compose config > /dev/null 2>&1; then
        echo "  ✓ docker-compose.yml syntax is valid"
    else
        echo "  ✗ docker-compose.yml has syntax errors"
        ((ERRORS++))
    fi
else
    echo "  ⚠ docker-compose not installed (skipping syntax check)"
    ((WARNINGS++))
fi

echo ""

# Check Python files syntax
echo "3. Validating Python files..."
if command -v python3 > /dev/null 2>&1; then
    PYTHON_FILES=(
        "scoring-worker/main.py"
        "admin-api/main.py"
        "docker/kamailio/publish_event.py"
    )
    
    for file in "${PYTHON_FILES[@]}"; do
        if [ -f "$file" ]; then
            if python3 -m py_compile "$file" 2>/dev/null; then
                echo "  ✓ $file"
            else
                echo "  ✗ Syntax error in $file"
                ((ERRORS++))
            fi
        fi
    done
else
    echo "  ⚠ python3 not installed (skipping syntax check)"
    ((WARNINGS++))
fi

echo ""

# Check SQL syntax (basic)
echo "4. Validating SQL files..."
if [ -f "docker/init.sql" ]; then
    # Basic check for common SQL keywords
    if grep -q "CREATE TABLE" docker/init.sql && grep -q "INSERT INTO" docker/init.sql; then
        echo "  ✓ docker/init.sql appears valid"
    else
        echo "  ⚠ docker/init.sql may be incomplete"
        ((WARNINGS++))
    fi
fi

echo ""

# Check YAML files
echo "5. Validating YAML files..."
if command -v python3 > /dev/null 2>&1; then
    YAML_FILES=(
        "config/scoring_config.yaml"
        "monitoring/prometheus/prometheus.yml"
    )
    
    for file in "${YAML_FILES[@]}"; do
        if [ -f "$file" ]; then
            if python3 -c "import yaml; yaml.safe_load(open('$file'))" 2>/dev/null; then
                echo "  ✓ $file"
            else
                echo "  ✗ Invalid YAML in $file"
                ((ERRORS++))
            fi
        fi
    done
else
    echo "  ⚠ python3 not installed (skipping YAML check)"
    ((WARNINGS++))
fi

echo ""

# Check documentation
echo "6. Checking documentation..."
DOC_FILES=(
    "README.md"
    "docs/ARCHITECTURE.md"
    "docs/DEPLOYMENT.md"
    "docs/RUNBOOK.md"
    "docs/SECURITY.md"
    "docs/QUICKSTART.md"
)

for file in "${DOC_FILES[@]}"; do
    if [ -f "$file" ]; then
        echo "  ✓ $file"
    else
        echo "  ⚠ Missing: $file"
        ((WARNINGS++))
    fi
done

echo ""

# Summary
echo "=== Validation Summary ==="
echo "Errors: $ERRORS"
echo "Warnings: $WARNINGS"
echo ""

if [ $ERRORS -eq 0 ]; then
    echo "✓ Setup validation PASSED"
    exit 0
else
    echo "✗ Setup validation FAILED ($ERRORS errors)"
    exit 1
fi
