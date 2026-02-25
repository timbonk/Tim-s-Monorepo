#!/bin/bash
set -euo pipefail

if [ -n "${ENV:-}" ]; then
  if [ "$ENV" = "local" ] || [ "$ENV" = "dev" ]; then
    MODAL_ENV="dev"
  elif [ "$ENV" = "prod" ]; then
    MODAL_ENV="main"
  else
    echo "Error: ENV must be either 'local', 'dev', or 'prod'"
    exit 1
  fi

  echo "Starting parallel deployment to $MODAL_ENV environment..."
  
  # Ensure module imports like -m jobs.<module>.main work when running from jobs/
  export PYTHONPATH="${PYTHONPATH:-}:$(pwd)/.."
  
  # Prevent Python from writing .pyc files - avoids race condition during parallel deploys
  export PYTHONDONTWRITEBYTECODE=1
  
  # Array to track PIDs and their corresponding module names
  declare -a PIDS
  declare -a MODULES
  
  # Function to deploy a module and track its PID
  deploy() {
    local module=$1
    modal deploy --env=$MODAL_ENV -m "$module" &
    PIDS+=($!)
    MODULES+=("$module")
  }
  
  # Run all deployments in parallel
  deploy jobs.main
  deploy jobs.ingest_kb_docs.main
  deploy jobs.elastic.main
  deploy jobs.agent_policies.main
  deploy jobs.session_analysis.main
  deploy jobs.litmus.main
  deploy jobs.insights.main
  deploy jobs.intents.main
  deploy jobs.ingest_transcripts.main
  deploy jobs.scrape_kb_docs.main
  deploy jobs.scrape_kb_docs.scheduler
  deploy jobs.ui_tests.main
  deploy jobs.git_build_commit.main
  deploy jobs.git_sync.main

  # Wait for all jobs and check exit codes
  FAILED_MODULES=()
  for i in "${!PIDS[@]}"; do
    if ! wait "${PIDS[$i]}"; then
      FAILED_MODULES+=("${MODULES[$i]}")
    fi
  done
  
  if [ "${#FAILED_MODULES[@]}" -gt 0 ]; then
    echo ""
    echo "========================================"
    echo "DEPLOYMENT FAILURES (${#FAILED_MODULES[@]}):"
    echo "========================================"
    for module in "${FAILED_MODULES[@]}"; do
      echo "  ❌ $module"
    done
    echo "========================================"
    exit 1
  fi
  
  echo "All deployments completed successfully!"
else
  echo "No deployment: ENV variable not set"
  exit 1
fi
