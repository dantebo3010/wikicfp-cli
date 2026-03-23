# Quick Start

This guide walks you through your first conference scan with WikiCFP Scanner.

## Step 1: Prepare Your Paper

You need either:

- **A PDF file** of your research paper, OR
- **The title and abstract** as text

The tool extracts title, abstract, and keywords from PDFs automatically.

## Step 2: Run Your First Scan

### Using a PDF

```bash
wikicfp scan --pdf path/to/your-paper.pdf
```

### Using Title and Abstract

```bash
wikicfp scan \
  --title "Deep Learning for Natural Language Understanding" \
  --abstract "This paper presents a novel transformer-based approach..."
```

## Step 3: Understanding the Output

WikiCFP Scanner displays a ranked table with the most relevant conferences:

```
┏━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━┳━━━━━━┳━━━━━━━┳━━━━━━━┓
┃ Rank ┃ Conference                    ┃ Deadline    ┃ CORE ┃ Match ┃ Score ┃
┡━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━╇━━━━━━╇━━━━━━━╇━━━━━━━┩
│ 1    │ ACL 2024                      │ 2024-04-15  │ A*   │ 95%   │ 0.92  │
│ 2    │ EMNLP 2024                    │ 2024-06-01  │ A    │ 88%   │ 0.85  │
│ 3    │ NAACL 2024                    │ 2024-05-20  │ A    │ 82%   │ 0.79  │
└──────┴───────────────────────────────┴─────────────┴──────┴───────┴───────┘
```

### Column Descriptions

| Column | Description |
|--------|-------------|
| **Rank** | Overall ranking position |
| **Conference** | Conference acronym and name |
| **Deadline** | Submission deadline date |
| **CORE** | CORE ranking (A*, A, B, C, or - for unranked) |
| **Match** | Topic match percentage from Claude AI |
| **Score** | Combined score (0.00-1.00) |

### Detailed Results

For the top conferences, you'll also see:

- **Submission URL** - Direct link to submission system
- **Format Requirements** - Template type and page limits
- **Match Reasoning** - Why the conference is relevant

## Step 4: Refine Your Search

### Filter by Categories

Focus on specific research areas:

```bash
wikicfp scan --pdf paper.pdf \
  -c "machine learning" \
  -c "natural language processing"
```

Use `wikicfp list-categories` to see all available categories.

### Adjust Deadline Range

By default, the tool finds conferences with deadlines 7-120 days away. Customize this:

```bash
# Only conferences with deadlines 14-90 days away
wikicfp scan --pdf paper.pdf \
  --min-deadline-days 14 \
  --max-deadline-days 90
```

### Limit Results

Show only the top N conferences:

```bash
wikicfp scan --pdf paper.pdf --limit 10
```

### Export Results

Save results for further analysis:

```bash
# Export as JSON
wikicfp scan --pdf paper.pdf --output json > results.json

# Export as CSV
wikicfp scan --pdf paper.pdf --output csv > results.csv
```

## Example: Complete Workflow

```bash
# 1. List available categories
wikicfp list-categories

# 2. Download CORE rankings (one-time setup)
wikicfp download-core -o data/core_rankings.csv

# 3. Scan for conferences
wikicfp scan --pdf my-paper.pdf \
  -c "deep learning" \
  -c "computer vision" \
  --min-deadline-days 14 \
  --max-deadline-days 60 \
  --limit 15

# 4. Export top results to JSON
wikicfp scan --pdf my-paper.pdf \
  -c "deep learning" \
  --limit 10 \
  --output json > top-conferences.json
```

## Understanding Scores

The combined score (0.00-1.00) is calculated from three factors:

| Factor | Weight | Description |
|--------|--------|-------------|
| Topic Match | 50% | Claude AI's relevance analysis |
| Deadline | 30% | Proximity to ideal deadline (~30 days) |
| CORE Tier | 20% | Conference ranking (A* > A > B > C) |

Higher scores indicate better overall fit considering relevance, timing, and prestige.

## Tips for Better Results

1. **Use PDFs with clear structure** - Papers with standard sections (Abstract, Introduction, etc.) extract better
2. **Be specific with categories** - Narrow down to 2-3 relevant categories for more focused results
3. **Adjust deadline range** - If you have a flexible timeline, widen the range for more options
4. **Check CORE rankings** - A* and A conferences are most competitive; B/C may have better acceptance rates

## Next Steps

- [CLI Reference](cli-reference.md) - All command options in detail
- [Configuration](configuration.md) - Customize default settings
- [FAQ](faq.md) - Common questions and troubleshooting
