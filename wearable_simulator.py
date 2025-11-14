import json
import time
import random
import paho.mqtt.client as mqtt
from datetime import datetime
import threading

class WearableSimulator:
    def __init__(self, broker_host="localhost", broker_port=1883):
        self.client = mqtt.Client()
        self.broker_host = broker_host
        self.broker_port = broker_port
        self.is_connected = False

        # Worker configurations with baselines
        self.workers = {
            1: {"name": "John Doe", "shift": "morning"},
            2: {"name": "Jane Smith", "shift": "afternoon"},
            3: {"name": "Mike Johnson", "shift": "night"}
        }

        # Each worker gets stable starting values
        self.worker_state = {
            1: {"heart_rate": 85.0, "body_temp": 37.0, "gas_level": 15.0},
            2: {"heart_rate": 80.0, "body_temp": 36.8, "gas_level": 10.0},
            3: {"heart_rate": 88.0, "body_temp": 37.1, "gas_level": 18.0}
        }

        # Setup MQTT callbacks
        self.client.on_connect = self.on_connect
        self.client.on_disconnect = self.on_disconnect

    def on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            self.is_connected = True
            print(f"✅ Connected to MQTT Broker: {self.broker_host}")
        else:
            print(f"❌ Failed to connect to MQTT Broker. Code: {rc}")

    def on_disconnect(self, client, userdata, rc):
        self.is_connected = False
        print("🔌 Disconnected from MQTT Broker")

    def connect(self):
        try:
            self.client.connect(self.broker_host, self.broker_port, 60)
            self.client.loop_start()

            # Wait for connection
            timeout = 10
            while not self.is_connected and timeout > 0:
                time.sleep(1)
                timeout -= 1

            if not self.is_connected:
                raise Exception("Connection timeout")

        except Exception as e:
            print(f"❌ Connection error: {e}")
            return False
        return True

    def update_worker_vitals(self, worker_id):
        """Gradually adjust vitals with small fluctuations and rare incidents"""
        data = self.worker_state[worker_id]

        # Small normal fluctuations
        data["heart_rate"] += random.uniform(-1, 1)
        data["body_temp"] += random.uniform(-0.05, 0.05)
        data["gas_level"] += random.uniform(-0.5, 0.5)

        # Rare incidents (5% chance) → values drift upward
        if random.random() < 0.05:
            data["heart_rate"] += random.uniform(5, 12)
            data["body_temp"] += random.uniform(0.2, 0.6)
            data["gas_level"] += random.uniform(5, 15)

        # Keep within realistic limits
        data["heart_rate"] = max(55, min(180, data["heart_rate"]))
        data["body_temp"] = max(35, min(41, data["body_temp"]))
        data["gas_level"] = max(0, min(200, data["gas_level"]))

        return {
            "worker_id": worker_id,
            "timestamp": datetime.now().isoformat(),
            "heart_rate": round(data["heart_rate"], 1),
            "body_temp": round(data["body_temp"], 1),
            "gas_level": round(data["gas_level"], 1),
            "worker_name": self.workers[worker_id]["name"],
            "shift": self.workers[worker_id]["shift"]
        }

    def simulate_worker(self, worker_id):
        """Simulate one worker's data with gradual, realistic changes"""
        while True:
            try:
                if not self.is_connected:
                    print(f"⚠️ Worker {worker_id}: Not connected to broker")
                    time.sleep(5)
                    continue

                # Update vitals gradually
                data = self.update_worker_vitals(worker_id)
                topic = f"factory/workers/{worker_id}/data"

                payload = json.dumps(data)
                result = self.client.publish(topic, payload, qos=1)

                if result.rc == mqtt.MQTT_ERR_SUCCESS:
                    # Status by thresholds, not random scenarios
                    if data["gas_level"] > 60 or data["heart_rate"] > 130 or data["body_temp"] > 38.5:
                        status_emoji = "🔴"
                    elif data["gas_level"] > 30 or data["heart_rate"] > 100 or data["body_temp"] > 37.5:
                        status_emoji = "🟡"
                    else:
                        status_emoji = "🟢"

                    print(f"{status_emoji} Worker {worker_id}: HR={data['heart_rate']}, Temp={data['body_temp']}, Gas={data['gas_level']}")
                else:
                    print(f"❌ Failed to publish data for worker {worker_id}")

                # Random interval between 2–5 seconds
                time.sleep(random.uniform(2, 5))

            except Exception as e:
                print(f"❌ Error simulating worker {worker_id}: {e}")
                time.sleep(5)

    def start_simulation(self):
        """Start simulating all workers"""
        if not self.connect():
            return

        print("🚀 Starting Worker Safety Monitoring Simulation...")
        print("📊 Monitoring 3 workers with realistic scenarios")
        print("-" * 60)

        # Start a thread for each worker
        threads = []
        for worker_id in self.workers.keys():
            thread = threading.Thread(target=self.simulate_worker, args=(worker_id,))
            thread.daemon = True
            thread.start()
            threads.append(thread)

        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print("\n🛑 Stopping simulation...")
            self.client.loop_stop()
            self.client.disconnect()

if __name__ == "__main__":
    simulator = WearableSimulator()
    simulator.start_simulation()
