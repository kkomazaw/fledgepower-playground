"""
IED Simulator Data Generator

Generates realistic electrical measurement data based on IEC 61850 data model.
"""

import time
import math
import random
from datetime import datetime
from typing import Dict, Any, List
import logging

logger = logging.getLogger(__name__)


class DataGenerator:
    """Generates electrical measurement data for IED simulation"""

    def __init__(self, config):
        """
        Initialize data generator

        Args:
            config: Configuration object
        """
        self.config = config
        self.simulation_config = config.simulation_config
        self.start_time = time.time()

        # Initialize state
        self.state = {}
        self._initialize_state()

    def _initialize_state(self):
        """Initialize internal state for data objects"""
        for ld in self.config.logical_devices:
            for ln in ld['logical_nodes']:
                for do in ln['data_objects']:
                    key = f"{ld['name']}/{ln['name']}.{do['name']}"

                    if do['type'] == 'energy':
                        self.state[key] = do.get('initial_value', 0.0)
                    elif do['type'] == 'counter':
                        self.state[key] = do.get('initial_value', 0)
                    elif do['type'] == 'behavior' or do['type'] == 'position':
                        self.state[key] = do.get('initial_value', 1)

    def get_current_hour(self) -> int:
        """Get current hour (0-23)"""
        return datetime.now().hour

    def get_load_factor(self) -> float:
        """
        Calculate load factor based on time of day

        Returns:
            Load factor multiplier (0.7 - 1.3)
        """
        load_curve = self.simulation_config.get('load_curve', {})

        if not load_curve.get('enabled', False):
            return 1.0

        current_hour = self.get_current_hour()
        peak_hours = load_curve.get('peak_hours', [])

        if current_hour in peak_hours:
            return load_curve.get('peak_factor', 1.3)
        else:
            return load_curve.get('off_peak_factor', 0.7)

    def generate_voltage(self, config: Dict[str, Any]) -> Dict[str, float]:
        """
        Generate three-phase voltage data

        Args:
            config: Voltage data object configuration

        Returns:
            Dict with phase voltages
        """
        nominal = config.get('nominal', 6600.0)
        variance = config.get('variance', 300.0)
        noise = config.get('noise', 50.0)

        # Time-based sinusoidal variation
        elapsed = time.time() - self.start_time
        wave = math.sin(elapsed * 0.1) * variance

        # Generate three-phase voltages with 120-degree phase shift
        voltages = {}
        for i, phase in enumerate(['A', 'B', 'C']):
            phase_shift = (2 * math.pi / 3) * i
            phase_wave = math.sin(elapsed * 0.1 + phase_shift) * variance
            phase_noise = random.uniform(-noise, noise)
            voltages[f'phsA' if phase == 'A' else f'phs{phase}'] = round(
                nominal + phase_wave + phase_noise, 1
            )

        return voltages

    def generate_current(self, config: Dict[str, Any]) -> Dict[str, float]:
        """
        Generate three-phase current data

        Args:
            config: Current data object configuration

        Returns:
            Dict with phase currents
        """
        base = config.get('base', 100.0)
        min_val = config.get('min', 50.0)
        max_val = config.get('max', 150.0)
        noise = config.get('noise', 10.0)

        # Apply load factor
        load_factor = self.get_load_factor()
        target = base * load_factor

        # Ensure within bounds
        target = max(min_val, min(max_val, target))

        # Generate three-phase currents
        currents = {}
        for phase in ['A', 'B', 'C']:
            phase_noise = random.uniform(-noise, noise)
            current = round(target + phase_noise, 1)
            currents[f'phsA' if phase == 'A' else f'phs{phase}'] = max(0, current)

        return currents

    def generate_power(self, voltage_data: Dict[str, float],
                       current_data: Dict[str, float],
                       config: Dict[str, Any]) -> float:
        """
        Calculate three-phase power

        Args:
            voltage_data: Phase voltages
            current_data: Phase currents
            config: Power data object configuration

        Returns:
            Total active power in Watts
        """
        power_factor = config.get('power_factor', 0.95)

        # Calculate average voltage and current
        avg_voltage = sum(voltage_data.values()) / len(voltage_data)
        avg_current = sum(current_data.values()) / len(current_data)

        # Three-phase power: P = sqrt(3) * V * I * cos(φ)
        power = math.sqrt(3) * avg_voltage * avg_current * power_factor

        return round(power, 1)

    def generate_data(self) -> Dict[str, Any]:
        """
        Generate complete dataset for all data objects

        Returns:
            Dictionary with all current measurement values
        """
        data = {
            'timestamp': datetime.utcnow().isoformat() + 'Z',
            'ied_name': self.config.ied_name,
            'logical_devices': []
        }

        for ld in self.config.logical_devices:
            ld_data = {
                'name': ld['name'],
                'logical_nodes': []
            }

            # Store voltage and current for power calculation
            voltage_data = None
            current_data = None

            for ln in ld['logical_nodes']:
                ln_data = {
                    'name': ln['name'],
                    'class': ln.get('class', ''),
                    'data_objects': []
                }

                for do in ln['data_objects']:
                    do_data = {
                        'name': do['name'],
                        'type': do['type'],
                        'fc': do.get('fc', 'MX'),
                        'quality': 'GOOD'
                    }

                    # Generate values based on type
                    if do['type'] == 'voltage':
                        values = self.generate_voltage(do)
                        do_data['values'] = values
                        voltage_data = values

                    elif do['type'] == 'current':
                        values = self.generate_current(do)
                        do_data['values'] = values
                        current_data = values

                    elif do['type'] == 'power':
                        if voltage_data and current_data:
                            power = self.generate_power(voltage_data, current_data, do)
                            do_data['value'] = power
                        else:
                            do_data['value'] = 0.0

                    elif do['type'] == 'energy':
                        # Increment energy meter
                        key = f"{ld['name']}/{ln['name']}.{do['name']}"
                        increment = do.get('increment_rate', 1.0) * self.config.update_interval
                        self.state[key] = self.state.get(key, 0.0) + increment
                        do_data['value'] = round(self.state[key], 2)

                    elif do['type'] == 'counter':
                        key = f"{ld['name']}/{ln['name']}.{do['name']}"
                        do_data['value'] = self.state.get(key, 0)

                    elif do['type'] == 'position':
                        key = f"{ld['name']}/{ln['name']}.{do['name']}"
                        do_data['value'] = self.state.get(key, 1)

                    elif do['type'] == 'behavior':
                        key = f"{ld['name']}/{ln['name']}.{do['name']}"
                        do_data['value'] = self.state.get(key, 1)

                    ln_data['data_objects'].append(do_data)

                ld_data['logical_nodes'].append(ln_data)

            data['logical_devices'].append(ld_data)

        return data

    def get_summary(self, data: Dict[str, Any]) -> str:
        """
        Get human-readable summary of current data

        Args:
            data: Generated data dictionary

        Returns:
            Summary string
        """
        summary = []

        for ld in data['logical_devices']:
            for ln in ld['logical_nodes']:
                for do in ln['data_objects']:
                    if do['type'] == 'voltage':
                        voltages = do['values']
                        avg_v = sum(voltages.values()) / len(voltages)
                        summary.append(f"Voltage: {avg_v:.1f}V")

                    elif do['type'] == 'current':
                        currents = do['values']
                        avg_i = sum(currents.values()) / len(currents)
                        summary.append(f"Current: {avg_i:.1f}A")

                    elif do['type'] == 'power':
                        summary.append(f"Power: {do['value']:.1f}W")

        return " | ".join(summary) if summary else "No data"
