#!/usr/bin/env python3
"""
VANET Traffic Monitoring System - Auto-Updating Dashboard
"""
import asyncio
import json
import random
import time
import os
import sys
import threading
import select
import msvcrt

# ============================================================
# VANET SIMULATION MODULE
# ============================================================
class Vehicle:
    def __init__(self, vehicle_id, x, y, speed, heading, vehicle_type):
        self.vehicle_id = vehicle_id
        self.x, self.y, self.speed, self.heading = x, y, speed, heading
        self.vehicle_type = vehicle_type
    
    def distance_to(self, other):
        import math
        return math.sqrt((self.x - other.x) ** 2 + (self.y - other.y) ** 2)


class VANETSimulator:
    def __init__(self):
        self.vehicles = {}
        self.transmissions = 0
        self.deliveries = 0
        self.rsu_positions = {"RSU1": (250, 250), "RSU2": (250, 750), "RSU3": (750, 250), "RSU4": (750, 750)}
    
    def add_vehicle(self, vid, x, y, speed, heading, vtype):
        self.vehicles[vid] = Vehicle(vid, x, y, speed, heading, vtype)
    
    def broadcast(self, source_id):
        if source_id not in self.vehicles:
            return
        source = self.vehicles[source_id]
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


# ============================================================
# SUMO SIMULATION MODULE
# ============================================================
class SUMOSimulator:
    def __init__(self):
        self.step = 0
        self.vehicles = []
        self.max_vehicles = 50
        self.vehicle_types = ["car", "truck", "bus"]
    
    def step_simulation(self):
        self.step += 1
        if len(self.vehicles) < self.max_vehicles and random.random() > 0.7:
            self.vehicles.append({
                "id": f"veh_{self.step}", "type": random.choice(self.vehicle_types),
                "x": random.uniform(0, 1000), "y": random.uniform(0, 1000),
                "speed": random.uniform(5, 20)
            })
        for v in self.vehicles:
            v["x"] = max(0, min(1000, v["x"] + random.uniform(-10, 10)))
            v["y"] = max(0, min(1000, v["y"] + random.uniform(-10, 10)))
            v["speed"] = max(0, min(25, v["speed"] + random.uniform(-2, 2)))
        if len(self.vehicles) > 10 and random.random() > 0.9:
            self.vehicles.pop(0)
    
    def get_stats(self):
        speeds = [v["speed"] for v in self.vehicles]
        return {"step": self.step, "vehicles": len(self.vehicles), "avg_speed": sum(speeds) / max(1, len(speeds))}


# ============================================================
# TRAFFIC SIGNAL CONTROLLER
# ============================================================
class TrafficSignalController:
    def __init__(self, controller_id, position):
        self.controller_id = controller_id
        self.position = position
        self.phase = 0  # 0=NS_GREEN, 1=NS_YELLOW, 2=EW_GREEN, 3=EW_YELLOW
        self.phase_timer = 0
        self.phase_duration = {0: 30, 1: 5, 2: 30, 3: 5}
        self.lane_queues = {
            'north': random.randint(5, 20),
            'south': random.randint(5, 20),
            'east': random.randint(5, 20),
            'west': random.randint(5, 20)
        }
        self.packets_sent = 0
    
    def get_signal(self, lane):
        if lane in ['north', 'south']:
            return ["GREEN", "YELLOW", "RED", "RED"][self.phase]
        return ["RED", "RED", "GREEN", "YELLOW"][self.phase]
    
    def update(self, dt=2.0):
        self.phase_timer += dt
        if self.phase_timer >= self.phase_duration[self.phase]:
            self.phase_timer = 0
            self.phase = (self.phase + 1) % 4
        
        for lane in self.lane_queues:
            self.lane_queues[lane] = max(0, self.lane_queues[lane] + random.randint(-2, 8))
            if self.get_signal(lane) == "GREEN":
                self.lane_queues[lane] = max(0, self.lane_queues[lane] - random.randint(3, 10))
        self.packets_sent += 1
    
    def get_total(self):
        return sum(self.lane_queues.values())
    
    def get_data(self):
        return {
            "id": self.controller_id, "pos": self.position,
            "total": self.get_total(),
            "ns_signal": self.get_signal('north'),
            "ew_signal": self.get_signal('east'),
            "queues": dict(self.lane_queues)
        }


