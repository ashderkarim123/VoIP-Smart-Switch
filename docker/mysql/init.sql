CREATE DATABASE IF NOT EXISTS icrs CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE icrs;

CREATE TABLE carriers (
  id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(100) NOT NULL,
  sip_uri VARCHAR(255) NOT NULL,
  priority INT DEFAULT 100,
  enabled TINYINT(1) DEFAULT 1,
  max_daily_calls INT DEFAULT 0,
  region VARCHAR(50) DEFAULT 'global',
  cost_per_min DECIMAL(6,4) DEFAULT 0.0000,
  notes VARCHAR(255),
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE dispatcher (
  id INT AUTO_INCREMENT PRIMARY KEY,
  setid INT DEFAULT 1,
  destination VARCHAR(255) NOT NULL,
  flags INT DEFAULT 0,
  attrs VARCHAR(255),
  description VARCHAR(255)
);

CREATE TABLE call_events (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  carrier_id INT,
  call_id VARCHAR(64),
  dst VARCHAR(32),
  sip_code INT,
  sip_reason VARCHAR(128),
  start_ts DATETIME,
  end_ts DATETIME,
  duration_seconds INT,
  answered TINYINT(1),
  routing_time_ms INT,
  kamailio_node VARCHAR(64),
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_call_events_carrier (carrier_id),
  CONSTRAINT fk_call_events_carrier FOREIGN KEY (carrier_id) REFERENCES carriers(id)
);

CREATE TABLE carrier_metrics (
  carrier_id INT PRIMARY KEY,
  window_start DATETIME,
  calls_total INT,
  calls_answered INT,
  calls_failed INT,
  asr FLOAT,
  acd FLOAT,
  fail_rate FLOAT,
  score FLOAT,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT fk_carrier_metrics_carrier FOREIGN KEY (carrier_id) REFERENCES carriers(id)
);

CREATE TABLE carrier_overrides (
  id INT AUTO_INCREMENT PRIMARY KEY,
  carrier_id INT NOT NULL,
  campaign VARCHAR(64),
  forced_destination VARCHAR(255),
  reason VARCHAR(255),
  expires_at DATETIME,
  created_by VARCHAR(64),
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  active TINYINT(1) DEFAULT 1,
  CONSTRAINT fk_overrides_carrier FOREIGN KEY (carrier_id) REFERENCES carriers(id)
);

CREATE TABLE admin_users (
  id INT AUTO_INCREMENT PRIMARY KEY,
  username VARCHAR(50) UNIQUE NOT NULL,
  password_hash VARCHAR(255) NOT NULL,
  role ENUM('viewer','analyst','admin') DEFAULT 'viewer',
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE audit_logs (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  username VARCHAR(50),
  action VARCHAR(100),
  target VARCHAR(100),
  payload JSON,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO carriers (name, sip_uri, priority, enabled, max_daily_calls, region, cost_per_min, notes) VALUES
  ('CarrierAlpha', 'sip:mock-carrier-a:5062', 80, 1, 50000, 'us-east', 0.0125, 'Baseline Tier-1'),
  ('CarrierBravo', 'sip:mock-carrier-b:5064', 70, 1, 60000, 'us-central', 0.0105, 'Low cost, watch QoS'),
  ('CarrierCharlie', 'sip:mock-carrier-c:5066', 90, 0, 40000, 'latam', 0.0190, 'Kept disabled for manual tests');

INSERT INTO dispatcher (setid, destination, flags, attrs, description) VALUES
  (1, 'sip:mock-carrier-a:5062', 500, 'carrier_id=1', 'CarrierAlpha PoC trunk'),
  (1, 'sip:mock-carrier-b:5064', 450, 'carrier_id=2', 'CarrierBravo PoC trunk'),
  (1, 'sip:mock-carrier-c:5066', 0, 'carrier_id=3', 'CarrierCharlie disabled by default');

INSERT INTO carrier_metrics (carrier_id, window_start, calls_total, calls_answered, calls_failed, asr, acd, fail_rate, score) VALUES
  (1, NOW(), 10, 6, 2, 0.6, 45.0, 0.2, 6.5),
  (2, NOW(), 10, 7, 1, 0.7, 52.0, 0.1, 7.2),
  (3, NOW(), 0, 0, 0, 0, 0, 0, 0);

INSERT INTO admin_users (username, password_hash, role) VALUES
  ('admin', '$2b$12$C.0gYfJmRoTSesFiNUFDoueGxEwHQ.ZVVrtQnkxiE.Uu9C/j0puFG', 'admin'),
  ('analyst', '$2b$12$J7YQxQ7bGm/SdQJNmPR9feMcMBXNIN1qNbfXDnpa9eKJeNEqXWiwW', 'analyst');

INSERT INTO audit_logs (username, action, target, payload) VALUES
  ('system', 'bootstrap', 'schema', JSON_OBJECT('version','poc-1'));

CREATE USER IF NOT EXISTS 'icrs_app'@'%' IDENTIFIED BY 'icrs_app_pw';
GRANT ALL PRIVILEGES ON icrs.* TO 'icrs_app'@'%';
FLUSH PRIVILEGES;
