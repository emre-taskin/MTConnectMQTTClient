# MTConnectMQTTClient


TimescaleDb
# Step 1: Create the Three Tables

-- 1.1. SAMPLES hypertable (high-frequency numeric data: axis positions, loads, speeds, vibration, etc.)
CREATE TABLE IF NOT EXISTS cnc_samples (
    time          TIMESTAMPTZ NOT NULL,
    machine_id    INTEGER NOT NULL,        
    data_item     TEXT NOT NULL,             
    value         DOUBLE PRECISION NOT NULL,
    unit          TEXT,
    metadata      JSONB                       
);

-- 1.2. EVENTS hypertable (CNC line, block, program changes, tool changes, etc.)
CREATE TABLE IF NOT EXISTS cnc_events (
    time          TIMESTAMPTZ NOT NULL,
    machine_id    INTEGER NOT NULL,
    event_type    TEXT NOT NULL,            
    value         TEXT,                     
    cnc_line      INTEGER,                   
    cnc_block     TEXT,                     
    program_name  TEXT,
    metadata      JSONB
);

-- 1.3. CONDITIONS hypertable (health status: NORMAL, WARNING, FAULT, ALARM)
CREATE TABLE IF NOT EXISTS cnc_conditions (
    time          TIMESTAMPTZ NOT NULL,
    machine_id    INTEGER NOT NULL,
    condition_type TEXT NOT NULL,           
    level         TEXT NOT NULL,       
    description   TEXT,
    metadata      JSONB
);

# Step 2: Convert Them to Hypertables (with good defaults for 1-second sampling + 100 machines)
-- Samples: the busiest table → shorter chunks + more space partitions
SELECT create_hypertable(
    'cnc_samples', 
    'time',
    partitioning_column => 'machine_id',
    number_partitions => 16,                    
    chunk_time_interval => INTERVAL '6 hours', 
    if_not_exists => TRUE
);

-- Events: lighter traffic
SELECT create_hypertable(
    'cnc_events', 
    'time',
    partitioning_column => 'machine_id',
    number_partitions => 8,
    chunk_time_interval => INTERVAL '1 day',
    if_not_exists => TRUE
);

-- Conditions: even lighter
SELECT create_hypertable(
    'cnc_conditions', 
    'time',
    partitioning_column => 'machine_id',
    number_partitions => 8,
    chunk_time_interval => INTERVAL '1 day',
    if_not_exists => TRUE
);

Step 3: Add Compression Policies

-- Compression for samples (best savings)
ALTER TABLE cnc_samples SET (
    timescaledb.compress,
    timescaledb.compress_orderby = 'time DESC',
    timescaledb.compress_segmentby = 'machine_id, data_item'
);
SELECT add_compression_policy('cnc_samples', INTERVAL '7 days');

-- Basic compression for events and conditions
ALTER TABLE cnc_events SET (timescaledb.compress, timescaledb.compress_orderby = 'time DESC');
SELECT add_compression_policy('cnc_events', INTERVAL '14 days');

ALTER TABLE cnc_conditions SET (timescaledb.compress, timescaledb.compress_orderby = 'time DESC');
SELECT add_compression_policy('cnc_conditions', INTERVAL '30 days');

# Step 4: Add Useful Indexes

-- Fast queries by machine + data item + time (most common pattern)
CREATE INDEX IF NOT EXISTS idx_cnc_samples_machine_data_time 
ON cnc_samples (machine_id, data_item, time DESC);

CREATE INDEX IF NOT EXISTS idx_cnc_events_machine_type_time 
ON cnc_events (machine_id, event_type, time DESC);

CREATE INDEX IF NOT EXISTS idx_cnc_conditions_machine_type 
ON cnc_conditions (machine_id, condition_type, time DESC);

# Step 5: Verify Everything

-- List your hypertables
SELECT h.hypertable_name, h.num_dimensions, d.time_interval FROM timescaledb_information.hypertables h JOIN timescaledb_information.dimensions d ON h.hypertable_name = d.hypertable_name WHERE h.hypertable_name LIKE 'cnc_%' AND d.dimension_type = 'Time';

-- See dimensions (time + space partitioning)
SELECT * FROM timescaledb_information.dimensions WHERE hypertable_name LIKE 'cnc_%';
