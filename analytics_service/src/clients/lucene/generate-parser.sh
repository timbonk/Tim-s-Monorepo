#!/bin/bash
# Generates lucene.parser.ts from lucene.grammar using peggy + ts-pegjs
#
# Prerequisites:
#   yarn add -D peggy ts-pegjs
#
# Usage:
#   ./clients/lucene/generate-parser.sh
#
# Or add to package.json scripts:
#   "generate:lucene-parser": "./clients/lucene/generate-parser.sh"

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

npx peggy \
  --plugin ts-pegjs \
  --extra-options-file "$SCRIPT_DIR/peggy.config.json" \
  -o "$SCRIPT_DIR/lucene.parser.ts" \
  "$SCRIPT_DIR/lucene.grammar"

echo "Generated lucene.parser.ts"
