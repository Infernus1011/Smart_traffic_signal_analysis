# VANET-Based Smart Traffic Signal Monitoring System

A distributed traffic monitoring system integrating VANETs (Vehicular Ad-hoc Networks), SUMO traffic simulation, and UDP-based communication for real-time traffic data collection and analysis.

## Features

- **VANET Communication**: V2V (Vehicle-to-Vehicle) and V2I (Vehicle-to-Infrastructure) simulation
- **SUMO Integration**: Realistic traffic simulation using SUMO simulator
- **UDP Communication**: Low-latency UDP-based data transmission
- **Central Aggregation**: Real-time data collection from multiple controllers
- **Congestion Detection**: Automatic alert generation for traffic congestion
- **Performance Evaluation**: Comprehensive metrics (latency, throughput, packet loss)
- **Dual Implementation**: Python and C implementations for comparison

## Project Structure

```
CN/
├── main.py                      # Original TCP-based system
├── main_udp.py                  # UDP-based main system
├── central_control.py           # Central Control Unit (TCP)
├── central_control_udp.py       # Central Control Unit (UDP)
├── traffic_controller.py        # Traffic Controller (TCP)
├── traffic_controller_udp.py    # Traffic Controller (UDP)
├── models.py                    # Data models
├── vanet_module.py              # VANET simulation module
├── sumo_integration.py          # SUMO TraCI integration
├── performance_eval.py          # Performance evaluation module
├── integrated_system.py        # Integrated full system
├── sumo_simulation/            # SUMO configuration files
│   ├── cross.sumocfg           # SUMO configuration
│   ├── cross.net.xml           # Road network definition
│   └── routes.rou.xml          # Vehicle routes
├── c_implementation/           # C-based UDP implementation
│   ├── central_server.c        # Central server (C)
│   ├── traffic_controller.c    # Traffic controller (C)
│   └── Makefile                # Build system
└── performance_results/        # Performance test outputs
```

## Requirements

- Python 3.8+
- SUMO (optional, for traffic simulation)

### Python Dependencies

```bash
pip install asyncio-json-logger  # Optional, for structured logging
```

### SUMO Installation

**Ubuntu/Debian:**
```bash
sudo apt install sumo sumo-tools sumo-doc
export SUMO_HOME=/usr/share/sumo
```

**Windows:**
Download from https://sumo.dlr.de/docs/Installing/index.html

## Running the System

### Option 1: Python UDP System (Recommended)

**Demo Mode with VANET:**
```bash
cd /home/Shashank/4th_sem/CN
python integrated_system.py demo --vanet --performance -n 4
```

**With SUMO Integration:**
```bash
python integrated_system.py sumo --headless
```

**Performance Tests Only:**
```bash
python integrated_system.py performance --output results.json
```

### Option 2: Individual Components

**Start Central Server:**
```bash
python central_control_udp.py
```

**Start Traffic Controllers:**
```bash
python traffic_controller_udp.py TSC-001 localhost 8765
python traffic_controller_udp.py TSC-002 localhost 8765
```

### Option 3: C Implementation

**Build:**
```bash
cd c_implementation
make all
```

**Run Demo:**
```bash
make run-demo
```

**Individual Components:**
```bash
# Terminal 1: Start server
./central_server 8765

# Terminal 2+: Start controllers
./traffic_controller TSC-001 localhost 8765
./traffic_controller TSC-002 localhost 8765
```

## System Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                     Central Control Unit                         │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────────┐  │
│  │   UDP       │  │  Traffic    │  │  Performance            │  │
│  │   Server    │  │  Aggregator │  │  Monitor                │  │
│  └─────────────┘  └─────────────┘  └─────────────────────────┘  │
└────────────────────────────┬────────────────────────────────────┘
                             │ UDP (Port 8765)
        ┌────────────────────┼────────────────────┐
        │                    │                    │
        ▼                    ▼                    ▼
┌───────────────┐    ┌───────────────┐    ┌───────────────┐
│   Traffic     │    │   Traffic     │    │   Traffic     │
│   Signal      │    │   Signal      │    │   Signal      │
│   Controller  │    │   Controller  │    │   Controller  │
│   TSC-001     │    │   TSC-002     │    │   TSC-003     │
└───────┬───────┘    └───────┬───────┘    └───────┬───────┘
        │                    │                    │
        └────────────────────┼────────────────────┘
                             │
                             ▼
                    ┌─────────────────┐
                    │   VANET Module  │
                    │  (V2V / V2I)    │
                    └────────┬────────┘
                             │
                             ▼
                    ┌─────────────────┐
                    │  SUMO Simulator│
                    │   (Optional)    │
                    └─────────────────┘
```

## Communication Protocol

### UDP Packet Format

```
+--------+--------+--------+--------+
| Header | Type   | Length | Seq    |
| (4B)   | (2B)   | (2B)   | (4B)   |
+--------+--------+--------+--------+
|         Payload (Variable)        |
+-----------------------------------+
```

### Message Types

| Type | Name | Description |
|------|------|-------------|
| 1 | REGISTER | Controller registration |
| 2 | TRAFFIC_DATA | Periodic traffic report |
| 3 | COMMAND | Control command from CCU |
| 4 | ACK | Acknowledgment |
| 5 | ALERT | Congestion/emergency alert |

### Traffic Data Format

```json
{
  "controller_id": "TSC-001",
  "timestamp": 1699999999.123,
  "vehicle_count": 45,
  "average_wait_time": 12.5,
  "signal_state": "GREEN",
  "lane_queue": {"north": 10, "south": 15, "east": 12, "west": 8}
}
```

## Performance Metrics

The system tracks:
- **Packets per second**: Message throughput
- **Latency**: End-to-end delay (ms)
- **Jitter**: Latency variation (ms)
- **Packet loss rate**: Percentage of dropped packets
- **Delivery rate**: Successful packet delivery percentage
- **Throughput**: Data rate (Kbps)

## VANET Features

- **Beacon Broadcasting**: Periodic status updates between nodes
- **V2V Warning**: Emergency vehicle and accident alerts
- **V2I Reporting**: Traffic signal status broadcasting
- **Interference Modeling**: Realistic radio channel effects
- **Transmission Range**: 300m default for V2V communication

## SUMO Integration

The system can integrate with SUMO for realistic traffic simulation:

1. **Network Definition**: Cross intersection with 4 traffic lights
2. **Vehicle Types**: Cars, trucks, buses with realistic behavior
3. **Traffic Flows**: Dynamic vehicle generation
4. **TraCI Protocol**: Real-time communication with SUMO

## Testing

### Normal Load Test
- 10 packets/second
- 256 bytes per packet
- Duration: 30 seconds

### High Load Test
- 100 packets/second
- 512 bytes per packet
- Duration: 30 seconds

### Burst Traffic Test
- 5 bursts of 50 packets
- Random intervals between bursts

### Congestion Test
- ~200 packets/second
- Simulated network congestion
- Duration: 20 seconds

## Commands

When running the central server:

```
list                    - List connected controllers
adjust <id> <seconds>   - Adjust signal timing
broadcast <seconds>     - Broadcast adjustment to all
emergency <id>          - Send emergency command
stats                   - Show performance statistics
quit                    - Exit
```

## References

- SUMO Documentation: https://sumo.dlr.de/docs/
- TraCI Python API: https://sumo.dlr.de/docs/TraCI.html
- VANET Research: https://en.wikipedia.org/wiki/Vehicular_ad_hoc_network
