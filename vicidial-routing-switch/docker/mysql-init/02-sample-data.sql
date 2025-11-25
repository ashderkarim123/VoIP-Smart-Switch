-- Insert sample data for testing
USE routing_switch;

-- Insert sample carriers
INSERT INTO carriers (name, sip_uri, priority, enabled, max_daily_calls, max_concurrent_calls, description) VALUES
('Carrier_A', 'sip:carrier1:5070', 100, 1, 10000, 200, 'Primary carrier - High quality'),
('Carrier_B', 'sip:carrier2:5071', 90, 1, 8000, 150, 'Secondary carrier - Good ASR'),
('Carrier_C', 'sip:backup.carrier.com:5060', 80, 1, 5000, 100, 'Backup carrier - Lower priority'),
('Carrier_D', 'sip:premium.carrier.com:5060', 110, 0, 15000, 250, 'Premium carrier - Currently disabled');

-- Insert dispatcher entries
INSERT INTO dispatcher (setid, destination, flags, priority, attrs, description, carrier_id) VALUES
(1, 'sip:carrier1:5070', 100, 10, 'weight=10', 'Carrier A - Primary', 1),
(1, 'sip:carrier2:5071', 90, 20, 'weight=8', 'Carrier B - Secondary', 2),
(1, 'sip:backup.carrier.com:5060', 80, 30, 'weight=5', 'Carrier C - Backup', 3),
(1, 'sip:premium.carrier.com:5060', 0, 40, 'weight=12', 'Carrier D - Disabled', 4);

-- Insert initial circuit breaker status for all carriers
INSERT INTO circuit_breaker_status (carrier_id, status, failure_count, last_check) 
SELECT id, 'closed', 0, NOW() FROM carriers;

-- Insert sample users
INSERT INTO users (username, email, password_hash, full_name, role, active) VALUES
('admin', 'admin@routing.local', '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewY.Q/DuqJLsMFrC', 'System Administrator', 'admin', 1),
('operator', 'operator@routing.local', '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewY.Q/DuqJLsMFrC', 'System Operator', 'operator', 1),
('viewer', 'viewer@routing.local', '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewY.Q/DuqJLsMFrC', 'Read Only User', 'viewer', 1);

-- Insert sample alert rules
INSERT INTO alert_rules (name, metric_type, threshold_value, comparison_operator, duration_seconds, severity, enabled, notification_channels) VALUES
('High Fail Rate', 'fail_rate', 0.3, '>', 300, 'critical', 1, '{"email": ["alerts@routing.local"], "webhook": ["https://slack.webhook.url"]}'),
('Low ASR', 'asr', 0.2, '<', 600, 'warning', 1, '{"email": ["alerts@routing.local"]}'),
('Circuit Breaker Open', 'circuit_breaker', 1, '=', 60, 'critical', 1, '{"email": ["alerts@routing.local"], "sms": ["+1234567890"]}'),
('High Packet Loss', 'packet_loss', 0.05, '>', 120, 'warning', 1, '{"email": ["network@routing.local"]}'),
('Long PDD', 'pdd', 5000, '>', 300, 'warning', 1, '{"email": ["alerts@routing.local"]}');

-- Insert sample routing rules
INSERT INTO routing_rules (name, rule_type, priority, enabled, conditions, carrier_preferences) VALUES
('US Prefixes', 'prefix', 100, 1, '{"prefixes": ["+1", "001"]}', '{"preferred": [1, 2], "blocked": []}'),
('Business Hours', 'time_based', 90, 1, '{"days": ["mon", "tue", "wed", "thu", "fri"], "start_time": "09:00", "end_time": "17:00"}', '{"preferred": [1], "blocked": []}'),
('Weekend Routes', 'time_based', 85, 1, '{"days": ["sat", "sun"]}', '{"preferred": [2, 3], "blocked": []}'),
('High Volume Protection', 'custom', 110, 1, '{"max_concurrent": 500, "action": "load_balance"}', '{"preferred": [], "blocked": []}');

-- Insert some sample historical metrics for testing
INSERT INTO carrier_metrics 
(carrier_id, window_start, window_end, window_type, calls_total, calls_answered, calls_failed, asr, acd, fail_rate, score) 
VALUES
-- Carrier A - Good performance
(1, DATE_SUB(NOW(), INTERVAL 5 MINUTE), NOW(), '5min', 100, 65, 10, 0.65, 120, 0.10, 85),
(1, DATE_SUB(NOW(), INTERVAL 15 MINUTE), NOW(), '15min', 300, 195, 30, 0.65, 118, 0.10, 85),
(1, DATE_SUB(NOW(), INTERVAL 60 MINUTE), NOW(), '60min', 1200, 780, 120, 0.65, 125, 0.10, 86),

-- Carrier B - Medium performance
(2, DATE_SUB(NOW(), INTERVAL 5 MINUTE), NOW(), '5min', 80, 36, 20, 0.45, 95, 0.25, 65),
(2, DATE_SUB(NOW(), INTERVAL 15 MINUTE), NOW(), '15min', 240, 108, 60, 0.45, 92, 0.25, 64),
(2, DATE_SUB(NOW(), INTERVAL 60 MINUTE), NOW(), '60min', 960, 432, 240, 0.45, 90, 0.25, 63),

-- Carrier C - Lower performance
(3, DATE_SUB(NOW(), INTERVAL 5 MINUTE), NOW(), '5min', 50, 15, 15, 0.30, 80, 0.30, 45),
(3, DATE_SUB(NOW(), INTERVAL 15 MINUTE), NOW(), '15min', 150, 45, 45, 0.30, 78, 0.30, 44),
(3, DATE_SUB(NOW(), INTERVAL 60 MINUTE), NOW(), '60min', 600, 180, 180, 0.30, 75, 0.30, 43);

-- Update dispatcher flags based on scores
UPDATE dispatcher d
JOIN carrier_metrics cm ON d.carrier_id = cm.carrier_id
SET d.flags = FLOOR(cm.score * 10)
WHERE cm.window_type = '5min'
AND cm.window_start = (
    SELECT MAX(window_start)
    FROM carrier_metrics cm2
    WHERE cm2.carrier_id = cm.carrier_id
    AND cm2.window_type = '5min'
);

-- Insert sample daily stats for reporting
INSERT INTO daily_stats (carrier_id, stat_date, total_calls, successful_calls, failed_calls, total_minutes, avg_call_duration, asr)
VALUES
(1, CURDATE(), 5000, 3250, 750, 6500.50, 120, 0.65),
(2, CURDATE(), 4000, 1800, 1200, 2700.25, 90, 0.45),
(3, CURDATE(), 2500, 750, 750, 937.50, 75, 0.30),
(1, DATE_SUB(CURDATE(), INTERVAL 1 DAY), 4800, 3120, 720, 6240.00, 120, 0.65),
(2, DATE_SUB(CURDATE(), INTERVAL 1 DAY), 3800, 1710, 1140, 2565.00, 90, 0.45),
(3, DATE_SUB(CURDATE(), INTERVAL 1 DAY), 2400, 720, 720, 900.00, 75, 0.30);

-- Insert sample audit log entries
INSERT INTO audit_log (username, action, entity_type, entity_id, old_value, new_value, ip_address)
VALUES
('admin', 'carrier.update', 'carrier', 1, '{"priority": 90}', '{"priority": 100}', '192.168.1.100'),
('operator', 'carrier.disable', 'carrier', 4, '{"enabled": true}', '{"enabled": false}', '192.168.1.101'),
('admin', 'alert.create', 'alert_rule', 1, NULL, '{"name": "High Fail Rate", "threshold": 0.3}', '192.168.1.100');