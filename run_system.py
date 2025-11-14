import subprocess
import time
import sys
import threading
import signal
import os

class SystemManager:
    def __init__(self):
        self.processes = []
        self.running = True
        
    def start_component(self, script_name, description):
        """Start a system component"""
        try:
            if not os.path.exists(script_name):
                print(f"❌ {description} script not found: {script_name}")
                return False

            print(f"🚀 Starting {description}...")
            process = subprocess.Popen([sys.executable, script_name])
            self.processes.append((process, description))
            time.sleep(2)  # Give time for startup
            return True
        except Exception as e:
            print(f"❌ Failed to start {description}: {e}")
            return False
    
    def stop_all(self):
        """Stop all running components"""
        print("\n🛑 Shutting down all components...")
        self.running = False
        
        for process, description in self.processes:
            try:
                print(f"⏹️ Stopping {description}...")
                process.terminate()
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                print(f"⚡ Force killing {description}...")
                process.kill()
            except Exception as e:
                print(f"❌ Error stopping {description}: {e}")
        
        print("✅ All components stopped")
    
    def signal_handler(self, signum, frame):
        """Handle Ctrl+C gracefully"""
        print("\n\n🚨 Shutdown signal received...")
        self.stop_all()
        sys.exit(0)
    
    def monitor_system(self):
        """Monitor system health"""
        while self.running:
            time.sleep(10)
            for process, description in self.processes:
                if process.poll() is not None:
                    print(f"⚠️ {description} has stopped unexpectedly!")
    
    def run_full_system(self):
        """Run the complete worker safety monitoring system"""
        print("="*70)
        print("🏭 WORKER SAFETY MONITORING SYSTEM")
        print("🤖 AI-Powered Real-time Safety Analysis")
        print("="*70)
        print()
        
        # Set up signal handler for graceful shutdown
        signal.signal(signal.SIGINT, self.signal_handler)
        
        # Mandatory components list
        components = [
            ('ai_safety_monitor.py', 'AI Safety Monitor'),
            ('web_dashboard.py', 'Web Dashboard'),
            ('test.py', 'Telegram Alert Bot'),
            ('wearable_simulator.py', 'Wearable Device Simulators'),
        ]
        
        print("📋 System Startup Sequence:")
        print("-" * 30)
        
        for script, description in components:
            self.start_component(script, description)
        
        print("\n" + "="*70)
        print("✅ SYSTEM FULLY OPERATIONAL!")
        print("="*70)
        print()
        print("📊 Access Points:")
        print(f"   • Web Dashboard: http://localhost:5000")
        print(f"   • MQTT Broker: localhost:1883")
        print()
        print("📡 MQTT Topics:")
        print(f"   • Worker Data: factory/workers/+/data")
        print(f"   • Safety Alerts: factory/alerts")
        print()
        print("🔍 Monitoring:")
        print(f"   • 3 simulated workers with realistic scenarios")
        print(f"   • AI safety analysis with ML risk detection")
        print(f"   • Real-time alerts for dangerous conditions")
        print()
        print("⚙️ System Components Status:")
        for _, description in self.processes:
            print(f"   ✅ {description}")
        print()
        print("🛑 Press Ctrl+C to shutdown all components")
        print("-" * 70)
        
        # Start monitoring thread
        monitor_thread = threading.Thread(target=self.monitor_system)
        monitor_thread.daemon = True
        monitor_thread.start()
        
        # Keep main thread alive
        try:
            while self.running:
                time.sleep(1)
        except KeyboardInterrupt:
            self.signal_handler(signal.SIGINT, None)

if __name__ == "__main__":
    manager = SystemManager()
    manager.run_full_system()
