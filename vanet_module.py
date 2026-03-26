import asyncio
import json
import math
import random
import time
from dataclasses import dataclass, asdict
from typing import Dict, List, Optional, Tuple
from enum import Enum
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger('VANET')


class MessageType(Enum):
    BEACON = 1
    V2V_WARNING = 2
    V2I_REPORT = 3
    EMERGENCY_BROADCAST = 4
    TRAFFIC_INFO = 5


@dataclass
class Vehicle:
    vehicle_id: str
    x: float
    y: float
    speed: float
    heading: float
    vehicle_type: str
    lane_id: str
    
    def distance_to(self, other: 'Vehicle') -> float:
        return math.sqrt((self.x - other.x) ** 2 + (self.y - other.y) ** 2)
    
    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class VANETMessage:
    msg_type: int
    source_id: str
    timestamp: float
    payload: dict
    
    def to_bytes(self) -> bytes:
        return json.dumps({
            "type": self.msg_type,
            "source": self.source_id,
            "ts": self.timestamp,
            "data": self.payload
        }).encode()


class V2VCommunication:
    MAX_TRANSMISSION_RANGE = 300.0
    PACKET_LOSS_PROBABILITY = 0.02
    INTERFERENCE_RADIUS = 50.0
    
    def __init__(self):
        self.vehicles: Dict[str, Vehicle] = {}
        self.message_buffer: List[VANETMessage] = []
        self.received_messages: List[VANETMessage] = []
        self.transmission_count = 0
        self.collision_count = 0
        
    def add_vehicle(self, vehicle: Vehicle):
        self.vehicles[vehicle.vehicle_id] = vehicle
        
    def remove_vehicle(self, vehicle_id: str):
        if vehicle_id in self.vehicles:
            del self.vehicles[vehicle_id]
    
    def update_vehicle_position(self, vehicle_id: str, x: float, y: float, speed: float, heading: float):
        if vehicle_id in self.vehicles:
            self.vehicles[vehicle_id].x = x
            self.vehicles[vehicle_id].y = y
            self.vehicles[vehicle_id].speed = speed
            self.vehicles[vehicle_id].heading = heading
    
    def get_neighbors(self, vehicle_id: str) -> List[Vehicle]:
        if vehicle_id not in self.vehicles:
            return []
        
        vehicle = self.vehicles[vehicle_id]
        neighbors = []
        
        for vid, other in self.vehicles.items():
            if vid != vehicle_id:
                dist = vehicle.distance_to(other)
                if dist <= self.MAX_TRANSMISSION_RANGE:
                    neighbors.append(other)
        
        return neighbors
    
    def broadcast_message(self, source_id: str, msg_type: MessageType, payload: dict) -> List[Tuple[Vehicle, bool]]:
        if source_id not in self.vehicles:
            return []
        
        source = self.vehicles[source_id]
        message = VANETMessage(
            msg_type=msg_type.value,
            source_id=source_id,
            timestamp=time.time(),
            payload=payload
        )
        
        delivery_results = []
        neighbors = self.get_neighbors(source_id)
        
        for neighbor in neighbors:
            if random.random() < self.PACKET_LOSS_PROBABILITY:
                delivery_results.append((neighbor, False))
            else:
                delivery_results.append((neighbor, True))
                self.received_messages.append(message)
        
        self.transmission_count += 1
        self.message_buffer.append(message)
        
        if len(self.message_buffer) > 1000:
            self.message_buffer = self.message_buffer[-500:]
        
        return delivery_results
    
    def send_warning(self, source_id: str, warning_type: str, location: Tuple[float, float], severity: str):
        payload = {
            "warning_type": warning_type,
            "location": location,
            "severity": severity,
            "vehicle_speed": self.vehicles[source_id].speed if source_id in self.vehicles else 0
        }
        return self.broadcast_message(source_id, MessageType.V2V_WARNING, payload)
    
    def send_traffic_info(self, source_id: str, vehicle_count: int, avg_speed: float):
        payload = {
            "vehicle_count": vehicle_count,
            "avg_speed": avg_speed,
            "density": vehicle_count / (math.pi * (self.MAX_TRANSMISSION_RANGE ** 2) / 10000)
        }
        return self.broadcast_message(source_id, MessageType.TRAFFIC_INFO, payload)
    
    def check_interference(self, vehicle1_id: str, vehicle2_id: str) -> bool:
        if vehicle1_id not in self.vehicles or vehicle2_id not in self.vehicles:
            return False
        dist = self.vehicles[vehicle1_id].distance_to(self.vehicles[vehicle2_id])
        return dist < self.INTERFERENCE_RADIUS and dist > 0
    
    def get_statistics(self) -> dict:
        return {
            "total_vehicles": len(self.vehicles),
            "total_transmissions": self.transmission_count,
            "messages_in_buffer": len(self.message_buffer),
            "received_messages": len(self.received_messages),
            "collision_count": self.collision_count,
            "delivery_rate": len(self.received_messages) / max(1, self.transmission_count) * 100
        }


