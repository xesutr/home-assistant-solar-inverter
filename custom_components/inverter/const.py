"""Constants for the Solar Inverter integration."""

from typing import Final

DOMAIN: Final = "inverter"

# Configuration Keys
CONF_PORT: Final = "port"
CONF_BAUDRATE: Final = "baudrate"

# Default Values
DEFAULT_PORT: Final = (
    "/dev/serial/by-id/usb-Prolific_Technology_Inc._USB-Serial_Controller-if00-port0"
)
DEFAULT_BAUDRATE: Final = 2400
DEFAULT_SCAN_INTERVAL: Final = 10  # Seconds between polling intervals

# Sensor Key Definitions: (Name, Unit, DeviceClass, StateClass)
SENSOR_TYPES: dict[str, tuple[str, str | None, str | None, str | None]] = {
    "ac_input_voltage": ("AC Input Voltage", "V", "voltage", "measurement"),
    "ac_input_frequency": (
        "AC Input Frequency",
        "Hz",
        "frequency",
        "measurement",
    ),
    "ac_output_voltage": ("AC Output Voltage", "V", "voltage", "measurement"),
    "ac_output_frequency": (
        "AC Output Frequency",
        "Hz",
        "frequency",
        "measurement",
    ),
    "ac_output_apparent_power": (
        "AC Output Apparent Power",
        "VA",
        "apparent_power",
        "measurement",
    ),
    "ac_output_active_power": (
        "AC Output Active Power",
        "W",
        "power",
        "measurement",
    ),
    "ac_output_load": ("AC Output Load", "%", None, "measurement"),
    "bus_voltage": ("Bus Voltage", "V", "voltage", "measurement"),
    "battery_voltage": ("Battery Voltage", "V", "voltage", "measurement"),
    "battery_capacity": ("Battery Capacity", "%", "battery", "measurement"),
    "battery_charging_current": (
        "Battery Charging Current",
        "A",
        "current",
        "measurement",
    ),
    "battery_discharge_current": (
        "Battery Discharge Current",
        "A",
        "current",
        "measurement",
    ),
    "inverter_heat_sink_temperature": (
        "Heat Sink Temperature",
        "°C",
        "temperature",
        "measurement",
    ),
    "pv1_input_current": ("PV1 Input Current", "A", "current", "measurement"),
    "pv1_input_voltage": ("PV1 Input Voltage", "V", "voltage", "measurement"),
    "pv1_charging_power": ("PV1 Charging Power", "W", "power", "measurement"),
    "battery_voltage_from_scc": (
        "SCC Battery Voltage",
        "V",
        "voltage",
        "measurement",
    ),
    # Binary Status Flags
    "is_load_on": ("Load Status", None, None, None),
    "is_battery_voltage_to_steady_while_charging": (
        "Battery Charging Stability",
        None,
        None,
        None,
    ),
    "is_charging_on": ("Charging Status", None, None, None),
    "is_scc_charging_on": ("SCC Charging Status", None, None, None),
    "is_ac_charging_on": ("AC Charging Status", None, None, None),
    "is_charging_to_float": ("Float Charging Mode", None, None, None),
    "is_switched_on": ("Inverter Power Status", None, None, None),
    # Dual MPPT Sensors
    "pv2_input_current": ("PV2 Input Current", "A", "current", "measurement"),
    "pv2_input_voltage": ("PV2 Input Voltage", "V", "voltage", "measurement"),
    "pv2_charging_power": ("PV2 Charging Power", "W", "power", "measurement"),
    "pv_total_charging_power": (
        "PV Total Charging Power",
        "W",
        "power",
        "measurement",
    ),
    # Hardware Energy Generation Counters (from HGEN)
    "daily_energy_generation": (
        "Daily Solar Generation",
        "kWh",
        "energy",
        "total_increasing",
    ),
    "monthly_energy_generation": (
        "Monthly Solar Generation",
        "kWh",
        "energy",
        "total_increasing",
    ),
    "yearly_energy_generation": (
        "Yearly Solar Generation",
        "kWh",
        "energy",
        "total_increasing",
    ),
    "total_energy_generation": (
        "Total Lifetime Solar Generation",
        "kWh",
        "energy",
        "total_increasing",
    ),
    # Calculated Battery Counters
    "battery_charge_kwh": (
        "Battery Total Charge Counter",
        "kWh",
        "energy",
        "total_increasing",
    ),
    "battery_discharge_kwh": (
        "Battery Total Discharge Counter",
        "kWh",
        "energy",
        "total_increasing",
    ),
}
