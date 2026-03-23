# Installation

This guide covers multiple ways to install WikiCFP Scanner.

## Prerequisites

Before installing, ensure you have:

- **Python 3.10+** - Check with `python --version`
- **uv** - Fast Python package manager ([install guide](https://github.com/astral-sh/uv))
- **Claude CLI** - For AI-powered analysis ([install guide](https://claude.ai/code))

## Installation Methods

### Method 1: Using uv (Recommended)

The fastest way to install as a global CLI tool:

```bash
uv tool install git+https://github.com/neul-labs/wikicfp-cli
```

Verify the installation:

```bash
wikicfp --version
```

### Method 2: From Source

Clone the repository and use the install script:

```bash
git clone https://github.com/neul-labs/wikicfp-cli
cd wikicfp-cli
./install.sh
```

### Method 3: Using pip

Install directly with pip:

```bash
pip install git+https://github.com/neul-labs/wikicfp-cli
```

### Method 4: Development Installation

For contributing or modifying the code:

```bash
git clone https://github.com/neul-labs/wikicfp-cli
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

WikiCFP Scanner uses Claude AI for relevance analysis. The Claude CLI must be installed and authenticated.

### Install Claude CLI

Follow the official installation guide at [claude.ai/code](https://claude.ai/code).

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
wikicfp download-core -o data/core_rankings.csv
```

If automatic download fails, manually download from [CORE Portal](https://portal.core.edu.au/conf-ranks/) and save to `data/core_rankings.csv`.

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
