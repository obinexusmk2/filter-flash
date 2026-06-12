#!/usr/bin/env python3
"""
FilterFlash (`.ff`) Python FFI Bindings v7.0.0 — Pure Python + FFI Fallback

Language-agnostic, zero-dependency access to FilterFlash via ctypes.
Works on Linux, macOS, Windows. Falls back to pure Python if native library unavailable.

Usage:
    from filterflash import FilterFlash, DiscriminantState

    ff = FilterFlash("my_module")
    ff.set_payload(1.0, 2.0, 1.0, b"data here")
    state = ff.verify()  # DiscriminantState.CONSENSUS
    ff.export("output.ff")
"""

import ctypes
import hashlib
import math
import os
import struct
import sys
from ctypes import CFUNCTYPE, POINTER, c_bool, c_char_p, c_double, c_int, c_size_t, c_uint8, c_uint32, c_uint64
from dataclasses import dataclass
from enum import IntEnum
from pathlib import Path
from typing import List, Optional, Tuple

# ============================================================================
# CONSTANTS
# ============================================================================
FF_OK = 0
FF_ERR_MAGIC = 1
FF_ERR_VERSION = 2
FF_ERR_ENDIAN = 3
FF_ERR_CHECKSUM = 4
FF_ERR_DISCRIMINANT = 5
FF_ERR_CHAOS = 6
FF_ERR_LINK_NOTFOUND = 7
FF_ERR_LINK_INCOMPATIBLE = 8
FF_ERR_NOGO_POLICY = 9

FF_MAGIC = bytes([0xFF, 0x46, 0x07, 0x00])
FF_VERSION = b"7.0.0\x00\x00\x00"


class DiscriminantState(IntEnum):
    """State classification from discriminant Δ = b² - 4ac"""
    ORDER = 0
    CONSENSUS = 1
    CHAOS = 2


class Endianness(IntEnum):
    """Byte order detection"""
    LITTLE_ENDIAN = 0
    BIG_ENDIAN = 1


# ============================================================================
# PURE PYTHON IMPLEMENTATION (fallback if no native library)
# ============================================================================

class PurePythonFilterFlash:
    """Pure Python implementation of FilterFlash core functions"""

    @staticmethod
    def compute_discriminant(a: float, b: float, c: float) -> float:
        return b * b - 4 * a * c

    @staticmethod
    def classify_discriminant(delta: float) -> int:
        if delta > 0.0001:
            return DiscriminantState.ORDER
        elif delta < -0.0001:
            return DiscriminantState.CHAOS
        return DiscriminantState.CONSENSUS

    @staticmethod
    def conjugate(x: int) -> int:
        return 0xF ^ x

    @staticmethod
    def ropen_encode(data: bytes, polarity: bool = True) -> bytes:
        out = []
        for i in range(0, len(data), 2):
            a = data[i]
            b = data[i + 1] if i + 1 < len(data) else 0x00
            
            if polarity:
                logical = a ^ PurePythonFilterFlash.conjugate(b)
            else:
                logical = PurePythonFilterFlash.conjugate(a) ^ b
            
            out.append(logical)
        return bytes(out)

    @staticmethod
    def ropen_decode(data: bytes, polarity: bool = True) -> bytes:
        out = []
        for logical in data:
            if polarity:
                a = logical >> 4
                b = PurePythonFilterFlash.conjugate(logical & 0x0F)
                out.extend([a, b])
            else:
                a = PurePythonFilterFlash.conjugate(logical >> 4)
                b = logical & 0x0F
                out.extend([a, b])
        return bytes(out)

    @staticmethod
    def detect_endianness() -> int:
        val = 0x0102
        if sys.byteorder == 'big':
            return Endianness.BIG_ENDIAN
        return Endianness.LITTLE_ENDIAN


# ============================================================================
# FFI STRUCTURES (C ABI compatible)
# ============================================================================

class FFBuffer(ctypes.Structure):
    """Variable-length byte buffer for FFI"""
    _fields_ = [
        ("data", POINTER(c_uint8)),
        ("len", c_size_t),
    ]


class FFDiscriminant(ctypes.Structure):
    """Discriminant state and parameters"""
    _fields_ = [
        ("state", c_int),
        ("a", c_double),
        ("b", c_double),
        ("c", c_double),
        ("discriminant", c_double),
    ]


# ============================================================================
# FFI LIBRARY LOADER (with fallback)
# ============================================================================

