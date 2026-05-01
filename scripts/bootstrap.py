"""One-shot bootstrap: create data dirs, generate Auth Server + mobile device
Ed25519 keypairs. Seeds happen automatically on service startup.

Usage:
    python -m scripts.bootstrap
"""

from __future__ import annotations

from pathlib import Path

from services.auth_server.app.config import settings as auth_settings
from services.auth_server.app.crypto.keys import KeyManager
from services.mobile_simulator.app.config import settings as mobile_settings
from services.mobile_simulator.app.device.keypair import DeviceKeypair


def main() -> None:
    Path("./data").mkdir(parents=True, exist_ok=True)
    Path("./data/keys").mkdir(parents=True, exist_ok=True)
    Path("./audit/storage").mkdir(parents=True, exist_ok=True)

    KeyManager(auth_settings.jwt_signing_key_path, kid=auth_settings.jwt_key_id)
    DeviceKeypair(mobile_settings.device_key_path)
    print("bootstrap: keys ready")
    print(f"  auth private:   {auth_settings.jwt_signing_key_path}")
    print(f"  mobile private: {mobile_settings.device_key_path}")
    print("(DB seeds will load automatically on service startup.)")


if __name__ == "__main__":
    main()
