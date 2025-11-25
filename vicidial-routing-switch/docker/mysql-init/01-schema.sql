-- Create routing_switch database if not exists
CREATE DATABASE IF NOT EXISTS routing_switch;
USE routing_switch;

-- Carriers table for SIP carrier configuration
CREATE TABLE IF NOT EXISTS carriers (
  id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(100) NOT NULL UNIQUE,
  sip_uri VARCHAR(255) NOT NULL,
  priority INT DEFAULT 100,
  enabled TINYINT(1) DEFAULT 1,
  max_daily_calls INT DEFAULT 0,
  max_concurrent_calls INT DEFAULT 100,
  auth_username VARCHAR(100),
  auth_password VARCHAR(100),
  description TEXT,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  INDEX idx_enabled (enabled),
  INDEX idx_priority (priority)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Dispatcher table for Kamailio dispatcher module
CREATE TABLE IF NOT EXISTS dispatcher (
  id INT AUTO_INCREMENT PRIMARY KEY,
  setid INT DEFAULT 1,
  destination VARCHAR(255) NOT NULL,
  flags INT DEFAULT 0,
  priority INT DEFAULT 0,
  attrs VARCHAR(255),
  description VARCHAR(255),
  carrier_id INT,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  FOREIGN KEY (carrier_id) REFERENCES carriers(id) ON DELETE CASCADE,
  INDEX idx_setid (setid),
  INDEX idx_flags (flags),
  INDEX idx_carrier (carrier_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Call events table for tracking all call attempts
CREATE TABLE IF NOT EXISTS call_events (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  carrier_id INT,
  call_id VARCHAR(64) NOT NULL,
  from_number VARCHAR(32),
  to_number VARCHAR(32) NOT NULL,
  sip_code INT,
  sip_reason VARCHAR(128),
  start_ts DATETIME NOT NULL,
  ring_ts DATETIME,
  answer_ts DATETIME,
  end_ts DATETIME,
  duration_seconds INT DEFAULT 0,
  billing_seconds INT DEFAULT 0,
  answered TINYINT(1) DEFAULT 0,
  failed TINYINT(1) DEFAULT 0,
  retry_count INT DEFAULT 0,
  kamailio_node VARCHAR(64),
  routing_time_ms INT,
  media_server VARCHAR(64),
  packet_loss FLOAT,
  jitter_ms FLOAT,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_carrier (carrier_id),
  INDEX idx_call_id (call_id),
  INDEX idx_start_ts (start_ts),
  INDEX idx_answered (answered),
  INDEX idx_failed (failed),
  FOREIGN KEY (carrier_id) REFERENCES carriers(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 PARTITION BY RANGE (YEAR(start_ts)) (
  PARTITION p2024 VALUES LESS THAN (2025),
  PARTITION p2025 VALUES LESS THAN (2026),
  PARTITION p_future VALUES LESS THAN MAXVALUE
);

-- Carrier metrics table for aggregated statistics
CREATE TABLE IF NOT EXISTS carrier_metrics (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  carrier_id INT NOT NULL,
  window_start DATETIME NOT NULL,
  window_end DATETIME NOT NULL,
  window_type ENUM('1min', '5min', '15min', '60min', '24hour') NOT NULL,
  calls_total INT DEFAULT 0,
  calls_answered INT DEFAULT 0,
  calls_failed INT DEFAULT 0,
  calls_busy INT DEFAULT 0,
  calls_no_answer INT DEFAULT 0,
  calls_cancelled INT DEFAULT 0,
  asr FLOAT DEFAULT 0 COMMENT 'Answer Seizure Ratio',
  acd FLOAT DEFAULT 0 COMMENT 'Average Call Duration in seconds',
  pdd FLOAT DEFAULT 0 COMMENT 'Post Dial Delay in ms',
  fail_rate FLOAT DEFAULT 0,
  avg_duration FLOAT DEFAULT 0,
  total_duration BIGINT DEFAULT 0,
  score FLOAT DEFAULT 0,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY uk_carrier_window (carrier_id, window_start, window_type),
  INDEX idx_window_start (window_start),
  INDEX idx_window_type (window_type),
  INDEX idx_score (score),
  FOREIGN KEY (carrier_id) REFERENCES carriers(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Failover events table
CREATE TABLE IF NOT EXISTS failover_events (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  call_id VARCHAR(64) NOT NULL,
  original_carrier_id INT,
  failover_carrier_id INT,
  failover_reason VARCHAR(255),
  sip_code INT,
  retry_number INT DEFAULT 1,
  success TINYINT(1) DEFAULT 0,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_call_id (call_id),
  INDEX idx_created_at (created_at),
  FOREIGN KEY (original_carrier_id) REFERENCES carriers(id) ON DELETE SET NULL,
  FOREIGN KEY (failover_carrier_id) REFERENCES carriers(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Circuit breaker status
CREATE TABLE IF NOT EXISTS circuit_breaker_status (
  id INT AUTO_INCREMENT PRIMARY KEY,
  carrier_id INT NOT NULL UNIQUE,
  status ENUM('closed', 'open', 'half_open') DEFAULT 'closed',
  failure_count INT DEFAULT 0,
  last_failure_time DATETIME,
  opened_at DATETIME,
  last_check DATETIME,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  FOREIGN KEY (carrier_id) REFERENCES carriers(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Routing rules for advanced routing logic
CREATE TABLE IF NOT EXISTS routing_rules (
  id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(100) NOT NULL,
  rule_type ENUM('prefix', 'time_based', 'geo', 'custom') NOT NULL,
  priority INT DEFAULT 100,
  enabled TINYINT(1) DEFAULT 1,
  conditions JSON,
  carrier_preferences JSON,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  INDEX idx_enabled_priority (enabled, priority)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Audit log for administrative actions
CREATE TABLE IF NOT EXISTS audit_log (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  user_id INT,
  username VARCHAR(100),
  action VARCHAR(100) NOT NULL,
  entity_type VARCHAR(50),
  entity_id INT,
  old_value JSON,
  new_value JSON,
  ip_address VARCHAR(45),
  user_agent VARCHAR(255),
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_user_id (user_id),
  INDEX idx_action (action),
  INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Daily statistics for billing and reporting
CREATE TABLE IF NOT EXISTS daily_stats (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  carrier_id INT NOT NULL,
  stat_date DATE NOT NULL,
  total_calls INT DEFAULT 0,
  successful_calls INT DEFAULT 0,
  failed_calls INT DEFAULT 0,
  total_minutes DECIMAL(10, 2) DEFAULT 0,
  avg_call_duration FLOAT DEFAULT 0,
  asr FLOAT DEFAULT 0,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY uk_carrier_date (carrier_id, stat_date),
  INDEX idx_stat_date (stat_date),
  FOREIGN KEY (carrier_id) REFERENCES carriers(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Users table for admin access
CREATE TABLE IF NOT EXISTS users (
  id INT AUTO_INCREMENT PRIMARY KEY,
  username VARCHAR(50) NOT NULL UNIQUE,
  email VARCHAR(100) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  full_name VARCHAR(100),
  role ENUM('admin', 'operator', 'viewer') DEFAULT 'viewer',
  active TINYINT(1) DEFAULT 1,
  last_login DATETIME,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Alerts configuration
CREATE TABLE IF NOT EXISTS alert_rules (
  id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(100) NOT NULL,
  metric_type VARCHAR(50) NOT NULL,
  threshold_value FLOAT NOT NULL,
  comparison_operator ENUM('>', '<', '>=', '<=', '=', '!=') NOT NULL,
  duration_seconds INT DEFAULT 60,
  severity ENUM('info', 'warning', 'critical') DEFAULT 'warning',
  enabled TINYINT(1) DEFAULT 1,
  notification_channels JSON,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Create indexes for better query performance
CREATE INDEX idx_call_events_composite ON call_events(carrier_id, start_ts, answered);
CREATE INDEX idx_metrics_composite ON carrier_metrics(carrier_id, window_type, window_start);

-- Create views for common queries
CREATE OR REPLACE VIEW v_carrier_current_stats AS
SELECT 
    c.id,
    c.name,
    c.enabled,
    c.priority,
    cm.asr,
    cm.acd,
    cm.fail_rate,
    cm.score,
    cb.status as circuit_breaker_status,
    cm.updated_at
FROM carriers c
LEFT JOIN carrier_metrics cm ON c.id = cm.carrier_id 
    AND cm.window_type = '5min'
    AND cm.window_start = (
        SELECT MAX(window_start) 
        FROM carrier_metrics 
        WHERE carrier_id = c.id AND window_type = '5min'
    )
LEFT JOIN circuit_breaker_status cb ON c.id = cb.carrier_id;

-- Create stored procedures for common operations
DELIMITER $$

CREATE PROCEDURE sp_update_carrier_score(
    IN p_carrier_id INT,
    IN p_window_type VARCHAR(10)
)
BEGIN
    DECLARE v_asr FLOAT;
    DECLARE v_acd FLOAT;
    DECLARE v_fail_rate FLOAT;
    DECLARE v_score FLOAT;
    DECLARE v_w_asr FLOAT DEFAULT 50;
    DECLARE v_w_acd FLOAT DEFAULT 30;
    DECLARE v_w_fail FLOAT DEFAULT 40;
    DECLARE v_w_priority FLOAT DEFAULT 10;
    DECLARE v_priority INT;
    
    -- Get current metrics
    SELECT asr, acd, fail_rate 
    INTO v_asr, v_acd, v_fail_rate
    FROM carrier_metrics
    WHERE carrier_id = p_carrier_id 
    AND window_type = p_window_type
    ORDER BY window_start DESC
    LIMIT 1;
    
    -- Get carrier priority
    SELECT priority INTO v_priority
    FROM carriers
    WHERE id = p_carrier_id;
    
    -- Calculate score using weighted formula
    SET v_score = (v_w_asr * v_asr) + 
                  (v_w_acd * LEAST(v_acd / 120, 1.0)) - 
                  (v_w_fail * v_fail_rate) + 
                  (v_w_priority * (v_priority / 100));
    
    -- Update score in metrics table
    UPDATE carrier_metrics
    SET score = v_score
    WHERE carrier_id = p_carrier_id 
    AND window_type = p_window_type
    AND window_start = (
        SELECT MAX(window_start) 
        FROM (SELECT window_start FROM carrier_metrics WHERE carrier_id = p_carrier_id AND window_type = p_window_type) AS t
    );
    
    -- Update dispatcher flags based on score (multiply by 10 for integer representation)
    UPDATE dispatcher
    SET flags = FLOOR(v_score * 10)
    WHERE carrier_id = p_carrier_id;
END$$

DELIMITER ;

-- Grant permissions for routing_user
GRANT ALL PRIVILEGES ON routing_switch.* TO 'routing_user'@'%';
FLUSH PRIVILEGES;