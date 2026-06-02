# RepoSage Evaluation Harness

Complete evaluation framework for RepoSage's retrieval and agent pipeline. Tests retrieval accuracy, answer quality, citation precision/recall, and performance across different system configurations.

## Overview

The harness provides:

- **Golden Q&A Sets**: Hand-curated question-answer pairs with expected citations for different repositories
- **Ablation Testing**: Compare 4 system configurations to identify which components matter most
- **Ragas Metrics**: Measure faithfulness, answer relevance, context precision/recall
- **Citation Evaluation**: Track citation precision and recall independently
- **Cost & Latency Tracking**: Monitor performance and API costs per question
- **Regression Detection**: Catch performance drops in CI/CD pipelines
- **Results Storage**: Save to JSON, CSV, Supabase, and display rich tables

## Quick Start

### Install Dependencies

```bash
pip install ragas rich pyyaml pydantic
```

### Run Evaluation

```bash
# Quick eval (5 questions, all configs)
python evals/run.py --repo fastapi --suite quick

# Full eval (20 questions, all configs)
python evals/run.py --repo fastapi --suite full

# Specific configs only
python evals/run.py --repo fastapi --suite full --config full hybrid
```

### Output

- `results/{run_id}_detailed.json` - Per-question results with all metrics
- `results/{run_id}_summary.csv` - Aggregate scores per config
- Console table showing comparison across configs
- Supabase records (if configured)

## Golden Sets

Golden sets are YAML files in `evals/golden_sets/` containing hand-curated Q&A pairs.

### Format

```yaml
metadata:
  repo: fastapi
  repo_url: https://github.com/tiangolo/fastapi
  total_questions: 20

questions:
  - id: "fastapi_001"
    question: "What router class handles dependency injection?"
    expected_answer: "The APIRouter class..."
    expected_citations:
      - "fastapi/routing.py"
      - "fastapi/dependencies/utils.py"
    difficulty: "medium"
```

### Creating Golden Sets

1. Identify 20 questions covering:
   - Architecture (how components work together)
   - Implementation (how specific features work)
   - Cross-file tracing (following code across files)
   - Configuration (how to set things up)

2. For each question:
   - Write a 2-4 sentence expected answer
   - List file paths that should be cited
   - Rate difficulty (easy/medium/hard)
   - Validate against actual repo code

Example:
```bash
# Generate using Claude/GPT
# Then validate each answer against actual fastapi codebase
# Check that file paths are real and contain the concepts
```

## Ablation Configurations

Four system configurations test increasing complexity:

| Config | BM25 | Dense | Graph | Reranker | Cost | Latency |
|--------|------|-------|-------|----------|------|---------|
| **dense_only** | ✗ | ✓ | ✗ | ✗ | $$ | ~1.8s |
| **hybrid** | ✓ | ✓ | ✗ | ✗ | $$ | ~2.1s |
| **hybrid_graph** | ✓ | ✓ | ✓ | ✗ | $$$ | ~2.5s |
| **full** | ✓ | ✓ | ✓ | ✓ | $$$$ | ~4.6s |

- **dense_only**: Baseline - only vector embeddings
- **hybrid**: Add BM25 keyword search
- **hybrid_graph**: Add import/call graph expansion
- **full**: Add reranker + reflection loop (most expensive)

Use to identify which components provide the best ROI.

## Metrics Explained

### Citation Metrics

- **Citation Precision**: `matches / citations_returned`
  - What fraction of returned citations were actually relevant?
- **Citation Recall**: `matches / expected_citations`
  - What fraction of the expected citations were found?

### Ragas Metrics (requires ragas library)

- **Faithfulness**: Does the answer stay grounded in retrieved context?
  - 0.0 = makes up information, 1.0 = perfectly grounded
- **Answer Relevance**: Does the answer address the question?
  - 0.0 = off-topic, 1.0 = perfectly addresses question
- **Context Precision**: Are right chunks at top of retrieval?
  - 0.0 = all top chunks are wrong, 1.0 = all top chunks are right
- **Context Recall**: Are all relevant chunks retrieved?
  - 0.0 = missing critical chunks, 1.0 = found everything

## GitHub Actions Integration

### Regression Testing (Push/PR)

