import asyncio
import json
import logging
import os
import sys
import struct
import time
from datetime import datetime
from typing import Dict, Optional, Tuple
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from models import ControlCommand, ControllerStatus

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    stream=sys.stdout
)
logger = logging.getLogger('CentralControlUDP')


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


class CentralControlUnitUDP:
    MSG_REGISTER = 1
    MSG_TRAFFIC_DATA = 2
    MSG_COMMAND = 3
    MSG_ACK = 4
    MSG_ALERT = 5
    
    CONGESTION_THRESHOLD = 50
    HIGH_LOAD_THRESHOLD = 30
    
    def __init__(self, host: str = "0.0.0.0", port: int = 8765):
        self.host = host
        self.port = port
        self.transport: Optional[asyncio.DatagramTransport] = None
        self.controllers: Dict[str, ControllerStatus] = {}
        self.client_addresses: Dict[str, Tuple[str, int]] = {}
        self.traffic_history: Dict[str, list] = defaultdict(list)
        self.packet_stats: Dict[str, int] = defaultdict(int)
        self.total_packets_received = 0
        self.total_bytes_received = 0
        self.start_time = time.time()
        self.sequence_number = 0
        
    def calculate_metrics(self) -> Dict:
        elapsed = time.time() - self.start_time
        return {
            'packets_per_second': self.total_packets_received / max(1, elapsed),
            'throughput_kbps': (self.total_bytes_received * 8) / (1024 * max(1, elapsed)),
            'total_packets': self.total_packets_received,
            'total_bytes': self.total_bytes_received,
            'active_controllers': len([c for c in self.controllers.values() if c.connected])
        }
    
    async def handle_datagram(self, data: bytes, addr: Tuple[str, int]):
        self.total_packets_received += 1
        self.total_bytes_received += len(data)
        
        packet = Packet.parse_packet(data)
        if packet is None:
            logger.warning(f"Invalid packet from {addr}")
            return
            
        msg_type, seq, payload = packet
        self.packet_stats[f"type_{msg_type}"] += 1
        
        try:
            message = json.loads(payload.decode())
            
            if msg_type == self.MSG_REGISTER:
                await self.handle_register(message, addr)
            elif msg_type == self.MSG_TRAFFIC_DATA:
                await self.handle_traffic_data(message, addr)
                
        except Exception as e:
            logger.error(f"Error handling packet from {addr}: {e}")
    
    async def handle_register(self, message: dict, addr: Tuple[str, int]):
        controller_id = message.get("controller_id")
        self.controllers[controller_id] = ControllerStatus(
            controller_id=controller_id,
            connected=True,
            last_update=datetime.now().timestamp()
        )
        self.client_addresses[controller_id] = addr
        logger.info(f"Registered controller: {controller_id} from {addr}")
        
        ack_payload = json.dumps({"status": "registered", "server_time": time.time()}).encode()
        self.send_to_addr(addr, self.MSG_ACK, self.sequence_number, ack_payload)
        self.sequence_number += 1
        
        self.print_dashboard()
    
    async def handle_traffic_data(self, message: dict, addr: Tuple[str, int]):
        controller_id = message.get("controller_id")
        data = message.get("data", {})
        
        self.traffic_history[controller_id].append({
            **data,
            "received_at": time.time(),
            "addr": addr
        })
        
        if len(self.traffic_history[controller_id]) > 100:
            self.traffic_history[controller_id] = self.traffic_history[controller_id][-100:]
        
        if controller_id in self.controllers:
            self.controllers[controller_id].last_update = time.time()
            self.controllers[controller_id].total_vehicles = data.get("vehicle_count", 0)
            self.controllers[controller_id].average_wait = data.get("average_wait_time", 0)
            self.controllers[controller_id].current_signal = data.get("signal_state", "UNKNOWN")
        
        vehicle_count = data.get("vehicle_count", 0)
        if vehicle_count > self.CONGESTION_THRESHOLD:
            logger.warning(f"CONGESTION ALERT: {controller_id} - {vehicle_count} vehicles!")
            await self.send_alert(controller_id, "congestion", vehicle_count)
        elif vehicle_count > self.HIGH_LOAD_THRESHOLD:
            logger.warning(f"HIGH LOAD: {controller_id} - {vehicle_count} vehicles")
            
        self.print_dashboard()
    
    async def send_alert(self, controller_id: str, alert_type: str, vehicle_count: int):
        alert_payload = json.dumps({
            "alert_type": alert_type,
            "controller_id": controller_id,
            "vehicle_count": vehicle_count,
            "timestamp": time.time()
        }).encode()
        
        for cid, addr in self.client_addresses.items():
            self.send_to_addr(addr, self.MSG_ALERT, self.sequence_number, alert_payload)
            self.sequence_number += 1
    
    def send_to_addr(self, addr: Tuple[str, int], msg_type: int, seq: int, payload: bytes):
        if self.transport:
            packet = Packet.create_packet(msg_type, seq, payload)
            self.transport.sendto(packet, addr)
    
    def send_command(self, controller_id: str, command: ControlCommand):
        if controller_id in self.client_addresses:
            cmd_payload = json.dumps({
                "command": command.command,
                "parameters": command.parameters,
                "target_controller": controller_id
            }).encode()
            self.send_to_addr(
                self.client_addresses[controller_id],
                self.MSG_COMMAND,
                self.sequence_number,
                cmd_payload
            )
            self.sequence_number += 1
            logger.info(f"Command sent to {controller_id}")
    
    def broadcast_command(self, command: ControlCommand):
        cmd_payload = json.dumps({
            "command": command.command,
            "parameters": command.parameters
        }).encode()
        
        for cid, addr in self.client_addresses.items():
            self.send_to_addr(addr, self.MSG_COMMAND, self.sequence_number, cmd_payload)
            self.sequence_number += 1
        logger.info(f"Broadcast command to all controllers")
    
    def print_dashboard(self):
        print("\n" + "="*100)
        print("              VANET TRAFFIC MONITORING - DASHBOARD")
        print("="*100)
        metrics = self.calculate_metrics()
        
        # System Overview
        total_vehicles = sum(c.total_vehicles for c in self.controllers.values())
        avg_wait = sum(c.average_wait for c in self.controllers.values()) / max(1, len(self.controllers))
        
        print(f"\n[ SYSTEM OVERVIEW ]")
        print(f"  Active Controllers:  {metrics['active_controllers']}/{len(self.controllers)}")
        print(f"  Total Vehicles:      {total_vehicles}")
        print(f"  Avg Wait Time:       {avg_wait:.1f} seconds")
        print(f"  Packets/sec:         {metrics['packets_per_second']:.2f}")
        print(f"  Throughput:          {metrics['throughput_kbps']:.2f} Kbps")
        
        # Controller Details
        print(f"\n[ TRAFFIC SIGNAL STATUS ]")
        print("-"*100)
        print(f"{'ID':<12} {'Signal':<8} {'Vehicles':<10} {'Wait(s)':<10} {'Congestion':<15} {'North':<8} {'South':<8} {'East':<8} {'West':<8}")
        print("-"*100)
        
        for ctrl in self.controllers.values():
            status = "ONLINE" if ctrl.connected else "OFFLINE"
            signal = ctrl.current_signal
            
            # Calculate congestion level
            if ctrl.total_vehicles > 80:
                congestion = "CRITICAL 🔴"
            elif ctrl.total_vehicles > 50:
                congestion = "HIGH 🟠"
            elif ctrl.total_vehicles > 30:
                congestion = "MODERATE 🟡"
            elif ctrl.total_vehicles > 10:
                congestion = "LOW 🟢"
            else:
                congestion = "MINIMAL ⚪"
            
            # Get lane queues if available
            history = self.traffic_history.get(ctrl.controller_id, [])
            lane_q = {'north': 0, 'south': 0, 'east': 0, 'west': 0}
            if history:
                last_data = history[-1]
                lane_q = last_data.get('lane_queue', lane_q)
            
            print(f"{ctrl.controller_id:<12} {signal:<8} {ctrl.total_vehicles:<10} {ctrl.average_wait:<10.1f} {congestion:<12} "
                  f"{lane_q.get('north', 0):<8} {lane_q.get('south', 0):<8} {lane_q.get('east', 0):<8} {lane_q.get('west', 0):<8}")
        
        # Alerts Section
        print(f"\n{'[ ALERTS & ANALYSIS ]':<30}")
        alerts = []
        for ctrl in self.controllers.values():
            if ctrl.total_vehicles > self.CONGESTION_THRESHOLD:
                alerts.append(f"⚠️  {ctrl.controller_id}: CONGESTION - {ctrl.total_vehicles} vehicles (threshold: {self.CONGESTION_THRESHOLD})")
            if ctrl.average_wait > 120:
                alerts.append(f"⏰ {ctrl.controller_id}: HIGH WAIT - {ctrl.average_wait:.1f}s avg wait time")
        
        if alerts:
            for alert in alerts[:5]:
                print(f"  {alert}")
        else:
            print("  ✅ No active alerts - Traffic flowing normally")
        
        # Traffic Analysis
        print(f"\n{'[ TRAFFIC ANALYSIS ]':<30}")
        if len(self.controllers) > 0:
            max_ctrl = max(self.controllers.values(), key=lambda c: c.total_vehicles)
            min_ctrl = min(self.controllers.values(), key=lambda c: c.total_vehicles)
            
            print(f"  Most Congested:    {max_ctrl.controller_id} ({max_ctrl.total_vehicles} vehicles)")
            print(f"  Least Congested:   {min_ctrl.controller_id} ({min_ctrl.total_vehicles} vehicles)")
            
            # Signal distribution
            signal_counts = {}
            for ctrl in self.controllers.values():
                sig = ctrl.current_signal
                signal_counts[sig] = signal_counts.get(sig, 0) + 1
            
            print(f"  Signal Distribution:")
            for sig, count in sorted(signal_counts.items()):
                bar = "█" * count
                print(f"    {sig:<8} {bar} ({count})")
        
        print(f"\n{'[ COMMANDS ]':<30}")
        print("  adjust <id> <sec>  - Adjust signal timing")
        print("  broadcast <sec>    - Adjust all signals")
        print("  emergency <id>     - Emergency mode")
        print("  stats              - Show detailed stats")
        print("  quit               - Exit")
        print("="*100)
    
    async def start(self):
        loop = asyncio.get_event_loop()
        self.transport, _ = await loop.create_datagram_endpoint(
            lambda: UDPProtocol(self),
            local_addr=(self.host, self.port)
        )
        logger.info(f"Central Control Unit (UDP) started on {self.host}:{self.port}")
        
        asyncio.create_task(self.periodic_stats())
        asyncio.create_task(self.periodic_dashboard())
        
        while True:
            await asyncio.sleep(1)
    
    async def periodic_stats(self):
        while True:
            await asyncio.sleep(5)
            metrics = self.calculate_metrics()
            logger.info(f"Stats: {metrics['packets_per_second']:.2f} packets/s, "
                       f"{metrics['throughput_kbps']:.2f} Kbps")
            self.print_dashboard()
    
    async def periodic_dashboard(self):
        while True:
            await asyncio.sleep(5)
            if len(self.controllers) > 0:
                self.print_dashboard()
    
    def stop(self):
        if self.transport:
            self.transport.close()


