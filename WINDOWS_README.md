# VANET Traffic Monitoring System - Windows Quick Start

## Prerequisites

1. **Python 3.8+** installed
   - Download: https://www.python.org/downloads/
   - During install, check "Add Python to PATH"

2. **Copy project files** from Linux to Windows:
   ```powershell
   scp user@linux-server:/home/Shashank/4th_sem/CN/* C:\Projects\CN\
   ```

## Running on Windows

### Method 1: Using run_system.py (Recommended)

```powershell
cd C:\Projects\CN
python run_system.py demo
```

### Method 2: Using run_windows.bat

```powershell
cd C:\Projects\CN
run_windows.bat
```

### Method 3: Manual Commands

```powershell
# Terminal 1: Start Central Server
python central_control_udp.py

# Terminal 2: Start Controllers
python traffic_controller_udp.py TSC-001
python traffic_controller_udp.py TSC-002
python traffic_controller_udp.py TSC-003
```

## Command Options

| Command | Description |
|---------|-------------|
| `python run_system.py server` | Start central server only |
| `python run_system.py client` | Start one controller |
| `python run_system.py demo` | Server + 3 controllers |
| `python run_system.py vanet` | With VANET simulation |
| `python run_system.py perf` | Performance tests |

## For C Implementation on Windows

You'll need:
1. **MinGW-w64** or **Visual Studio** with C compiler
2. Compile with: `gcc -o central_server.exe central_server.c -lws2_32 -lpthread`

Or use **WSL (Windows Subsystem for Linux)**:
```powershell
wsl
cd /home/Shashank/4th_sem/CN
make run-demo
```

## Checking Output

Dashboard output appears in the **terminal window running the central server**.

Log files are saved to:
- `dashboard.log` (C implementation)
- Console output (Python implementation)

## Troubleshooting

**"Python not found":**
```powershell
# Check Python is installed
python --version

# If not, restart terminal or add Python to PATH
```

**Port already in use:**
```powershell
# Change port in commands
python central_control_udp.py  # Uses default 8765
python traffic_controller_udp.py TSC-001 localhost 8766
```

**Permission denied:**
```powershell
# Run as Administrator or use different port
```
