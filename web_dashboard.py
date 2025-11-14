from flask import Flask, render_template, jsonify
import json
import paho.mqtt.client as mqtt
import threading
import time
from collections import defaultdict, deque
from datetime import datetime

app = Flask(__name__)

class DashboardData:
    def __init__(self):
        self.worker_data = defaultdict(lambda: {
            'current': {},
            'history': deque(maxlen=50),
            'alerts': deque(maxlen=20)
        })
        self.system_stats = {
            'total_alerts': 0,
            'active_workers': 0,
            'system_status': 'ONLINE'
        }

dashboard_data = DashboardData()

class MQTTDashboardClient:
    def __init__(self, broker_host="localhost", broker_port=1883):
        self.client = mqtt.Client()
        self.broker_host = broker_host
        self.broker_port = broker_port
        
        # Setup callbacks
        self.client.on_connect = self.on_connect
        self.client.on_message = self.on_message
        
        # Start MQTT client
        self.start_client()
    
    def on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            print("✅ Dashboard connected to MQTT Broker")
            client.subscribe("factory/workers/+/data", qos=1)
            client.subscribe("factory/alerts", qos=2)
        else:
            print(f"❌ Dashboard connection failed. Code: {rc}")
    
    def on_message(self, client, userdata, msg):
        try:
            topic_parts = msg.topic.split('/')
            data = json.loads(msg.payload.decode())
            
            if msg.topic.startswith("factory/workers/"):
                # Worker data
                worker_id = int(topic_parts[2])
                
                # Update current data
                dashboard_data.worker_data[worker_id]['current'] = data
                
                # Add to history
                data_point = {
                    'timestamp': data['timestamp'],
                    'heart_rate': data['heart_rate'],
                    'body_temp': data['body_temp'],
                    'gas_level': data['gas_level']
                }
                dashboard_data.worker_data[worker_id]['history'].append(data_point)
                
                # Update system stats
                dashboard_data.system_stats['active_workers'] = len(dashboard_data.worker_data)
                
            elif msg.topic == "factory/alerts":
                # Alert data
                worker_id = data['worker_id']
                dashboard_data.worker_data[worker_id]['alerts'].append(data)
                dashboard_data.system_stats['total_alerts'] += 1
                
        except Exception as e:
            print(f"❌ Dashboard error processing message: {e}")
    
    def start_client(self):
        try:
            self.client.connect(self.broker_host, self.broker_port, 60)
            self.client.loop_start()
        except Exception as e:
            print(f"❌ Dashboard MQTT connection error: {e}")

# Initialize MQTT client
mqtt_client = MQTTDashboardClient()

@app.route('/')
def dashboard():
    return render_template('dashboard.html')

@app.route('/api/workers')
def get_workers():
    """Get current worker data"""
    workers = []
    for worker_id, data in dashboard_data.worker_data.items():
        if data['current']:
            current = data['current']
            
            # Determine status
            status = 'SAFE'
            if (current.get('heart_rate', 0) > 120 or 
                current.get('body_temp', 0) > 38.0 or 
                current.get('gas_level', 0) > 50):
                status = 'DANGER'
            elif (current.get('heart_rate', 0) > 110 or 
                  current.get('body_temp', 0) > 37.5 or 
                  current.get('gas_level', 0) > 40):
                status = 'WARNING'
            
            workers.append({
                'id': worker_id,
                'name': current.get('worker_name', f'Worker {worker_id}'),
                'status': status,
                'heart_rate': current.get('heart_rate'),
                'body_temp': current.get('body_temp'),
                'gas_level': current.get('gas_level'),
                'last_update': current.get('timestamp')
            })
    
    return jsonify(workers)

@app.route('/api/worker/<int:worker_id>/history')
def get_worker_history(worker_id):
    """Get worker sensor history"""
    history = list(dashboard_data.worker_data[worker_id]['history'])
    return jsonify(history)

@app.route('/api/alerts')
def get_alerts():
    """Get recent alerts"""
    all_alerts = []
    for worker_id, data in dashboard_data.worker_data.items():
        for alert in data['alerts']:
            all_alerts.append(alert)
    
    # Sort by timestamp
    all_alerts.sort(key=lambda x: x['timestamp'], reverse=True)
    return jsonify(all_alerts[:10])  # Return last 10 alerts

@app.route('/api/stats')
def get_stats():
    """Get system statistics"""
    return jsonify(dashboard_data.system_stats)

if __name__ == '__main__':
    print("🌐 Starting Worker Safety Dashboard...")
    print("📊 Dashboard will be available at: http://localhost:5000")
    app.run(debug=True, host='0.0.0.0', port=5000)