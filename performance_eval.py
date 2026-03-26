import asyncio
import json
import time
import statistics
import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
from collections import defaultdict
from datetime import datetime
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger('PerformanceEval')


@dataclass
class PacketRecord:
    seq_num: int
    sent_time: float
    received_time: Optional[float] = None
    ack_time: Optional[float] = None
    size: int = 0
    dropped: bool = False
    corrupted: bool = False
    latency_ms: float = 0.0
    jitter_ms: float = 0.0


@dataclass
class NetworkMetrics:
    packets_sent: int = 0
    packets_received: int = 0
    packets_dropped: int = 0
    packets_corrupted: int = 0
    total_bytes_sent: int = 0
    total_bytes_received: int = 0
    min_latency_ms: float = float('inf')
    max_latency_ms: float = 0.0
    avg_latency_ms: float = 0.0
    jitter_ms: float = 0.0
    delivery_rate: float = 0.0
    throughput_kbps: float = 0.0
    start_time: float = 0.0
    end_time: float = 0.0


class PerformanceEvaluator:
    def __init__(self, name: str = "System"):
        self.name = name
        self.packet_records: Dict[str, List[PacketRecord]] = defaultdict(list)
        self.network_metrics: Dict[str, NetworkMetrics] = {}
        self.start_time = time.time()
        self.evaluation_interval = 1.0
        self.latency_history: List[float] = []
        
    def reset(self):
        self.packet_records.clear()
        self.network_metrics.clear()
        self.latency_history.clear()
        self.start_time = time.time()
    
    def record_packet_sent(self, connection_id: str, seq_num: int, size: int = 0):
        record = PacketRecord(
            seq_num=seq_num,
            sent_time=time.time(),
            size=size
        )
        self.packet_records[connection_id].append(record)
        
        if connection_id not in self.network_metrics:
            self.network_metrics[connection_id] = NetworkMetrics()
        
        metrics = self.network_metrics[connection_id]
        metrics.packets_sent += 1
        metrics.total_bytes_sent += size
    
    def record_packet_received(self, connection_id: str, seq_num: int):
        for record in self.packet_records[connection_id]:
            if record.seq_num == seq_num and record.received_time is None:
                record.received_time = time.time()
                record.latency_ms = (record.received_time - record.sent_time) * 1000
                self.latency_history.append(record.latency_ms)
                
                metrics = self.network_metrics[connection_id]
                metrics.packets_received += 1
                metrics.total_bytes_received += record.size
                
                metrics.min_latency_ms = min(metrics.min_latency_ms, record.latency_ms)
                metrics.max_latency_ms = max(metrics.max_latency_ms, record.latency_ms)
                return
    
    def record_packet_dropped(self, connection_id: str, seq_num: int):
        for record in self.packet_records[connection_id]:
            if record.seq_num == seq_num:
                record.dropped = True
                self.network_metrics[connection_id].packets_dropped += 1
                return
        
        record = PacketRecord(
            seq_num=seq_num,
            sent_time=time.time(),
            dropped=True
        )
        self.packet_records[connection_id].append(record)
        self.network_metrics[connection_id].packets_dropped += 1
    
    def record_packet_corrupted(self, connection_id: str, seq_num: int):
        for record in self.packet_records[connection_id]:
            if record.seq_num == seq_num:
                record.corrupted = True
                self.network_metrics[connection_id].packets_corrupted += 1
                return
    
    def calculate_metrics(self) -> Dict:
        elapsed = time.time() - self.start_time
        
        total_sent = sum(m.packets_sent for m in self.network_metrics.values()) if self.network_metrics else 0
        total_received = sum(m.packets_received for m in self.network_metrics.values()) if self.network_metrics else 0
        total_dropped = sum(m.packets_dropped for m in self.network_metrics.values()) if self.network_metrics else 0
        total_bytes = sum(m.total_bytes_sent for m in self.network_metrics.values()) if self.network_metrics else 0
        
        all_latencies = [r.latency_ms for records in self.packet_records.values() 
                        for r in records if r.latency_ms > 0]
        
        latency_dict = {
            "min_ms": min(all_latencies) if all_latencies else 0,
            "max_ms": max(all_latencies) if all_latencies else 0,
            "avg_ms": statistics.mean(all_latencies) if all_latencies else 0,
            "median_ms": statistics.median(all_latencies) if all_latencies else 0,
            "stdev_ms": statistics.stdev(all_latencies) if len(all_latencies) > 1 else 0,
            "jitter_ms": statistics.stdev(all_latencies) if len(all_latencies) > 1 else 0
        }
        
        result = {
            "evaluation_name": self.name,
            "elapsed_time_s": round(elapsed, 2),
            "total_packets_sent": total_sent,
            "total_packets_received": total_received,
            "total_packets_dropped": total_dropped,
            "overall_delivery_rate": (total_received / total_sent * 100) if total_sent > 0 else 0,
            "overall_throughput_kbps": (total_bytes * 8) / (1024 * max(0.001, elapsed)),
            "latency": latency_dict
        }
        
        result["per_connection"] = {}
        for conn_id, metrics in self.network_metrics.items():
            conn_elapsed = elapsed
            latencies = [r.latency_ms for r in self.packet_records[conn_id] if r.latency_ms > 0]
            result["per_connection"][conn_id] = {
                "packets_sent": metrics.packets_sent,
                "packets_received": metrics.packets_received,
                "packets_dropped": metrics.packets_dropped,
                "delivery_rate": (metrics.packets_received / metrics.packets_sent * 100) 
                                if metrics.packets_sent > 0 else 0,
                "throughput_kbps": (metrics.total_bytes_sent * 8) / (1024 * max(0.001, conn_elapsed)),
                "avg_latency_ms": statistics.mean(latencies) if latencies else 0
            }
        
        return result
    
    def print_report(self):
        metrics = self.calculate_metrics()
        
        print("\n" + "=" * 70)
        print(f"     PERFORMANCE EVALUATION REPORT - {metrics['evaluation_name']}")
        print("=" * 70)
        
        print(f"\n[ OVERVIEW ]")
        print(f"  Elapsed Time:        {metrics['elapsed_time_s']:.2f} seconds")
        print(f"  Total Packets Sent:  {metrics['total_packets_sent']}")
        print(f"  Total Received:      {metrics['total_packets_received']}")
        print(f"  Total Dropped:       {metrics['total_packets_dropped']}")
        
        print(f"\n[ DELIVERY & THROUGHPUT ]")
        print(f"  Delivery Rate:       {metrics['overall_delivery_rate']:.2f}%")
        print(f"  Throughput:          {metrics['overall_throughput_kbps']:.2f} Kbps")
        
        lat = metrics['latency']
        print(f"\n[ LATENCY STATISTICS ]")
        print(f"  Minimum:             {lat['min_ms']:.2f} ms")
        print(f"  Maximum:             {lat['max_ms']:.2f} ms")
        print(f"  Average:             {lat['avg_ms']:.2f} ms")
        print(f"  Median:              {lat['median_ms']:.2f} ms")
        print(f"  Jitter (StDev):      {lat['jitter_ms']:.2f} ms")
        
        if metrics.get('per_connection'):
            print(f"\n[ PER-CONNECTION METRICS ]")
            print(f"  {'Connection':<20} {'Sent':<8} {'Recv':<8} {'Drop':<8} {'Rate%':<8} {'Throughput':<12}")
            print(f"  {'-'*64}")
            for conn_id, conn_metrics in metrics['per_connection'].items():
                print(f"  {conn_id:<20} {conn_metrics['packets_sent']:<8} "
                      f"{conn_metrics['packets_received']:<8} {conn_metrics['packets_dropped']:<8} "
                      f"{conn_metrics['delivery_rate']:<8.1f} {conn_metrics['throughput_kbps']:<12.2f}")
        
        print("\n" + "=" * 70)
        
        return metrics


