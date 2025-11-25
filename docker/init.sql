-- Intelligent Call-Routing Switch Database Schema
-- For Vicidial Integration

CREATE DATABASE IF NOT EXISTS vicidial_routing;
USE vicidial_routing;

-- Carriers table
CREATE TABLE carriers (
  id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(100) NOT NULL,
  sip_uri VARCHAR(255) NOT NULL,
  priority INT DEFAULT 100,
  enabled TINYINT(1) DEFAULT 1,
  max_daily_calls INT DEFAULT 0,
  max_concurrent_calls INT DEFAULT 0,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  INDEX idx_enabled (enabled),
  INDEX idx_priority (priority)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Kamailio dispatcher table (for carrier routing)
CREATE TABLE dispatcher (
  id INT AUTO_INCREMENT PRIMARY KEY,
  setid INT DEFAULT 1,
  destination VARCHAR(255) NOT NULL,
  flags INT DEFAULT 0,
  priority INT DEFAULT 0,
  attrs VARCHAR(255),
  description VARCHAR(255),
  carrier_id INT,
  INDEX idx_setid_flags (setid, flags DESC),
  INDEX idx_carrier_id (carrier_id),
  FOREIGN KEY (carrier_id) REFERENCES carriers(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Call events table (for historical analysis)
CREATE TABLE call_events (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  carrier_id INT,
  call_id VARCHAR(64),
  from_uri VARCHAR(255),
  to_uri VARCHAR(255),
  dst VARCHAR(32),
  sip_code INT,
  sip_reason VARCHAR(128),
  start_ts DATETIME(3),
  end_ts DATETIME(3),
  duration_seconds INT,
  answered TINYINT(1) DEFAULT 0,
  failover_attempts INT DEFAULT 0,
  routing_time_ms INT,
  kamailio_node VARCHAR(64),
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_carrier_id (carrier_id),
  INDEX idx_call_id (call_id),
  INDEX idx_start_ts (start_ts),
  INDEX idx_sip_code (sip_code),
  FOREIGN KEY (carrier_id) REFERENCES carriers(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Carrier metrics table (aggregated metrics per window)
CREATE TABLE carrier_metrics (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  carrier_id INT NOT NULL,
  window_start DATETIME NOT NULL,
  window_duration_minutes INT DEFAULT 60,
  calls_total INT DEFAULT 0,
  calls_answered INT DEFAULT 0,
  calls_failed INT DEFAULT 0,
  asr FLOAT DEFAULT 0.0,
  acd FLOAT DEFAULT 0.0,
  fail_rate FLOAT DEFAULT 0.0,
  score FLOAT DEFAULT 0.0,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (carrier_id, window_start),
  INDEX idx_window_start (window_start),
  FOREIGN KEY (carrier_id) REFERENCES carriers(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Admin audit log
CREATE TABLE admin_audit_log (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  user_id VARCHAR(64),
  action VARCHAR(64) NOT NULL,
  resource_type VARCHAR(64),
  resource_id INT,
  old_value TEXT,
  new_value TEXT,
  ip_address VARCHAR(45),
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_user_id (user_id),
  INDEX idx_action (action),
  INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Sample carriers
INSERT INTO carriers (name, sip_uri, priority, enabled, max_daily_calls) VALUES
('Carrier A', 'sip:carrier-a@mock-carrier-a:5080', 100, 1, 10000),
('Carrier B', 'sip:carrier-b@mock-carrier-b:5081', 100, 1, 10000);

-- Sample dispatcher entries (linked to carriers)
INSERT INTO dispatcher (setid, destination, flags, priority, description, carrier_id) VALUES
(1, 'sip:carrier-a@mock-carrier-a:5080', 100, 0, 'Carrier A - Mock', 1),
(1, 'sip:carrier-b@mock-carrier-b:5081', 100, 0, 'Carrier B - Mock', 2);

-- Create user for Kamailio and applications
CREATE USER IF NOT EXISTS 'routing_user'@'%' IDENTIFIED BY 'routing_pass';
GRANT SELECT, INSERT, UPDATE ON vicidial_routing.* TO 'routing_user'@'%';
GRANT SELECT, UPDATE ON vicidial_routing.dispatcher TO 'routing_user'@'%';
FLUSH PRIVILEGES;
