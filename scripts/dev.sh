#!/bin/bash
# scripts/dev.sh - Start all services with dynamic ports

set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(dirname "$SCRIPT_DIR")"

# Colors
GREEN='\033[0;32m'; YELLOW='\033[0;33m'; RED='\033[0;31m'; NC='\033[0m'

# Check if uv is installed
if ! command -v uv &> /dev/null; then
    echo -e "${RED}Error: uv is not installed. Please install it first:${NC}"
    echo "curl -LsSf https://astral.sh/uv/install.sh | sh"
    exit 1
fi

fail_with_fix() {
    local message=$1
    local fix_command=$2
    echo -e "${RED}Error: ${message}${NC}"
    echo -e "${YELLOW}Fix:${NC} ${fix_command}"
    exit 1
}

require_command() {
    local cmd=$1
    local install_hint=$2
    if ! command -v "$cmd" >/dev/null 2>&1; then
        fail_with_fix "'$cmd' is not installed." "$install_hint"
    fi
}

check_postgres_prereqs() {
    local install_hint="brew install postgresql && brew services start postgresql"
    require_command psql "$install_hint"
    require_command createuser "$install_hint"
    require_command createdb "$install_hint"

    if ! psql -d postgres -Atqc "SELECT 1;" >/dev/null 2>&1; then
        fail_with_fix \
            "Cannot connect to local PostgreSQL database 'postgres'." \
            "Ensure PostgreSQL is running, then run: createuser -s postgres && createdb giga_support"
    fi

    local postgres_superuser
    postgres_superuser="$(psql -d postgres -Atqc "SELECT 1 FROM pg_roles WHERE rolname='postgres' AND rolsuper" 2>/dev/null || true)"
    if [ "$postgres_superuser" != "1" ]; then
        fail_with_fix \
            "PostgreSQL superuser role 'postgres' is missing." \
            "Run: createuser -s postgres"
    fi

    local giga_support_db
    giga_support_db="$(psql -d postgres -Atqc "SELECT 1 FROM pg_database WHERE datname='giga_support'" 2>/dev/null || true)"
    if [ "$giga_support_db" != "1" ]; then
        fail_with_fix \
            "PostgreSQL database 'giga_support' does not exist." \
            "Run: createdb giga_support"
    fi

    if ! psql -h localhost -p 5433 -U postgres -d analytics -Atqc "SELECT 1;" >/dev/null 2>&1; then
        fail_with_fix \
            "Cannot connect to PostgreSQL 18 analytics database on port 5433." \
            "See Notion getting-started guide: install postgresql@18, configure it on port 5433, then run: cd db/analytics && make setup"
    fi
}

check_aws_prereqs() {
    require_command aws "brew install awscli"

    local aws_access_key
    local aws_secret_key
    aws_access_key="${AWS_ACCESS_KEY_ID:-$(aws configure get aws_access_key_id 2>/dev/null || true)}"
    aws_secret_key="${AWS_SECRET_ACCESS_KEY:-$(aws configure get aws_secret_access_key 2>/dev/null || true)}"

    if [ -z "$aws_access_key" ] || [ -z "$aws_secret_key" ]; then
        fail_with_fix \
            "AWS CLI is not configured with an access key and secret key." \
            "Run: aws configure"
    fi
}

check_npm_auth_prereqs() {
    local npmrc_path="$HOME/.npmrc"
    if [ ! -f "$npmrc_path" ]; then
        fail_with_fix \
            "~/.npmrc was not found." \
            "Add //registry.npmjs.org/:_authToken=<your_token> to ~/.npmrc"
    fi

    if ! grep -Eq '^[[:space:]]*//registry\.npmjs\.org/:_authToken=[^[:space:]]+' "$npmrc_path"; then
        fail_with_fix \
            "Missing npm auth token for registry.npmjs.org in ~/.npmrc." \
            "Add //registry.npmjs.org/:_authToken=<your_token> to ~/.npmrc"
    fi
}

# other preflightchecks
check_postgres_prereqs
check_aws_prereqs
check_npm_auth_prereqs
require_command dbmate "brew install dbmate"

# Setup venv using uv if missing
setup_venv() {
    local svc=$1
    local python_version=$2
    if [ ! -d "$ROOT/$svc/venv" ]; then
        echo -e "${YELLOW}Setting up venv for $svc (Python $python_version)...${NC}"
        (cd "$ROOT/$svc" && uv venv venv --python "$python_version")
        (cd "$ROOT/$svc" && source venv/bin/activate && uv pip install -r requirements.txt)
    fi
}

