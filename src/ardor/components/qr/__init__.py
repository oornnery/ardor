"""Re-exports the public names of `qr.py`."""

from .qr import (
    COLOR,
    DEFAULT_LABEL,
    DEFAULT_SIZE,
    MAX_BORDER,
    QUIET_ZONE,
    WIFI_SECURITY,
    WIFI_SPECIAL,
    QRCode,
    qr_matrix,
    qr_svg,
    wifi_qr,
)

__all__ = [
    "COLOR",
    "DEFAULT_LABEL",
    "DEFAULT_SIZE",
    "MAX_BORDER",
    "QUIET_ZONE",
    "WIFI_SECURITY",
    "WIFI_SPECIAL",
    "QRCode",
    "qr_matrix",
    "qr_svg",
    "wifi_qr",
]
