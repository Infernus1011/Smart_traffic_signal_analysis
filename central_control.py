import asyncio
import json
import logging
import os
import sys
from datetime import datetime
from typing import Dict, Optional
from collections import defaultdict
from models import ControlCommand, CommandType, ControllerStatus, TrafficData

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    stream=sys.stdout
)
logger = logging.getLogger('CentralControl')


class CentralControlUnit:
    def __init__(self, host: str = "0.0.0.0", port: int = 8765):
        self.host = host
        self.port = port
        self.controllers: Dict[str, ControllerStatus] = {}
        self.traffic_history: Dict[str, list] = defaultdict(list)
        self.connected_clients: Dict[str, asyncio.StreamWriter] = {}
        self.server: Optional[asyncio.Server] = None

    async def handle_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        client_addr = writer.get_extra_info('peername')
        client_id = None
        logger.info(f"New connection from {client_addr}")

        try:
            while True:
                data = await reader.read(4096)
                if not data:
                    break
                
                try:
                    message = json.loads(data.decode())
                    msg_type = message.get("type")
                    
                    if msg_type == "REGISTER":
                        client_id = message.get("controller_id")
                        self.controllers[client_id] = ControllerStatus(
                            controller_id=client_id,
                            connected=True,
                            last_update=datetime.now().timestamp()
                        )
                        self.connected_clients[client_id] = writer
                        logger.info(f"Registered controller: {client_id}")
                        self.print_dashboard()
                        
                    elif msg_type == "TRAFFIC_DATA":
                        if client_id:
                            traffic_data = message.get("data", {})
                            await self.process_traffic_data(client_id, traffic_data)
                            
                    elif msg_type == "COMMAND_ACK":
                        logger.info(f"Command acknowledged by {client_id}")
                        
                except json.JSONDecodeError:
                    logger.error(f"Invalid JSON from {client_addr}")

        except Exception as e:
            logger.error(f"Client error: {e}")
        finally:
            if client_id and client_id in self.controllers:
                self.controllers[client_id].connected = False
                logger.info(f"Controller disconnected: {client_id}")
            if client_id in self.connected_clients:
                del self.connected_clients[client_id]
            writer.close()
            await writer.wait_closed()
            self.print_dashboard()

    async def process_traffic_data(self, controller_id: str, data: dict):
        self.traffic_history[controller_id].append({
            **data,
            "received_at": datetime.now().timestamp()
        })
        
        if len(self.traffic_history[controller_id]) > 100:
            self.traffic_history[controller_id] = self.traffic_history[controller_id][-100:]
        
        if controller_id in self.controllers:
            self.controllers[controller_id].last_update = datetime.now().timestamp()
            self.controllers[controller_id].total_vehicles = data.get("vehicle_count", 0)
            self.controllers[controller_id].average_wait = data.get("average_wait_time", 0)
            self.controllers[controller_id].current_signal = data.get("signal_state", "UNKNOWN")
        
        if data.get("vehicle_count", 0) > 50:
            logger.warning(f"HIGH TRAFFIC ALERT: {controller_id} - {data.get('vehicle_count')} vehicles!")
        
        self.print_dashboard()

    def print_dashboard(self):
        try:
            os.system('clear' if os.name == 'posix' else 'cls')
        except:
            print("\n" + "="*70)
        print("\n" + "="*70)
        print("       TRAFFICWATCH - CENTRAL CONTROL UNIT")
        print("="*70)
        print(f"Connected Controllers: {len([c for c in self.controllers.values() if c.connected])}/{len(self.controllers)}")
        print("-"*70)
        print(f"{'Controller ID':<20} {'Status':<10} {'Vehicles':<10} {'Wait(s)':<10} {'Signal':<10}")
        print("-"*70)
        
        for ctrl in self.controllers.values():
            status = "ONLINE" if ctrl.connected else "OFFLINE"
            print(f"{ctrl.controller_id:<20} {status:<10} {ctrl.total_vehicles:<10} {ctrl.average_wait:<10.1f} {ctrl.current_signal:<10}")
        
        print("-"*70)
        print(f"Commands: broadcast <timing_adjustment> | send <controller_id> <timing_adjustment>")
        print("          emergency <controller_id> | list | quit")
        print("="*70)

    async def broadcast_command(self, command: ControlCommand):
        for controller_id, writer in self.connected_clients.items():
            if self.controllers.get(controller_id, ControllerStatus("", False, 0)).connected:
                try:
                    message = json.dumps({
                        "type": "COMMAND",
                        "data": {
                            "command": command.command,
                            "parameters": command.parameters,
                            "target_controller": controller_id
                        }
                    })
                    writer.write(message.encode())
                    await writer.drain()
                except Exception as e:
                    logger.error(f"Failed to send to {controller_id}: {e}")

    async def send_to_controller(self, controller_id: str, command: ControlCommand):
        if controller_id in self.connected_clients:
            try:
                writer = self.connected_clients[controller_id]
                message = json.dumps({
                    "type": "COMMAND",
                    "data": {
                        "command": command.command,
                        "parameters": command.parameters,
                        "target_controller": controller_id
                    }
                })
                writer.write(message.encode())
                await writer.drain()
                logger.info(f"Command sent to {controller_id}")
            except Exception as e:
                logger.error(f"Failed to send to {controller_id}: {e}")
        else:
            logger.warning(f"Controller {controller_id} not connected")

    async def start(self):
        self.server = await asyncio.start_server(
            self.handle_client, self.host, self.port
        )
        
        addr = self.server.sockets[0].getsockname()
        logger.info(f"Central Control Unit started on {addr[0]}:{addr[1]}")
        
        async with self.server:
            await self.server.serve_forever()

    def stop(self):
        if self.server is not None:
            self.server.close()


async def main():
    ccu = CentralControlUnit()
    
    command_task = asyncio.create_task(ccu.start())
    
    await asyncio.sleep(1)
    
    while True:
        try:
            cmd = input("\n> ").strip().split()
            if not cmd:
                continue
            
            if cmd[0] == "quit":
                break
            elif cmd[0] == "list":
                print("Connected controllers:", list(ccu.controllers.keys()))
            elif cmd[0] == "broadcast" and len(cmd) > 1:
                adjustment = int(cmd[1])
                command = ControlCommand(
                    command="ADJUST_TIMING",
                    parameters={"adjustment": adjustment}
                )
                await ccu.broadcast_command(command)
                print(f"Broadcasted timing adjustment: {adjustment}s")
            elif cmd[0] == "send" and len(cmd) > 2:
                controller_id = cmd[1]
                adjustment = int(cmd[2])
                command = ControlCommand(
                    command="ADJUST_TIMING",
                    parameters={"adjustment": adjustment}
                )
                await ccu.send_to_controller(controller_id, command)
                print(f"Sent to {controller_id}: {adjustment}s adjustment")
            elif cmd[0] == "emergency" and len(cmd) > 1:
                controller_id = cmd[1]
                command = ControlCommand(
                    command="EMERGENCY",
                    parameters={}
                )
                await ccu.send_to_controller(controller_id, command)
                print(f"Emergency sent to {controller_id}")
                
        except KeyboardInterrupt:
            break
        except Exception as e:
            print(f"Error: {e}")
    
    ccu.server.close()
    await command_task


if __name__ == "__main__":
    asyncio.run(main())
