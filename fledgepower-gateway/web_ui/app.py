#!/usr/bin/env python3
"""
FledgePOWER Gateway Web UI
Simple Flask-based management interface
"""

from flask import Flask, render_template, jsonify
import json
import time
from datetime import datetime
import threading
import os

app = Flask(__name__)

# Global state shared with bridge
gateway_state = {
    'status': 'starting',
    'ied_connected': False,
    'mqtt_connected': False,
    'ied_host': os.getenv('IED_ADDRESS', 'ied-simulator'),
    'ied_port': os.getenv('IED_PORT', '10102'),
    'mqtt_broker': os.getenv('MQTT_BROKER', 'mosquitto'),
    'mqtt_port': os.getenv('MQTT_PORT', '1883'),
    'last_data': None,
    'messages_sent': 0,
    'start_time': time.time(),
    'last_update': None,
    'errors': []
}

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
        'errors': gateway_state['errors'][-10:]  # Last 10 errors
    })

@app.route('/api/data')
def api_data():
    """API endpoint for latest IED data"""
    if gateway_state['last_data']:
        return jsonify(gateway_state['last_data'])
    else:
        return jsonify({'error': 'No data available'}), 404

def run_web_ui():
    """Run Flask web server"""
    app.run(host='0.0.0.0', port=8081, debug=False, use_reloader=False)

if __name__ == '__main__':
    run_web_ui()
