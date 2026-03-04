#!/usr/bin/env python3
"""
FledgePOWER Gateway - Integrated Application
Combines IED bridge functionality with Web UI
"""

import sys
import time
import json
import socket
import logging
import threading
import os
from datetime import datetime
import paho.mqtt.client as mqtt
from flask import Flask, render_template, jsonify
import requests

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Configuration
IED_HOST = os.getenv('IED_ADDRESS', 'ied-simulator')
IED_PORT = int(os.getenv('IED_PORT', '10102'))
MQTT_BROKER = os.getenv('MQTT_BROKER', 'mosquitto')
MQTT_PORT = int(os.getenv('MQTT_PORT', '1883'))
MQTT_TOPIC = 'fledge/substation'
FLEDGE_API = os.getenv('FLEDGE_API', 'http://fledge:8081')
FLEDGE_ASSET_NAME = 'substation_data'

# Global state
gateway_state = {
    'status': 'starting',
    'ied_connected': False,
    'mqtt_connected': False,
    'ied_host': IED_HOST,
    'ied_port': IED_PORT,
    'mqtt_broker': MQTT_BROKER,
    'mqtt_port': MQTT_PORT,
    'last_data': None,
    'messages_sent': 0,
    'start_time': time.time(),
    'last_update': None,
    'errors': []
}

# Flask app
app = Flask(__name__, template_folder='/usr/local/fledge/web_ui/templates')

@app.route('/')
def index():
    """Main dashboard page"""
    return render_template('index.html')

@app.route('/api/status')
def api_status():
    """API endpoint for gateway status"""
    uptime = int(time.time() - gateway_state['start_time'])
    hours = uptime // 3600
    minutes = (uptime % 3600) // 60
    seconds = uptime % 60

    return jsonify({
        'status': gateway_state['status'],
        'ied': {
            'connected': gateway_state['ied_connected'],
            'host': gateway_state['ied_host'],
            'port': gateway_state['ied_port']
        },
        'mqtt': {
            'connected': gateway_state['mqtt_connected'],
            'broker': gateway_state['mqtt_broker'],
            'port': gateway_state['mqtt_port']
        },
        'statistics': {
            'messages_sent': gateway_state['messages_sent'],
            'uptime': f"{hours:02d}:{minutes:02d}:{seconds:02d}",
            'last_update': gateway_state['last_update']
        },
        'last_data': gateway_state['last_data'],
        'errors': gateway_state['errors'][-10:]
    })

@app.route('/api/data')
def api_data():
    """API endpoint for latest IED data"""
    if gateway_state['last_data']:
        return jsonify(gateway_state['last_data'])
    else:
        return jsonify({'error': 'No data available'}), 404


