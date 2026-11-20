#!/usr/bin/env python3
"""Exercise real ESPHome device schemas on both sides of the relation change.

Run in ESPHome 2026.8 and 2026.11 environments. Only the full-config context is
adapted; the production generator and ESPHome's actual DEVICE_SCHEMA are used.
"""
import copy
import importlib.util
from pathlib import Path

from esphome.core import CORE, ID
from esphome.core.config import DEVICE_SCHEMA


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("ev_subdevice_test", ROOT / "components/emporiavue/__init__.py")
component = importlib.util.module_from_spec(spec)
spec.loader.exec_module(component)
HAS_RELATION = any(getattr(key, "schema", key) == "relation" for key in DEVICE_SCHEMA.schema)


class FullConfig(dict):
    def get_config_for_path(self, path):
        value = self
        for key in path:
            value = value[key]
        return value


def config(merged=False):
    name = component._default_entity_name
    return {
        "id": ID("samd_reader"),
        "esphome_subdevices": True,
        "mains": {"line_1": {"voltage": {"name": name("Line 1 Voltage")}}},
        "circuits": {
            "cir1": {"name": "Heat Pump", "power": [{"name": name("Heat Pump Power"),
                       "energy": {"name": name("Heat Pump Today's Energy")}}]},
            "cir2": {"name": "Hidden", "current": {"name": "Internal Current", "internal": True}},
            "cir3": {"name": "Explicit", "current": {"name": "Explicit Current", "device_id": ID("user_device")}},
        },
        "groups": {
            "grid": {"name": "Grid", "sources_to_subdevice": [], "power": [{"name": name("Grid Power")}]},
            "heat_pump": {"name": "Heat Pump", "sources_to_subdevice": ["cir1"] if merged else []},
        },
    }


def validate(node, devices):
    full_config = FullConfig(esphome={"devices": devices})
    token = component.fv.full_config.set(full_config)
    try:
        return component._final_validate_esphome_subdevices(node)
    finally:
        component.fv.full_config.reset(token)


def main():
    for merged in (False, True):
        CORE.reset()
        node = config(merged)
        existing = {"id": ID("user_device"), "name": "User Device"}
        devices = [copy.deepcopy(existing)]
        assert validate(node, devices) is node
        expected_owner = "group_heat_pump" if merged else "cir1"
        generated = {str(device["id"]): device for device in devices[1:]}
        assert set(generated) == {
            "emporiavue_samd_reader_main_line_1",
            f"emporiavue_samd_reader_{expected_owner}",
            "emporiavue_samd_reader_group_grid",
        }
        assert devices[0] == existing
        for device in generated.values():
            if HAS_RELATION:
                assert device["relation"] == "via"
            else:
                assert "relation" not in device
        power = node["circuits"]["cir1"]["power"][0]
        assert power["name"] == "Power" and power["energy"]["name"] == "Today's Energy"
        assert str(power["device_id"]) == f"emporiavue_samd_reader_{expected_owner}"
        assert str(power["energy"]["device_id"]) == str(power["device_id"])
        assert node["mains"]["line_1"]["voltage"]["name"] == "Voltage"
        assert node["groups"]["grid"]["power"][0]["name"] == "Power"
        assert "device_id" not in node["circuits"]["cir2"]["current"]
        assert str(node["circuits"]["cir3"]["current"]["device_id"]) == "user_device"

    disabled = config()
    disabled["esphome_subdevices"] = False
    assert validate(disabled, []) is disabled
    assert "device_id" not in disabled["circuits"]["cir1"]["power"][0]
    devices = [{"id": ID("emporiavue_samd_reader_main_line_1"), "name": "Conflict"}]
    try:
        validate(config(), devices)
    except component.cv.Invalid as error:
        assert "conflicts with esphome.devices" in str(error)
    else:
        raise AssertionError("Accepted conflicting generated device ID")
    assert len(devices) == 1
    print(f"PASS subdevices: relation={'via' if HAS_RELATION else 'legacy'}, mains/circuits/groups, source ownership, names, IDs, explicit/internal entities, disabled and conflicts")


if __name__ == "__main__":
    main()