Runs on every push and PR:
- Executes quick suite (5 questions)
- Compares faithfulness vs baseline
- Fails workflow if drop > 0.05
- Posts results table as PR comment

### Deep Evaluation (Nightly)

Runs daily at 2 AM UTC:
- Executes full suite (20 questions)
- Tests all configs
- Stores results for trend analysis

## Environment Setup

Required environment variables:

```bash
# Database
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DB=repo_sage
POSTGRES_USER=postgres
POSTGRES_PASSWORD=secret

# Supabase (optional)
SUPABASE_URL=https://xxx.supabase.co
SUPABASE_KEY=xxx

# LLM
GROQ_API_KEY=xxx
```

## File Structure

```
evals/
├── __init__.py
├── run.py                  # Main evaluation runner
├── README.md              # This file
├── golden_sets/
│   ├── fastapi.yaml       # FastAPI Q&A set
│   ├── django.yaml        # Django Q&A set (future)
│   └── ...
└── results/
    ├── eval_fastapi_20240115_143022_detailed.json
    ├── eval_fastapi_20240115_143022_summary.csv
    └── ...
```

## Results Schema

### Detailed JSON

```json
{
  "question_id": "fastapi_001",
  "config_name": "full",
  "generated_answer": "The APIRouter class...",
  "citations_returned": ["fastapi/routing.py", "fastapi/dependencies/utils.py"],
  "latency_ms": 3200.5,
  "cost_usd": 0.0045,
  "faithfulness": 0.87,
  "answer_relevance": 0.92,
  "citation_precision": 0.91,
  "citation_recall": 0.88
}
```

### Summary CSV

```csv
config,num_questions,avg_faithfulness,avg_answer_relevance,avg_citation_precision,avg_citation_recall,avg_latency_ms,avg_cost_usd
dense_only,20,0.71,0.68,0.62,0.68,1800.2,0.0023
hybrid,20,0.78,0.74,0.71,0.74,2100.1,0.0024
hybrid_graph,20,0.83,0.79,0.79,0.81,2500.3,0.0031
full,20,0.91,0.87,0.88,0.87,4600.5,0.0062
```

## Example: Adding a New Repository

1. Create golden set:
   ```bash
   cp evals/golden_sets/fastapi.yaml evals/golden_sets/django.yaml
   # Edit with Django-specific questions
   ```

2. Run evaluation:
   ```bash
   python evals/run.py --repo django --suite full
   ```

3. Results automatically saved to `results/`

## Troubleshooting

### "Golden set not found"
- Check file exists at `evals/golden_sets/{repo}.yaml`

### "Error connecting to database"
- Verify PostgreSQL running
- Check POSTGRES_* environment variables
- Run: `psql -U postgres -d repo_sage -c "SELECT 1"`

### "Ragas metrics are None"
- Install ragas: `pip install ragas`
- Note: ragas requires evaluator LLM (see ragas docs)

### "Supabase save failed"
- Install supabase: `pip install supabase`
- Check SUPABASE_URL and SUPABASE_KEY
- Ensure evals table exists in Supabase

## Cost Estimates

For reference, typical costs per question with Groq (llama-3.3-70b):

- Dense-only: ~$0.002
- Hybrid: ~$0.002
- Hybrid+Graph: ~$0.003
- Full: ~$0.006

For 20 questions × 4 configs = 80 evaluations:
- Quick suite: ~$0.10-0.15
- Full suite: ~$0.30-0.50

## Performance Targets

Aim for:
- **Faithfulness**: > 0.80
- **Citation Precision**: > 0.75
- **Citation Recall**: > 0.80
- **Latency**: < 5s per question
- **Cost**: < $0.01 per question

## Advanced: Custom Metrics

Edit `QuestionResult.compute_metrics()` to add custom scoring:

```python
def compute_metrics(self, retrieved_context: str = "") -> None:
    # ... existing code ...
    
    # Add custom metric
    self.custom_metric = self._compute_custom_metric()

def _compute_custom_metric(self) -> float:
    """Your custom metric implementation."""
    # ...
    return score
```

## Contributing

When adding new golden sets:
- Include 20+ questions
- Cover multiple difficulty levels
- Validate all expected citations
- Include metadata with repo details
- Test with all 4 configs before committing

## License

Same as main RepoSage project.
