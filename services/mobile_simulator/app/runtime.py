from __future__ import annotations

from shared.kepler_common.audit_types import AuditWriter

from .config import settings
from .device.keypair import DeviceKeypair

device = DeviceKeypair(settings.device_key_path)
audit = AuditWriter(settings.audit_log_path, service="mobile-simulator")
