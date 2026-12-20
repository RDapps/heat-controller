"""
controller.py

The Controller class is the brains of the Wine Controller.

Responsibilities:
    • Read the temperature
    • Control the heater
    • Log events
    • Log temperature history
    • Track controller state
"""

from datetime import datetime
from enum import Enum

import config
import sensor

from logger import (
    controller_logger,
    console_logger,
    error_logger,
    log_temperature,
)

from meross import MerossPlug


class ControllerState(Enum):
    STARTING = "Starting"
    RUNNING = "Running"
    STOPPING = "Stopping"
    ERROR = "Error"


class Controller:

    def __init__(self):

        # --------------------------------------------------
        # Controller State
        # --------------------------------------------------

        self.state = ControllerState.STARTING

        # --------------------------------------------------
        # Temperature
        # --------------------------------------------------

        self.temperature = 0.0
        self.target_temperature = config.TARGET_TEMPERATURE

        # --------------------------------------------------
        # Heater
        # --------------------------------------------------

        self.heater = MerossPlug()
        self.heater_on = False

        # --------------------------------------------------
        # Statistics
        # --------------------------------------------------

        self.minimum_temperature = None
        self.maximum_temperature = None
        self.reading_count = 0

        # --------------------------------------------------
        # Timing
        # --------------------------------------------------

        self.start_time = None
        self.last_updated = None

    # ======================================================
    # Properties
    # ======================================================

    @property
    def heater_on_temperature(self):

        return self.target_temperature - config.HYSTERESIS

    @property
    def heater_off_temperature(self):

        return self.target_temperature + config.HYSTERESIS

    # ======================================================
    # Start
    # ======================================================

    async def start(self):

        console_logger.info("Starting Wine Controller...")
        controller_logger.info("Starting Wine Controller...")

        await self.heater.connect()

        self.start_time = datetime.now()

        self.state = ControllerState.RUNNING

        console_logger.info(
            f"Target Temperature : {self.target_temperature:.1f} °C"
        )

        console_logger.info(
            f"Heater ON below    : {self.heater_on_temperature:.1f} °C"
        )

        console_logger.info(
            f"Heater OFF above   : {self.heater_off_temperature:.1f} °C"
        )

    # ======================================================
    # Update
    # ======================================================

    async def update(self):

        try:

            # ----------------------------------------------
            # Read temperature
            # ----------------------------------------------

            self.temperature = sensor.read_temperature()

            self.last_updated = datetime.now()

            self.reading_count += 1

            # ----------------------------------------------
            # Statistics
            # ----------------------------------------------

            if (
                self.minimum_temperature is None
                or self.temperature < self.minimum_temperature
            ):
                self.minimum_temperature = self.temperature

            if (
                self.maximum_temperature is None
                or self.temperature > self.maximum_temperature
            ):
                self.maximum_temperature = self.temperature

            # ----------------------------------------------
            # Log temperature
            # ----------------------------------------------

            log_temperature(
                self.temperature,
                self.target_temperature,
                self.heater_on,
                self.last_updated.isoformat(timespec="seconds"),
            )

            # ----------------------------------------------
            # Heater ON
            # ----------------------------------------------

            if (
                not self.heater_on
                and self.temperature <= self.heater_on_temperature
            ):

                console_logger.info(
                    f"{self.temperature:.2f} °C -> Heater ON"
                )

                controller_logger.info("Turning heater ON")

                await self.heater.turn_on()

                self.heater_on = True

            # ----------------------------------------------
            # Heater OFF
            # ----------------------------------------------

            elif (
                self.heater_on
                and self.temperature >= self.heater_off_temperature
            ):

                console_logger.info(
                    f"{self.temperature:.2f} °C -> Heater OFF"
                )

                controller_logger.info("Turning heater OFF")

                await self.heater.turn_off()

                self.heater_on = False

        except Exception:

            self.state = ControllerState.ERROR

            error_logger.exception("Controller update failed")

            raise

    # ======================================================
    # Shutdown
    # ======================================================

    async def shutdown(self):

        self.state = ControllerState.STOPPING

        console_logger.info("Stopping Wine Controller...")

        if self.heater_on:

            await self.heater.turn_off()

        await self.heater.disconnect()

        controller_logger.info("Controller stopped")