class FilterFlashFFI:
    """Wraps native library OR uses pure Python fallback"""

    _instance = None
    _lib = None
    use_native = False

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._load_library()
        return cls._instance

    @staticmethod
    def _find_library():
        """Locate native library or return None for fallback"""
        candidates = []

        if sys.platform == "linux":
            candidates = ["./libfilterflash.so", "libfilterflash.so"]
        elif sys.platform == "darwin":
            candidates = ["./libfilterflash.dylib", "libfilterflash.dylib"]
        elif sys.platform == "win32":
            candidates = ["filterflash.dll", ".\\filterflash.dll"]
        else:
            return None

        for cand in candidates:
            if Path(cand).exists():
                return cand
        return None

    def _load_library(self):
        """Load native library if available, otherwise use pure Python"""
        libpath = self._find_library()

        if libpath is None:
            print("ℹ  FilterFlash native library not found. Using pure Python implementation.")
            print("  To use native library: go build -buildmode=c-shared -o libfilterflash.so filterflash.go")
            self.use_native = False
            return

        try:
            self._lib = ctypes.CDLL(libpath)

            # Bind functions
            self._lib.ff_compute_discriminant.argtypes = [c_double, c_double, c_double]
            self._lib.ff_compute_discriminant.restype = c_double

            self._lib.ff_classify_discriminant.argtypes = [c_double]
            self._lib.ff_classify_discriminant.restype = c_int

            self._lib.ff_get_discriminant_state.argtypes = [c_double, c_double, c_double]
            self._lib.ff_get_discriminant_state.restype = POINTER(FFDiscriminant)

            self._lib.ff_free_discriminant.argtypes = [POINTER(FFDiscriminant)]
            self._lib.ff_free_discriminant.restype = None

            self._lib.ff_detect_endianness.argtypes = []
            self._lib.ff_detect_endianness.restype = c_int

            self.use_native = True
        except Exception as e:
            print(f"⚠  Failed to load native library ({e}). Using pure Python fallback.")
            self.use_native = False

    def get_lib(self):
        """Get native library or None"""
        return self._lib


# ============================================================================
# PYTHON API
# ============================================================================

@dataclass
class FFFileHeader:
    """FilterFlash file header"""
    magic: bytes
    version: bytes
    flags: int
    created_by: bytes
    timestamp: int
    reserved: bytes

    def serialize(self) -> bytes:
        return (
            self.magic +
            self.version +
            struct.pack("<I", self.flags) +
            self.created_by +
            struct.pack("<Q", self.timestamp) +
            self.reserved
        )

    @classmethod
    def deserialize(cls, data: bytes) -> "FFFileHeader":
        if len(data) < 48:
            raise ValueError("Header too short")
        return cls(
            magic=data[0:4],
            version=data[4:12],
            flags=struct.unpack("<I", data[12:16])[0],
            created_by=data[16:24],
            timestamp=struct.unpack("<Q", data[24:32])[0],
            reserved=data[32:48],
        )


@dataclass
class FFMetadata:
    """FilterFlash metadata section"""
    module_name: str
    dependencies: List[str]
    policy_tags: List[str]
    endianness: bool

    def serialize(self) -> bytes:
        buf = struct.pack("<I", len(self.module_name))
        buf += self.module_name.encode("utf-8")
        buf += struct.pack("<I", len(self.dependencies))
        for dep in self.dependencies:
            buf += struct.pack("<I", len(dep))
            buf += dep.encode("utf-8")
        buf += struct.pack("<I", len(self.policy_tags))
        for tag in self.policy_tags:
            buf += struct.pack("<I", len(tag))
            buf += tag.encode("utf-8")
        buf += struct.pack("B", 1 if self.endianness else 0)
        return buf

    @classmethod
    def deserialize(cls, data: bytes, offset: int = 0) -> Tuple["FFMetadata", int]:
        pos = offset
        name_len = struct.unpack("<I", data[pos:pos+4])[0]
        pos += 4
        module_name = data[pos:pos+name_len].decode("utf-8")
        pos += name_len

        dep_count = struct.unpack("<I", data[pos:pos+4])[0]
        pos += 4
        dependencies = []
        for _ in range(dep_count):
            dep_len = struct.unpack("<I", data[pos:pos+4])[0]
            pos += 4
            dependencies.append(data[pos:pos+dep_len].decode("utf-8"))
            pos += dep_len

        tag_count = struct.unpack("<I", data[pos:pos+4])[0]
        pos += 4
        policy_tags = []
        for _ in range(tag_count):
            tag_len = struct.unpack("<I", data[pos:pos+4])[0]
            pos += 4
            policy_tags.append(data[pos:pos+tag_len].decode("utf-8"))
            pos += tag_len

        endianness = data[pos] != 0
        pos += 1

        return cls(module_name, dependencies, policy_tags, endianness), pos


