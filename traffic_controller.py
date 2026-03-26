import asyncio
import json
import random
import logging
from datetime import datetime
from typing import Optional
from enum import Enum
from dataclasses import asdict
from models import TrafficData, ControlCommand, SignalState

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger('TrafficController')


class TrafficSignalController:
    CYCLE_STATES = [SignalState.GREEN, SignalState.YELLOW, SignalState.RED]
    CYCLE_DURATION = {SignalState.GREEN: 30, SignalState.YELLOW: 5, SignalState.RED: 45}

    def __init__(self, controller_id: str, server_host: str = "localhost", server_port: int = 8765):
        self.controller_id = controller_id
        self.server_host = server_host
        self.server_port = server_port
        self.reader: Optional[asyncio.StreamReader] = None
        self.writer: Optional[asyncio.StreamWriter] = None
        self.running = False
        self.current_state_index = 0
        self.state_timer = 0
        self.lanes = ['north', 'south', 'east', 'west']
        self.lane_queues = {lane: random.randint(0, 15) for lane in self.lanes}

    async def connect(self):
        try:
            self.reader, self.writer = await asyncio.wait_for(
                asyncio.open_connection(self.server_host, self.server_port),
                timeout=5.0
            )
            logger.info(f"{self.controller_id}: Connected to central control")
            
            connect_msg = json.dumps({
                "type": "REGISTER",
                "controller_id": self.controller_id
            }) + "\n"
            self.writer.write(connect_msg.encode())
            await self.writer.drain()
            return True
        except Exception as e:
            logger.error(f"{self.controller_id}: Connection failed - {e}")
            return False

    async def send_traffic_data(self):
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

        traffic_data = TrafficData(
            controller_id=self.controller_id,
            timestamp=datetime.now().timestamp(),
            vehicle_count=vehicle_count,
            average_wait_time=round(avg_wait, 2),
            signal_state=state.value,
            lane_queue=dict(self.lane_queues)
        )

        try:
            message = json.dumps({
                "type": "TRAFFIC_DATA",
                "data": asdict(traffic_data)
            }) + "\n"
            self.writer.write(message.encode())
            await self.writer.drain()
            logger.info(f"{self.controller_id}: Sent data - {vehicle_count} vehicles, {state.value} signal")
        except Exception as e:
            logger.error(f"{self.controller_id}: Send failed - {e}")

    def update_signal_state(self):
        self.state_timer += 2
        current_state = self.CYCLE_STATES[self.current_state_index]
        
        if self.state_timer >= self.CYCLE_DURATION[current_state]:
            self.state_timer = 0
            self.current_state_index = (self.current_state_index + 1) % len(self.CYCLE_STATES)
            logger.info(f"{self.controller_id}: Signal changed to {self.CYCLE_STATES[self.current_state_index].value}")

    async def handle_incoming(self):
        try:
            while self.running:
                if self.reader:
                    data = await self.reader.readline()
                    if not data:
                        break
                    try:
                        message = json.loads(data.decode())
                        if message.get("type") == "COMMAND":
                            cmd_data = message.get("data", {})
                            command = ControlCommand(
                                command=cmd_data.get("command", ""),
                                parameters=cmd_data.get("parameters", {}),
                                target_controller=cmd_data.get("target_controller")
                            )
                            await self.handle_command(command)
                    except json.JSONDecodeError:
                        pass
        except Exception as e:
            logger.error(f"{self.controller_id}: Read error - {e}")

    async def handle_command(self, command: ControlCommand):
        if command.target_controller and command.target_controller != self.controller_id:
            return
            
        logger.info(f"{self.controller_id}: Received command - {command.command}")
        
        if command.command == "ADJUST_TIMING":
            adjustment = command.parameters.get("adjustment", 0)
            for state in self.CYCLE_DURATION:
                self.CYCLE_DURATION[state] += adjustment
            logger.info(f"{self.controller_id}: Timing adjusted by {adjustment}s")
            
        elif command.command == "EMERGENCY":
            self.current_state_index = 0
            self.state_timer = 0
            logger.warning(f"{self.controller_id}: EMERGENCY mode activated!")
        
        ack = ControlCommand(
            command="ACKNOWLEDGE",
            parameters={"original_command": command.command, "status": "executed"},
            target_controller=self.controller_id
        )
        
        try:
            message = json.dumps({
                "type": "COMMAND_ACK",
                "data": asdict(ack)
            }) + "\n"
            self.writer.write(message.encode())
            await self.writer.drain()
        except Exception as e:
            logger.error(f"{self.controller_id}: Ack send failed - {e}")

    async def run(self):
        self.running = True
        
        if not await self.connect():
            logger.error(f"{self.controller_id}: Failed to connect, exiting")
            return

        logger.info(f"{self.controller_id}: Starting traffic monitoring")
        
        reader_task = asyncio.create_task(self.handle_incoming())
        
        while self.running:
            try:
                self.update_signal_state()
                await self.send_traffic_data()
                await asyncio.sleep(2)
            except Exception as e:
                logger.error(f"{self.controller_id}: Error - {e}")
                break
        
        reader_task.cancel()
        self.writer.close()
        await self.writer.wait_closed()
        logger.info(f"{self.controller_id}: Stopped")

    def stop(self):
        self.running = False


async def start_controller(controller_id: str, server_host: str = "localhost", server_port: int = 8765):
    controller = TrafficSignalController(controller_id, server_host, server_port)
    await controller.run()


if __name__ == "__main__":
    import sys
    controller_id = sys.argv[1] if len(sys.argv) > 1 else "TSC-001"
    server_host = sys.argv[2] if len(sys.argv) > 2 else "localhost"
    server_port = int(sys.argv[3]) if len(sys.argv) > 3 else 8765
    asyncio.run(start_controller(controller_id, server_host, server_port))
