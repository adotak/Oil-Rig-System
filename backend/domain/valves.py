import random
from .core import ValveState, ValveConfig, ValveType

LEAK_CHANCE = 0.008  # per reading: about one leak a minute across the four valves
FAILURE_RATIO = 0.75  # a valve fails once it has lost a quarter of its normal pressure

class Valve:
    def __init__(self, config: ValveConfig):
        self.config = config
        self.state = ValveState.CLOSED
        self.current_pressure = config.nominal_pressure
        self.sensor_fault = False
        self.leaking = False

    def open(self):
        if self.state == ValveState.FAULT:
            return
        self.state = ValveState.OPEN

    def close(self):
        if self.state == ValveState.FAULT:
            return
        self.state = ValveState.CLOSED

    def monitor(self):
        if self.state == ValveState.FAULT:
            return

        nominal = self.config.nominal_pressure
        if self.leaking:
            # A leak loses pressure over several readings, so it can be noticed before the failure.
            self.current_pressure -= nominal * random.uniform(0.03, 0.05)
            if self.current_pressure < nominal * FAILURE_RATIO:
                self.sensor_fault = True
                self.state = ValveState.FAULT
            return

        # Healthy: small noise around the normal pressure.
        self.current_pressure += (nominal - self.current_pressure) * 0.2 + random.uniform(-0.01, 0.01) * nominal
        if random.random() < LEAK_CHANCE:
            self.leaking = True

    @property
    def pressure_ratio(self):
        """Pressure as a share of normal, so valves of different sizes can be compared."""
        return self.current_pressure / self.config.nominal_pressure

    def perform_maintenance(self):
        self.sensor_fault = False
        self.leaking = False
        self.state = ValveState.CLOSED
        self.current_pressure = self.config.nominal_pressure

class ButterflyValve(Valve):
    def __init__(self, id: str, location: str):
        super().__init__(ValveConfig(id, 1500.0, 1100.0, location, ValveType.BUTTERFLY))

class GateValve(Valve):
    def __init__(self, id: str, location: str):
        super().__init__(ValveConfig(id, 2000.0, 1500.0, location, ValveType.GATE))
        
class CheckValve(Valve):
    def __init__(self, id: str, location: str):
        super().__init__(ValveConfig(id, 2500.0, 1800.0, location, ValveType.CHECK))

class PressureReliefValve(Valve):
    def __init__(self, id: str, location: str):
        super().__init__(ValveConfig(id, 3000.0, 2500.0, location, ValveType.PRESSURE_RELIEF))
