# node_utils

Node.js utilities for jobs that need to call TypeScript/JavaScript code, specifically the BlockNote markdown conversion functions from `workflows/frontend/lib/server-blocknote`.

## Container Setup

The Modal image must be configured to copy and install the Node.js dependencies. Add this to your job's image definition:

```python
image = (
    modal.Image.debian_slim()
    .apt_install("git", "nodejs", "npm")
    .pip_install_from_requirements("requirements.txt")
    # Copy server-blocknote source from workflows, then overlay build config from node_utils
    .add_local_dir("../workflows/frontend/lib/server-blocknote", "/app/blocknote/src", copy=True)
    .add_local_dir("node_utils", "/app/blocknote", copy=True)
    .run_commands("cd /app/blocknote && npm install")
)
```

This:
1. Installs Node.js and npm in the container
2. Copies the server-blocknote TypeScript source to `/app/blocknote/src`
3. Copies the CLI wrapper and package.json to `/app/blocknote`
4. Runs `npm install` to install dependencies (including `tsx` for running TypeScript directly)

## Python API

Import from `node_utils.blocknote`:

```python
from node_utils.blocknote import (
    MarkdownInput,
    markdown_to_blocks,
    blocks_to_markdown,
    validate_blocks,
)

# Convert markdown to BlockNote blocks (batch operation)
results = markdown_to_blocks([
    MarkdownInput(markdown="# Hello World"),
    MarkdownInput(markdown="Some paragraph text"),
])
# results is a list of block arrays, one per input

# Convert blocks back to markdown
markdown_list = blocks_to_markdown(results)
# markdown_list is a list of markdown strings

# Validate blocks for markdown compatibility
validation_results = validate_blocks(results)
for result in validation_results:
    if not result.valid:
        for error in result.errors:
            print(f"{error.path}: {error.message}")
```

All operations are batch-only to avoid Node.js/JSDOM startup overhead per file.

## CLI Usage

The CLI can also be called directly for debugging:

```bash
# From /app/blocknote in the container
echo '[{"markdown": "# Hello"}]' | npx tsx cli.ts markdownToBlocks
echo '[{"blocks": [...]}]' | npx tsx cli.ts blocksToMarkdown
echo '[{"blocks": [...]}]' | npx tsx cli.ts validate
```

## Running Tests

From the jobs directory with the venv activated:

```bash
cd /path/to/jobs
source venv/bin/activate
python3 -m pytest tests/node_utils/test_blocknote.py -v
```

The tests require Node.js to be installed and will be skipped if it's not available.

## How It Works

1. `cli.ts` sets up JSDOM globals to provide DOM APIs that BlockNote requires
2. It dynamically imports the server-blocknote module after DOM setup
3. The Python wrapper (`blocknote.py`) calls the CLI via subprocess with JSON stdin/stdout
4. `tsx` runs the TypeScript directly without a separate build step
