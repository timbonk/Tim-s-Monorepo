#!/bin/bash
set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Get the directory where this script is located
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

echo -e "${GREEN}=== Test Environment Setup ===${NC}"

# Check if Docker is installed
if ! command -v docker &> /dev/null; then
    echo -e "${RED}Error: Docker is not installed or not in PATH${NC}"
    echo ""
    echo "Docker Desktop is required to run Elasticsearch for tests."
    echo ""
    echo "Installation instructions:"
    echo "  → Visit: https://docs.docker.com/desktop/setup/install/mac-install/"
    echo "  → Download Docker.dmg for your Mac (Intel or Apple Silicon)"
    echo "  → Drag Docker.app to Applications folder"
    echo "  → Open Docker Desktop and accept the agreement"
    echo ""
    echo "After installing, start Docker Desktop and run this script again."
    exit 1
fi

# Check if Docker daemon is running
if ! docker info &> /dev/null; then
    echo -e "${RED}Error: Docker daemon is not running${NC}"
    echo ""
    echo "Docker is installed but not running."
    echo ""
    echo "Start Docker Desktop:"
    echo "  → Open Docker Desktop from Applications"
    echo "  → Or use Spotlight: Cmd+Space, type 'Docker'"
    echo ""
    echo "After starting Docker, run this script again."
    exit 1
fi

echo -e "${YELLOW}Checking Elasticsearch container status...${NC}"

# Check if container is already running
if docker ps --format '{{.Names}}' | grep -q "^elasticsearch_test$"; then
    echo -e "${GREEN}Elasticsearch container is already running${NC}"
else
    # Start Elasticsearch
    echo -e "${YELLOW}Starting Elasticsearch container...${NC}"
    docker-compose -f docker-compose.test.yml up -d
    
    # Wait for Elasticsearch to be healthy
    echo -e "${YELLOW}Waiting for Elasticsearch to be ready...${NC}"
    RETRY_COUNT=0
    MAX_RETRIES=30
    
    while [ $RETRY_COUNT -lt $MAX_RETRIES ]; do
        if curl -s http://localhost:9200/_cluster/health > /dev/null 2>&1; then
            echo -e "${GREEN}Elasticsearch is ready!${NC}"
            break
        fi
        
        RETRY_COUNT=$((RETRY_COUNT + 1))
        echo -n "."
        sleep 2
    done
    echo ""
    
    if [ $RETRY_COUNT -eq $MAX_RETRIES ]; then
        echo -e "${RED}Error: Elasticsearch failed to start within 60 seconds${NC}"
        exit 1
    fi
fi

# Set environment variable for tests
export ELASTICSEARCH_TEST_HOST="http://localhost:9200"

echo -e "${GREEN}✓ Test environment ready!${NC}"
echo ""
echo "Environment variables set:"
echo "  ELASTICSEARCH_TEST_HOST=http://localhost:9200"
echo ""
echo "To use this in your current shell, run:"
echo -e "  ${YELLOW}source ./setup_tests.sh${NC}  (or: . ./setup_tests.sh)"
echo ""
echo "Or set the env var manually:"
echo -e "  ${YELLOW}export ELASTICSEARCH_TEST_HOST=http://localhost:9200${NC}"
echo ""
echo "You can now run tests with:"
echo "  pytest tests/agents/ -v"
echo "  pytest tests/analytics/ -v"
echo ""
echo "To stop Elasticsearch when done:"
echo "  docker-compose -f tests/docker-compose.test.yml down"

