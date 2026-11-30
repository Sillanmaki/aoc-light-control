"""Independent, standard-library-only AOC Light FX control."""

from .controller import LightFXController
from .protocol import MODEL, PID, VID

__version__ = "0.1.0"
__all__ = ["LightFXController", "MODEL", "PID", "VID", "__version__"]
