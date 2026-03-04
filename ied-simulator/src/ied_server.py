"""
IED Simulator Server

Simplified IEC 61850 MMS-like server using JSON over TCP.
Note: This is a simplified implementation for demonstration purposes.
For production use, consider using libiec61850.
"""

import socket
import json
import threading
import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)


class IEDServer:
    """
    Simplified IEC 61850 MMS Server

    This implementation uses JSON over TCP instead of the full MMS protocol.
    Clients can connect and receive periodic data updates.
    """

    def __init__(self, config, data_generator):
        """
        Initialize IED Server

        Args:
            config: Configuration object
            data_generator: DataGenerator instance
        """
        self.config = config
        self.data_generator = data_generator
        self.host = config.server_host
        self.port = config.server_port
        self.running = False
        self.server_socket = None
        self.clients = []
        self.clients_lock = threading.Lock()

    def start(self):
        """Start the IED server"""
        logger.info(f"Starting IED Server on {self.host}:{self.port}")

        try:
            self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.server_socket.bind((self.host, self.port))
            self.server_socket.listen(5)
            self.running = True

            logger.info(f"IED Server listening on {self.host}:{self.port}")

            # Start accepting connections in a separate thread
            accept_thread = threading.Thread(target=self._accept_connections, daemon=True)
            accept_thread.start()

            return True

        except Exception as e:
            logger.error(f"Failed to start IED Server: {e}")
            return False

    def _accept_connections(self):
        """Accept incoming client connections"""
        while self.running:
            try:
                self.server_socket.settimeout(1.0)
                client_socket, address = self.server_socket.accept()
                logger.info(f"Client connected from {address}")

                with self.clients_lock:
                    self.clients.append({
                        'socket': client_socket,
                        'address': address,
                        'active': True
                    })

                # Handle client in separate thread
                client_thread = threading.Thread(
                    target=self._handle_client,
                    args=(client_socket, address),
                    daemon=True
                )
                client_thread.start()

            except socket.timeout:
                continue
            except Exception as e:
                if self.running:
                    logger.error(f"Error accepting connection: {e}")

    def _handle_client(self, client_socket: socket.socket, address: tuple):
        """
        Handle individual client connection

        Args:
            client_socket: Client socket
            address: Client address tuple
        """
        try:
            # Send welcome message
            welcome = {
                'type': 'welcome',
                'ied_name': self.config.ied_name,
                'message': 'IED Simulator - JSON over TCP'
            }
            self._send_message(client_socket, welcome)

            # Keep connection open for receiving requests
            while self.running:
                client_socket.settimeout(5.0)
                try:
                    data = client_socket.recv(1024)
                    if not data:
                        break

                    # Process request
                    request = json.loads(data.decode('utf-8'))
                    response = self._process_request(request)
                    self._send_message(client_socket, response)

                except socket.timeout:
                    continue
                except json.JSONDecodeError:
                    error_msg = {'type': 'error', 'message': 'Invalid JSON'}
                    self._send_message(client_socket, error_msg)
                except Exception as e:
                    logger.error(f"Error handling client request: {e}")
                    break

        except Exception as e:
            logger.error(f"Client handler error for {address}: {e}")
        finally:
            logger.info(f"Client disconnected: {address}")
            client_socket.close()
            self._remove_client(client_socket)

    def _process_request(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process client request

        Args:
            request: Request dictionary

        Returns:
            Response dictionary
        """
        req_type = request.get('type', 'unknown')

        if req_type == 'get_data':
            # Return current data
            data = self.data_generator.generate_data()
            return {
                'type': 'data',
                'data': data
            }

        elif req_type == 'get_model':
            # Return IED data model
            return {
                'type': 'model',
                'ied_name': self.config.ied_name,
                'logical_devices': self.config.logical_devices
            }

        elif req_type == 'ping':
            return {
                'type': 'pong',
                'timestamp': self.data_generator.generate_data()['timestamp']
            }

        else:
            return {
                'type': 'error',
                'message': f'Unknown request type: {req_type}'
            }

    def _send_message(self, client_socket: socket.socket, message: Dict[str, Any]):
        """
        Send JSON message to client

        Args:
            client_socket: Client socket
            message: Message dictionary
        """
        try:
            json_data = json.dumps(message) + '\n'
            client_socket.sendall(json_data.encode('utf-8'))
        except Exception as e:
            logger.error(f"Error sending message: {e}")

    def _remove_client(self, client_socket: socket.socket):
        """
        Remove client from list

        Args:
            client_socket: Client socket to remove
        """
        with self.clients_lock:
            self.clients = [c for c in self.clients if c['socket'] != client_socket]

    def broadcast_data(self, data: Dict[str, Any]):
        """
        Broadcast data to all connected clients

        Args:
            data: Data dictionary to broadcast
        """
        message = {
            'type': 'update',
            'data': data
        }

        with self.clients_lock:
            for client in self.clients[:]:  # Copy list to avoid modification during iteration
                try:
                    self._send_message(client['socket'], message)
                except Exception as e:
                    logger.error(f"Error broadcasting to client {client['address']}: {e}")
                    # Remove failed client
                    try:
                        client['socket'].close()
                    except:
                        pass
                    self.clients.remove(client)

    def get_client_count(self) -> int:
        """Get number of connected clients"""
        with self.clients_lock:
            return len(self.clients)

    def stop(self):
        """Stop the IED server"""
        logger.info("Stopping IED Server...")
        self.running = False

        # Close all client connections
        with self.clients_lock:
            for client in self.clients:
                try:
                    client['socket'].close()
                except:
                    pass
            self.clients.clear()

        # Close server socket
        if self.server_socket:
            try:
                self.server_socket.close()
            except:
                pass

        logger.info("IED Server stopped")
