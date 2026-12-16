#!/usr/bin/env python3
"""
Build libaseq as a shared library for the Python ctypes bindings.

Native build:
    python3 libaseq/python/build_libaseq.py

Cross-build a Windows DLL from Linux/WSL:
    python3 libaseq/python/build_libaseq.py --target windows \
        --cc x86_64-w64-mingw32-gcc

The resulting library is written to libaseq/python/lib/
(libaseq.dll, libaseq.so or libaseq.dylib).
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]

LIBASEQ_SOURCES = [
    "libaseq/libaseq.c",
    "libaseq/libaseq_util.c",
    "libaseq/libaseq_aiff.c",
    "libaseq/libaseq_adpcm.c",
    "libaseq/libaseq_table.c",
    "libaseq/libaseq_bank.c",
    "libaseq/libaseq_seq.c",
]

ENGINE_COMMON_SOURCES = [
    "src/audio/data.c",
    "src/audio/effects.c",
    "src/audio/heap.c",
    "src/audio/playback.c",
    "src/audio/seqplayer.c",
    "src/pc/mixer.c",
    "src/buffers/buffers.c",
    "libaseq/examples/libaseq_stub_platform.c",
]

ENGINE_US_SOURCES = [
    "src/audio/load.c",
    "src/audio/synthesis.c",
]

ENGINE_SH_SOURCES = [
    "src/audio/load_sh.c",
    "src/audio/synthesis_sh.c",
    "src/audio/port_sh.c",
    "src/audio/audio_session_presets_sh.c",
    "src/audio/shindou_debug_prints.c",
]

DEFINES = [
    "VERSION_US=1",
    "EXTERNAL_DATA=1",
    "AVOID_UB=1",
    "USE_SYSTEM_MALLOC=1",
    "_LANGUAGE_C=1",
    "F3DEX_GBI_2E=1",
    "NO_SEGMENTED_MEMORY=1",
]


def default_output(target):
    libdir = HERE / "lib"
    if target == "windows":
        return libdir / "libaseq.dll"
    if target == "macos":
        return libdir / "libaseq.dylib"
    return libdir / "libaseq.so"


def build(target="native", cc=None, output=None, version="us"):
    if target == "native":
        if sys.platform == "win32":
            target = "windows"
        elif sys.platform == "darwin":
            target = "macos"
        else:
            target = "linux"

    output = Path(output) if output else default_output(target)
    output.parent.mkdir(parents=True, exist_ok=True)

    if cc is None:
        cc = os.environ.get("LIBASEQ_CC") or os.environ.get("CC")
        if not cc:
            if target == "windows" and sys.platform != "win32":
                cc = "x86_64-w64-mingw32-gcc"
            else:
                cc = "gcc"

    source_names = list(LIBASEQ_SOURCES + ENGINE_COMMON_SOURCES)
    if version in ("sh", "cn"):
        source_names += ENGINE_SH_SOURCES
    else:
        source_names += ENGINE_US_SOURCES
        if version == "eu":
            source_names.append("src/audio/port_eu.c")
    sources = [REPO_ROOT / p for p in source_names]
    missing = [str(p) for p in sources if not p.is_file()]
    if missing:
        raise RuntimeError("missing source files:\n" + "\n".join(missing))

    version_define = "VERSION_{}=1".format({
        "jp": "JP", "us": "US", "eu": "EU", "sh": "SH", "cn": "CN"
    }[version])

    cmd = [cc, "-O2"]
    if target == "windows":
        cmd += ["-shared", "-static-libgcc", "-Wl,--export-all-symbols"]
    elif target == "macos":
        cmd += ["-dynamiclib", "-fPIC"]
    else:
        cmd += ["-shared", "-fPIC"]

    for inc in ("include", "src", "."):
        cmd += ["-I", str(REPO_ROOT / inc)]
    for define in DEFINES:
        if define.startswith("VERSION_"):
            continue
        cmd.append("-D" + define)
    cmd.append("-D" + version_define)

    cmd += [str(p) for p in sources]
    cmd += ["-lm", "-o", str(output)]

    try:
        result = subprocess.run(cmd, cwd=str(REPO_ROOT), text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except FileNotFoundError:
        raise RuntimeError(
            "could not execute '{}'. Install a C compiler or pass --cc."
            .format(cc)
        )

    if result.returncode != 0:
        raise RuntimeError(
            "build failed:\n{}\n{}".format(" ".join(cmd), result.stderr)
        )
    if not output.is_file():
        raise RuntimeError("compiler did not create " + str(output))
    return output


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", choices=["native", "windows", "linux", "macos"],
                        default="native")
    parser.add_argument("--cc", help="C compiler (default: gcc / CC)")
    parser.add_argument("--output", help="output shared-library path")
    parser.add_argument("--version", default="us",
                        choices=["jp", "us", "eu", "sh", "cn"])
    args = parser.parse_args(argv)

    try:
        path = build(args.target, args.cc, args.output, args.version)
    except Exception as exc:
        print("build_libaseq: {}".format(exc), file=sys.stderr)
        return 1

    print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