class FledgeBridge:
    """IEC 61850 to MQTT Bridge"""

    def __init__(self):
        self.ied_socket = None
        self.mqtt_client = None
        self.running = False

    def connect_ied(self):
        """Connect to IED Simulator"""
        try:
            logger.info(f'Connecting to IED at {IED_HOST}:{IED_PORT}')
            self.ied_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.ied_socket.settimeout(10.0)
            self.ied_socket.connect((IED_HOST, IED_PORT))

            # Receive welcome
            data = self.ied_socket.recv(4096)
            welcome = json.loads(data.decode('utf-8'))
            logger.info(f'Connected to IED: {welcome.get("ied_name", "Unknown")}')
            gateway_state['ied_connected'] = True
            return True
        except Exception as e:
            logger.error(f'Failed to connect to IED: {e}')
            gateway_state['ied_connected'] = False
            gateway_state['errors'].append(f'IED connection failed: {e}')
            return False

    def connect_mqtt(self):
        """Connect to MQTT broker"""
        try:
            logger.info(f'Connecting to MQTT broker at {MQTT_BROKER}:{MQTT_PORT}')
            self.mqtt_client = mqtt.Client(client_id='fledgepower-gateway')
            self.mqtt_client.on_connect = self._on_mqtt_connect
            self.mqtt_client.on_disconnect = self._on_mqtt_disconnect
            self.mqtt_client.connect(MQTT_BROKER, MQTT_PORT, 60)
            self.mqtt_client.loop_start()
            return True
        except Exception as e:
            logger.error(f'Failed to connect to MQTT: {e}')
            gateway_state['mqtt_connected'] = False
            gateway_state['errors'].append(f'MQTT connection failed: {e}')
            return False

    def _on_mqtt_connect(self, client, userdata, flags, rc):
        """MQTT connection callback"""
        logger.info(f'Connected to MQTT broker (rc={rc})')
        gateway_state['mqtt_connected'] = True

    def _on_mqtt_disconnect(self, client, userdata, rc):
        """MQTT disconnection callback"""
        logger.warning(f'Disconnected from MQTT broker (rc={rc})')
        gateway_state['mqtt_connected'] = False

    def send_to_fledge(self, data):
        """Send data to Fledge API"""
        try:
            # Extract readings from IED data structure
            readings = {}

            # Get logical device data if available
            logical_devices = data.get('logical_devices', [])
            if logical_devices and len(logical_devices) > 0:
                logical_nodes = logical_devices[0].get('logical_nodes', [])
                for ln in logical_nodes:
                    data_objects = ln.get('data_objects', [])
                    for do in data_objects:
                        do_name = do.get('name', '')
                        values = do.get('values', {})
                        # Flatten values with object name prefix
                        for key, value in values.items():
                            reading_name = f"{do_name}_{key}".replace('.', '_')
                            readings[reading_name] = value

            # Add basic metadata
            readings['ied_name'] = data.get('ied_name', 'unknown')

            # Prepare Fledge asset payload
            fledge_payload = {
                "timestamp": data.get('timestamp', datetime.now().isoformat()),
                "asset": FLEDGE_ASSET_NAME,
                "readings": readings
            }

            # Send to Fledge
            url = f"{FLEDGE_API}/fledge/asset"
            response = requests.post(url, json=fledge_payload, timeout=2)

            if response.status_code == 200:
                logger.info(f'Sent data to Fledge API (asset: {FLEDGE_ASSET_NAME})')
                return True
            else:
                logger.warning(f'Fledge API returned status {response.status_code}')
                return False

        except Exception as e:
            logger.error(f'Error sending to Fledge API: {e}')
            gateway_state['errors'].append(f'Fledge API error: {e}')
            return False

    def poll_and_publish(self):
        """Poll IED and publish to MQTT and Fledge"""
        try:
            # Request data from IED
            request = json.dumps({'type': 'get_data'}) + '\n'
            self.ied_socket.sendall(request.encode('utf-8'))

            # Receive response
            buffer = b''
            while b'\n' not in buffer:
                chunk = self.ied_socket.recv(4096)
                if not chunk:
                    break
                buffer += chunk

            if buffer:
                # Parse only the first JSON object (up to first newline)
                line = buffer.split(b'\n')[0]
                response = json.loads(line.decode('utf-8'))
                if response.get('type') == 'data':
                    data = response.get('data', {})

                    # Update state
                    gateway_state['last_data'] = data
                    gateway_state['last_update'] = datetime.now().isoformat()

                    # Publish to MQTT
                    topic = f'{MQTT_TOPIC}/{data.get("ied_name", "unknown")}'
                    payload = json.dumps(data)
                    result = self.mqtt_client.publish(topic, payload, qos=1)

                    if result.rc == mqtt.MQTT_ERR_SUCCESS:
                        gateway_state['messages_sent'] += 1
                        logger.info(f'Published data to {topic}')
                    else:
                        logger.error(f'Failed to publish (rc={result.rc})')
                        gateway_state['errors'].append(f'MQTT publish failed: rc={result.rc}')

                    # Fledge will receive data via MQTT South plugin
                    # self.send_to_fledge(data)

        except Exception as e:
            logger.error(f'Error in poll_and_publish: {e}')
            gateway_state['errors'].append(f'Poll error: {e}')
            raise

    def run(self):
        """Run the bridge"""
        logger.info('Starting FledgePOWER Bridge...')
        gateway_state['status'] = 'connecting'

        # Connect to IED
        if not self.connect_ied():
            logger.error('Failed to start: IED connection failed')
            gateway_state['status'] = 'error'
            return

        # Connect to MQTT
        if not self.connect_mqtt():
            logger.error('Failed to start: MQTT connection failed')
            gateway_state['status'] = 'error'
            return

        # Wait for MQTT connection
        time.sleep(2)

        logger.info('Bridge running, polling every 1 second...')
        gateway_state['status'] = 'running'
        self.running = True

        try:
            while self.running:
                self.poll_and_publish()
                time.sleep(1)
        except KeyboardInterrupt:
            logger.info('Shutting down...')
        except Exception as e:
            logger.error(f'Fatal error: {e}')
            gateway_state['status'] = 'error'
            gateway_state['errors'].append(f'Fatal error: {e}')
        finally:
            if self.ied_socket:
                self.ied_socket.close()
            if self.mqtt_client:
                self.mqtt_client.loop_stop()
                self.mqtt_client.disconnect()


def run_web_ui():
    """Run Flask web server"""
    logger.info('Starting Web UI on port 8081...')
    app.run(host='0.0.0.0', port=8081, debug=False, use_reloader=False)


def main():
    """Main entry point"""
    logger.info('============================================')
    logger.info('FledgePOWER Gateway Starting')
    logger.info('============================================')
    logger.info('Configuration:')
    logger.info(f'  - IED Address: {IED_HOST}')
    logger.info(f'  - IED Port: {IED_PORT}')
    logger.info(f'  - MQTT Broker: {MQTT_BROKER}')
    logger.info(f'  - MQTT Port: {MQTT_PORT}')
    logger.info(f'  - Web UI: http://0.0.0.0:8081')
    logger.info('============================================')

    # Start Web UI in separate thread
    web_thread = threading.Thread(target=run_web_ui, daemon=True)
    web_thread.start()

    # Give Web UI time to start
    time.sleep(2)

    # Run bridge in main thread
    bridge = FledgeBridge()
    bridge.run()


if __name__ == '__main__':
    main()
