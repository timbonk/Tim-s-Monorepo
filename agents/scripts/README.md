# agents/scripts

Developer scripts and tools for the agents service.

## Available Tools

### Chatbot CLI (`chatbot_cli/`)

Interactive terminal client for testing the REST chat API.

**Quick start:**
```bash
python scripts/chatbot_cli/chatbot_cli.py --help
```

See [chatbot_cli/README.md](chatbot_cli/README.md) for full documentation.

## Running Scripts

All scripts should be run from the `agents/` directory:

```bash
python scripts/{tool_name}/{script_name}.py
```

## Adding New Scripts

1. Create a new folder: `scripts/{your_tool_name}/`
2. Add your script(s) and a README.md explaining:
   - What the script does
   - How to run it
   - Required dependencies
   - Examples
3. Update this index (scripts/README.md) with a brief description and quick start command

## Structure

Each tool should be self-contained in its own directory:

```
scripts/
├── README.md           # This file
└── {tool_name}/
    ├── README.md       # Tool-specific documentation
    ├── {script}.py     # Main script
    └── ...             # Additional files
```
