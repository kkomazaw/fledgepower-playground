"""
IED Simulator Configuration Module

Loads and manages configuration from YAML file.
"""

import os
import yaml
from pathlib import Path
from typing import Dict, Any


class Config:
    """Configuration manager for IED Simulator"""

    def __init__(self, config_path: str = None):
        """
        Initialize configuration

        Args:
            config_path: Path to YAML configuration file
        """
        if config_path is None:
            # Default: config/ied_config.yaml
            base_dir = Path(__file__).parent.parent
            config_path = base_dir / "config" / "ied_config.yaml"

        self.config_path = Path(config_path)
        self.config = self._load_config()

    def _load_config(self) -> Dict[str, Any]:
        """Load configuration from YAML file"""
        if not self.config_path.exists():
            raise FileNotFoundError(f"Configuration file not found: {self.config_path}")

        with open(self.config_path, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)

        # Override with environment variables if present
        self._apply_env_overrides(config)

        return config

    def _apply_env_overrides(self, config: Dict[str, Any]) -> None:
        """Apply environment variable overrides"""
        # IED Name
        if 'IED_NAME' in os.environ:
            config['ied']['name'] = os.environ['IED_NAME']

        # Server host
        if 'SERVER_HOST' in os.environ:
            config['ied']['server']['host'] = os.environ['SERVER_HOST']

        # Server port
        if 'SERVER_PORT' in os.environ:
            config['ied']['server']['port'] = int(os.environ['SERVER_PORT'])

        # Update interval
        if 'UPDATE_INTERVAL' in os.environ:
            config['ied']['update']['interval'] = float(os.environ['UPDATE_INTERVAL'])

    @property
    def ied_name(self) -> str:
        """Get IED name"""
        return self.config['ied']['name']

    @property
    def server_host(self) -> str:
        """Get server host"""
        return self.config['ied']['server']['host']

    @property
    def server_port(self) -> int:
        """Get server port"""
        return self.config['ied']['server']['port']

    @property
    def update_interval(self) -> float:
        """Get update interval in seconds"""
        return self.config['ied']['update']['interval']

    @property
    def logical_devices(self) -> list:
        """Get logical devices configuration"""
        return self.config['ied']['logical_devices']

    @property
    def simulation_config(self) -> Dict[str, Any]:
        """Get simulation configuration"""
        return self.config.get('simulation', {})

    def get_logical_node(self, ld_name: str, ln_name: str) -> Dict[str, Any]:
        """
        Get logical node configuration

        Args:
            ld_name: Logical device name
            ln_name: Logical node name

        Returns:
            Logical node configuration dict
        """
        for ld in self.logical_devices:
            if ld['name'] == ld_name:
                for ln in ld['logical_nodes']:
                    if ln['name'] == ln_name:
                        return ln
        return None

    def __repr__(self) -> str:
        return f"Config(ied_name='{self.ied_name}', port={self.server_port})"
