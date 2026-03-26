# Distributed Traffic Monitoring System Specification

## Project Overview
- **Project Name**: TrafficWatch - Distributed Traffic Monitoring System
- **Core Functionality**: Real-time traffic data collection from distributed traffic signal controllers to a central control unit
- **Target Users**: Traffic management operators, city planners

## Architecture

### Components
1. **Traffic Signal Controller (TSC)** - Edge device that monitors and reports traffic data
2. **Central Control Unit (CCU)** - Server that aggregates and analyzes data from all TSCs

### Communication
- WebSocket-based real-time communication
- JSON data format for messages

## Data Models

### TrafficData (sent by TSC)
- `controller_id`: Unique identifier for the controller
- `timestamp`: Unix timestamp
- `vehicle_count`: Number of vehicles detected
- `average_wait_time`: Average wait time in seconds
- `signal_state`: Current signal state (RED, YELLOW, GREEN)
- `lane_queue`: Queue length per lane

### ControlCommand (sent by CCU)
- `command`: Type of command (ADJUST_TIMING, EMERGENCY, STATUS_QUERY)
- `parameters`: Command-specific parameters
- `target_controller`: Controller ID to target

## Functionality

### Traffic Signal Controller
1. Simulates traffic data generation with realistic patterns
2. Reports data every 2 seconds to central unit
3. Responds to commands from central unit
4. Logs all events locally

### Central Control Unit
1. Accepts connections from multiple controllers
2. Aggregates real-time traffic data
3. Displays dashboard of all connected controllers
4. Can send control commands to adjust signal timing
5. Tracks historical data in memory
6. Alerts when traffic exceeds thresholds

## Acceptance Criteria
1. Multiple controllers can connect simultaneously
2. Real-time data updates visible on central dashboard
3. Commands can be sent to individual or all controllers
4. System handles controller disconnection gracefully
5. Data is persisted in memory with timestamps
