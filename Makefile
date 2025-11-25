# Makefile for Vicidial Routing Switch

.PHONY: help build up down logs ps test validate clean

help: ## Show this help message
	@echo "Vicidial Routing Switch - Makefile Commands"
	@echo ""
	@echo "Usage: make [target]"
	@echo ""
	@echo "Targets:"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-15s %s\n", $$1, $$2}'

build: ## Build all Docker images
	docker-compose build

up: ## Start all services
	docker-compose up -d
	@echo "Waiting for services to be healthy..."
	@sleep 10
	@docker-compose ps

down: ## Stop all services
	docker-compose down

logs: ## Show logs from all services
	docker-compose logs -f

ps: ## Show status of all services
	docker-compose ps

test: ## Run acceptance tests
	./tests/acceptance_tests.sh

validate: ## Validate setup
	./scripts/validate-setup.sh

setup: ## Run setup check
	./scripts/setup-poc.sh

clean: ## Remove all containers, volumes, and images
	docker-compose down -v
	@echo "Note: Images are preserved. To remove images, run: docker-compose down --rmi all"

init-db: ## Initialize database (if not auto-initialized)
	docker-compose exec mysql mysql -uroot -prootpass < docker/init.sql

health: ## Check health of all services
	@echo "Checking service health..."
	@curl -s http://localhost:8000/health | jq . || echo "Admin API: Not responding"
	@curl -s http://localhost:8001/health | jq . || echo "Scoring Worker: Not responding"
	@docker-compose exec mysql mysqladmin ping -h localhost -uroot -prootpass || echo "MySQL: Not responding"
	@docker-compose exec redis redis-cli ping || echo "Redis: Not responding"

restart: ## Restart all services
	docker-compose restart

rebuild: ## Rebuild and restart all services
	docker-compose build --no-cache
	docker-compose up -d
