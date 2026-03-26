#!/usr/bin/env python3
import asyncio
import argparse
import sys
import os
import signal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from central_control import CentralControlUnit
from traffic_controller import TrafficSignalController


class TrafficMonitoringSystem:
    def __init__(self):
        self.ccu = None
        self.controllers = []
        self.processes = []

    async def start_central(self, host: str, port: int):
        self.ccu = CentralControlUnit(host, port)
        await self.ccu.start()

    async def start_controllers(self, count: int, host: str, port: int):
        controllers = []
        for i in range(1, count + 1):
            ctrl = TrafficSignalController(f"TSC-{i:03d}", host, port)
            controllers.append(asyncio.create_task(ctrl.run()))
        return controllers

    async def run(self, args):
        host = args.host
        port = args.port
        controller_id = args.controller_id
        
        if args.mode == "central":
            await self.start_central(host, port)
        elif args.mode == "controller":
            controller = TrafficSignalController(controller_id, host, port)
            await controller.run()
        elif args.mode == "demo":
            self.ccu = CentralControlUnit(host, port)
            ccu_task = asyncio.create_task(self.ccu.start())
            
            await asyncio.sleep(1)
            
            controllers = []
            for i in range(1, args.num_controllers + 1):
                ctrl = TrafficSignalController(f"TSC-{i:03d}", host, port)
                controllers.append(asyncio.create_task(ctrl.run()))
            
            print(f"Started {args.num_controllers} controllers. Press Ctrl+C to stop.")
            
            try:
                await asyncio.gather(ccu_task, *controllers, return_exceptions=True)
            except KeyboardInterrupt:
                print("\nShutting down...")
            except KeyboardInterrupt:
                print("\nShutting down...")
                for ctrl in controllers:
                    ctrl.cancel()

    def run_sync(self, args):
        try:
            asyncio.run(self.run(args))
        except KeyboardInterrupt:
            print("\nShutting down...")
            if self.ccu:
                self.ccu.stop()


def main():
    parser = argparse.ArgumentParser(description="TrafficWatch - Distributed Traffic Monitoring System")
    parser.add_argument("mode", choices=["central", "controller", "demo"], 
                        help="Mode to run: central (server), controller (client), or demo (both)")
    parser.add_argument("controller_id", nargs="?", default="TSC-001", help="Controller ID (for controller mode)")
    parser.add_argument("host", nargs="?", default="localhost", help="Server host (for controller mode)")
    parser.add_argument("port", nargs="?", type=int, default=8765, help="Server port (for controller mode)")
    parser.add_argument("--num-controllers", type=int, default=3, 
                        help="Number of controllers to start in demo mode (default: 3)")
    
    args = parser.parse_args()
    
    if args.mode == "controller" and not args.controller_id:
        parser.error("controller_id is required in controller mode")
    
    system = TrafficMonitoringSystem()
    system.run_sync(args)


if __name__ == "__main__":
    main()