class TrafficSignalVANET:
    def __init__(self, signal_id: str, x: float, y: float):
        self.signal_id = signal_id
        self.x = x
        self.y = y
        self.phase: str = "RED"
        self.phase_timers = {"GREEN": 30, "YELLOW": 5, "RED": 45}
        self.phase_index = 0
        self.phases = ["GREEN", "YELLOW", "RED"]
        self.communiation_range = 500.0
        self.connected_vehicles: List[str] = []
        self.last_broadcast = 0
        self.broadcast_interval = 1.0
        
    def get_signal_state(self) -> str:
        return self.phase
    
    def update_phase(self, delta_time: float):
        self.phase_timers[self.phase] -= delta_time
        if self.phase_timers[self.phase] <= 0:
            self.phase_index = (self.phase_index + 1) % len(self.phases)
            self.phase = self.phases[self.phase_index]
            self.phase_timers = {"GREEN": 30, "YELLOW": 5, "RED": 45}
    
    def get_vehicles_in_range(self, v2v: V2VCommunication) -> List[Vehicle]:
        vehicles = []
        for vid, vehicle in v2v.vehicles.items():
            dist = math.sqrt((vehicle.x - self.x) ** 2 + (vehicle.y - self.y) ** 2)
            if dist <= self.communiation_range:
                vehicles.append(vehicle)
        return vehicles
    
    def broadcast_signal_status(self, v2v: V2VCommunication) -> Optional[VANETMessage]:
        current_time = time.time()
        if current_time - self.last_broadcast < self.broadcast_interval:
            return None
        
        payload = {
            "signal_id": self.signal_id,
            "phase": self.phase,
            "x": self.x,
            "y": self.y,
            "vehicles_nearby": len(self.get_vehicles_in_range(v2v)),
            "phase_remaining": self.phase_timers[self.phase]
        }
        
        message = VANETMessage(
            msg_type=MessageType.V2I_REPORT.value,
            source_id=self.signal_id,
            timestamp=current_time,
            payload=payload
        )
        
        self.last_broadcast = current_time
        return message
    
    def adjust_timing(self, adjustment: int):
        for phase in self.phase_timers:
            self.phase_timers[phase] += adjustment
        logger.info(f"{self.signal_id}: Timing adjusted by {adjustment}s")