class UDPProtocol(asyncio.DatagramProtocol):
    def __init__(self, handler: CentralControlUnitUDP):
        self.handler = handler
    
    def datagram_received(self, data: bytes, addr: Tuple[str, int]):
        asyncio.create_task(self.handler.handle_datagram(data, addr))
    
    def error_received(self, exc):
        logging.error(f"UDP error: {exc}")


async def main():
    ccu = CentralControlUnitUDP()
    
    server_task = asyncio.create_task(ccu.start())
    await asyncio.sleep(0.5)
    
    print("Central Control Unit started. Type 'quit' to exit.")
    print("Commands: adjust <id> <sec> | broadcast <sec> | emergency <id> | stats | quit")
    
    while True:
        try:
            cmd = input("\n> ").strip().split()
            if not cmd:
                continue
            
            if cmd[0] == "quit":
                break
            elif cmd[0] == "stats":
                print(json.dumps(ccu.calculate_metrics(), indent=2))
            elif cmd[0] == "dashboard":
                ccu.print_dashboard()
            elif cmd[0] == "broadcast" and len(cmd) > 1:
                adjustment = int(cmd[1])
                command = ControlCommand(
                    command="ADJUST_TIMING",
                    parameters={"adjustment": adjustment}
                )
                ccu.broadcast_command(command)
            elif cmd[0] == "adjust" and len(cmd) > 2:
                controller_id = cmd[1]
                adjustment = int(cmd[2])
                command = ControlCommand(
                    command="ADJUST_TIMING",
                    parameters={"adjustment": adjustment}
                )
                ccu.send_command(controller_id, command)
            elif cmd[0] == "emergency" and len(cmd) > 1:
                controller_id = cmd[1]
                command = ControlCommand(command="EMERGENCY", parameters={})
                ccu.send_command(controller_id, command)
                
        except KeyboardInterrupt:
            break
        except Exception as e:
            print(f"Error: {e}")
    
    ccu.stop()
    server_task.cancel()


if __name__ == "__main__":
    asyncio.run(main())
