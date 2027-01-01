"""Bearing geometry and the defect frequencies that follow from it.

Frequencies are multiples of shaft speed, for a fixed outer race and rotating inner race. `bsf` is the spin rate of a
rolling element. A damaged element strikes both races each turn, so its fault shows at `bsf2` = 2 x BSF. Sources differ
in which of the two they print: CWRU's "Rolling Element" column (4.7135) is 2 x BSF.
"""
from dataclasses import dataclass
from math import cos, radians


@dataclass(frozen=True)
class Bearing:
    name: str
    n: int            # rolling elements (per row)
    d: float          # rolling element diameter, same unit as D
    D: float          # pitch diameter
    angle: float = 0  # contact angle, degrees
    source: str = ""

    @property
    def orders(self):
        r = self.d / self.D * cos(radians(self.angle))
        bsf = (1 - r**2) * self.D / (2 * self.d)
        return {"ftf": (1 - r) / 2, "bpfo": self.n * (1 - r) / 2, "bpfi": self.n * (1 + r) / 2,
                "bsf": bsf, "bsf2": 2 * bsf}

    def frequencies(self, shaft_hz):
        return {k: v * shaft_hz for k, v in self.orders.items()}


_CWRU = "https://engineering.case.edu/bearingdatacenter/bearing-information"
CWRU_DE = Bearing("SKF 6205-2RS JEM", 9, 0.3126, 1.537, 0, _CWRU)  # inches; n inferred from the published multiples
CWRU_FE = Bearing("SKF 6203-2RS JEM", 8, 0.2656, 1.122, 0, _CWRU)
XJTU = Bearing("LDK UER204", 8, 7.92, 34.55, 0, "https://biaowang.tech/xjtu-sy-bearing-datasets/")
FEMTO = Bearing("PRONOSTIA test bearing", 13, 3.5, 25.6, 0, "IEEE PHM 2012 challenge details, appendix A.1 (no contact angle given)")
# The data paper gives 12 balls a row, a ball radius of 3.56 mm, a contact angle of 10.2 degrees and, at 40 Hz, BPFO 195.8 Hz and
# BPFI 284.2 Hz, but no pitch diameter. 38.05 mm is the pitch diameter that reproduces both printed frequencies (4.895 and 7.105 orders).
FERRARA = Bearing("SKF 1205 ETN9", 12, 7.12, 38.05, 10.2,
                  "Arpa, Gabrielli, Battarra and Mucchi, Data in Brief 55 (2024) 110620, tables 2 and 3")
PADERBORN = Bearing("6203", 8, 6.75, 28.55, 0,  # healthy and damaged bearings come from several makers; sizes "nearly" equal
                    "Lessmeier et al. 2016, https://papers.phmsociety.org/index.php/phme/article/view/1577")
# The IMS readme gives no geometry. These widely quoted values are checked against the data in scripts/audit_ims.py.
IMS = Bearing("Rexnord ZA-2115", 16, 0.331, 2.815, 15.17, "secondary; not in the dataset's readme")
