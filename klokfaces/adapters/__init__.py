"""
Procedural native multi-shape watchface adapters.

Importing this package registers all built-in 4x-supersampled procedural adapters
(`minimal_60`, `azure_sweep`, `ultratr`, `diver_light`, `diver_indigo`, `silk_ribbon`,
`utility`, the 14 monochrome `calendar_*` editions, the 2 `desk_*` industrial clocks,
`riviera_maritime`, and the exact 27-edition Bauhaus Clock studio collection) into
`klokfaces.core.layout.PROCEDURAL_ADAPTERS`.
"""

from klokfaces.adapters import azure_sweep  # noqa: F401
from klokfaces.adapters import bauhaus_clock  # noqa: F401
from klokfaces.adapters import bauhaus_minimal  # noqa: F401
from klokfaces.adapters import calendar_face  # noqa: F401
from klokfaces.adapters import desk_clock  # noqa: F401
from klokfaces.adapters import drum_clock  # noqa: F401
from klokfaces.adapters import riviera_maritime  # noqa: F401
from klokfaces.adapters import royal_diver  # noqa: F401
from klokfaces.adapters import silk_ribbon  # noqa: F401
from klokfaces.adapters import ultra_digital  # noqa: F401
from klokfaces.adapters import utility_field  # noqa: F401
