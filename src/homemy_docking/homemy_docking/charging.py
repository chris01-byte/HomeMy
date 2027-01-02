"""When charging ends and begins again, and when the robot may switch itself off. Pure Python; no ROS.

The station goes on by itself when nobody asks (contracts/hardware/charging-station.md). What is decided here is what only the robot knows:
the voltage at the battery as the PMU measures it.
"""

from dataclasses import dataclass
from typing import NamedTuple, Optional

STUCK = "Das Laden lässt sich am Akku nicht abschalten. Deshalb bleibt die Station jetzt aus. Bitte den Ladebaustein prüfen lassen."
BLIND = "Der zweite Temperaturfühler am Akku meldet sich nicht. Die Station misst selbst und lädt weiter. Bitte den Fühler prüfen."


@dataclass
class ChargingLimits:
    full_v: float = 41.3                # V at the battery while it charges, calculated for 95 %; to be set by a measured curve
    full_s: float = 60.0
    rest_full_v: float = 40.8           # V without charging from which the PMU itself takes the battery for full (soc_full_mv)
    again_percent: float = 85.0
    again_v: float = 40.0               # V at rest, if there is no percentage
    settle_s: float = 120.0             # so long after charging the voltage is no voltage at rest yet
    cold_c: float = 2.0                 # 0 to 45 are allowed, the sensor may be wrong by 1
    warm_c: float = 43.0
    margin_c: float = 3.0
    flows_s: float = 20.0               # so long after the supply came the charge current may take
    retry_s: float = 300.0
    obeys_s: float = 15.0               # so long after HOLD there may still be a charge current
    silent_s: float = 60.0              # so long the second sensor may say nothing
    off_after_s: float = 30.0           # it has charged so long before it switches itself off
    charge_a: float = 2.0               # A of the charger, for the time that is left
    capacity_ah: float = 17.5


class Battery(NamedTuple):
    voltage: Optional[float] = None     # V at the battery
    charging: bool = False              # the PMU sees a charge current
    percentage: Optional[float] = None  # 0 to 100
    celsius: Optional[float] = None     # of the second sensor on the battery


class Charging:
    """Asked about once per second while the station supplies the robot."""

    def __init__(self, limits=None):
        self.limits = limits or ChargingLimits()
        self.gone()

    def gone(self):
        """The robot has left, or the station does not supply any more."""
        self.hold = False                                           # wanted from the charge module: no charging
        self.stop = False                                           # wanted from it as well: HOLD does not help, the station has to be off
        self.anew = False                                           # a short STOP makes the station begin again
        self.full, self.temperature_holds = False, False
        self.began = self.above = self.flowed = self.stopped = self.asked = self.defied = self.blind = None
        self.problem, self.may_switch_off = None, False             # problem: a German sentence, the app shows it

    def step(self, time, battery, stay_on=True):
        limits = self.limits
        self.anew = False
        self.problem = None if self.problem == BLIND else self.problem
        self.began = self.began if self.began is not None else time
        if battery.charging:
            self.flowed = self.flowed if self.flowed is not None else time
            self.stopped, self.problem = None, None
        elif self.stopped is None:
            self.stopped, self.flowed = time, None
        self._temperature(battery.celsius)
        self._full(time, battery)
        if self.full and self._low(time, battery):
            self.full, self.above = False, None
            self._begin_again(time)
        self.hold = self.full or self.temperature_holds
        self._obeyed(time, battery)
        if not self.hold and not battery.charging and time - max(self.began, self.asked or 0.0, self.stopped or 0.0) > limits.flows_s:
            self._no_current(time, battery)
        low = battery.percentage < limits.again_percent if battery.percentage is not None else (battery.voltage or 99.0) < limits.again_v
        self.may_switch_off = bool(not stay_on and low and self.flowed is not None and time - self.flowed > limits.off_after_s)
        self.blind = None if battery.celsius is not None else self.blind if self.blind is not None else time
        if self.blind is not None and time - self.blind > limits.silent_s and self.problem is None:
            self.problem = BLIND

    def _obeyed(self, time, battery):
        """HOLD has to end the charging. If it does not, the relay in the charge module sticks, and nobody would notice until it matters."""
        self.defied = (self.defied if self.defied is not None else time) if self.hold and battery.charging else None
        if self.defied is not None and time - self.defied > self.limits.obeys_s:
            self.stop, self.problem = True, STUCK

    def _temperature(self, celsius):
        limits = self.limits
        if celsius is None:
            return                                                  # the station has a sensor of its own; without this one step() says so
        if not limits.cold_c <= celsius <= limits.warm_c:
            self.temperature_holds = True
            self.problem = f"Der Akku ist zu {'kalt' if celsius < limits.cold_c else 'warm'} zum Laden ({celsius:.0f} °C)."
        elif self.temperature_holds and limits.cold_c + limits.margin_c <= celsius <= limits.warm_c - limits.margin_c:
            self.temperature_holds, self.problem = False, None
            self.anew = True

    def _full(self, time, battery):
        if battery.charging and battery.voltage is not None and battery.voltage >= self.limits.full_v:
            self.above = self.above if self.above is not None else time
            if time - self.above >= self.limits.full_s:
                self.full = True
        else:
            self.above = None

    def _low(self, time, battery):
        limits = self.limits
        if battery.charging or self.stopped is None or time - self.stopped < limits.settle_s:
            return False
        if battery.percentage is not None:
            return battery.percentage < limits.again_percent
        return battery.voltage is not None and battery.voltage < limits.again_v

    def _begin_again(self, time):
        self.anew, self.asked = True, time

    def _no_current(self, time, battery):
        """The station supplies the robot, but nothing flows into the battery."""
        if battery.voltage is not None and battery.voltage >= self.limits.rest_full_v:
            self.full, self.problem = True, None                    # the station has ended it, as it may
            return
        self.problem = "Es fließt kein Strom in den Akku. Vielleicht sind die Kontakte verschmutzt."
        if self.asked is None or time - self.asked > self.limits.retry_s:
            self._begin_again(time)

    def minutes_left(self, battery):
        if not battery.charging or battery.percentage is None:
            return None
        return max(0, round((95.0 - battery.percentage) / 100 * self.limits.capacity_ah / self.limits.charge_a * 60))
