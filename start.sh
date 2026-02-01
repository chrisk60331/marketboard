#!/bin/bash

# Backboard Marketplace Startup Script
# ------------------------------------

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo -e "${GREEN}"
echo "╔═══════════════════════════════════════════╗"
echo "║       Backboard Marketplace               ║"
echo "╚═══════════════════════════════════════════╝"
echo -e "${NC}"

# Check for Docker and docker-compose
if ! command -v docker &> /dev/null; then
    echo -e "${RED}Error: Docker is not installed${NC}"
    echo "Please install Docker to run this application"
    exit 1
fi

if ! command -v docker-compose &> /dev/null && ! docker compose version &> /dev/null; then
    echo -e "${RED}Error: docker-compose is not installed${NC}"
    echo "Please install docker-compose to run this application"
    exit 1
fi

# Check for .env file
if [ ! -f ".env" ]; then
    echo -e "${YELLOW}Warning: .env file not found${NC}"
    echo "Creating .env from example..."
    
    if [ -f ".env.example" ]; then
        cp .env.example .env
        echo -e "${YELLOW}Please edit .env and set your BACKBOARD_API_KEY${NC}"
    else
        cat > .env << EOF
# Backboard API Configuration
BACKBOARD_API_KEY=your_api_key_here

# Flask Configuration
FLASK_HOST=0.0.0.0
FLASK_PORT=5001
FLASK_DEBUG=false
EOF
        echo -e "${YELLOW}Created .env file. Please set your BACKBOARD_API_KEY${NC}"
    fi
fi

# Load environment variables
export $(grep -v '^#' .env | xargs)

# Check for API key
if [ -z "$BACKBOARD_API_KEY" ] || [ "$BACKBOARD_API_KEY" = "your_api_key_here" ]; then
    echo -e "${RED}Error: BACKBOARD_API_KEY not set in .env file${NC}"
    echo "Please add your Backboard API key to the .env file"
    exit 1
fi

# Use docker compose (newer) or docker-compose (older)
if docker compose version &> /dev/null; then
    DOCKER_COMPOSE_CMD="docker compose"
else
    DOCKER_COMPOSE_CMD="docker-compose"
fi

echo -e "${GREEN}Building and starting Docker containers...${NC}"
echo ""

# Build and start containers
$DOCKER_COMPOSE_CMD up --build

echo -e "${GREEN}Server started on http://localhost:5001${NC}"
