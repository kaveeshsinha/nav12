"""Drawing coordinates for the interactive, nose-left model cutaways.

Distances in the drawing are deliberately exaggerated for small screens.
Power, cylinder count and driven axles still come from the catalogue.
"""
from typing import NamedTuple


class Plan(NamedTuple):
    front: int  # Front and rear axle centres in the 1000-unit viewBox
    rear: int
    screen: int  # Base of the windscreen
    engine: int
    gearbox: int
    width: float = 1
    back_seat: bool = False
    transverse: bool = False


LAYOUTS = {
    'porsche-911-gt3':           Plan(233, 745, 274, 852, 680, .96),
    'porsche-911-turbo-s':       Plan(230, 746, 269, 854, 680, .98, back_seat=True),
    'mercedes-amg-gt-63':        Plan(201, 765, 354, 239, 372),
    'mercedes-sl-65-amg':        Plan(204, 754, 355, 228, 387, .95),
    'bmw-m4-competition':        Plan(194, 771, 336, 227, 386, .92, back_seat=True),
    'bmw-m3-e30':                Plan(198, 762, 302, 207, 349, .9, back_seat=True),
    'audi-r8-performance':       Plan(226, 804, 230, 666, 817, 1.04),
    'audi-rs6-avant':            Plan(215, 783, 303, 152, 288, .91, back_seat=True),
    'mclaren-750s':              Plan(236, 803, 224, 651, 796, 1.03),
    'mclaren-f1':                Plan(218, 801, 220, 674, 826, .99),
    'aston-martin-db12':         Plan(197, 774, 362, 273, 708, .98, back_seat=True),
    'aston-martin-vanquish':     Plan(196, 777, 397, 302, 711, .97),
    'bentley-continental-gt-speed': Plan(186, 760, 335, 203, 342, .97, back_seat=True),
    'bentley-flying-spur-speed': Plan(172, 762, 311, 182, 322, .87, back_seat=True),
    'bugatti-chiron':            Plan(218, 798, 229, 688, 543, 1.05),
    'bugatti-veyron-16-4':       Plan(210, 791, 240, 686, 541, 1.04),
    'ferrari-296-gtb':           Plan(234, 786, 247, 643, 803, 1.01),
    'lamborghini-huracan-sto':   Plan(238, 787, 211, 651, 800, 1.02),
    'lotus-emira-v6-se':         Plan(225, 783, 238, 666, 666, 1.01, transverse=True),
    'lotus-emira-turbo-se':      Plan(225, 783, 238, 666, 666, 1.01, transverse=True),
    'jaguar-f-type-r':           Plan(193, 766, 357, 244, 382, 1.02),
    'jaguar-e-type':             Plan(194, 745, 407, 291, 446, .85),
}

# These two feature stories have bespoke drawings on the model page.
# The studio needs a shared set of coordinates for all cars.
STUDIO_LAYOUTS = {
    **LAYOUTS,
    'ferrari-812-superfast': Plan(202, 770, 392, 297, 707),
    'lamborghini-revuelto': Plan(236, 800, 221, 661, 817),
}
