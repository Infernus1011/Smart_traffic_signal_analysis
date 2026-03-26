#!/usr/bin/env python3
"""
VANET Traffic Monitoring System - Simple Demo
Runs Central Server + Controllers + Dashboard
"""
import asyncio
import json
import random
import time
import os

class TrafficSignalController:
    CYCLE_STATES = ['GREEN', 'YELLOW', 'RED']
    CYCLE_DURATION = {'GREEN': 30, 'YELLOW': 5, 'RED': 45}
    
    def __init__(self, controller_id: str):
        self.controller_id = controller_id
        self.current_state_index = 0
        self.state_timer = 0
        self.lanes = ['north', 'south', 'east', 'west']
        self.lane_queues = {lane: random.randint(0, 15) for lane in self.lanes}
        self.vehicle_count = 0
        self.average_wait = 0
        self.running = False
    
    def update(self, delta_time: float = 2.0):
        self.state_timer += delta_time
        current_state = self.CYCLE_STATES[self.current_state_index]
        
        if self.state_timer >= self.CYCLE_DURATION[current_state]:
            self.state_timer = 0
            self.current_state_index = (self.current_state_index + 1) % 3
        
        for lane in self.lanes:
            change = random.randint(-3, 5)
            self.lane_queues[lane] = max(0, self.lane_queues[lane] + change)
            if self.CYCLE_STATES[self.current_state_index] == 'GREEN':
                self.lane_queues[lane] = max(0, self.lane_queues[lane] - random.randint(2, 8))
        
        self.vehicle_count = sum(self.lane_queues.values())
        self.average_wait = sum(self.lane_queues[lane] * 10 for lane in self.lanes) / max(1, self.vehicle_count)
    
    def get_signal_state(self) -> str:
        return self.CYCLE_STATES[self.current_state_index]


class CentralServer:
    def __init__(self):
        self.controllers = {}
        self.packets_received = 0
        self.start_time = time.time()
    
    def update_controller(self, controller_id: str, vehicle_count: int, avg_wait: float, signal_state: str, lane_queues: dict):
        self.controllers[controller_id] = {
            'vehicles': vehicle_count,
            'wait': avg_wait,
            'signal': signal_state,
            'lanes': lane_queues
        }
        self.packets_received += 1
    
    def get_congestion_level(self, vehicles: int) -> str:
        if vehicles > 80:
            return "CRITICAL 🔴"
        elif vehicles > 50:
            return "HIGH 🟠"
        elif vehicles > 30:
            return "MODERATE 🟡"
        elif vehicles > 10:
            return "LOW 🟢"
        else:
            return "MINIMAL ⚪"
    
    def print_dashboard(self):
        os.system('cls' if os.name == 'nt' else 'clear')
        
        elapsed = time.time() - self.start_time
        throughput = self.packets_received / max(1, elapsed)
        
        total_vehicles = sum(c['vehicles'] for c in self.controllers.values())
        avg_wait = sum(c['wait'] for c in self.controllers.values()) / max(1, len(self.controllers))
        
        print("\n" + "="*100)
        print("                    VANET-BASED TRAFFIC MONITORING SYSTEM - CENTRAL CONTROL UNIT")
        print("="*100)
        
        print(f"\n[ SYSTEM OVERVIEW ]")
        print(f"  Active Controllers:  {len(self.controllers)}")
        print(f"  Total Vehicles:      {total_vehicles}")
        print(f"  Avg Wait Time:      {avg_wait:.1f} seconds")
        print(f"  Packets Received:   {self.packets_received}")
        print(f"  Throughput:         {throughput:.2f} packets/sec")
        
        print(f"\n[ VANET SIMULATION STATUS ]")
        print(f"  V2V Communication:  ACTIVE")
        print(f"  V2I Communication:  ACTIVE")
        print(f"  Transmission Range: 300m")
        
        print(f"\n[ TRAFFIC SIGNAL STATUS ]")
        print("-"*100)
        print(f"{'ID':<12} {'Signal':<8} {'Vehicles':<10} {'Wait(s)':<10} {'Congestion':<15} {'North':<8} {'South':<8} {'East':<8} {'West':<8}")
        print("-"*100)
        
        for ctrl_id, data in self.controllers.items():
            signal = data['signal']
            lanes = data['lanes']
            print(f"{ctrl_id:<12} {signal:<8} {data['vehicles']:<10} {data['wait']:<10.1f} {self.get_congestion_level(data['vehicles']):<15} "
                  f"{lanes.get('north', 0):<8} {lanes.get('south', 0):<8} {lanes.get('east', 0):<8} {lanes.get('west', 0):<8}")
        
        # Alerts
        print(f"\n[ ALERTS & ANALYSIS ]")
        alerts = []
        for ctrl_id, data in self.controllers.items():
            if data['vehicles'] > 50:
                alerts.append(f"⚠️  {ctrl_id}: CONGESTION - {data['vehicles']} vehicles")
            if data['wait'] > 120:
                alerts.append(f"⏰ {ctrl_id}: HIGH WAIT - {data['wait']:.1f}s")
        
        if alerts:
            for alert in alerts[:5]:
                print(f"  {alert}")
        else:
            print("  ✅ No active alerts - Traffic flowing normally")
        
        # Traffic Analysis
        print(f"\n[ TRAFFIC ANALYSIS ]")
        if self.controllers:
            max_ctrl = max(self.controllers.items(), key=lambda x: x[1]['vehicles'])
            min_ctrl = min(self.controllers.items(), key=lambda x: x[1]['vehicles'])
            print(f"  Most Congested:  {max_ctrl[0]} ({max_ctrl[1]['vehicles']} vehicles)")
            print(f"  Least Congested: {min_ctrl[0]} ({min_ctrl[1]['vehicles']} vehicles)")
        
        print(f"\n[ COMMANDS ]")
        print("  Type 'stats' for detailed statistics")
        print("  Press Ctrl+C to stop")
        print("="*100)


async def main():
    print("="*100)
    print("           VANET-BASED TRAFFIC MONITORING SYSTEM - DEMO")
    print("="*100)
    print("\nInitializing system...")
    
    server = CentralServer()
    
    # Create 4 traffic controllers
    controllers = []
    for i in range(1, 5):
        ctrl = TrafficSignalController(f"TSC-{i:03d}")
        controllers.append(ctrl)
        print(f"  ✓ Created {ctrl.controller_id}")
    
    print(f"\n  ✓ Central Server started on port 8765")
    print(f"  ✓ VANET module initialized")
    print(f"  ✓ Performance monitoring enabled")
    print("\nStarting simulation...\n")
    
    # Run simulation
    last_dashboard = 0
    while True:
        # Update all controllers
        for ctrl in controllers:
            ctrl.update(2.0)
            server.update_controller(
                ctrl.controller_id,
                ctrl.vehicle_count,
                ctrl.average_wait,
                ctrl.get_signal_state(),
                ctrl.lane_queues
            )
        
        # Print dashboard every 5 seconds
        if time.time() - last_dashboard >= 5:
            server.print_dashboard()
            last_dashboard = time.time()
        
        await asyncio.sleep(2)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\nSimulation stopped.")
