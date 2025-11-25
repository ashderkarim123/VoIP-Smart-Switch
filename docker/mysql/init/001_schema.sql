CREATE DATABASE IF NOT EXISTS icr CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE icr;

CREATE TABLE IF NOT EXISTS carriers (
  id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(100) NOT NULL,
  sip_uri VARCHAR(255) NOT NULL,
  priority INT DEFAULT 100,
  enabled TINYINT(1) DEFAULT 1,
  max_daily_calls INT DEFAULT 0,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS dispatcher (
  id INT AUTO_INCREMENT PRIMARY KEY,
  setid INT DEFAULT 1,
  destination VARCHAR(255) NOT NULL,
  flags INT DEFAULT 0,
  attrs VARCHAR(255),
  description VARCHAR(255)
);

CREATE TABLE IF NOT EXISTS call_events (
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
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_call_events_carrier (carrier_id),
  CONSTRAINT fk_call_events_carrier FOREIGN KEY (carrier_id) REFERENCES carriers(id)
);

CREATE TABLE IF NOT EXISTS carrier_metrics (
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

CREATE TABLE IF NOT EXISTS audit_logs (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  actor VARCHAR(64) NOT NULL,
  action VARCHAR(64) NOT NULL,
  target VARCHAR(255),
  payload JSON,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO carriers (name, sip_uri, priority, enabled, max_daily_calls) VALUES
  ('Carrier Alpha', 'sip:mock-carrier:5062', 120, 1, 0),
  ('Carrier Bravo', 'sip:mock-carrier:5063', 100, 1, 0)
ON DUPLICATE KEY UPDATE sip_uri = VALUES(sip_uri);

INSERT INTO dispatcher (setid, destination, flags, attrs, description) VALUES
  (1, 'sip:mock-carrier:5062', 800, 'carrier_id=1', 'Alpha default'),
  (1, 'sip:mock-carrier:5063', 500, 'carrier_id=2', 'Bravo default')
ON DUPLICATE KEY UPDATE destination = VALUES(destination), flags = VALUES(flags), attrs = VALUES(attrs);
