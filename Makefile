# AffineDrift build pipeline
#
# Current build strategy:
#   - css/ and js/ are the canonical source directories
#   - _site/css/ and _site/js/ are mirrors enforced by sync_frontend_assets.py
#   - Quarto renders *.qmd → _site/*.html (run: quarto render)
#
# Usage:
#   make build       Sync canonical assets to _site/ mirrors
#   make check       Verify no drift between canonical assets and mirrors
#   make lint        Run CSS and HTML linters
#   make test        Run unit and integration tests
#   make security    Bandit plus the ledger-backed dependency audit
#   make all         build + check + lint

.PHONY: all build check lint test security

all: build check lint

build:
	python3 scripts/sync_frontend_assets.py

check:
	python3 scripts/sync_frontend_assets.py --check

lint:
	npm run lint:css

test:
	python3 -m pytest tests/ --cov=src
	npm test -- --coverage

# The dependency audit mirrors the blocking CI step: it audits the pinned
# requirements.txt and takes every tolerated advisory from the ledger through
# scripts/pip_audit_exceptions.py (#6239). The script runs once on its own so a
# malformed or expired ledger fails loudly here instead of arriving at pip-audit as an
# empty argument list, which would look like an unexplained advisory finding.
security:
	bandit -r src/ -c pyproject.toml
	python3 scripts/pip_audit_exceptions.py
	pip-audit -r requirements.txt --progress-spinner=off $$(python3 scripts/pip_audit_exceptions.py --emit-ignore-args)
