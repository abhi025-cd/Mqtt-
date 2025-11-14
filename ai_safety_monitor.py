import json
import pandas as pd
import numpy as np
import paho.mqtt.client as mqtt
import joblib
from datetime import datetime
import time

class SafetyAIModel:
    def __init__(self, model_file='safety_model.pkl'):
        self.model_file = model_file
        self.model = None
        self.is_trained = False

        # Load the saved model
        try:
            self.model = joblib.load(self.model_file)
            self.is_trained = True
            print(f"💾 Loaded AI safety model from '{self.model_file}'")
        except Exception as e:
            print(f"❌ Failed to load model: {e}")
            self.is_trained = False

    def predict_safety(self, heart_rate, body_temp, gas_level):
        """Predict safety status for given sensor readings"""
        if not self.is_trained:
            print("❌ Model not trained or loaded.")
            return None
            
        features = np.array([[heart_rate, body_temp, gas_level]])
        prediction = self.model.predict(features)[0]
        probability = self.model.predict_proba(features)[0]
        
        return {
            'status': 'DANGER' if prediction == 1 else 'SAFE',
            'danger_probability': probability[1],
            'confidence': max(probability)
        }

# SafetyMonitor remains mostly the same
class SafetyMonitor:
    def __init__(self, broker_host="localhost", broker_port=1883):
        self.client = mqtt.Client()
        self.broker_host = broker_host
        self.broker_port = broker_port
        self.is_connected = False
        
        # Initialize AI model (loaded from file)
        self.ai_model = SafetyAIModel()
        
        # Worker data storage
        self.worker_data = {}
        
        # MQTT callbacks
        self.client.on_connect = self.on_connect
        self.client.on_message = self.on_message
        self.client.on_disconnect = self.on_disconnect
        
    def on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            self.is_connected = True
            print(f"✅ AI Monitor connected to MQTT Broker: {self.broker_host}")
            client.subscribe("factory/workers/+/data", qos=1)
            print("📡 Subscribed to worker data topics")
        else:
            print(f"❌ Failed to connect to MQTT Broker. Code: {rc}")
    
    def on_disconnect(self, client, userdata, rc):
        self.is_connected = False
        print("🔌 AI Monitor disconnected from MQTT Broker")
    
    def on_message(self, client, userdata, msg):
        try:
            topic_parts = msg.topic.split('/')
            worker_id = int(topic_parts[2])
            data = json.loads(msg.payload.decode())
            
            prediction = self.ai_model.predict_safety(
                data['heart_rate'],
                data['body_temp'],
                data['gas_level']
            )
            
            if prediction:
                self.worker_data[worker_id] = {
                    **data,
                    **prediction,
                    'analysis_time': datetime.now().isoformat()
                }
                
                status_emoji = "🟢" if prediction['status'] == 'SAFE' else "🚨"
                confidence_pct = prediction['confidence'] * 100
                
                print(f"{status_emoji} Worker {worker_id}: {prediction['status']} "
                      f"(Confidence: {confidence_pct:.1f}%)")
                
                if prediction['status'] == 'DANGER':
                    self.send_alert(worker_id, data, prediction)
        except Exception as e:
            print(f"❌ Error processing message: {e}")
    
    def send_alert(self, worker_id, sensor_data, prediction):
        try:
            risks = []
            if sensor_data['heart_rate'] > 120:
                risks.append(f"High heart rate ({sensor_data['heart_rate']} bpm)")
            if sensor_data['body_temp'] > 38.0:
                risks.append(f"High body temperature ({sensor_data['body_temp']}°C)")
            if sensor_data['gas_level'] > 50:
                risks.append(f"Dangerous gas level ({sensor_data['gas_level']} ppm)")

            alert_data = {
                "worker_id": worker_id,
                "worker_name": sensor_data.get('worker_name', f'Worker {worker_id}'),
                "alert": "🚨 SAFETY ALERT: " + ", ".join(risks),
                "status": "CRITICAL",
                "danger_probability": prediction['danger_probability'],
                "sensor_readings": sensor_data,
                "timestamp": datetime.now().isoformat(),
                "recommended_action": self.get_recommended_action(sensor_data)
            }
            
            alert_topic = "factory/alerts"
            payload = json.dumps(alert_data)
            result = self.client.publish(alert_topic, payload, qos=2)
            
            if result.rc == mqtt.MQTT_ERR_SUCCESS:
                print(f"🚨 ALERT SENT for Worker {worker_id}: {', '.join(risks)}")
            else:
                print(f"❌ Failed to send alert for Worker {worker_id}")
        except Exception as e:
            print(f"❌ Error sending alert: {e}")
    
    def get_recommended_action(self, sensor_data):
        actions = []
        if sensor_data['heart_rate'] > 120:
            actions.append("Stop work immediately and rest")
        if sensor_data['body_temp'] > 38.0:
            actions.append("Move to cool area and hydrate")
        if sensor_data['gas_level'] > 50:
            actions.append("Evacuate area and check ventilation")
        return "; ".join(actions) if actions else "Seek immediate medical attention"
    
    def start_monitoring(self):
        try:
            self.client.connect(self.broker_host, self.broker_port, 60)
            self.client.loop_start()
            timeout = 10
            while not self.is_connected and timeout > 0:
                time.sleep(1)
                timeout -= 1
            if not self.is_connected:
                raise Exception("Connection timeout")
            
            print("🤖 AI Safety Monitoring System Started")
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print("\n🛑 Stopping AI Safety Monitor...")
        finally:
            self.client.loop_stop()
            self.client.disconnect()

if __name__ == "__main__":
    monitor = SafetyMonitor()
    monitor.start_monitoring()
