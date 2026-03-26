"""
Simple Windows Launcher for VANET Traffic Monitoring System
Run this instead of the shell-based integrated_system.py

Usage:
    python run_system.py server    - Start central server
    python run_system.py client    - Start traffic controller
    python run_system.py demo      - Start demo (server + 3 controllers)
    python run_system.py vanet     - Start with VANET simulation
"""

import subprocess
import sys
import os
import time

def get_python_cmd():
    return sys.executable

def run_server():
    print("Starting Central Control Unit (UDP) on port 8765...")
    subprocess.run([get_python_cmd(), "central_control_udp.py"])

def run_client(controller_id="TSC-001"):
    print(f"Starting Traffic Controller: {controller_id}...")
    subprocess.run([get_python_cmd(), "traffic_controller_udp.py", controller_id])

def run_demo():
    print("Starting Central Server...")
    server_proc = subprocess.Popen([get_python_cmd(), "central_control_udp.py"])
    
    time.sleep(2)
    
    print("Starting 3 Traffic Controllers...")
    controllers = []
    for i in range(1, 4):
        ctrl_id = f"TSC-{i:03d}"
        proc = subprocess.Popen([get_python_cmd(), "traffic_controller_udp.py", ctrl_id])
        controllers.append(proc)
        time.sleep(0.5)
    
    print("\nSystem running. Press Ctrl+C in windows to stop.\n")
    
    try:
        server_proc.wait()
    except KeyboardInterrupt:
        print("\nShutting down...")
        server_proc.terminate()
        for proc in controllers:
            proc.terminate()

def run_vanet_demo():
    print("Starting VANET + Traffic Monitoring System...")
    subprocess.run([
        get_python_cmd(), "integrated_system.py", "demo", 
        "--vanet", "--performance", "-n", "3"
    ])

def run_performance():
    print("Running Performance Tests...")
    subprocess.run([
        get_python_cmd(), "integrated_system.py", "performance"
    ])

def main():
    if len(sys.argv) < 2:
        print(__doc__)
        print("\nCommands:")
        print("  python run_system.py server     - Central server only")
        print("  python run_system.py client     - Controller only (TSC-001)")
        print("  python run_system.py demo       - Full demo")
        print("  python run_system.py vanet      - With VANET simulation")
        print("  python run_system.py perf      - Performance tests")
        return
    
    cmd = sys.argv[1].lower()
    
    if cmd == "server":
        run_server()
    elif cmd == "client":
        run_client()
    elif cmd == "demo":
        run_demo()
    elif cmd == "vanet":
        run_vanet_demo()
    elif cmd == "perf" or cmd == "performance":
        run_performance()
    else:
        print(f"Unknown command: {cmd}")
        print("Use 'python run_system.py' to see available commands.")

if __name__ == "__main__":
    main()
