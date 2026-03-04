"""
IED Simulator Main Entry Point

Simulates an IEC 61850 compliant IED (Intelligent Electronic Device)
for substation automation testing.
"""

import sys
import time
import signal
import logging
from pathlib import Path

# Add src directory to path
sys.path.insert(0, str(Path(__file__).parent))

from config import Config
from data_generator import DataGenerator
from ied_server import IEDServer


# Configure logging
def setup_logging():
    """Setup logging configuration"""
    log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    logging.basicConfig(
        level=logging.INFO,
        format=log_format,
        handlers=[
            logging.StreamHandler(sys.stdout)
        ]
    )


logger = logging.getLogger(__name__)


class IEDSimulator:
    """Main IED Simulator application"""

    def __init__(self, config_path: str = None):
        """
        Initialize IED Simulator

        Args:
            config_path: Path to configuration file
        """
        self.config = Config(config_path)
        self.data_generator = DataGenerator(self.config)
        self.server = IEDServer(self.config, self.data_generator)
        self.running = False

        # Setup signal handlers
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)

    def _signal_handler(self, signum, frame):
        """Handle shutdown signals"""
        logger.info(f"Received signal {signum}, shutting down...")
        self.stop()

    def start(self):
        """Start the IED simulator"""
        logger.info("=" * 60)
        logger.info("IED Simulator Starting")
        logger.info("=" * 60)
        logger.info(f"IED Name: {self.config.ied_name}")
        logger.info(f"Server: {self.config.server_host}:{self.config.server_port}")
        logger.info(f"Update Interval: {self.config.update_interval}s")
        logger.info("=" * 60)

        # Start server
        if not self.server.start():
            logger.error("Failed to start server")
            return False

        self.running = True

        # Main loop: generate and broadcast data
        try:
            iteration = 0
            while self.running:
                iteration += 1

                # Generate data
                data = self.data_generator.generate_data()

                # Broadcast to connected clients
                if self.server.get_client_count() > 0:
                    self.server.broadcast_data(data)

                # Log summary
                if iteration % 10 == 0:  # Log every 10 iterations
                    summary = self.data_generator.get_summary(data)
                    client_count = self.server.get_client_count()
                    logger.info(f"[{iteration}] Clients: {client_count} | {summary}")

                # Wait for next update
                time.sleep(self.config.update_interval)

        except KeyboardInterrupt:
            logger.info("Keyboard interrupt received")
        except Exception as e:
            logger.error(f"Error in main loop: {e}", exc_info=True)
        finally:
            self.stop()

        return True

    def stop(self):
        """Stop the IED simulator"""
        if not self.running:
            return

        logger.info("Stopping IED Simulator...")
        self.running = False

        # Stop server
        self.server.stop()

        logger.info("IED Simulator stopped")

    def run_once(self):
        """Generate and print data once (for testing)"""
        logger.info("Generating sample data...")
        data = self.data_generator.generate_data()

        import json
        print(json.dumps(data, indent=2))


def main():
    """Main entry point"""
    setup_logging()

    # Parse command line arguments
    import argparse
    parser = argparse.ArgumentParser(description='IED Simulator')
    parser.add_argument(
        '--config',
        type=str,
        help='Path to configuration file'
    )
    parser.add_argument(
        '--test',
        action='store_true',
        help='Generate sample data and exit'
    )
    parser.add_argument(
        '--version',
        action='version',
        version='IED Simulator v1.0.0'
    )

    args = parser.parse_args()

    # Create and run simulator
    try:
        simulator = IEDSimulator(config_path=args.config)

        if args.test:
            simulator.run_once()
        else:
            simulator.start()

    except FileNotFoundError as e:
        logger.error(f"Configuration error: {e}")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        sys.exit(1)


if __name__ == '__main__':
    main()
