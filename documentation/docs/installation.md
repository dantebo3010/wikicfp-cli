# Installation

This guide covers multiple ways to install WikiCFP Scanner.

## Prerequisites

Before installing, ensure you have:

- **Python 3.10+** - Check with `python --version`
- **uv** - Fast Python package manager ([install guide](https://github.com/astral-sh/uv))
- **Claude Code CLI** (optional) - for relevance ranking ([install guide](https://claude.com/claude-code)). Without it, `scan` still runs and ranks by deadline and CORE tier.

## Installation Methods

### Method 1: Using uv (Recommended)

The fastest way to install as a global CLI tool:

```bash
uv tool install git+https://github.com/dipankar/wikicfp-cli
```

Verify the installation:

```bash
wikicfp --version
```

### Method 2: From Source

Clone the repository and use the install script:

```bash
git clone https://github.com/dipankar/wikicfp-cli
cd wikicfp-cli
./install.sh
```

### Method 3: Using pip

Install directly with pip:

```bash
pip install git+https://github.com/dipankar/wikicfp-cli
```

### Method 4: Development Installation

For contributing or modifying the code:

```bash
git clone https://github.com/dipankar/wikicfp-cli
cd wikicfp-cli
uv sync --all-extras
```

Run commands with `uv run`:

```bash
uv run wikicfp --help
```

## Verifying Installation

After installation, verify everything works:

```bash
# Check version
wikicfp --version

# List available categories
wikicfp list-categories
```

You should see the version number and a list of 20 CS categories.

## Setting Up Claude CLI

WikiCFP Scanner asks Claude for relevance scores through the Claude Code CLI (`claude -p`). It is optional: if `claude` is missing or not signed in, `scan` prints a warning and ranks by deadline and CORE tier only (use `--no-ai` to skip it deliberately).

### Install Claude CLI

Follow the official installation guide at [claude.com/claude-code](https://claude.com/claude-code).

### Authenticate

```bash
claude auth
```

### Verify

```bash
claude --version
```

### Custom Claude Path

If Claude is installed in a non-standard location, set the `CLAUDE_PATH` environment variable:

```bash
export CLAUDE_PATH=/path/to/claude
```

Add this to your shell profile (`~/.bashrc`, `~/.zshrc`) for persistence.

## Optional: Download CORE Rankings

For conference tier information (A*, A, B, C rankings), download the CORE rankings:

```bash
wikicfp download-core
```

This saves to `~/.local/share/wikicfp-scanner/core_rankings.csv` (or `$XDG_DATA_HOME/...`), which `scan` reads by default. Use `-o PATH` plus `WIKICFP_CORE_RANKINGS=PATH` (or `scan --core-rankings PATH`) for another location. If the automatic download fails, export the CSV from the [CORE portal](https://portal.core.edu.au/conf-ranks/) and save it there.

## Troubleshooting

### "Command not found: wikicfp"

Ensure the installation directory is in your PATH:

```bash
# For uv tool installations
export PATH="$HOME/.local/bin:$PATH"
```

### "Python version not supported"

WikiCFP Scanner requires Python 3.10+. Upgrade Python or use pyenv to manage versions.

### "Claude CLI not found"

See [Setting Up Claude CLI](#setting-up-claude-cli) above.

## Next Steps

- [Quick Start Guide](quickstart.md) - Run your first scan
- [CLI Reference](cli-reference.md) - Full command documentation
