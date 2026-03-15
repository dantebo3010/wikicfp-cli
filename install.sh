#!/bin/bash
# Install wikicfp-scanner globally using uv

set -e

echo "Installing wikicfp-scanner..."

# Check if uv is installed
if ! command -v uv &> /dev/null; then
    echo "uv not found. Installing uv..."
    curl -LsSf https://astral.sh/uv/install.sh | sh
    export PATH="$HOME/.local/bin:$PATH"
fi

# Install wikicfp as a global tool
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
uv tool install --force "$SCRIPT_DIR"

echo ""
echo "Installation complete!"
echo "Run 'wikicfp --help' to get started."
