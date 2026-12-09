"""The Solar Inverter integration."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
import logging
import time
from typing import Any

import serial

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
)

from .const import (
    CONF_BAUDRATE,
    CONF_PORT,
    DEFAULT_BAUDRATE,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)
PLATFORMS: list[Platform] = [Platform.SENSOR]

# RTC Senkronizasyon Periyodu (2 Saat = 7200 Saniye)
RTC_SYNC_INTERVAL_SECONDS = 7200


def calculate_crc(cmd: bytes) -> bytes:
    """Calculate CRC16 (XMODEM/PI30) with byte escaping for inverter commands."""
    crc = 0x0000
    for byte in cmd:
        da = ((crc >> 8) & 0xFF) >> 4
        crc = (crc << 4) & 0xFFFF
        crc ^= ((da ^ (byte >> 4)) & 0x0F) * 0x1021
        da = ((crc >> 8) & 0xFF) >> 4
        crc = (crc << 4) & 0xFFFF
        crc ^= ((da ^ (byte & 0x0F)) & 0x0F) * 0x1021

    crc_high = (crc >> 8) & 0xFF
    crc_low = crc & 0xFF

    if crc_high in (0x28, 0x0D, 0x0A):
        crc_high += 1
    if crc_low in (0x28, 0x0D, 0x0A):
        crc_low += 1

    return bytes([crc_high, crc_low])


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Solar Inverter from a config entry."""
    coordinator = InverterDataUpdateCoordinator(
        hass,
        port=entry.data[CONF_PORT],
        baudrate=entry.data.get(CONF_BAUDRATE, DEFAULT_BAUDRATE),
    )

    await coordinator.async_config_entry_first_refresh()

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    if unload_ok := await hass.config_entries.async_unload_platforms(
        entry, PLATFORMS
    ):
        hass.data[DOMAIN].pop(entry.entry_id)

    return unload_ok


class InverterDataUpdateCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Class to manage fetching data directly from the serial port."""

    def __init__(
        self,
        hass: HomeAssistant,
        port: str,
        baudrate: int,
    ) -> None:
        """Initialize the coordinator."""
        self.port = port
        self.baudrate = baudrate

        # 0.0 değeri sayesinde ilk veri çekiminde RTC anında güncellenir
        self._last_rtc_sync_time: float = 0.0

        # In-memory integral state for battery counters
        self._last_integral_time: float = time.time()
        self._total_battery_charge_kwh: float = 0.0
        self._total_battery_discharge_kwh: float = 0.0

        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=DEFAULT_SCAN_INTERVAL),
        )

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch data from inverter via executor thread to avoid blocking loop."""
        try:
            return await self.hass.async_add_executor_job(
                self._fetch_serial_data
            )
        except Exception as err:
            self._last_integral_time = time.time()
            raise UpdateFailed(
                f"Serial communication error: {err}"
            ) from err

    def _send_command(
        self, ser: serial.Serial, command_str: str, use_crc: bool = True
    ) -> str | None:
        """Send command (with or without CRC) and parse raw byte response safely."""
        try:
            cmd_bytes = command_str.encode("ascii")
            if use_crc:
                crc_bytes = calculate_crc(cmd_bytes)
                full_payload = cmd_bytes + crc_bytes + b"\r"
            else:
                full_payload = cmd_bytes + b"\r"

            ser.reset_input_buffer()
            ser.reset_output_buffer()

            ser.write(full_payload)

            raw_response = ser.read_until(b"\r")
            if not raw_response or len(raw_response) < 2:
                _LOGGER.debug(
                    "No valid response received for command: %s", command_str
                )
                return None

            clean_str = (
                raw_response.decode("ascii", errors="ignore").strip()
            )
            
            # Sadece parantez varsa temizle (^1 gibi yanıtları bozmaması için)
            if clean_str.startswith("("):
                clean_str = clean_str[1:]

            if use_crc and len(clean_str) >= 2:
                clean_str = clean_str[:-2]

            return clean_str.strip()
        except Exception as err:
            _LOGGER.warning(
                "Error executing command %s: %s", command_str, err
            )
            return None

    def _sync_inverter_rtc(self, ser: serial.Serial) -> None:
        """Sync Home Assistant current time to Inverter internal RTC via ^S???DAT command."""
        now_str = datetime.now().strftime("%y%m%d%H%M%S")  # YYMMDDHHMMSS
        # DAT ile tarih dizesi arasında boşluk YOK
        cmd_str = f"^S???DAT{now_str}"

        _LOGGER.info("Syncing Inverter RTC clock with Home Assistant time: %s", cmd_str)
        response = self._send_command(ser, cmd_str, use_crc=True)

        if response and "^1" in response:
            _LOGGER.info("Inverter RTC clock successfully synchronized.")
        else:
            _LOGGER.warning("Inverter RTC clock sync response unexpected: %s", response)

    def _fetch_serial_data(self) -> dict[str, Any]:
        """Synchronous reading process executed in thread pool."""
        results: dict[str, Any] = {}
        now = time.time()

        commands_to_run = [
            "QPIGS",
            "HPVB",
            "HGEN",
        ]

        raw_responses: dict[str, str | None] = {}

        with serial.Serial(
            port=self.port,
            baudrate=self.baudrate,
            timeout=2.0,
            bytesize=serial.EIGHTBITS,
            parity=serial.PARITY_NONE,
            stopbits=serial.STOPBITS_ONE,
        ) as ser:
            # --- RTC ZAMAN SENKRONİZASYONU KONTROLÜ (İlk açılışta + Her 2 saatte bir) ---
            if (now - self._last_rtc_sync_time) >= RTC_SYNC_INTERVAL_SECONDS:
                self._sync_inverter_rtc(ser)
                self._last_rtc_sync_time = now
                time.sleep(0.5)

            # --- NORMAL KOMUT SORGULARI ---
            for cmd in commands_to_run:
                use_crc = True if cmd == "QPIGS" else False
                raw_responses[cmd] = self._send_command(
                    ser, cmd, use_crc=use_crc
                )
                time.sleep(2.5)

        # --- 1. PARSE QPIGS ---
        qpigs_raw = raw_responses.get("QPIGS")
        if qpigs_raw:
            tokens = qpigs_raw.split(" ")
            if len(tokens) >= 16:
                results["ac_input_voltage"] = float(tokens[0])
                results["ac_input_frequency"] = float(tokens[1])
                results["ac_output_voltage"] = float(tokens[2])
                results["ac_output_frequency"] = float(tokens[3])
                results["ac_output_apparent_power"] = int(tokens[4])
                results["ac_output_active_power"] = int(tokens[5])
                results["ac_output_load"] = int(tokens[6])
                results["bus_voltage"] = float(tokens[7])
                results["battery_voltage"] = float(tokens[8])
                results["battery_charging_current"] = float(tokens[9])
                results["battery_capacity"] = int(tokens[10])
                results["inverter_heat_sink_temperature"] = int(tokens[11])
                results["pv1_input_current"] = float(tokens[12])
                results["pv1_input_voltage"] = float(tokens[13])
                results["battery_voltage_from_scc"] = float(tokens[14])
                results["battery_discharge_current"] = float(tokens[15])

                if len(tokens) > 16:
                    status_bits = tokens[16]
                    if len(status_bits) >= 8:
                        results["is_load_on"] = int(status_bits[0])
                        results[
                            "is_battery_voltage_to_steady_while_charging"
                        ] = int(status_bits[1])
                        results["is_charging_on"] = int(status_bits[2])
                        results["is_scc_charging_on"] = int(status_bits[3])
                        results["is_ac_charging_on"] = int(status_bits[4])
                        results["is_charging_to_float"] = int(status_bits[5])
                        results["is_switched_on"] = int(status_bits[7])

                pv1_v = results.get("pv1_input_voltage", 0.0)
                pv1_a = results.get("pv1_input_current", 0.0)
                results["pv1_charging_power"] = round(pv1_v * pv1_a, 2)

        # --- 2. PARSE HPVB ---
        hpvb_raw = raw_responses.get("HPVB")
        if hpvb_raw:
            tokens_hpvb = hpvb_raw.split(" ")
            if len(tokens_hpvb) >= 3:
                try:
                    results["pv2_input_voltage"] = float(tokens_hpvb[0])
                    results["pv2_input_current"] = float(tokens_hpvb[1])
                    results["pv2_charging_power"] = float(tokens_hpvb[2])
                except ValueError:
                    results["pv2_input_voltage"] = 0.0
                    results["pv2_input_current"] = 0.0
                    results["pv2_charging_power"] = 0.0

        # --- 3. TOPLAM PV GÜCÜ ---
        p1 = results.get("pv1_charging_power", 0.0)
        p2 = results.get("pv2_charging_power", 0.0)
        results["pv_total_charging_power"] = round(p1 + p2, 2)

        # --- 4. PARSE HGEN ---
        hgen_raw = raw_responses.get("HGEN")
        if hgen_raw:
            tokens_hgen = hgen_raw.split(" ")
            if len(tokens_hgen) >= 6:
                try:
                    results["daily_energy_generation"] = float(tokens_hgen[2])
                    results["monthly_energy_generation"] = float(
                        tokens_hgen[3]
                    )
                    results["yearly_energy_generation"] = float(
                        tokens_hgen[4]
                    )
                    results["total_energy_generation"] = float(tokens_hgen[5])
                except ValueError:
                    results["daily_energy_generation"] = 0.0
                    results["monthly_energy_generation"] = 0.0
                    results["yearly_energy_generation"] = 0.0
                    results["total_energy_generation"] = 0.0

        # --- BATARYA RIEMANN INTEGRALI ---
        elapsed_seconds = now - self._last_integral_time
        self._last_integral_time = now

        bat_v = results.get("battery_voltage", 0.0)
        c_curr = results.get("battery_charging_current", 0.0)
        d_curr = results.get("battery_discharge_current", 0.0)

        w_charge = bat_v * c_curr
        w_discharge = bat_v * d_curr

        delta_charge_kwh = (w_charge * elapsed_seconds) / 3600000.0
        delta_discharge_kwh = (w_discharge * elapsed_seconds) / 3600000.0

        self._total_battery_charge_kwh += delta_charge_kwh
        self._total_battery_discharge_kwh += delta_discharge_kwh

        results["battery_charge_kwh"] = round(
            self._total_battery_charge_kwh, 4
        )
        results["battery_discharge_kwh"] = round(
            self._total_battery_discharge_kwh, 4
        )

        return results
