from dataclasses import dataclass, asdict
from enum import Enum
from typing import Optional
import json
import time


class SignalState(Enum):
    RED = "RED"
    YELLOW = "YELLOW"
    GREEN = "GREEN"


class CommandType(Enum):
    ADJUST_TIMING = "ADJUST_TIMING"
    EMERGENCY = "EMERGENCY"
    STATUS_QUERY = "STATUS_QUERY"
    ACKNOWLEDGE = "ACKNOWLEDGE"


@dataclass
class TrafficData:
    controller_id: str
    timestamp: float
    vehicle_count: int
    average_wait_time: float
    signal_state: str
    lane_queue: dict

    def to_json(self) -> str:
        return json.dumps(asdict(self))

    @classmethod
    def from_json(cls, data: str) -> 'TrafficData':
        return cls(**json.loads(data))


@dataclass
class ControlCommand:
    command: str
    parameters: dict
    target_controller: Optional[str] = None

    def to_json(self) -> str:
        return json.dumps(asdict(self))

    @classmethod
    def from_json(cls, data: str) -> 'ControlCommand':
        d = json.loads(data)
        return cls(**d)


@dataclass
class ControllerStatus:
    controller_id: str
    connected: bool
    last_update: float
    total_vehicles: int = 0
    average_wait: float = 0.0
    current_signal: str = "UNKNOWN"

    def to_dict(self) -> dict:
        return asdict(self)
