import json
import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report
import paho.mqtt.client as mqtt
import joblib
from datetime import datetime
import threading
import time

class SafetyAIModel:
    def __init__(self):
        self.model = None
        self.is_trained = False
        
    def generate_training_data(self, n_samples=1000):
        """Generate synthetic training data for safety classification"""
        np.random.seed(42)
        
        data = []
        for _ in range(n_samples):
            # Generate realistic sensor readings
            heart_rate = np.random.normal(85, 20)
            body_temp = np.random.normal(36.8, 1.2)
            gas_level = np.random.exponential(25)
            
            # Determine safety status based on thresholds
            danger_conditions = [
                heart_rate > 120,           # High heart rate
                body_temp > 38.0,           # Fever/heat stress
                gas_level > 50,             # Dangerous gas levels
                (heart_rate > 110 and body_temp > 37.5),  # Combined stress
                (gas_level > 40 and heart_rate > 100)     # Gas + elevated HR
            ]
            
            safety_status = 0 if not any(danger_conditions) else 1
            
            data.append({
                'heart_rate': heart_rate,
                'body_temp': body_temp,
                'gas_level': gas_level,
                'safety_status': safety_status
            })
        
        return pd.DataFrame(data)
    
    def train_model(self):
        """Train the AI safety model"""
        print("🤖 Training AI Safety Model...")
        
        # Generate training data
        df = self.generate_training_data()
        
        # Prepare features and target
        X = df[['heart_rate', 'body_temp', 'gas_level']]
        y = df['safety_status']
        
        # Split data
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42
        )
        
        # Train Random Forest model
        self.model = RandomForestClassifier(
            n_estimators=100,
            random_state=42,
            max_depth=10
        )
        
        self.model.fit(X_train, y_train)
        
        # Evaluate model
        y_pred = self.model.predict(X_test)
        print("📊 Model Performance:")
        print(classification_report(y_test, y_pred, 
                                    target_names=['SAFE', 'DANGER']))
        
        self.is_trained = True
        
        # Save model
        joblib.dump(self.model, 'safety_model.pkl')
        print("💾 Model saved as 'safety_model.pkl'")
    
    def predict_safety(self, heart_rate, body_temp, gas_level):
        """Predict safety status for given sensor readings"""
        if not self.is_trained:
            return None
            
        features = np.array([[heart_rate, body_temp, gas_level]])
        prediction = self.model.predict(features)[0]
        probability = self.model.predict_proba(features)[0]
        
        return {
            'status': 'DANGER' if prediction == 1 else 'SAFE',
            'danger_probability': probability[1],
            'confidence': max(probability)
        }

class SafetyMonitor:
    def __init__(self, broker_host="localhost", broker_port=1883):
        self.client = mqtt.Client()
        self.broker_host = broker_host
        self.broker_port = broker_port
        self.is_connected = False
        
        # Initialize AI model
        self.ai_model = SafetyAIModel()
        self.ai_model.train_model()
        
        # Worker data storage
        self.worker_data = {}
        
        # Setup MQTT callbacks
        self.client.on_connect = self.on_connect
        self.client.on_message = self.on_message
        self.client.on_disconnect = self.on_disconnect
        
    def on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            self.is_connected = True
            print(f"✅ AI Monitor connected to MQTT Broker: {self.broker_host}")
            
            # Subscribe to all worker data topics
            client.subscribe("factory/workers/+/data", qos=1)
            print("📡 Subscribed to worker data topics")
        else:
            print(f"❌ Failed to connect to MQTT Broker. Code: {rc}")
    
    def on_disconnect(self, client, userdata, rc):
        self.is_connected = False
        print("🔌 AI Monitor disconnected from MQTT Broker")
    
    def on_message(self, client, userdata, msg):
        """Process incoming worker data and perform AI safety analysis"""
        try:
            # Parse message
            topic_parts = msg.topic.split('/')
            worker_id = int(topic_parts[2])
            
            data = json.loads(msg.payload.decode())
            
            # Perform AI safety prediction
            prediction = self.ai_model.predict_safety(
                data['heart_rate'],
                data['body_temp'],
                data['gas_level']
            )
            
            if prediction:
                # Store worker data with prediction
                self.worker_data[worker_id] = {
                    **data,
                    **prediction,
                    'analysis_time': datetime.now().isoformat()
                }
                
                # Display analysis
                status_emoji = "🟢" if prediction['status'] == 'SAFE' else "🚨"
                confidence_pct = prediction['confidence'] * 100
                
                print(f"{status_emoji} Worker {worker_id}: {prediction['status']} "
                      f"(Confidence: {confidence_pct:.1f}%)")
                
                # Send alert if dangerous
                if prediction['status'] == 'DANGER':
                    self.send_alert(worker_id, data, prediction)
                    
        except Exception as e:
            print(f"❌ Error processing message: {e}")
    
    def send_alert(self, worker_id, sensor_data, prediction):
        """Send emergency alert via MQTT"""
        try:
            # Determine specific risk factors
            risks = []
            if sensor_data['heart_rate'] > 120:
                risks.append(f"High heart rate ({sensor_data['heart_rate']} bpm)")
            if sensor_data['body_temp'] > 40:
                risks.append(f"High body temperature ({sensor_data['body_temp']}°C)")
            if sensor_data['gas_level'] > 50:
                risks.append(f"Dangerous gas level ({sensor_data['gas_level']} ppm)")
            
            alert_data = {
                "worker_id": worker_id,
                "worker_name": sensor_data.get('worker_name', f'Worker {worker_id}'),
                "alert": "🚨 SAFETY ALERT: " + ", ".join(risks),
                "status": "CRITICAL",
                "danger_probability": prediction['danger_probability'],
                "sensor_readings": {
                    "heart_rate": sensor_data['heart_rate'],
                    "body_temp": sensor_data['body_temp'],
                    "gas_level": sensor_data['gas_level']
                },
                "timestamp": datetime.now().isoformat(),
                "recommended_action": self.get_recommended_action(sensor_data)
            }
            
            # Publish alert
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
        """Get recommended action based on sensor data"""
        actions = []
        
        if sensor_data['heart_rate'] > 120:
            actions.append("Stop work immediately and rest")
        if sensor_data['body_temp'] > 38.0:
            actions.append("Move to cool area and hydrate")
        if sensor_data['gas_level'] > 50:
            actions.append("Evacuate area and check ventilation")
            
        return "; ".join(actions) if actions else "Seek immediate medical attention"
    
    def start_monitoring(self):
        """Start the safety monitoring system"""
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
            
            print("🤖 AI Safety Monitoring System Started")
            print("🔍 Analyzing worker data in real-time...")
            print("-" * 60)
            
            # Keep monitoring
            while True:
                time.sleep(1)
                
        except KeyboardInterrupt:
            print("\n🛑 Stopping AI Safety Monitor...")
        except Exception as e:
            print(f"❌ Error in monitoring: {e}")
        finally:
            self.client.loop_stop()
            self.client.disconnect()

if __name__ == "__main__":
    monitor = SafetyMonitor()
    monitor.start_monitoring()