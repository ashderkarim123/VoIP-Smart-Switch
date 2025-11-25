.PHONY: help build up down start stop restart logs clean validate test quick-start

# Colors for output
GREEN := \033[0;32m
YELLOW := \033[1;33m
RED := \033[0;31m
NC := \033[0m # No Color

# Default target
help:
	@echo "$(GREEN)Intelligent Call Routing Switch - Management Commands$(NC)"
	@echo ""
	@echo "Available targets:"
	@echo "  $(YELLOW)quick-start$(NC)  - Complete setup and start all services"
	@echo "  $(YELLOW)build$(NC)        - Build all Docker images"
	@echo "  $(YELLOW)up$(NC)           - Start all services in background"
	@echo "  $(YELLOW)down$(NC)         - Stop and remove all containers"
	@echo "  $(YELLOW)start$(NC)        - Start stopped services"
	@echo "  $(YELLOW)stop$(NC)         - Stop running services"
	@echo "  $(YELLOW)restart$(NC)      - Restart all services"
	@echo "  $(YELLOW)logs$(NC)         - Follow logs from all services"
	@echo "  $(YELLOW)validate$(NC)     - Run PoC validation tests"
	@echo "  $(YELLOW)test$(NC)         - Generate test SIP traffic"
	@echo "  $(YELLOW)clean$(NC)        - Clean up everything (including data)"
	@echo "  $(YELLOW)status$(NC)       - Show service status"
	@echo "  $(YELLOW)shell-<svc>$(NC)  - Open shell in service container"
	@echo ""
	@echo "Examples:"
	@echo "  make quick-start     # First time setup"
	@echo "  make logs            # View all logs"
	@echo "  make shell-mysql     # MySQL CLI"
	@echo "  make test            # Generate test calls"

# Quick start - complete setup
quick-start:
	@echo "$(GREEN)Starting Quick Setup...$(NC)"
	@./scripts/quick-start.sh

# Build all images
build:
	@echo "$(GREEN)Building Docker images...$(NC)"
	@docker-compose build

# Start all services
up:
	@echo "$(GREEN)Starting all services...$(NC)"
	@docker-compose up -d
	@echo "$(GREEN)Services started. Waiting for initialization...$(NC)"
	@sleep 10
	@docker-compose ps

# Stop and remove containers
down:
	@echo "$(YELLOW)Stopping all services...$(NC)"
	@docker-compose down

# Start stopped services
start:
	@echo "$(GREEN)Starting services...$(NC)"
	@docker-compose start

# Stop running services
stop:
	@echo "$(YELLOW)Stopping services...$(NC)"
	@docker-compose stop

# Restart all services
restart: stop start
	@echo "$(GREEN)Services restarted$(NC)"

# Follow logs
logs:
	@docker-compose logs -f

# Validate PoC setup
validate:
	@echo "$(GREEN)Running validation...$(NC)"
	@./scripts/validate-poc.sh

# Generate test traffic
test:
	@echo "$(GREEN)Generating test SIP traffic...$(NC)"
	@docker-compose run --rm vicidial_mock sipp -sn uac -r 10 -rp 1000 -m 100 kamailio:5060
	@echo "$(GREEN)Test traffic completed$(NC)"

# Clean everything
clean:
	@echo "$(RED)Warning: This will delete all data!$(NC)"
	@read -p "Are you sure? (y/N) " confirm && [ "$$confirm" = "y" ] || exit 1
	@echo "$(RED)Cleaning up...$(NC)"
	@docker-compose down -v
	@rm -rf data logs
	@echo "$(GREEN)Cleanup complete$(NC)"

# Show status
status:
	@echo "$(GREEN)Service Status:$(NC)"
	@docker-compose ps
	@echo ""
	@echo "$(GREEN)Resource Usage:$(NC)"
	@docker stats --no-stream

# Service-specific shells
shell-mysql:
	@docker-compose exec mysql mysql -uroot -proot_password_123 routing_switch

shell-redis:
	@docker-compose exec redis redis-cli

shell-kamailio:
	@docker-compose exec kamailio bash

shell-scoring:
	@docker-compose exec scoring_worker bash

shell-api:
	@docker-compose exec admin_api bash

# Specific service logs
logs-kamailio:
	@docker-compose logs -f kamailio

logs-scoring:
	@docker-compose logs -f scoring_worker

logs-api:
	@docker-compose logs -f admin_api

logs-mysql:
	@docker-compose logs -f mysql

# Database operations
db-backup:
	@echo "$(GREEN)Backing up database...$(NC)"
	@docker-compose exec mysql mysqldump -uroot -proot_password_123 routing_switch > backup_$(shell date +%Y%m%d_%H%M%S).sql
	@echo "$(GREEN)Backup completed$(NC)"

db-restore:
	@echo "$(YELLOW)Restoring database from backup...$(NC)"
	@read -p "Enter backup file name: " file && \
	docker-compose exec -T mysql mysql -uroot -proot_password_123 routing_switch < $$file
	@echo "$(GREEN)Restore completed$(NC)"

# Monitoring
monitor:
	@echo "$(GREEN)Opening monitoring dashboards...$(NC)"
	@echo "Grafana: http://localhost:3001 (admin/admin)"
	@echo "Prometheus: http://localhost:9090"
	@echo "RabbitMQ: http://localhost:15672 (admin/admin123)"
	@open http://localhost:3001 2>/dev/null || xdg-open http://localhost:3001 2>/dev/null || echo "Please open manually"

# Admin UI
admin:
	@echo "$(GREEN)Opening Admin UI...$(NC)"
	@echo "URL: http://localhost:3000"
	@echo "Login: admin / admin123"
	@open http://localhost:3000 2>/dev/null || xdg-open http://localhost:3000 2>/dev/null || echo "Please open manually"

# API Documentation
api-docs:
	@echo "$(GREEN)Opening API Documentation...$(NC)"
	@echo "URL: http://localhost:8000/docs"
	@open http://localhost:8000/docs 2>/dev/null || xdg-open http://localhost:8000/docs 2>/dev/null || echo "Please open manually"

# Development helpers
dev-setup:
	@echo "$(GREEN)Setting up development environment...$(NC)"
	@cp .env.example .env 2>/dev/null || true
	@mkdir -p logs data
	@echo "$(GREEN)Development environment ready$(NC)"

# Health check
health:
	@echo "$(GREEN)Checking service health...$(NC)"
	@curl -s http://localhost:8000/api/system/health | python3 -m json.tool || echo "$(RED)Admin API not healthy$(NC)"
	@curl -s http://localhost:8001/api/health | python3 -m json.tool || echo "$(RED)Scoring Worker not healthy$(NC)"
	@curl -s http://localhost:9090/-/healthy || echo "$(RED)Prometheus not healthy$(NC)"

# Performance test
perf-test:
	@echo "$(GREEN)Running performance test (1000 calls)...$(NC)"
	@docker-compose run --rm vicidial_mock sipp -sn uac -r 100 -rp 100 -m 1000 kamailio:5060 -trace_stat
	@echo "$(GREEN)Performance test completed$(NC)"

# Update scoring weights
update-scoring:
	@echo "$(YELLOW)Updating scoring configuration...$(NC)"
	@docker-compose restart scoring_worker
	@echo "$(GREEN)Scoring worker restarted with new configuration$(NC)"

.DEFAULT_GOAL := help