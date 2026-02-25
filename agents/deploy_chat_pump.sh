#!/bin/bash

# Deploy the chat-pump Modal app
#
# Usage:
#   Local: source venv/bin/activate && ENV=dev ./deploy_chat_pump.sh
#   CI/CD: ENV is set via GitHub Actions workflow

set -e

if [ -z "$ENV" ]; then
  echo "Error: ENV must be set (dev or prod)"
  echo "Usage: ENV=dev ./deploy_chat_pump.sh"
  exit 1
fi

if [ "$ENV" = "local" ] || [ "$ENV" = "dev" ]; then
  MODAL_ENV="dev"
elif [ "$ENV" = "prod" ]; then
  MODAL_ENV="main"
else
  echo "Error: ENV must be 'local', 'dev', or 'prod'"
  exit 1
fi

echo "Deploying chat-pump to Modal $MODAL_ENV environment..."

# Ensure module imports work (e.g., from vault import get_secret)
export PYTHONPATH="${PYTHONPATH:-}:$(pwd)"

# Deploy using module syntax
modal deploy --env=$MODAL_ENV -m chat_pump.modal_coordinator

echo "Deployment complete!"
echo ""
echo "Verify with: modal app list --env=$MODAL_ENV"
echo "View logs with: modal app logs chat-pump --env=$MODAL_ENV"