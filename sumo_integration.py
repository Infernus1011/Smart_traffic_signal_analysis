import asyncio
import json
import logging
import os
import sys
import time
from typing import Dict, List, Optional, Tuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger('SUMOIntegration')


class SUMOConnection:
    TRACI_PORT = 8813
    
    def __init__(self, sumo_home: Optional[str] = None):
        self.sumo_home = sumo_home or os.environ.get('SUMO_HOME', '/usr/share/sumo')
        self.sumo_binary = os.path.join(self.sumo_home, 'bin', 'sumo-gui')
        self.traci = None
        self.connected = False
        self.step_count = 0
        
    def connect(self, config_file: str = "sumo_simulation/cross.sumocfg", headless: bool = True) -> bool:
        try:
            import traci
            
            if headless:
                sumo_binary = os.path.join(self.sumo_home, 'bin', 'sumo')
            else:
                sumo_binary = os.path.join(self.sumo_home, 'bin', 'sumo-gui')
            
            if not os.path.exists(sumo_binary):
                logger.warning(f"SUMO binary not found at {sumo_binary}, using traci defaults")
                sumo_binary = "sumo"
            
            traci.start(["sumo", "-c", config_file, "--no-step-log", "true"])
            self.traci = traci
            self.connected = True
            logger.info(f"Connected to SUMO simulation")
            return True
            
        except ImportError:
            logger.warning("TraCI not available. Install with: pip install sumolib traci")
            return False
        except Exception as e:
            logger.error(f"Failed to connect to SUMO: {e}")
            return False
    
    def simulate_step(self) -> bool:
        if not self.connected or not self.traci:
            return False
        try:
            self.traci.simulationStep()
            self.step_count += 1
            return True
        except Exception as e:
            logger.error(f"Simulation step error: {e}")
            return False
    
    def get_vehicle_data(self) -> List[Dict]:
        if not self.connected or not self.traci:
            return []
        
        vehicles = []
        try:
            for veh_id in self.traci.vehicle.getIDList():
                vehicles.append({
                    "id": veh_id,
                    "x": self.traci.vehicle.getPosition(veh_id)[0],
                    "y": self.traci.vehicle.getPosition(veh_id)[1],
                    "speed": self.traci.vehicle.getSpeed(veh_id),
                    "heading": self.traci.vehicle.getAngle(veh_id),
                    "lane": self.traci.vehicle.getLaneID(veh_id),
                    "type": self.traci.vehicle.getTypeID(veh_id),
                    "co2": self.traci.vehicle.getCO2Emission(veh_id),
                    "fuel": self.traci.vehicle.getFuelConsumption(veh_id)
                })
        except Exception as e:
            logger.debug(f"Vehicle data error: {e}")
        
        return vehicles
    
    def get_traffic_light_data(self) -> Dict[str, Dict]:
        if not self.connected or not self.traci:
            return {}
        
        tls_data = {}
        try:
            for tl_id in self.traci.trafficlight.getIDList():
                current_phase = self.traci.trafficlight.getPhase(tl_id)
                program = self.traci.trafficlight.getProgram(tl_id)
                phase_name = self.traci.trafficlight.getPhaseName(tl_id)
                
                state = self.traci.trafficlight.getRedYellowGreenState(tl_id)
                lanes = self.traci.trafficlight.getControlledLanes(tl_id)
                
                tls_data[tl_id] = {
                    "phase": current_phase,
                    "state": state,
                    "program": program,
                    "phase_name": phase_name,
                    "controlled_lanes": lanes,
                    "next_switch": self.traci.trafficlight.getNextSwitch(tl_id)
                }
        except Exception as e:
            logger.debug(f"Traffic light data error: {e}")
        
        return tls_data
    
    def get_lane_data(self) -> Dict[str, Dict]:
        if not self.connected or not self.traci:
            return {}
        
        lanes_data = {}
        try:
            for lane_id in self.traci.lane.getIDList():
                lanes_data[lane_id] = {
                    "vehicle_count": self.traci.lane.getVehicleNumber(lane_id),
                    "mean_speed": self.traci.lane.getMeanSpeed(lane_id),
                    "occupancy": self.traci.lane.getLastStepOccupancy(lane_id),
                    "waiting_time": self.traci.lane.getWaitingTime(lane_id)
                }
        except Exception as e:
            logger.debug(f"Lane data error: {e}")
        
        return lanes_data
    
    def get_induction_loop_data(self) -> Dict[str, Dict]:
        if not self.connected or not self.traci:
            return {}
        
        loops_data = {}
        try:
            for loop_id in self.traci.inductionloop.getIDList():
                loops_data[loop_id] = {
                    "vehicle_count": self.traci.inductionloop.getVehicleNumber(loop_id),
                    "last_vehicle": self.traci.inductionloop.getLastVehicleID(loop_id),
                    "mean_speed": self.traci.inductionloop.getMeanSpeed(loop_id)
                }
        except Exception as e:
            logger.debug(f"Induction loop data error: {e}")
        
        return loops_data
    
    def set_traffic_light_phase(self, tl_id: str, phase: int):
        if not self.connected or not self.traci:
            return
        try:
            self.traci.trafficlight.setPhase(tl_id, phase)
            logger.info(f"Set {tl_id} to phase {phase}")
        except Exception as e:
            logger.error(f"Failed to set phase: {e}")
    
    def close(self):
        if self.connected and self.traci:
            self.traci.close()
            self.connected = False
            logger.info("SUMO connection closed")