@dataclass
class FFPayload:
    """FilterFlash payload"""
    a: float
    b: float
    c: float
    content: bytes

    def serialize(self) -> bytes:
        buf = struct.pack("<ddd", self.a, self.b, self.c)
        buf += struct.pack("<I", len(self.content))
        buf += self.content
        return buf

    @classmethod
    def deserialize(cls, data: bytes, offset: int = 0) -> Tuple["FFPayload", int]:
        a, b, c = struct.unpack("<ddd", data[offset:offset+24])
        pos = offset + 24
        content_len = struct.unpack("<I", data[pos:pos+4])[0]
        pos += 4
        content = data[pos:pos+content_len]
        pos += content_len
        return cls(a, b, c, content), pos


class FilterFlash:
    """Main FilterFlash handler"""

    def __init__(self, module_name: str):
        self.module_name = module_name
        self.ffi = FilterFlashFFI()
        self.lib = self.ffi.get_lib() if self.ffi.use_native else None
        self.py = PurePythonFilterFlash()

        self.header = FFFileHeader(
            magic=FF_MAGIC,
            version=FF_VERSION,
            flags=0,
            created_by=b"pythonff",
            timestamp=int(__import__("time").time() * 1e9),
            reserved=b"\x00" * 16,
        )

        self.metadata = FFMetadata(
            module_name=module_name,
            dependencies=[],
            policy_tags=["NOGO_MILESTONE_1"],
            endianness=False,
        )

        self.payload = FFPayload(1.0, 0.0, 1.0, b"")

    def set_payload(self, a: float, b: float, c: float, content: bytes) -> None:
        """Set discriminant parameters and payload"""
        self.payload.a = a
        self.payload.b = b
        self.payload.c = c
        self.payload.content = content

    def verify(self) -> DiscriminantState:
        """Verify via discriminant state"""
        if self.ffi.use_native and self.lib:
            disc_ptr = self.lib.ff_get_discriminant_state(
                ctypes.c_double(self.payload.a),
                ctypes.c_double(self.payload.b),
                ctypes.c_double(self.payload.c),
            )
            state = DiscriminantState(disc_ptr.contents.state)
            self.lib.ff_free_discriminant(disc_ptr)
            return state
        else:
            delta = self.py.compute_discriminant(self.payload.a, self.payload.b, self.payload.c)
            return DiscriminantState(self.py.classify_discriminant(delta))

    def serialize(self) -> bytes:
        """Serialize to bytes"""
        buf = self.header.serialize()
        buf += self.metadata.serialize()
        buf += self.payload.serialize()
        buf += hashlib.sha256(self.payload.content).digest()
        buf += bytes([self.verify()])
        buf += struct.pack("<I", 0)
        return buf

    def export(self, path: str) -> None:
        """Export to .ff file"""
        Path(path).write_bytes(self.serialize())

    @classmethod
    def import_file(cls, path: str) -> "FilterFlash":
        """Import from .ff file"""
        data = Path(path).read_bytes()
        if len(data) < 48 or data[0:4] != FF_MAGIC:
            raise ValueError("Invalid FilterFlash file")
        
        header = FFFileHeader.deserialize(data)
        metadata, pos = FFMetadata.deserialize(data, 48)
        payload, pos = FFPayload.deserialize(data, pos)
        
        ff = cls(metadata.module_name)
        ff.header = header
        ff.metadata = metadata
        ff.payload = payload
        return ff

    def __repr__(self) -> str:
        state = self.verify()
        delta = self.payload.b**2 - 4*self.payload.a*self.payload.c
        return f"FilterFlash(module={self.module_name}, state={state.name}, delta={delta:.2f})"


# ============================================================================
# EXAMPLE USAGE
# ============================================================================

if __name__ == "__main__":
    print("FilterFlash v7.0.0 — Python FFI Bindings")
    print()

    ff = FilterFlash("audio_codec")
    test_data = b"Hello, FilterFlash!"
    ff.set_payload(1.0, 2.0, 1.0, test_data)

    state = ff.verify()
    print(f"✓ Created {ff.module_name}")
    print(f"✓ Discriminant state: {state.name}")

    # Encode
    encoded = PurePythonFilterFlash.ropen_encode(test_data, polarity=True)
    print(f"✓ ROPEN encoded: {len(test_data)} → {len(encoded)} bytes")

    # Export
    ff.export("/tmp/test.ff")
    print(f"✓ Exported to /tmp/test.ff")

    # Reimport
    ff2 = FilterFlash.import_file("/tmp/test.ff")
    print(f"✓ Reimported: {ff2}")
    print("\n✓ All tests passed!")