# ============================================================
# CENTRAL CONTROL UNIT
# ============================================================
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
    
    def get_metrics(self):
        elapsed = time.time() - self.start_time
        total = sum(c['total'] for c in self.controllers.values())
        return {
            "controllers": len(self.controllers),
            "vehicles": total,
            "packets": self.packets,
            "pps": self.packets / max(1, elapsed)
        }


# ============================================================
# MAIN SYSTEM WITH AUTO-UPDATING DASHBOARD
# ============================================================
class System:
    def __init__(self):
        self.ccu = CentralControlUnit()
        self.vanet = VANETSimulator()
        self.sumo = SUMOSimulator()
        self.controllers = []
        self.running = True
    
    def init_system(self):
        positions = [(0, 0), (500, 0), (500, 500), (0, 500)]
        for i in range(1, 5):
            self.controllers.append(TrafficSignalController(f"TSC-{i:03d}", positions[i-1]))
        for i in range(20):
            self.vanet.add_vehicle(f"VAN_{i:03d}", random.uniform(0, 1000),
                                  random.uniform(0, 1000), random.uniform(5, 20),
                                  random.uniform(0, 360), random.choice(["car", "truck"]))
    
    def print_dashboard(self):
        os.system('cls' if os.name == 'nt' else 'clear')
        m = self.ccu.get_metrics()
        v = self.vanet.get_stats()
        s = self.sumo.get_stats()
        time_str = time.strftime("%H:%M:%S")
        
        print(f"""
╔══════════════════════════════════════════════════════════════════════════════════════════════════════════════════╗
║              VANET-BASED TRAFFIC SIGNAL MONITORING SYSTEM                          Time: {time_str}         ║
╠══════════════════════════════════════════════════════════════════════════════════════════════════════════════════╣

║  [ SYSTEM OVERVIEW ]                              [ VANET MODULE ]                    [ SUMO MODULE ]        ║
║  ├ Active Controllers: {m['controllers']:<3}                        ├ Active Vehicles: {v['vehicles']:<3}                  ├ Simulation Step: {s['step']:<4}         ║
║  ├ Total Vehicles: {m['vehicles']:<5}                        ├ Transmissions: {v['transmissions']:<3}                  ├ SUMO Vehicles: {s['vehicles']:<3}           ║
║  ├ Packets: {m['packets']:<6}                             ├ Delivery Rate: {v['delivery_rate']:>5.1f}%               ├ Avg Speed: {s['avg_speed']:>5.1f} m/s      ║
║  └ Packets/sec: {m['pps']:<5.2f}                           └ Range: 300m                         └ Network: 4 intersections  ║
╠══════════════════════════════════════════════════════════════════════════════════════════════════════════════════╣
║                                          TRAFFIC SIGNAL STATUS                                                    ║
╠══════════════════════════════════════════════════════════════════════════════════════════════════════════════════╣
║  ID         NS Signal   EW Signal   Vehicles   Wait    Congestion      │ North  South  East  West                ║
║  ──────────────────────────────────────────────────────────────────────┼───────────────────────────────────║""")
        
        for ctrl in self.controllers:
            data = self.ccu.controllers.get(ctrl.controller_id, ctrl.get_data())
            level, emoji = self.ccu.get_congestion(data['total'])
            queues = data['queues']
            
            ns = data['ns_signal'][0]
            ew = data['ew_signal'][0]
            wait = data['total'] * 2
            
            print(f"║  {ctrl.controller_id:<10} {ns:<10}  {ew:<10}  {data['total']:<10} {wait:<8.0f}s  {level:<12}{emoji:<3} │ {queues['north']:<7}{queues['south']:<7}{queues['east']:<7}{queues['west']:<7}        ║")
        
        # Traffic Flow Bar
        ns_total = sum(self.ccu.controllers.get(c.controller_id, {}).get('queues', {}).get('north', 0) + 
                      self.ccu.controllers.get(c.controller_id, {}).get('queues', {}).get('south', 0) 
                      for c in self.controllers)
        ew_total = sum(self.ccu.controllers.get(c.controller_id, {}).get('queues', {}).get('east', 0) + 
                      self.ccu.controllers.get(c.controller_id, {}).get('queues', {}).get('west', 0) 
                      for c in self.controllers)
        total = ns_total + ew_total
        ns_pct = (ns_total / max(1, total)) * 100
        ew_pct = (ew_total / max(1, total)) * 100
        
        print(f"""╠══════════════════════════════════════════════════════════════════════════════════════════════════════════════════╣
║  TRAFFIC FLOW:  NS={ns_total} ({ns_pct:.0f}%) | EW={ew_total} ({ew_pct:.0f}%)                                                              ║
║  NS: {'█' * int(ns_pct/3)}{'░' * (33 - int(ns_pct/3))} EW                                                                  ║""")
        
        # Alerts
        active_alerts = [a for a in self.ccu.alerts if time.time() - a['time'] < 30]
        print(f"""╠══════════════════════════════════════════════════════════════════════════════════════════════════════════════════╣
║  ALERTS:""")
        if active_alerts:
            for a in active_alerts[:3]:
                print(f"  ⚠️ {a['id']}: {a['vehicles']} vehicles")
        else:
            print(f"  ✅ No active alerts - Traffic flowing normally")
        
        print(f"""╠══════════════════════════════════════════════════════════════════════════════════════════════════════════════════╣
║  COMMANDS: stats | lanes | analysis | quit                                                                     ║
╚══════════════════════════════════════════════════════════════════════════════════════════════════════════════════╝""")
    
    def show_stats(self):
        m = self.ccu.get_metrics()
        print(f"\n{'='*60}")
        print("  PERFORMANCE STATISTICS")
        print(f"{'='*60}")
        print(f"  Active Controllers:    {m['controllers']}")
        print(f"  Total Vehicles:       {m['vehicles']}")
        print(f"  Packets Received:     {m['packets']}")
        print(f"  Packets/Second:      {m['pps']:.2f}")
        print(f"  Protocol:            UDP")
        print(f"{'='*60}")
    
    def show_lanes(self):
        print(f"\n{'='*80}")
        print("  LANE-LEVEL SIGNAL DETAILS")
        print(f"{'='*80}")
        for ctrl in self.controllers:
            data = self.ccu.controllers.get(ctrl.controller_id, ctrl.get_data())
            print(f"\n  {ctrl.controller_id} (Position: {ctrl.position})")
            print(f"  {'-'*50}")
            print(f"  {'Lane':<10} {'Signal':<12} {'Queue'}")
            print(f"  {'-'*50}")
            for lane in ['north', 'south', 'east', 'west']:
                print(f"  {lane.capitalize():<10} {ctrl.get_signal(lane):<12} {data['queues'][lane]}")
        print(f"{'='*80}")
    
    def show_analysis(self):
        m = self.ccu.get_metrics()
        v = self.vanet.get_stats()
        s = self.sumo.get_stats()
        
        print(f"\n{'='*100}")
        print("                              📊 DATA ANALYSIS & INSIGHTS")
        print(f"{'='*100}")
        
        print(f"\n  1. SYSTEM PERFORMANCE")
        print(f"  ─────────────────────────────────────────────────────")
        print(f"  • Active Controllers:     {m['controllers']}")
        print(f"  • Total Packets:        {m['packets']}")
        print(f"  • Throughput:           {m['pps']:.2f} packets/sec")
        print(f"  • Protocol:             UDP")
        
        print(f"\n  2. TRAFFIC ANALYSIS")
        print(f"  ─────────────────────────────────────────────────────")
        total = m['vehicles']
        for ctrl in self.controllers:
            data = self.ccu.controllers.get(ctrl.controller_id, ctrl.get_data())
            level, emoji = self.ccu.get_congestion(data['total'])
            pct = (data['total'] / max(1, total)) * 100
            print(f"  • {ctrl.controller_id}: {data['total']} vehicles ({pct:.1f}%) - {level} {emoji}")
        
        print(f"\n  3. SIGNAL TIMING")
        print(f"  ─────────────────────────────────────────────────────")
        ns_green = sum(1 for c in self.controllers if c.get_signal('north') == 'GREEN')
        ew_green = sum(1 for c in self.controllers if c.get_signal('east') == 'GREEN')
        print(f"  • Cycle: GREEN(30s) → YELLOW(5s) → RED(30s) → YELLOW(5s)")
        print(f"  • NS GREEN: {ns_green}/4 intersections")
        print(f"  • EW GREEN: {ew_green}/4 intersections")
        
        print(f"\n  4. VANET COMMUNICATION")
        print(f"  ─────────────────────────────────────────────────────")
        print(f"  • V2V Vehicles:         {v['vehicles']}")
        print(f"  • Transmissions:       {v['transmissions']}")
        print(f"  • Delivery Rate:       {v['delivery_rate']:.1f}%")
        print(f"  • RSU Deployed:       4")
        
        print(f"\n  5. SUMO SIMULATION")
        print(f"  ─────────────────────────────────────────────────────")
        print(f"  • Simulation Step:     {s['step']}")
        print(f"  • Active Vehicles:     {s['vehicles']}")
        print(f"  • Avg Speed:          {s['avg_speed']:.1f} m/s")
        
        # Recommendations
        print(f"\n  6. RECOMMENDATIONS")
        print(f"  ─────────────────────────────────────────────────────")
        congested = [(c.controller_id, self.ccu.controllers.get(c.controller_id, {}).get('total', 0)) 
                    for c in self.controllers]
        congested.sort(key=lambda x: x[1], reverse=True)
        if congested and congested[0][1] > 50:
            print(f"  ⚠️  High congestion at {congested[0][0]} ({congested[0][1]} vehicles)")
            print(f"      → Consider increasing GREEN signal duration")
        else:
            print(f"  ✅ Traffic flow is normal")
        
        print(f"\n{'='*100}")
    
    def run(self):
        self.init_system()
        
        # Simulation thread
        def sim_loop():
            while self.running:
                for ctrl in self.controllers:
                    ctrl.update(2.0)
                    self.ccu.update(ctrl.controller_id, ctrl.get_data())
                
                self.sumo.step_simulation()
                for veh in self.sumo.vehicles:
                    if veh["id"] not in self.vanet.vehicles:
                        self.vanet.add_vehicle(veh["id"], veh["x"], veh["y"], veh["speed"], 0, veh["type"])
                
                if self.vanet.vehicles:
                    self.vanet.broadcast(random.choice(list(self.vanet.vehicles.keys())))
                
                time.sleep(2)
        
        sim_thread = threading.Thread(target=sim_loop, daemon=True)
        sim_thread.start()
        
        # Auto-update dashboard every 5 seconds
        print("\n" + "="*80)
        print("  VANET TRAFFIC MONITORING SYSTEM")
        print("="*80)
        print("  Type 'stats', 'lanes', 'analysis', or 'quit'")
        print("="*80)
        
        last_update = 0
        
        while self.running:
            current_time = time.time()
            
            # Auto-update dashboard every 5 seconds
            if current_time - last_update >= 5:
                self.print_dashboard()
                print("\nCommand (or wait 5s): ", end="", flush=True)
                last_update = current_time
            
            # Check for keyboard input (non-blocking on Windows)
            if msvcrt.kbhit():
                cmd = input().strip().lower()
                if cmd:
                    if cmd == 'quit':
                        self.running = False
                        break
                    elif cmd == 'stats':
                        self.show_stats()
                        input("\nPress Enter to continue...")
                    elif cmd == 'lanes':
                        self.show_lanes()
                        input("\nPress Enter to continue...")
                    elif cmd == 'analysis':
                        self.show_analysis()
                        input("\nPress Enter to continue...")
            
            time.sleep(0.1)


if __name__ == "__main__":
    try:
        System().run()
    except KeyboardInterrupt:
        print("\n\nShutting down...")
