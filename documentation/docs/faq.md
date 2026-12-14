# FAQ & Troubleshooting

Common questions and solutions for WikiCFP Scanner.

## Frequently Asked Questions

### General

??? question "What is WikiCFP Scanner?"
    WikiCFP Scanner is a CLI tool that helps researchers find relevant academic conferences for their papers. It scrapes WikiCFP, analyzes your paper with Claude AI, and ranks conferences by relevance.

??? question "Do I need a Claude API key?"
    No, you don't need a direct API key. WikiCFP Scanner uses the Claude CLI, which handles authentication separately. Install Claude Code from [claude.com/claude-code](https://claude.com/claude-code) and sign in (`claude auth`). Claude is optional: without it, scans rank by deadline and CORE tier only.

??? question "How accurate is the relevance matching?"
    The AI matching is quite accurate but not perfect. Claude analyzes your paper's title, abstract, and keywords against each conference's topics and CFP text. Always review the top results manually. The tool provides reasoning for each match to help you evaluate.

??? question "Is WikiCFP Scanner free to use?"
    Yes, the tool itself is free and open source (MIT license). However, Claude CLI usage may have associated costs depending on your Anthropic account.

??? question "How often is conference data updated?"
    WikiCFP data is cached locally with a 24-hour TTL for listings and 12 hours for details. Use `--no-cache` for fresh data, or `wikicfp clear-cache` to clear all cached data.

### Installation

??? question "Which Python version do I need?"
    Python 3.10 or higher is required. Check your version with `python --version`.

??? question "What is uv?"
    uv is a fast Python package manager from Astral (the Ruff team). It's much faster than pip and handles dependencies better. Install it with:

    ```bash
    curl -LsSf https://astral.sh/uv/install.sh | sh
    ```

??? question "Can I use pip instead of uv?"
    Yes, you can install with pip:

    ```bash
    pip install git+https://github.com/dipankar/wikicfp-cli
    ```

    However, uv is recommended for faster installation and better dependency resolution.

### Usage

??? question "How do I find the best categories for my paper?"
    Run `wikicfp list-categories` to see all 20 available categories. You can specify multiple categories with repeated `-c` flags:

    ```bash
    wikicfp scan --pdf paper.pdf \
      -c "machine learning" \
      -c "deep learning" \
      -c "computer vision"
    ```

??? question "Why are some conferences missing deadlines?"
    WikiCFP listing pages don't always show deadlines. The tool fetches detailed pages for deadline info, but some conferences may have incomplete data on WikiCFP itself.

??? question "How do I get CORE rankings?"
    Download CORE rankings with:

    ```bash
    wikicfp download-core
    ```

    If automatic download fails, manually download from [CORE Portal](https://portal.core.edu.au/conf-ranks/) and save the CSV.

??? question "Can I search multiple categories at once?"
    Yes, use the `-c` flag multiple times:

    ```bash
    wikicfp scan --pdf paper.pdf \
      -c "artificial intelligence" \
      -c "machine learning" \
      -c "natural language processing"
    ```

??? question "How do I export results for later analysis?"
    Use the `--output` flag:

    ```bash
    # JSON export
    wikicfp scan --pdf paper.pdf --output json > results.json

    # CSV export
    wikicfp scan --pdf paper.pdf --output csv > results.csv
    ```

---

## Troubleshooting

### "Claude CLI not found"

**Cause**: Claude CLI is not installed or not in your PATH. The scan still completes (relevance shows as unavailable and `relevance.analyzed` is `false` in JSON).

**Solution**:

1. Install Claude Code from [claude.com/claude-code](https://claude.com/claude-code)
2. Authenticate with `claude auth`
3. Verify with `claude --version`

If Claude is installed but not found, set the `CLAUDE_PATH` environment variable:

```bash
export CLAUDE_PATH=/path/to/claude
```

Add this to your shell profile (`~/.bashrc`, `~/.zshrc`) for persistence.

### "Failed to extract PDF"

**Cause**: PDF cannot be read or has unusual formatting.

**Solution**:

1. Ensure the PDF is not password-protected
2. Try a different PDF version of the same paper
3. Use `--title` and `--abstract` instead:
   ```bash
   wikicfp scan \
     --title "Your Paper Title" \
     --abstract "Your paper abstract text..."
   ```

### "Command not found: wikicfp"

**Cause**: The installation directory is not in your PATH.

**Solution**:

```bash
# For uv tool installations
export PATH="$HOME/.local/bin:$PATH"

# Add to shell profile for persistence
echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc
```

### Slow Scanning / Rate Limiting

**Cause**: WikiCFP requires a 5-second delay between requests to prevent overloading.

**Solution**: This is expected behavior. Tips to speed up:

1. Use caching (enabled by default)
2. Limit categories with `-c` flag
3. Reduce conferences analyzed with `--max-conferences 25`
4. Subsequent runs use cached data (24-hour TTL)

### No Conferences Found

**Cause**: Selected categories may not have conferences with upcoming deadlines.

**Solution**:

1. Try different categories (`wikicfp list-categories`)
2. Expand deadline range:
   ```bash
   wikicfp scan --pdf paper.pdf --max-deadline-days 180
   ```
3. Verify WikiCFP is accessible in your browser

### Cache Issues / Stale Data

**Cause**: Cached data may be outdated.

**Solution**:

```bash
# Clear all cached data
wikicfp clear-cache

# Or disable caching for a single run
wikicfp scan --pdf paper.pdf --no-cache
```

### JSON/CSV Output Errors

**Cause**: Special characters in conference names or encoding issues.

**Solution**: Pipe to a file instead of displaying in terminal:

```bash
wikicfp scan --pdf paper.pdf --output json > results.json
```

### "Python version not supported"

**Cause**: Python version is below 3.10.

**Solution**: Upgrade Python or use pyenv:

```bash
# Using pyenv
pyenv install 3.11.0
pyenv global 3.11.0

# Verify
python --version
```

### Low Relevance Scores

**Cause**: Paper content may not match well with extracted CFP topics.

**Solution**:

1. Ensure your PDF has a clear abstract section
2. Try using `--title` and `--abstract` with well-written text
3. Check if your research area has good WikiCFP coverage
4. Review the reasoning in detailed output

### Permission Denied Errors

**Cause**: Insufficient permissions for cache directory or output files.

**Solution**:

```bash
# Use a custom cache directory
wikicfp scan --pdf paper.pdf --cache-dir /tmp/wikicfp-cache

# Check permissions
ls -la ~/.cache/wikicfp-scanner/
```

---

## Getting Help

If your issue isn't covered here:

1. **Search existing issues**: Check [GitHub Issues](https://github.com/dipankar/wikicfp-cli/issues)
2. **Open a new issue**: Include:
   - Command you ran
   - Full error message
   - Python version (`python --version`)
   - Tool version (`wikicfp --version`)
   - Operating system
3. **Check documentation**: Review other docs pages for guidance
