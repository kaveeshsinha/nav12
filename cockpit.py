"""Tuning for NaV12's illustrative straight-line simulator.

Speed at the rev limit in each gear, acceleration envelope and shift timing
are animation parameters. Keep them separate from manufacturer specifications.
"""
COCKPITS = {
    'ferrari-812-superfast': dict(voice='V12', tone='#ff5a51', idle=900, limit=8900,
                                 vmax=342, gears=[80, 122, 166, 211, 259, 302, 349],
                                 launch=11.4, power=310, shift=.16),
    'bugatti-chiron': dict(voice='W16', tone='#62c6ff', idle=800, limit=6700,
                           vmax=420, gears=[98, 151, 207, 266, 323, 382, 438],
                           launch=12.6, power=449, shift=.19),
    'porsche-911-gt3': dict(voice='Flat-six', tone='#ffc84a', idle=900, limit=9000,
                            vmax=318, gears=[72, 115, 153, 195, 237, 279, 326],
                            launch=10.0, power=234, shift=.13),
}
