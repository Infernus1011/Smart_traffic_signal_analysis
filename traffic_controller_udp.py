import asyncio
import json
import os
import random
import sys
import time
import struct
import logging
from datetime import datetime
from typing import Optional, Tuple
from dataclasses import asdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from models import TrafficData, ControlCommand, SignalState

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger('TrafficControllerUDP')


class Packet:
    HEADER = b'TFW\x01'
    FORMAT = '!4sHHI'
    
    @staticmethod
    def create_packet(msg_type: int, seq: int, payload: bytes) -> bytes:
        length = len(payload) + struct.calcsize(Packet.FORMAT)
        header = struct.pack(Packet.FORMAT, Packet.HEADER, msg_type, length, seq)
        return header + payload
    
    @staticmethod
    def parse_packet(data: bytes) -> Optional[Tuple[int, int, bytes]]:
        if len(data) < struct.calcsize(Packet.FORMAT):
            return None
        header, msg_type, length, seq = struct.unpack(Packet.FORMAT, data[:struct.calcsize(Packet.FORMAT)])
        if header != Packet.HEADER:
            return None
        if len(data) < length:
            return None
        return msg_type, seq, data[struct.calcsize(Packet.FORMAT):length]


class TrafficSignalControllerUDP:
    MSG_REGISTER = 1
    MSG_TRAFFIC_DATA = 2
    MSG_COMMAND = 3
    MSG_ACK = 4
    MSG_ALERT = 5
    
    CYCLE_STATES = [SignalState.GREEN, SignalState.YELLOW, SignalState.RED]
    CYCLE_DURATION = {SignalState.GREEN: 30, SignalState.YELLOW: 5, SignalState.RED: 45}
    
    def __init__(self, controller_id: str, server_host: str = "localhost", server_port: int = 8765):
        self.controller_id = controller_id
        self.server_host = server_host
        self.server_port = server_port
        self.transport: Optional[asyncio.DatagramTransport] = None
        self.protocol: Optional['UDPControllerProtocol'] = None
        self.running = False
        self.current_state_index = 0
        self.state_timer = 0
        self.lanes = ['north', 'south', 'east', 'west']
        self.lane_queues = {lane: random.randint(0, 15) for lane in self.lanes}
        self.sequence_number = 0
        self.packets_sent = 0
        self.last_report_time = 0
        self.report_interval = 2.0
        
    async def connect(self) -> bool:
        try:
            loop = asyncio.get_event_loop()
            self.transport, self.protocol = await loop.create_datagram_endpoint(
                lambda: UDPControllerProtocol(self),
                local_addr=('0.0.0.0', 0)
            )
            
            register_payload = json.dumps({
                "controller_id": self.controller_id,
                "timestamp": time.time()
            }).encode()
            
            self.send_packet(self.MSG_REGISTER, register_payload)
            logger.info(f"{self.controller_id}: Connected to central control")
            
            self.running = True
            await asyncio.sleep(0.5)
            return True
        except Exception as e:
            logger.error(f"{self.controller_id}: Connection failed - {e}")
            return False
    
    def send_packet(self, msg_type: int, payload: bytes):
        if self.transport:
            packet = Packet.create_packet(msg_type, self.sequence_number, payload)
            self.transport.sendto(packet, (self.server_host, self.server_port))
            self.sequence_number += 1
            self.packets_sent += 1
    
    def update_signal_state(self, delta_time: float = 2.0):
        self.state_timer += delta_time
        current_state = self.CYCLE_STATES[self.current_state_index]
        
        if self.state_timer >= self.CYCLE_DURATION[current_state]:
            self.state_timer = 0
            self.current_state_index = (self.current_state_index + 1) % len(self.CYCLE_STATES)
            new_state = self.CYCLE_STATES[self.current_state_index]
            logger.info(f"{self.controller_id}: Signal changed to {new_state.value}")
    
    def simulate_traffic(self):
        state = self.CYCLE_STATES[self.current_state_index]
        
        for lane in self.lanes:
            change = random.randint(-3, 5)
            self.lane_queues[lane] = max(0, self.lane_queues[lane] + change)
            
            if state == SignalState.GREEN:
                self.lane_queues[lane] = max(0, self.lane_queues[lane] - random.randint(2, 8))
        
        vehicle_count = sum(self.lane_queues.values())
        avg_wait = sum(
            self.lane_queues[lane] * (self.CYCLE_DURATION[SignalState.RED] if state != SignalState.GREEN else 5)
            for lane in self.lanes
        ) / max(1, vehicle_count)
        
        return vehicle_count, avg_wait, state.value
    
    async def report_traffic_data(self):
        vehicle_count, avg_wait, signal_state = self.simulate_traffic()
        
        traffic_data = TrafficData(
            controller_id=self.controller_id,
            timestamp=time.time(),
            vehicle_count=vehicle_count,
            average_wait_time=round(avg_wait, 2),
            signal_state=signal_state,
            lane_queue=dict(self.lane_queues)
        )
        
        payload = json.dumps({
            "controller_id": self.controller_id,
            "data": asdict(traffic_data)
        }).encode()
        
        self.send_packet(self.MSG_TRAFFIC_DATA, payload)
        
        logger.info(f"{self.controller_id}: Sent data - {vehicle_count} vehicles, {signal_state} signal")
    
    def handle_command(self, command_data: dict):
        command = command_data.get("command", "")
        parameters = command_data.get("parameters", {})
        
        logger.info(f"{self.controller_id}: Received command - {command}")
        
        if command == "ADJUST_TIMING":
            adjustment = parameters.get("adjustment", 0)
            for state in self.CYCLE_DURATION:
                self.CYCLE_DURATION[state] += adjustment
            logger.info(f"{self.controller_id}: Timing adjusted by {adjustment}s")
            
        elif command == "EMERGENCY":
            self.current_state_index = 0
            self.state_timer = 0
            logger.warning(f"{self.controller_id}: EMERGENCY mode activated!")
    
    def handle_alert(self, alert_data: dict):
        alert_type = alert_data.get("alert_type", "unknown")
        logger.warning(f"{self.controller_id}: ALERT received - {alert_type}")
    
    async def run(self):
        if not await self.connect():
            logger.error(f"{self.controller_id}: Failed to connect, exiting")
            return
        
        logger.info(f"{self.controller_id}: Starting traffic monitoring (UDP)")
        
        last_step_time = time.time()
        
        while self.running:
            try:
                current_time = time.time()
                delta_time = current_time - last_step_time
                last_step_time = current_time
                
                self.update_signal_state(delta_time)
                
                if current_time - self.last_report_time >= self.report_interval:
                    await self.report_traffic_data()
                    self.last_report_time = current_time
                
                await asyncio.sleep(0.1)
                
            except Exception as e:
                logger.error(f"{self.controller_id}: Error - {e}")
                break
        
        self.stop()
    
    def stop(self):
        self.running = False
        if self.transport:
            self.transport.close()
        logger.info(f"{self.controller_id}: Stopped")