class SUMOToTrafficDataConverter:
    SIGNAL_MAP = {
        'G': 'GREEN',
        'g': 'GREEN',
        'y': 'YELLOW',
        'Y': 'YELLOW',
        'r': 'RED',
        'R': 'RED',
        'o': 'OFF'
    }
    
    def __init__(self, sumo_conn: SUMOConnection):
        self.sumo = sumo_conn
    
    def get_controller_data(self) -> List[Dict]:
        controllers = []
        tls_data = self.sumo.get_traffic_light_data()
        lane_data = self.sumo.get_lane_data()
        
        for tl_id, tl_info in tls_data.items():
            vehicle_count = 0
            wait_time = 0.0
            lane_queues = {}
            
            for lane in tl_info.get('controlled_lanes', []):
                if lane in lane_data:
                    vehicle_count += lane_data[lane]['vehicle_count']
                    wait_time += lane_data[lane]['waiting_time']
                    lane_queues[lane] = lane_data[lane]['vehicle_count']
            
            signal_state = self._map_signal_state(tl_info['state'])
            
            avg_wait = wait_time / max(1, vehicle_count) if vehicle_count > 0 else 0
            
            controllers.append({
                'controller_id': tl_id,
                'timestamp': time.time(),
                'vehicle_count': vehicle_count,
                'average_wait_time': round(avg_wait, 2),
                'signal_state': signal_state,
                'lane_queue': lane_queues,
                'raw_state': tl_info['state'],
                'phase': tl_info['phase'],
                'next_switch': tl_info['next_switch']
            })
        
        return controllers
    
    def _map_signal_state(self, state: str) -> str:
        if not state:
            return "UNKNOWN"
        
        if 'G' in state or 'g' in state:
            return "GREEN"
        elif 'y' in state or 'Y' in state:
            return "YELLOW"
        elif 'r' in state or 'R' in state:
            return "RED"
        else:
            return "OFF"
    
    def get_vehicle_positions(self) -> List[Dict]:
        return self.sumo.get_vehicle_data()
    
    def get_aggregated_traffic_stats(self) -> Dict:
        vehicles = self.sumo.get_vehicle_data()
        lanes = self.sumo.get_lane_data()
        
        total_vehicles = len(vehicles)
        avg_speed = sum(v['speed'] for v in vehicles) / max(1, total_vehicles) if vehicles else 0
        
        congested_lanes = [lid for lid, ld in lanes.items() if ld['occupancy'] > 0.5]
        
        return {
            'total_vehicles': total_vehicles,
            'average_speed': round(avg_speed, 2),
            'total_lanes': len(lanes),
            'congested_lanes': len(congested_lanes),
            'congested_lane_ids': congested_lanes,
            'timestamp': time.time()
        }


class SUMOSimulator:
    def __init__(self, config_dir: str = "sumo_simulation", sumo_home: Optional[str] = None):
        self.config_dir = config_dir
        self.sumo_conn = SUMOConnection(sumo_home)
        self.converter = SUMOToTrafficDataConverter(self.sumo_conn)
        self.running = False
        self.step_delay = 0.1
        
    async def start(self, headless: bool = True):
        config_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), 
                                   self.config_dir, "cross.sumocfg")
        
        if self.sumo_conn.connect(config_file, headless):
            self.running = True
            logger.info("SUMO Simulator started")
            return True
        return False
    
    async def step(self) -> Dict:
        if not self.running:
            return {}
        
        self.sumo_conn.simulate_step()
        
        return {
            'step': self.sumo_conn.step_count,
            'controllers': self.converter.get_controller_data(),
            'vehicles': self.converter.get_vehicle_positions(),
            'stats': self.converter.get_aggregated_traffic_stats()
        }
    
    def stop(self):
        self.running = False
        self.sumo_conn.close()
        logger.info("SUMO Simulator stopped")


async def run_sumo_simulation_with_udp(udp_central, num_steps: int = 100):
    sumo = SUMOSimulator()
    
    if not await sumo.start(headless=True):
        logger.error("Failed to start SUMO")
        return
    
    logger.info(f"Running {num_steps} simulation steps...")
    
    try:
        for i in range(num_steps):
            data = await sumo.step()
            
            for ctrl_data in data.get('controllers', []):
                message = json.dumps({
                    "type": "TRAFFIC_DATA",
                    "data": ctrl_data
                })
                logger.debug(f"Step {i}: {ctrl_data['controller_id']} - "
                           f"{ctrl_data['vehicle_count']} vehicles, "
                           f"{ctrl_data['signal_state']}")
            
            await asyncio.sleep(sumo.step_delay)
            
            if (i + 1) % 10 == 0:
                stats = data.get('stats', {})
                logger.info(f"Step {i+1}: {stats.get('total_vehicles', 0)} vehicles, "
                          f"avg speed: {stats.get('average_speed', 0):.2f} m/s")
    
    except KeyboardInterrupt:
        logger.info("Simulation interrupted")
    finally:
        sumo.stop()


if __name__ == "__main__":
    print("SUMO Integration Module")
    print("=" * 50)
    print("Note: Requires SUMO to be installed")
    print("Install: sudo apt install sumo sumo-tools sumo-doc")
    print("Or: pip install sumolib traci")