class LoadTester:
    def __init__(self, evaluator: PerformanceEvaluator):
        self.evaluator = evaluator
        self.high_load_scenarios = []
        
    async def simulate_normal_load(self, duration_s: int = 30):
        logger.info(f"Simulating normal load for {duration_s}s...")
        
        conn_id = "normal_load_test"
        packets_per_sec = 10
        packet_size = 256
        
        start = time.time()
        seq = 0
        
        while time.time() - start < duration_s:
            self.evaluator.record_packet_sent(conn_id, seq, packet_size)
            
            if random.random() > 0.02:
                self.evaluator.record_packet_received(conn_id, seq)
            
            seq += 1
            await asyncio.sleep(1 / packets_per_sec)
    
    async def simulate_high_load(self, duration_s: int = 30):
        logger.info(f"Simulating high load for {duration_s}s...")
        
        conn_id = "high_load_test"
        packets_per_sec = 100
        packet_size = 512
        
        start = time.time()
        seq = 0
        
        while time.time() - start < duration_s:
            self.evaluator.record_packet_sent(conn_id, seq, packet_size)
            
            drop_prob = 0.05 if random.random() > 0.1 else 0.15
            if random.random() > drop_prob:
                self.evaluator.record_packet_received(conn_id, seq)
            
            seq += 1
            await asyncio.sleep(1 / packets_per_sec)
    
    async def simulate_burst_traffic(self, num_bursts: int = 5, burst_size: int = 50):
        logger.info(f"Simulating {num_bursts} bursts of {burst_size} packets...")
        
        conn_id = "burst_test"
        
        for burst in range(num_bursts):
            logger.info(f"Burst {burst + 1}/{num_bursts}")
            
            for i in range(burst_size):
                seq = burst * burst_size + i
                self.evaluator.record_packet_sent(conn_id, seq, 256)
                
                if random.random() > 0.08:
                    self.evaluator.record_packet_received(conn_id, seq)
            
            await asyncio.sleep(random.uniform(2, 5))
    
    async def simulate_congestion(self, duration_s: int = 20):
        logger.info(f"Simulating network congestion for {duration_s}s...")
        
        conn_id = "congestion_test"
        packet_size = 1024
        seq = 0
        
        start = time.time()
        while time.time() - start < duration_s:
            rate = 200 + random.randint(-50, 100)
            
            for _ in range(min(10, rate // 10)):
                self.evaluator.record_packet_sent(conn_id, seq, packet_size)
                
                if random.random() > 0.12:
                    self.evaluator.record_packet_received(conn_id, seq)
                else:
                    self.evaluator.record_packet_dropped(conn_id, seq)
                
                seq += 1
            
            await asyncio.sleep(0.1)


async def run_performance_tests():
    print("\n" + "=" * 70)
    print("     VANET TRAFFIC MONITORING SYSTEM - PERFORMANCE EVALUATION")
    print("=" * 70)
    
    evaluator = PerformanceEvaluator("UDP_VANET_System")
    tester = LoadTester(evaluator)
    
    print("\n[TEST 1] Normal Load (30s @ 10 pkt/s)")
    await tester.simulate_normal_load(30)
    
    print("\n[TEST 2] High Load (30s @ 100 pkt/s)")
    await tester.simulate_high_load(30)
    
    print("\n[TEST 3] Burst Traffic")
    await tester.simulate_burst_traffic(5, 50)
    
    print("\n[TEST 4] Network Congestion (20s @ ~200 pkt/s)")
    await tester.simulate_congestion(20)
    
    evaluator.print_report()
    
    return evaluator.calculate_metrics()


class RealTimeMonitor:
    def __init__(self):
        self.metrics_history: List[Dict] = []
        self.alert_thresholds = {
            'latency_ms': 100,
            'drop_rate': 5.0,
            'jitter_ms': 20
        }
        
    async def monitor_loop(self, evaluator: PerformanceEvaluator, interval: float = 5.0):
        while True:
            current = evaluator.calculate_metrics()
            self.metrics_history.append(current)
            
            alerts = self.check_thresholds(current)
            if alerts:
                logger.warning(f"ALERTS: {', '.join(alerts)}")
            
            await asyncio.sleep(interval)
    
    def check_thresholds(self, metrics: Dict) -> List[str]:
        alerts = []
        
        if metrics['latency']['avg_ms'] > self.alert_thresholds['latency_ms']:
            alerts.append(f"High Latency: {metrics['latency']['avg_ms']:.2f}ms")
        
        drop_rate = 100 - metrics['overall_delivery_rate']
        if drop_rate > self.alert_thresholds['drop_rate']:
            alerts.append(f"High Drop Rate: {drop_rate:.2f}%")
        
        jitter = metrics['latency'].get('jitter_ms', 0)
        if jitter > self.alert_thresholds['jitter_ms']:
            alerts.append(f"High Jitter: {jitter:.2f}ms")
        
        return alerts


if __name__ == "__main__":
    asyncio.run(run_performance_tests())