class UDPControllerProtocol(asyncio.DatagramProtocol):
    def __init__(self, controller: TrafficSignalControllerUDP):
        self.controller = controller
    
    def datagram_received(self, data: bytes, addr: Tuple[str, int]):
        packet = Packet.parse_packet(data)
        if packet is None:
            return
        
        msg_type, seq, payload = packet
        
        try:
            message = json.loads(payload.decode())
            
            if msg_type == self.controller.MSG_COMMAND:
                self.controller.handle_command(message)
            elif msg_type == self.controller.MSG_ALERT:
                self.controller.handle_alert(message)
                
        except Exception as e:
            logging.error(f"Error handling packet: {e}")
    
    def error_received(self, exc):
        logger.error(f"UDP error: {exc}")


async def start_controller(controller_id: str, server_host: str = "localhost", server_port: int = 8765):
    controller = TrafficSignalControllerUDP(controller_id, server_host, server_port)
    await controller.run()


async def run_multiple_controllers(count: int, server_host: str = "localhost", server_port: int = 8765):
    controllers = []
    
    for i in range(1, count + 1):
        controller = TrafficSignalControllerUDP(f"TSC-{i:03d}", server_host, server_port)
        task = asyncio.create_task(controller.run())
        controllers.append((f"TSC-{i:03d}", task))
        await asyncio.sleep(0.2)
    
    logger.info(f"Started {count} controllers")
    
    try:
        await asyncio.gather(*[t for _, t in controllers], return_exceptions=True)
    except KeyboardInterrupt:
        logger.info("Shutting down controllers...")
        for cid, task in controllers:
            task.cancel()


if __name__ == "__main__":
    import sys
    import os
    
    controller_id = sys.argv[1] if len(sys.argv) > 1 else "TSC-001"
    server_host = sys.argv[2] if len(sys.argv) > 2 else "localhost"
    server_port = int(sys.argv[3]) if len(sys.argv) > 3 else 8765
    
    asyncio.run(start_controller(controller_id, server_host, server_port))
