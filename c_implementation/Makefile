# VANET Traffic Monitoring System - C Implementation
# Makefile for building UDP-based communication modules

CC = gcc
CFLAGS = -Wall -Wextra -O2 -pthread -lm
TARGETS = central_server traffic_controller

.PHONY: all clean run-server run-controller help

all: $(TARGETS)

central_server: central_server.c
	$(CC) $(CFLAGS) -o $@ $<

traffic_controller: traffic_controller.c
	$(CC) $(CFLAGS) -o $@ $<

run-server: central_server
	./central_server 8765

run-controller: traffic_controller
	./traffic_controller TSC-001 localhost 8765

run-demo: all
	@echo "Starting Central Server in background..."
	@./central_server 8765 &
	@SERVER_PID=$$!
	@sleep 1
	@echo "Starting 3 Traffic Controllers..."
	@./traffic_controller TSC-001 localhost 8765 &
	@./traffic_controller TSC-002 localhost 8765 &
	@./traffic_controller TSC-003 localhost 8765 &
	@sleep 1
	@echo "System running. Press Ctrl+C to stop."
	@wait

clean:
	rm -f $(TARGETS) *.o

help:
	@echo "VANET Traffic Monitoring System - C Implementation"
	@echo ""
	@echo "Targets:"
	@echo "  make all           - Build all executables"
	@echo "  make run-server    - Run central server"
	@echo "  make run-controller - Run single traffic controller"
	@echo "  make run-demo      - Run full demo (server + 3 controllers)"
	@echo "  make clean         - Remove built executables"
	@echo ""
	@echo "Usage:"
	@echo "  ./central_server [port]           - Start server"
	@echo "  ./traffic_controller [id] [host] [port] - Start controller"