# Setup frontend if missing
setup_frontend() {
    if [ ! -d "$ROOT/workflows/frontend/node_modules" ]; then
        echo -e "${YELLOW}Installing frontend dependencies...${NC}"
        (cd "$ROOT/workflows/frontend" && yarn install --frozen-lockfile)
    fi
}

# Setup analytics_service if missing
setup_analytics_service() {
    if [ ! -d "$ROOT/analytics_service/node_modules" ]; then
        echo -e "${YELLOW}Installing analytics_service dependencies...${NC}"
        (cd "$ROOT/analytics_service" && yarn install --frozen-lockfile)
    fi
}

# Auto-setup on first run (in parallel)
setup_venv giga_support 3.12 & PID1=$!
setup_venv agents 3.12 & PID2=$!
setup_venv jobs 3.12 & PID3=$!
setup_frontend & PID4=$!
setup_analytics_service & PID5=$!

# Wait for all setup jobs and fail if any failed
SETUP_FAILED=0
wait $PID1 || { echo -e "${RED}giga_support setup failed${NC}"; SETUP_FAILED=1; }
wait $PID2 || { echo -e "${RED}agents setup failed${NC}"; SETUP_FAILED=1; }
wait $PID3 || { echo -e "${RED}jobs setup failed${NC}"; SETUP_FAILED=1; }
wait $PID4 || { echo -e "${RED}frontend setup failed${NC}"; SETUP_FAILED=1; }
wait $PID5 || { echo -e "${RED}analytics_service setup failed${NC}"; SETUP_FAILED=1; }

if [ $SETUP_FAILED -ne 0 ]; then
    echo -e "${RED}Setup failed. Check errors above.${NC}"
    exit 1
fi

# Find available port starting from base
find_port() {
    local port=$1
    while lsof -i :$port >/dev/null 2>&1; do
        port=$((port + 1))
    done
    echo $port
}

# Allocate ports (use wide gaps to avoid collision since services start async)
GIGA_PORT=$(find_port 8000)
AGENTS_PORT=$(find_port 8100)
JOBS_PORT=$(find_port 8200)
ANALYTICS_PORT=$(find_port 8300)
CONSOLE_BACKEND_PORT=$(find_port 8400)
FE_PORT=$(find_port 3000)

echo -e "${GREEN}=== Starting Development Environment ===${NC}"
echo "giga_support:    http://localhost:$GIGA_PORT"
echo "agents:          http://localhost:$AGENTS_PORT"
echo "jobs:            http://localhost:$JOBS_PORT"
echo "analytics:       http://localhost:$ANALYTICS_PORT"
echo "console-backend: http://localhost:$CONSOLE_BACKEND_PORT"
echo -e "${GREEN}Frontend:        http://localhost:$FE_PORT${NC}"
echo ""

# Cleanup on exit - kill all descendant processes
cleanup() {
    echo -e "\n${YELLOW}Stopping services...${NC}"
    # Kill all processes listening on our ports
    for port in $GIGA_PORT $AGENTS_PORT $JOBS_PORT $ANALYTICS_PORT $CONSOLE_BACKEND_PORT $FE_PORT; do
        lsof -ti :$port | xargs kill -9 2>/dev/null || true
    done
    # Kill any Python processes running from our venvs
    pkill -9 -f "$ROOT/giga_support/venv" 2>/dev/null || true
    pkill -9 -f "$ROOT/agents/venv" 2>/dev/null || true
    pkill -9 -f "$ROOT/jobs/venv" 2>/dev/null || true
    # Kill any tsx processes for analytics_service
    pkill -9 -f "tsx.*analytics_service" 2>/dev/null || true
    # Also kill any remaining child processes
    pkill -9 -P $$ 2>/dev/null || true
    wait 2>/dev/null
    echo -e "${GREEN}Done${NC}"
}
trap cleanup EXIT INT TERM

