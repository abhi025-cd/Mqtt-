import paho.mqtt.client as mqtt
import requests
import json
from datetime import datetime

# Telegram bot details
BOT_TOKEN = "8106814523:AAGE6C8VKwM1KdAJhyhKm9B_J0vRcOE2n-E"
CHAT_ID = "1055121158"   # Replace with your chat ID

# Function to send message to Telegram
def send_telegram_message(message):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": CHAT_ID,
        "text": message,
        "parse_mode": "Markdown"
    }
    try:
        requests.post(url, data=payload)
    except Exception as e:
        print("❌ Telegram error:", e)

# When MQTT message is received
def on_message(client, userdata, msg):
    try:
        data = json.loads(msg.payload.decode())
        
        # Format alert message
        alert_message = f"""
🚨 *Factory Alert* 🚨
👷 Worker: {data['worker_name']} (ID: {data['worker_id']})
⚠️ Alert: {data['alert']}
📊 Status: *{data['status']}*  
🔥 Danger Probability: *{data['danger_probability']}*

📈 *Sensor Readings*:
- ❤️ Heart Rate: {data['sensor_readings']['heart_rate']} bpm
- 🌡️ Body Temp: {data['sensor_readings']['body_temp']} °C
- 🏭 Gas Level: {data['sensor_readings']['gas_level']} ppm

🕒 Time: {data['timestamp']}

✅ *Recommended Action*:  
{data['recommended_action']}
"""
        # Send to Telegram
        send_telegram_message(alert_message.strip())

        print("✅ Alert sent to Telegram")
    
    except Exception as e:
        print("❌ Error processing message:", e)

# MQTT setup
def main():
    client = mqtt.Client()
    client.on_message = on_message
    client.connect("localhost", 1883, 60)  # Change if broker is remote
    client.subscribe("factory/alerts")

    print("🚀 Listening for alerts on 'factory/alerts'...")
    client.loop_forever()

if __name__ == "__main__":
    main()
