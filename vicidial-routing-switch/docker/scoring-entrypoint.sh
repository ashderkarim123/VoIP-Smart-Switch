#!/bin/bash
set -e

echo "Starting Scoring Worker initialization..."

# Wait for dependencies
echo "Waiting for MySQL..."
until nc -z ${MYSQL_HOST:-mysql} 3306; do
    sleep 2
done

echo "Waiting for Redis..."
until nc -z ${REDIS_HOST:-redis} 6379; do
    sleep 2
done

echo "Waiting for RabbitMQ..."
until nc -z ${RABBITMQ_HOST:-rabbitmq} 5672; do
    sleep 2
done

echo "All dependencies are ready!"

# Start the scoring worker
echo "Starting Scoring Worker..."
exec "$@"