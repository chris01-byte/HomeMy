"""Liest Strom und Spannung vom INA228 (TI SBOSA20, Abschnitt 7.6). Messwiderstand des Moduls Adafruit 5832: 15 mOhm."""


class Ina228:
    def __init__(self, i2c, adresse=0x40, ohm=0.015):
        self.i2c, self.adresse, self.ohm = i2c, adresse, ohm

    def _wert(self, register):
        b = self.i2c.readfrom_mem(self.adresse, register, 3)
        roh = (b[0] << 12) | (b[1] << 4) | (b[2] >> 4)              # 24 Bit, die untersten vier sind leer
        return roh - (1 << 20) if roh & (1 << 19) else roh

    def lesen(self):
        """(A, V), oder (None, None), wenn das Modul schweigt oder etwas anderes am Draht hängt."""
        try:
            kennung = self.i2c.readfrom_mem(self.adresse, 0x3F, 2)
            if (kennung[0] << 4 | kennung[1] >> 4) != 0x228:
                return None, None
            return self._wert(4) * 312.5e-9 / self.ohm, self._wert(5) * 195.3125e-6
        except OSError:
            return None, None
