#!/bin/bash
set -e

echo "Starting Kamailio initialization..."

# Wait for MySQL to be ready
echo "Waiting for MySQL to be ready..."
until nc -z ${MYSQL_HOST:-mysql} 3306; do
    echo "MySQL is not ready yet..."
    sleep 2
done
echo "MySQL is ready!"

# Wait for Redis to be ready
echo "Waiting for Redis to be ready..."
until nc -z ${REDIS_HOST:-redis} 6379; do
    echo "Redis is not ready yet..."
    sleep 2
done
echo "Redis is ready!"

# Wait for RabbitMQ to be ready
echo "Waiting for RabbitMQ to be ready..."
until nc -z ${RABBITMQ_HOST:-rabbitmq} 5672; do
    echo "RabbitMQ is not ready yet..."
    sleep 2
done
echo "RabbitMQ is ready!"

# Replace environment variables in kamailio.cfg
sed -i "s/MYSQL_HOST/${MYSQL_HOST:-mysql}/g" /etc/kamailio/kamailio.cfg
sed -i "s/MYSQL_USER/${MYSQL_USER:-routing_user}/g" /etc/kamailio/kamailio.cfg
sed -i "s/MYSQL_PASSWORD/${MYSQL_PASSWORD:-routing_pass_123}/g" /etc/kamailio/kamailio.cfg
sed -i "s/REDIS_HOST/${REDIS_HOST:-redis}/g" /etc/kamailio/kamailio.cfg
sed -i "s/RABBITMQ_HOST/${RABBITMQ_HOST:-rabbitmq}/g" /etc/kamailio/kamailio.cfg
sed -i "s/SIP_DOMAIN/${SIP_DOMAIN:-routing.local}/g" /etc/kamailio/kamailio.cfg

echo "Kamailio configuration updated with environment variables"

# Start Kamailio
echo "Starting Kamailio..."
exec "$@"