class VANETSimulator:
    def __init__(self, num_intersections: int = 4):
        self.v2v_comm = V2VCommunication()
        self.traffic_signals: Dict[str, TrafficSignalVANET] = {}
        self.roadside_units: Dict[str, Tuple[float, float]] = {}
        self.message_log: List[dict] = []
        self.simulation_time = 0.0
        
        self._initialize_traffic_signals(num_intersections)
        self._initialize_rsu()
    
    def _initialize_traffic_signals(self, count: int):
        positions = [
            ("TL1", 0.0, 0.0),
            ("TL2", 500.0, 0.0),
            ("TL3", 500.0, 500.0),
            ("TL4", 0.0, 500.0)
        ]
        
        for i, (tl_id, x, y) in enumerate(positions[:count]):
            self.traffic_signals[tl_id] = TrafficSignalVANET(tl_id, x, y)
    
    def _initialize_rsu(self):
        self.roadside_units = {
            "RSU1": (250.0, 250.0),
            "RSU2": (250.0, 750.0),
            "RSU3": (750.0, 250.0),
            "RSU4": (750.0, 750.0)
        }
    
    def add_sumo_vehicle(self, vehicle_id: str, x: float, y: float, speed: float, heading: float, vehicle_type: str, lane_id: str):
        vehicle = Vehicle(vehicle_id, x, y, speed, heading, vehicle_type, lane_id)
        self.v2v_comm.add_vehicle(vehicle)
    
    def update_sumo_vehicle(self, vehicle_id: str, x: float, y: float, speed: float, heading: float):
        self.v2v_comm.update_vehicle_position(vehicle_id, x, y, speed, heading)
    
    def remove_sumo_vehicle(self, vehicle_id: str):
        self.v2v_comm.remove_vehicle(vehicle_id)
    
    def step(self, delta_time: float):
        self.simulation_time += delta_time
        
        for signal in self.traffic_signals.values():
            signal.update_phase(delta_time)
            
            message = signal.broadcast_signal_status(self.v2v_comm)
            if message:
                self.message_log.append({
                    "time": self.simulation_time,
                    "type": "V2I",
                    "source": signal.signal_id,
                    "data": message.payload
                })
        
        if len(self.message_log) > 5000:
            self.message_log = self.message_log[-2500:]
    
    def generate_beacon(self, vehicle_id: str) -> Optional[VANETMessage]:
        if vehicle_id not in self.v2v_comm.vehicles:
            return None
        
        vehicle = self.v2v_comm.vehicles[vehicle_id]
        payload = {
            "position": (vehicle.x, vehicle.y),
            "speed": vehicle.speed,
            "heading": vehicle.heading,
            "type": vehicle.vehicle_type
        }
        
        return VANETMessage(
            msg_type=MessageType.BEACON.value,
            source_id=vehicle_id,
            timestamp=time.time(),
            payload=payload
        )
    
    def vehicle_detect_emergency(self, vehicle_id: str):
        if vehicle_id not in self.v2v_comm.vehicles:
            return
        
        vehicle = self.v2v_comm.vehicles[vehicle_id]
        self.v2v_comm.send_warning(
            vehicle_id,
            "emergency_vehicle",
            (vehicle.x, vehicle.y),
            "critical"
        )
        
        self.message_log.append({
            "time": self.simulation_time,
            "type": "emergency",
            "source": vehicle_id,
            "data": {"x": vehicle.x, "y": vehicle.y}
        })
    
    def get_congestion_report(self) -> dict:
        vehicle_counts = {}
        avg_speeds = {}
        
        for signal_id, signal in self.traffic_signals.items():
            nearby = signal.get_vehicles_in_range(self.v2v_comm)
            vehicle_counts[signal_id] = len(nearby)
            if nearby:
                avg_speeds[signal_id] = sum(v.speed for v in nearby) / len(nearby)
            else:
                avg_speeds[signal_id] = 0
        
        return {
            "timestamp": self.simulation_time,
            "vehicle_counts": vehicle_counts,
            "average_speeds": avg_speeds,
            "total_vehicles": len(self.v2v_comm.vehicles),
            "v2v_stats": self.v2v_comm.get_statistics()
        }
    
    def get_statistics(self) -> dict:
        return {
            "simulation_time": self.simulation_time,
            "total_vehicles": len(self.v2v_comm.vehicles),
            "v2v_statistics": self.v2v_comm.get_statistics(),
            "traffic_signals": {
                sig_id: {
                    "phase": sig.phase,
                    "vehicles_nearby": len(sig.get_vehicles_in_range(self.v2v_comm))
                }
                for sig_id, sig in self.traffic_signals.items()
            },
            "message_log_size": len(self.message_log)
        }


def create_realistic_vehicle_simulation(v2v: V2VCommunication, num_vehicles: int = 20):
    vehicle_types = ["car", "truck", "bus", "motorcycle"]
    
    for i in range(num_vehicles):
        vid = f"veh_{i:03d}"
        x = random.uniform(0, 1000)
        y = random.uniform(0, 1000)
        speed = random.uniform(5, 25)
        heading = random.uniform(0, 360)
        vtype = random.choice(vehicle_types)
        lane = random.choice(["E0", "E1", "E2", "E3", "E4", "E5", "E6", "E7"])
        
        vehicle = Vehicle(vid, x, y, speed, heading, vtype, lane)
        v2v.add_vehicle(vehicle)
    
    return v2v


if __name__ == "__main__":
    print("VANET Module - Testing V2V Communication")
    print("=" * 50)
    
    vanet = VANETSimulator(num_intersections=4)
    v2v = vanet.v2v_comm
    
    create_realistic_vehicle_simulation(v2v, num_vehicles=15)
    
    print(f"Added {len(v2v.vehicles)} vehicles")
    
    for i, (vid, v) in enumerate(list(v2v.vehicles.items())[:3]):
        neighbors = v2v.get_neighbors(vid)
        print(f"{vid}: {len(neighbors)} neighbors within {V2VCommunication.MAX_TRANSMISSION_RANGE}m")
        
        v2v.send_warning(vid, "accident", (v.x, v.y), "medium")
    
    print("\nV2V Statistics:")
    stats = v2v.get_statistics()
    for key, value in stats.items():
        print(f"  {key}: {value}")
