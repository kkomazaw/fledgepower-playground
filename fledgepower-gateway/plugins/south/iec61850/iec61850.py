"""
Fledge South Plugin for IED Simulator (IEC 61850-like)

Connects to IED Simulator and retrieves measurement data.
"""

import copy
import logging
import socket
import json
from datetime import datetime, timezone

from fledge.common import logger
from fledge.plugins.common import utils
from fledge.services.south import exceptions

__author__ = "FledgePOWER Playground"
__copyright__ = "Copyright (c) 2024"
__license__ = "Apache 2.0"
__version__ = "${VERSION}"

_DEFAULT_CONFIG = {
    'plugin': {
        'description': 'IEC 61850 South Plugin for IED Simulator',
        'type': 'string',
        'default': 'iec61850',
        'readonly': 'true'
    },
    'assetName': {
        'description': 'Asset name',
        'type': 'string',
        'default': 'IED_SUBSTATION',
        'order': '1',
        'displayName': 'Asset Name'
    },
    'address': {
        'description': 'IED Simulator address',
        'type': 'string',
        'default': 'ied-simulator',
        'order': '2',
        'displayName': 'IED Address'
    },
    'port': {
        'description': 'IED Simulator port',
        'type': 'integer',
        'default': '102',
        'order': '3',
        'displayName': 'IED Port'
    },
    'pollInterval': {
        'description': 'Polling interval in milliseconds',
        'type': 'integer',
        'default': '1000',
        'order': '4',
        'displayName': 'Poll Interval (ms)'
    }
}

_LOGGER = logger.setup(__name__, level=logging.INFO)


def plugin_info():
    """Return plugin information"""
    return {
        'name': 'iec61850',
        'version': '1.0.0',
        'mode': 'poll',
        'type': 'south',
        'interface': '1.0',
        'config': _DEFAULT_CONFIG
    }


def plugin_init(config):
    """
    Initialize the plugin

    Args:
        config: Plugin configuration

    Returns:
        handle: Plugin handle
    """
    _LOGGER.info('IEC 61850 South Plugin initialized')

    handle = copy.deepcopy(config)
    handle['socket'] = None
    handle['connected'] = False

    return handle


def plugin_poll(handle):
    """
    Poll for data from IED

    Args:
        handle: Plugin handle

    Returns:
        readings: List of readings
    """
    asset_name = handle['assetName']['value']
    address = handle['address']['value']
    port = int(handle['port']['value'])

    readings = []

    try:
        # Connect if not connected
        if not handle['connected']:
            _connect(handle, address, port)

        # Request data
        request = {'type': 'get_data'}
        _send_message(handle['socket'], request)

        # Receive response
        response = _receive_message(handle['socket'])

        if response and response.get('type') == 'data':
            data = response.get('data', {})

            # Convert IED data to Fledge readings
            readings = _convert_to_readings(asset_name, data)

    except Exception as e:
        _LOGGER.error(f'Error polling IED: {e}')
        handle['connected'] = False
        if handle['socket']:
            try:
                handle['socket'].close()
            except:
                pass
            handle['socket'] = None

    return readings


def _connect(handle, address, port):
    """Connect to IED Simulator"""
    try:
        _LOGGER.info(f'Connecting to IED at {address}:{port}')

        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(5.0)
        sock.connect((address, port))

        handle['socket'] = sock
        handle['connected'] = True

        # Receive welcome message
        welcome = _receive_message(sock)
        _LOGGER.info(f'Connected to IED: {welcome.get("ied_name", "Unknown")}')

    except Exception as e:
        _LOGGER.error(f'Failed to connect to IED: {e}')
        handle['connected'] = False
        raise


def _send_message(sock, message):
    """Send JSON message to IED"""
    json_data = json.dumps(message) + '\n'
    sock.sendall(json_data.encode('utf-8'))


def _receive_message(sock):
    """Receive JSON message from IED"""
    buffer = b''
    while b'\n' not in buffer:
        chunk = sock.recv(4096)
        if not chunk:
            break
        buffer += chunk

    if buffer:
        return json.loads(buffer.decode('utf-8'))
    return None


def _convert_to_readings(asset_name, ied_data):
    """
    Convert IED data to Fledge readings format

    Args:
        asset_name: Asset name
        ied_data: IED data dictionary

    Returns:
        List of Fledge readings
    """
    readings = []

    # Extract timestamp
    timestamp = ied_data.get('timestamp', datetime.now(timezone.utc).isoformat())

    for ld in ied_data.get('logical_devices', []):
        for ln in ld.get('logical_nodes', []):
            # Create reading for each logical node
            reading_data = {}

            for do in ln.get('data_objects', []):
                do_name = do['name']
                do_type = do['type']

                # Handle different data types
                if 'values' in do:
                    # Multi-phase values (voltage, current)
                    for phase, value in do['values'].items():
                        key = f"{do_name}_{phase}"
                        reading_data[key] = value

                elif 'value' in do:
                    # Single value
                    reading_data[do_name] = do['value']

            # Create reading if we have data
            if reading_data:
                reading = {
                    'asset': f"{asset_name}_{ln['name']}",
                    'timestamp': timestamp,
                    'readings': reading_data
                }
                readings.append(reading)

    return readings


def plugin_reconfigure(handle, new_config):
    """
    Reconfigure the plugin

    Args:
        handle: Plugin handle
        new_config: New configuration

    Returns:
        new_handle: New plugin handle
    """
    _LOGGER.info('IEC 61850 South Plugin reconfigured')

    # Close existing connection
    plugin_shutdown(handle)

    # Re-initialize with new config
    new_handle = plugin_init(new_config)

    return new_handle


def plugin_shutdown(handle):
    """
    Shutdown the plugin

    Args:
        handle: Plugin handle
    """
    _LOGGER.info('IEC 61850 South Plugin shutting down')

    if handle['socket']:
        try:
            handle['socket'].close()
        except:
            pass
        handle['socket'] = None

    handle['connected'] = False

    return handle
