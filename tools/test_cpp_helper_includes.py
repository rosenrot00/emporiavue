#!/usr/bin/env python3
"""Ensure formatting helpers are explicitly included, not transitively exposed.

Compile the production include block against both header arrangements. The
modern fixture intentionally removes helpers.h's obsolete forwarding include.
Full ESP32 builds separately verify the actual ESPHome headers and linking.
"""
from pathlib import Path
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
header = (ROOT / "components/emporiavue/emporiavue.h").read_text()
block = header[header.index('#include "esphome/core/helpers.h"'):
               header.index('#include "esphome/core/preferences.h"')]
declaration = "#pragma once\n#include <string>\nnamespace esphome {std::string str_sprintf(const char*, ...);}\n"
program = "\nvoid check() {auto *formatter=&esphome::str_sprintf; (void)formatter;}\n"


def main():
    for modern in (False, True):
        with tempfile.TemporaryDirectory(prefix="emporiavue-headers-") as directory:
            root = Path(directory)
            core = root / "esphome/core"
            core.mkdir(parents=True)
            (core / "helpers.h").write_text("#pragma once\n" if modern else declaration)
            if modern:
                (core / "alloc_helpers.h").write_text(declaration)
            for standard in ("c++17", "c++20"):
                command = ["c++", f"-std={standard}", "-Wall", "-Werror", "-fsyntax-only",
                           "-I", str(root), "-x", "c++", "-"]
                subprocess.run(command, input=block + program, text=True, check=True)
            if modern:
                # Negative control: the pre-fix include must reproduce the fault.
                result = subprocess.run(command, input='#include "esphome/core/helpers.h"' + program,
                                        text=True, capture_output=True)
                assert result.returncode != 0 and "str_sprintf" in result.stderr
    print("PASS C++ helper includes: legacy/current layout, C++17/C++20, missing-forwarder negative control")


if __name__ == "__main__":
    main()
