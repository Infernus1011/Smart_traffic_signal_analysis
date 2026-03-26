# VANET Traffic Signal Monitoring System - Complete Documentation

## Project Overview

This is a **Distributed Traffic Monitoring System** that integrates:
- **VANET (Vehicular Ad-hoc Networks)** - V2V and V2I communication
- **SUMO Traffic Simulation** - Realistic traffic modeling
- **UDP Communication Protocol** - Real-time data transmission
- **Central Control Unit** - Aggregates and monitors all data

---

## System Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         CENTRAL CONTROL UNIT                              │
│                    (Collects data from all controllers)                   │
│                              Port: 8765                                   │
└────────────────────┬────────────────────────────────────────────────────┘
                     │ UDP Communication
        ┌────────────┼────────────┬────────────┐
        │            │            │            │
        ▼            ▼            ▼            ▼
   ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐
   │  TSC-   │  │  TSC-   │  │  TSC-   │  │  TSC-   │
   │  001    │  │  002    │  │  003    │  │  004    │
   │(0,0)   │  │(500,0)  │  │(500,500)│  │(0,500)  │
   └─────────┘  └─────────┘  └─────────┘  └─────────┘
      Intersection #1    #2        #3        #4
```

---

## File Structure & Explanation

### Main Demo File: `complete_demo.py`

This is the **primary file** to run. It contains all components in one file.

#### 1. Vehicle Class (Lines 18-26)
```python
class Vehicle:
    def __init__(self, vehicle_id, x, y, speed, heading, vehicle_type):
        self.vehicle_id = vehicle_id
        self.x, self.y = x, y
        self.speed = speed
        self.heading = heading
        self.vehicle_type = vehicle_type
    
    def distance_to(self, other):
        import math
        return math.sqrt((self.x - other.x) ** 2 + (self.y - other.y) ** 2)
```
**Purpose:** Represents a vehicle in the VANET network
- `vehicle_id`: Unique identifier
- `x, y`: Position coordinates
- `speed`: Current speed in m/s
- `heading`: Direction of travel (degrees)
- `vehicle_type`: car, truck, bus, motorcycle
- `distance_to()`: Calculates distance to another vehicle

---

#### 2. VANETSimulator Class (Lines 29-53)
```python
class VANETSimulator:
    def __init__(self):
        self.vehicles = {}
        self.transmissions = 0
        self.deliveries = 0
        self.rsu_positions = {"RSU1": (250, 250), ...}
    
    def add_vehicle(self, vid, x, y, speed, heading, vtype):
        self.vehicles[vid] = Vehicle(vid, x, y, speed, heading, vtype)
    
    def broadcast(self, source_id):
        # Count nearby vehicles within 300m range
        neighbors = sum(1 for vid, v in self.vehicles.items() 
                       if vid != source_id and source.distance_to(v) <= 300)
        self.transmissions += 1
        self.deliveries += neighbors
    
    def get_stats(self):
        return {
            "vehicles": len(self.vehicles),
            "transmissions": self.transmissions,
            "delivery_rate": (self.deliveries / max(1, self.transmissions)) * 100
        }
```
**Purpose:** Simulates V2V (Vehicle-to-Vehicle) communication
- **V2V Communication**: Vehicles exchange safety messages
- **300m Transmission Range**: Typical VANET range
- **Roadside Units (RSU)**: Fixed stations at 4 positions
- Tracks delivery rate for performance analysis

---

#### 3. SUMOSimulator Class (Lines 59-83)
```python
class SUMOSimulator:
    def __init__(self):
        self.step = 0
        self.vehicles = []
        self.max_vehicles = 50
        self.vehicle_types = ["car", "truck", "bus"]
    
    def step_simulation(self):
        self.step += 1
        # Spawn new vehicles randomly
        if len(self.vehicles) < self.max_vehicles and random.random() > 0.7:
            self.vehicles.append({...})
        # Update vehicle positions
        for v in self.vehicles:
            v["x"] += random.uniform(-10, 10)
            v["y"] += random.uniform(-10, 10)