# Export env vars for inter-service communication
export ENV=local
export AWS_REGION=us-east-1
export AWS_DEFAULT_REGION=us-east-1
export POLICY_BACKEND_URL="http://localhost:$GIGA_PORT"
export AGENTS_BACKEND_URL="http://localhost:$AGENTS_PORT"
export AGENTS_INTERNAL_URL="http://localhost:$AGENTS_PORT"
export JOBS_URL="http://localhost:$JOBS_PORT"
export NEXT_PUBLIC_BACKEND_API_URL="http://localhost:$GIGA_PORT"
export NEXT_PUBLIC_AGENTS_BACKEND_URL="http://localhost:$AGENTS_PORT"
export NEXT_PUBLIC_AGENTS_WEBSOCKET_URL="ws://localhost:$AGENTS_PORT/chat/ws"
export ANALYTICS_URL="http://localhost:$ANALYTICS_PORT"
export NEXT_PUBLIC_BACKEND_ANALYTICS_URL="http://localhost:$ANALYTICS_PORT"
export CONSOLE_BACKEND_URL="http://localhost:$CONSOLE_BACKEND_PORT"
export DATABASE_PRIMARY_URL="postgresql://postgres@localhost:5432/giga_support"
export DATABASE_ANALYTICS_URL="postgresql://postgres@localhost:5433/analytics"
export ANALYTICS_TOKEN="local-analytics-token"

# Frontend auth config (PropelAuth)
export NEXT_PUBLIC_AUTH_URL="https://83908137.propelauthtest.com"
export DISABLE_CSP=true

# Generate frontend .env.local (Next.js needs this for NEXT_PUBLIC_* vars)
cat > "$ROOT/workflows/frontend/.env.local" << EOF
NEXT_PUBLIC_BACKEND_API_URL=http://localhost:$GIGA_PORT
NEXT_PUBLIC_AGENTS_BACKEND_URL=http://localhost:$AGENTS_PORT
NEXT_PUBLIC_AGENTS_WEBSOCKET_URL=ws://localhost:$AGENTS_PORT/chat/ws
AGENTS_INTERNAL_URL=http://localhost:$AGENTS_PORT
NEXT_PUBLIC_AUTH_URL=https://83908137.propelauthtest.com
ANALYTICS_URL=http://localhost:$ANALYTICS_PORT
NEXT_PUBLIC_BACKEND_ANALYTICS_URL=http://localhost:$ANALYTICS_PORT
CONSOLE_BACKEND_URL=http://localhost:$CONSOLE_BACKEND_PORT
DISABLE_CSP=true
ENV=local
AWS_REGION=us-east-1
AWS_DEFAULT_REGION=us-east-1
EOF

# Start giga_support (Django)
(
    cd "$ROOT/giga_support"
    source venv/bin/activate
    # Run migrations
    python manage.py migrate

    # Create superuser if it doesn't exist
    echo "from django.contrib.auth import get_user_model; User = get_user_model(); User.objects.filter(username='user').exists() or User.objects.create_superuser('user', 'user@gigaml.com', 'user')" | python manage.py shell

    ENV=local python manage.py runserver 0.0.0.0:$GIGA_PORT 2>&1 | sed "s/^/[giga_support] /"
) &

# Start agents (FastAPI)
(
    cd "$ROOT/agents"
    source venv/bin/activate
    uvicorn main:app --host 0.0.0.0 --port $AGENTS_PORT --reload 2>&1 | sed "s/^/[agents]       /"
) &

# Start agents LiveKit worker
(
    cd "$ROOT/agents"
    source venv/bin/activate
    ./run_livekit_worker.sh 2>&1 | sed "s/^/[livekit]      /"
) &

# Start jobs (FastAPI)
(
    cd "$ROOT/jobs"
    source venv/bin/activate
    uvicorn main:fast_api_app --host 0.0.0.0 --port $JOBS_PORT --reload 2>&1 | sed "s/^/[jobs]         /"
) &

# Run analytics DB migrations (PG 18 on port 5433)
(
    cd "$ROOT/db/analytics"
    DATABASE_URL="postgres://postgres@localhost:5433/analytics?sslmode=disable" make up 2>&1 | sed "s/^/[analytics-db]  /"
)

# Start analytics server (Node/Express)
(
    cd "$ROOT/analytics_service"
    PORT=$ANALYTICS_PORT npx tsx watch src/http/analytics/start.ts 2>&1 | sed "s/^/[analytics]     /"
) &

# Start console-backend server (Node/Express)
(
    cd "$ROOT/analytics_service"
    PORT=$CONSOLE_BACKEND_PORT npx tsx watch src/http/console/start.ts 2>&1 | sed "s/^/[console-be]    /"
) &

# Start frontend (Next.js)
(
    cd "$ROOT/workflows/frontend"
    yarn dev -p $FE_PORT 2>&1 | sed "s/^/[frontend]     /"
) &

# Wait for all background jobs
wait
