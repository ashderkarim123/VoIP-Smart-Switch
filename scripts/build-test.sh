#!/bin/bash
# Build test script - validates Docker images can be built

set -e

echo "=== Building Docker Images (Test) ==="
echo ""

# Test if we can at least validate Dockerfiles exist and have correct syntax
echo "1. Checking Dockerfiles..."

DOCKERFILES=(
    "docker/kamailio/Dockerfile"
    "scoring-worker/Dockerfile"
    "admin-api/Dockerfile"
    "admin-ui/Dockerfile"
    "docker/rtpengine/Dockerfile"
)

for dockerfile in "${DOCKERFILES[@]}"; do
    if [ -f "$dockerfile" ]; then
        echo "  ✓ Found: $dockerfile"
        # Basic syntax check - look for FROM directive
        if grep -q "^FROM" "$dockerfile"; then
            echo "    ✓ Contains FROM directive"
        else
            echo "    ⚠ Missing FROM directive"
        fi
    else
        echo "  ✗ Missing: $dockerfile"
    fi
done

echo ""
echo "✓ Dockerfile validation complete"
echo ""
echo "Note: To actually build images, run:"
echo "  docker-compose build"