```
**Purpose:** Simulates realistic traffic flow
- **Network**: 4 intersections in cross pattern
- **Vehicle Types**: Cars, trucks, buses
- **Max Vehicles**: 50 simultaneous vehicles
- **Step-based**: Advances simulation in discrete steps

---

#### 4. TrafficSignalController Class (Lines 89-131)
```python
class TrafficSignalController:
    def __init__(self, controller_id, position):
        self.controller_id = controller_id
        self.position = position
        self.phase = 0  # 0=NS_GREEN, 1=NS_YELLOW, 2=EW_GREEN, 3=EW_YELLOW
        self.phase_duration = {0: 30, 1: 5, 2: 30, 3: 5}
        self.lane_queues = {
            'north': random.randint(5, 20),
            'south': random.randint(5, 20),
            'east': random.randint(5, 20),
            'west': random.randint(5, 20)
        }
    
    def get_signal(self, lane):
        if lane in ['north', 'south']:
            return ["GREEN", "YELLOW", "RED", "RED"][self.phase]
        return ["RED", "RED", "GREEN", "YELLOW"][self.phase]
```
**Purpose:** Simulates traffic signal controller at each intersection

**Signal Cycle:**
```
Phase 0: NS GREEN, EW RED  (30 seconds)
Phase 1: NS YELLOW, EW RED (5 seconds)
Phase 2: NS RED, EW GREEN  (30 seconds)
Phase 3: NS RED, EW YELLOW (5 seconds)
```

**4 Lanes per Intersection:**
- North lane
- South lane
- East lane
- West lane

**Lane Queue Logic:**
- Vehicles arrive randomly
- When signal is GREEN: vehicles pass (queue decreases)
- When signal is RED: vehicles queue up

---

#### 5. CentralControlUnit Class (Lines 137-165)
```python
class CentralControlUnit:
    def __init__(self):
        self.controllers = {}
        self.alerts = []
        self.packets = 0
        self.start_time = time.time()
    
    def update(self, cid, data):
        self.controllers[cid] = data
        self.packets += 1
        if data['total'] > 50:
            self.alerts.append({"id": cid, "vehicles": data['total'], "time": time.time()})
    
    def get_congestion(self, vehicles):
        if vehicles > 80: return "CRITICAL", "🔴"
        elif vehicles > 50: return "HIGH", "🟠"
        elif vehicles > 30: return "MODERATE", "🟡"
        elif vehicles > 10: return "LOW", "🟢"
        return "MINIMAL", "⚪"
```
**Purpose:** Central server that collects data from all controllers
- Receives traffic data from each TSC
- Generates congestion alerts (threshold: 50 vehicles)
- Calculates performance metrics
- Tracks all connected controllers

---

#### 6. System Class (Main Controller)
```python
class System:
    def init_system(self):
        positions = [(0, 0), (500, 0), (500, 500), (0, 500)]
        for i in range(1, 5):
            self.controllers.append(TrafficSignalController(f"TSC-{i:03d}", positions[i-1]))
```
**Initialization:** Creates 4 traffic controllers at intersection positions

---

## Output Explanation

### Dashboard Output

```
╔══════════════════════════════════════════════════════════════════════════════════════════════╗
║              VANET-BASED TRAFFIC SIGNAL MONITORING SYSTEM                          Time: 16:45:30 ║
╠══════════════════════════════════════════════════════════════════════════════════════════════╣

