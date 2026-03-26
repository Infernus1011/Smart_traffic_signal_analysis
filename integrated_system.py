#!/usr/bin/env python3
import asyncio
import argparse
import json
import logging
import os
import signal
import sys
import time

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger('IntegratedSystem')

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from central_control_udp import CentralControlUnitUDP
from traffic_controller_udp import TrafficSignalControllerUDP, run_multiple_controllers
from vanet_module import VANETSimulator, VANETMessage, MessageType
from performance_eval import PerformanceEvaluator, run_performance_tests, RealTimeMonitor
from models import ControlCommand


class IntegratedTrafficSystem:
    def __init__(self):
        self.ccu: CentralControlUnitUDP = None
        self.vanet: VANETSimulator = None
        self.evaluator: PerformanceEvaluator = None
        self.monitor: RealTimeMonitor = None
        self.running = False
        self.mode = "demo"
        
    async def start_central(self, host: str, port: int):
        self.ccu = CentralControlUnitUDP(host, port)
        await self.ccu.start()
    
    async def start_controllers(self, count: int, host: str, port: int):
        await run_multiple_controllers(count, host, port)
    
    async def start_vanet(self):
        self.vanet = VANETSimulator(num_intersections=4)
        logger.info("VANET simulator initialized")
    
    async def start_performance_monitoring(self):
        self.evaluator = PerformanceEvaluator("Integrated_System")
        self.monitor = RealTimeMonitor()
        asyncio.create_task(self.monitor.monitor_loop(self.evaluator, interval=5.0))
    
    async def run_demo(self, args):
        self.running = True
        host = args.host
        port = args.port
        
        logger.info("Starting Integrated Traffic Monitoring System (VANET + UDP + SUMO)")
        
        self.ccu = CentralControlUnitUDP(host, port)
        ccu_task = asyncio.create_task(self.ccu.start())
        
        await asyncio.sleep(0.5)
        
        if args.vanet:
            await self.start_vanet()
        
        if args.performance:
            await self.start_performance_monitoring()
        
        if args.num_controllers > 0:
            controllers = []
            for i in range(1, args.num_controllers + 1):
                ctrl = TrafficSignalControllerUDP(f"TSC-{i:03d}", host, port)
                task = asyncio.create_task(ctrl.run())
                controllers.append(task)
                await asyncio.sleep(0.3)
            
            logger.info(f"Started {args.num_controllers} traffic controllers")
            
            try:
                while self.running:
                    await asyncio.sleep(1)
                    
                    if self.vanet and args.vanet:
                        self.vanet.step(1.0)
                        
                        if args.performance and self.evaluator:
                            report = self.vanet.get_congestion_report()
                            if report['total_vehicles'] > 0:
                                self.evaluator.record_packet_sent(
                                    "VANET", 
                                    int(time.time() * 1000),
                                    len(json.dumps(report))
                                )
                    
            except KeyboardInterrupt:
                logger.info("Shutting down...")
                for ctrl in controllers:
                    ctrl.cancel()
        
        ccu_task.cancel()
    
    async def run_performance_test(self, args):
        logger.info("Running performance evaluation tests...")
        results = await run_performance_tests()
        
        if args.output:
            with open(args.output, 'w') as f:
                json.dump(results, f, indent=2)
            logger.info(f"Results saved to {args.output}")
        
        return results
    
    def run_sync(self, args):
        try:
            if args.mode == "performance":
                asyncio.run(self.run_performance_test(args))
            else:
                asyncio.run(self.run_demo(args))
        except KeyboardInterrupt:
            logger.info("\nShutting down...")
            if self.ccu:
                self.ccu.stop()


def setup_logging(verbose: bool = False):
    import logging
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        stream=sys.stdout
    )


def main():
    parser = argparse.ArgumentParser(
        description="Integrated VANET-Based Traffic Monitoring System",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Run full demo with VANET and performance monitoring
  python integrated_system.py demo --vanet --performance -n 4
  
  # Run with SUMO integration (requires SUMO installed)
  python integrated_system.py sumo --headless
  
  # Run performance tests only
  python integrated_system.py performance --output results.json
  
  # Run as standalone central server
  python integrated_system.py central
  
  # Run as standalone controller
  python integrated_system.py controller TSC-001
        """
    )
    
    parser.add_argument("mode", 
                       choices=["demo", "central", "controller", "sumo", "performance"],
                       help="Operation mode")
    
    parser.add_argument("controller_id", nargs="?", default="TSC-001",
                       help="Controller ID (for controller mode)")
    
    parser.add_argument("--host", default="localhost",
                       help="Server host (default: localhost)")
    parser.add_argument("--port", type=int, default=8765,
                       help="Server port (default: 8765)")
    parser.add_argument("-n", "--num-controllers", type=int, default=3,
                       help="Number of controllers in demo mode (default: 3)")
    parser.add_argument("--vanet", action="store_true",
                       help="Enable VANET simulation")
    parser.add_argument("--performance", action="store_true",
                       help="Enable performance monitoring")
    parser.add_argument("--sumo-config", default="sumo_simulation/cross.sumocfg",
                       help="SUMO configuration file path")
    parser.add_argument("--headless", action="store_true",
                       help="Run SUMO in headless mode")
    parser.add_argument("-o", "--output",
                       help="Output file for performance results")
    parser.add_argument("-v", "--verbose", action="store_true",
                       help="Verbose logging")
    
    args = parser.parse_args()
    setup_logging(args.verbose)
    
    system = IntegratedTrafficSystem()
    system.run_sync(args)


if __name__ == "__main__":
    main()
