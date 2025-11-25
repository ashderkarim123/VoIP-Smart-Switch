# Contributing to Intelligent Call Routing Switch

Thank you for your interest in contributing! This document provides guidelines for contributing to the project.

## Table of Contents

1. [Code of Conduct](#code-of-conduct)
2. [Getting Started](#getting-started)
3. [Development Setup](#development-setup)
4. [Making Changes](#making-changes)
5. [Testing](#testing)
6. [Submitting Changes](#submitting-changes)
7. [Coding Standards](#coding-standards)
8. [Documentation](#documentation)

---

## Code of Conduct

We are committed to providing a welcoming and inclusive environment. Please:

- Be respectful and constructive
- Accept feedback gracefully
- Focus on what is best for the community
- Show empathy towards others

---

## Getting Started

### Prerequisites

- Docker 24.0+
- Docker Compose 2.20+
- Python 3.11+
- Node.js 18+ (for UI development)
- Git

### Fork and Clone

```bash
# Fork the repository on GitHub
# Clone your fork
git clone https://github.com/YOUR_USERNAME/routing-switch.git
cd routing-switch

# Add upstream remote
git remote add upstream https://github.com/your-org/routing-switch.git
```

---

## Development Setup

### Quick Start

```bash
# Start development environment
./start.sh

# View logs
docker-compose logs -f

# Run tests
cd tests/acceptance && ./verify_acceptance.sh
```

### Component-Specific Setup

**Scoring Worker:**

```bash
cd scoring-worker
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
pip install -r requirements-dev.txt  # Testing dependencies

# Run locally
python -m app.main
```

**Admin API:**

```bash
cd admin-api
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Run locally
uvicorn app.main:app --reload
```

**Admin UI:**

```bash
cd admin-ui
npm install

# Run development server
npm run dev
```

---

## Making Changes

### Branch Naming

Use descriptive branch names:

- `feature/add-carrier-priority-override`
- `fix/scoring-worker-memory-leak`
- `docs/update-deployment-guide`
- `refactor/simplify-dispatcher-logic`

### Commit Messages

Follow conventional commits:

```
<type>(<scope>): <subject>

<body>

<footer>
```

**Types:**
- `feat`: New feature
- `fix`: Bug fix
- `docs`: Documentation only
- `style`: Code style changes (formatting)
- `refactor`: Code refactoring
- `perf`: Performance improvement
- `test`: Adding tests
- `chore`: Maintenance tasks

**Example:**

```
feat(scoring): Add exponential moving average smoothing

Implement EMA smoothing for carrier scores to prevent rapid
score fluctuations due to short-term variations.

Closes #123
```

---

## Testing

### Run All Tests

```bash
# Acceptance tests
cd tests/acceptance
./verify_acceptance.sh

# Unit tests (Python)
cd scoring-worker
pytest

cd admin-api
pytest

# Load tests
cd tests/load
./run_load_test.sh --agents 300 --ratio 2.0 --duration 60
```

### Writing Tests

**Python (pytest):**

```python
# scoring-worker/tests/test_scorer.py
import pytest
from app.scorer import CarrierScorer

def test_score_calculation():
    scorer = CarrierScorer()
    metrics = {
        'calls': 100,
        'answered': 60,
        'duration': 3000,
        'failed': 40
    }
    score = scorer.calculate_score(metrics, priority=100)
    assert 0 <= score <= 100
```

**Integration tests:**

```bash
# tests/integration/test_carrier_management.sh
#!/bin/bash
# Test carrier enable/disable flow
carrier_id=$(curl -s -X POST http://localhost:8000/api/v1/carriers ... | jq -r '.id')
curl -X POST http://localhost:8000/api/v1/carriers/$carrier_id/disable
# Assert disabled
curl -X POST http://localhost:8000/api/v1/carriers/$carrier_id/enable
# Assert enabled
```

### Code Coverage

Aim for >80% code coverage:

```bash
# Python coverage
cd scoring-worker
pytest --cov=app --cov-report=html

# View report
open htmlcov/index.html
```

---

## Submitting Changes

### Pull Request Process

1. **Update your fork:**
   ```bash
   git fetch upstream
   git rebase upstream/main
   ```

2. **Create a pull request:**
   - Title: Clear, concise description
   - Description: What, why, how
   - Link to related issues
   - Include screenshots for UI changes

3. **Checklist:**
   - [ ] Tests added/updated
   - [ ] Documentation updated
   - [ ] Code follows style guide
   - [ ] All tests pass
   - [ ] No linting errors
   - [ ] Commits are signed off

4. **Review process:**
   - Two approvals required
   - All CI checks must pass
   - Address review comments
   - Maintain clean commit history

### Pull Request Template

```markdown
## Description
Brief description of changes

## Type of Change
- [ ] Bug fix
- [ ] New feature
- [ ] Breaking change
- [ ] Documentation update

## Testing
How have these changes been tested?

## Checklist
- [ ] Tests added/updated
- [ ] Documentation updated
- [ ] Code follows style guide
- [ ] All tests pass

## Screenshots (if applicable)

## Related Issues
Closes #XXX
```

---

## Coding Standards

### Python (PEP 8)

```bash
# Format with black
black scoring-worker/app

# Lint with flake8
flake8 scoring-worker/app

# Type checking with mypy
mypy scoring-worker/app
```

**Standards:**
- Line length: 100 characters
- Use type hints
- Docstrings for all public functions
- Follow PEP 8 naming conventions

**Example:**

```python
def calculate_score(
    self,
    metrics: Dict[str, int],
    priority: int
) -> float:
    """
    Calculate carrier score based on metrics.
    
    Args:
        metrics: Dictionary with keys: calls, answered, duration, failed
        priority: Manual carrier priority (0-200)
    
    Returns:
        Normalized score (0-100)
    """
    # Implementation
    pass
```

### JavaScript/TypeScript

```bash
# Format with prettier
npm run format

# Lint with eslint
npm run lint
```

**Standards:**
- Use TypeScript
- Functional components (React)
- ESLint recommended rules

### SQL

- Use uppercase for keywords
- Indent subqueries
- Use meaningful aliases
- Add comments for complex queries

```sql
-- Example
SELECT 
    c.id,
    c.name,
    cm.score,
    COUNT(ce.id) AS total_calls
FROM carriers c
LEFT JOIN carrier_metrics cm ON cm.carrier_id = c.id
LEFT JOIN call_events ce ON ce.carrier_id = c.id
WHERE c.enabled = 1
  AND ce.start_ts >= DATE_SUB(NOW(), INTERVAL 1 HOUR)
GROUP BY c.id, c.name, cm.score
ORDER BY cm.score DESC;
```

### Shell Scripts

- Use `set -e` at the beginning
- Quote all variables
- Add comments for complex logic
- Use meaningful function names

```bash
#!/bin/bash
set -e

function check_service_health() {
    local service_name=$1
    local health_url=$2
    
    if curl -sf "$health_url" > /dev/null; then
        echo "✓ $service_name is healthy"
        return 0
    else
        echo "✗ $service_name is not healthy"
        return 1
    fi
}
```

---

## Documentation

### Required Documentation

For new features, update:

1. **README.md** - If user-facing
2. **Runbook** - Operational procedures
3. **API Docs** - OpenAPI/Swagger specs
4. **Code Comments** - Inline documentation
5. **Architecture Diagrams** - If design changes

### Documentation Standards

- Use Markdown
- Include code examples
- Add screenshots for UI
- Keep diagrams up to date
- Write for operators, not just developers

### Diagram Tools

- Architecture: Draw.io, Mermaid
- Sequence diagrams: Mermaid
- Network diagrams: Draw.io

---

## Project Structure

```
routing-switch/
├── admin-api/           # Admin REST API
├── admin-ui/            # Admin web interface
├── config/              # Configuration files
├── docker/              # Docker configurations
│   ├── kamailio/
│   ├── rtpengine/
│   ├── mysql/
│   ├── rabbitmq/
│   ├── prometheus/
│   └── grafana/
├── scoring-worker/      # Scoring engine
├── docs/                # Documentation
├── k8s/                 # Kubernetes manifests
│   └── helm/
├── tests/               # Test suites
│   ├── sipp/
│   ├── load/
│   └── acceptance/
├── docker-compose.yml   # PoC deployment
├── README.md
└── LICENSE.md
```

---

## Getting Help

- **Documentation**: `/docs` directory
- **GitHub Issues**: Report bugs, request features
- **Slack**: #routing-switch channel
- **Email**: engineering@company.com

---

## License

By contributing, you agree that your contributions will be licensed under the MIT License.

---

**Thank you for contributing!** 🎉