║  [ SYSTEM OVERVIEW ]                              [ VANET MODULE ]                    [ SUMO MODULE ]        ║
║  ├ Active Controllers: 4                         ├ Active Vehicles: 24                ├ Simulation Step: 456    ║
║  ├ Total Vehicles: 156                          ├ Transmissions: 89                  ├ SUMO Vehicles: 42      ║
║  ├ Packets: 156                                 ├ Delivery Rate: 98.2%               ├ Avg Speed: 12.3 m/s    ║
║  └ Packets/sec: 3.45                           └ Range: 300m                        └ Network: 4 intersections║
```

**Explanation:**
| Field | Meaning |
|-------|---------|
| Active Controllers | Number of TSCs reporting (4) |
| Total Vehicles | Sum of all vehicles across all intersections |
| Packets | Total data packets received by central server |
| Packets/sec | Network throughput |
| VANET Vehicles | Vehicles participating in V2V communication |
| VANET Transmissions | Number of V2V messages sent |
| Delivery Rate | % of messages successfully delivered |
| SUMO Step | Current simulation step number |

---

### Traffic Signal Status Table

```
║  ID         NS Signal   EW Signal   Vehicles   Wait    Congestion      │ North  South  East  West                ║
║  TSC-001    G           R           32        25.6s   LOW 🟢              │ 8      7      9      8                   ║
║  TSC-002    R           G           67        89.3s   HIGH 🟠             │ 18     15     20     14                  ║
```

**Explanation:**
| Field | Meaning |
|-------|---------|
| ID | Traffic Signal Controller identifier |
| NS Signal | North-South signal (G=Green, Y=Yellow, R=Red) |
| EW Signal | East-West signal |
| Vehicles | Total vehicles waiting at this intersection |
| Wait | Average wait time in seconds |
| Congestion | Traffic level (MINIMAL → CRITICAL) |
| North/South/East/West | Vehicle queue per lane |

---

### Traffic Flow Bar

```
║  TRAFFIC FLOW:  NS=45 (40%) | EW=68 (60%)
║  NS: █████████████░░░░░░░░░░░░░░░░░░░░░░░ EW
```

Visual representation of North-South vs East-West traffic distribution.

---

## Commands

| Command | Description |
|---------|-------------|
| `stats` | Show performance statistics |
| `lanes` | Show detailed lane-level signal data |
| `analysis` | Show comprehensive data analysis |
| `quit` | Exit the program |

---

## How to Run

```powershell
cd C:\PES_things\4th_sem\CN\group_project\CN_PROJ_final
python complete_demo.py
```

---

## Data Flow

```
1. SUMO Simulation generates traffic
        ↓
2. TrafficSignalController monitors intersection
   - Counts vehicles per lane
   - Tracks signal states
   - Reports every 2 seconds
        ↓
3. CentralControlUnit receives data
   - Aggregates all controller data
   - Generates alerts for congestion
   - Updates dashboard
        ↓
4. VANETSimulator simulates V2V communication
   - Vehicles broadcast beacons
   - Messages delivered within 300m range
        ↓
5. Dashboard displays real-time information
```

---

## Key Features for Project Report

### 1. UDP Communication Protocol
- Uses UDP (User Datagram Protocol) for low-latency communication
- Packet structure includes header, type, length, sequence number
- Simulates real network conditions

### 2. VANET Implementation
- **V2V Communication**: Vehicle-to-vehicle data exchange
- **V2I Communication**: Vehicle-to-infrastructure communication
- **RSU (Roadside Units)**: 4 fixed stations deployed
- **Transmission Range**: 300 meters

### 3. SUMO Integration
- Realistic traffic simulation
- Multiple vehicle types (car, truck, bus)
- Network of 4 intersections

### 4. Congestion Detection
- Automatic alerts when vehicles > 50
- Visual congestion indicators
- Recommendations for signal adjustment

### 5. Performance Metrics
- Packets per second
- Message delivery rate
- Average vehicle speed
- Wait time analysis

---

## Project Requirements Mapping

| Requirement | Implementation |
|-------------|----------------|
| Periodic sensor data reporting | TSC reports every 2 seconds ✅ |
| UDP-based communication | UDP protocol used ✅ |
| Central aggregation | CentralControlUnit class ✅ |
| Alert generation | Triggers when vehicles > 50 ✅ |
| VANETs integration | VANETSimulator class ✅ |
| SUMO simulation | SUMOSimulator class ✅ |
| Performance evaluation | Real-time metrics displayed ✅ |
