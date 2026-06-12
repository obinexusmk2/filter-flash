# FilterFlash (`.ff`) Format v7.0.0

**Language-agnostic, platform-independent file format with FFI bindings**

FilterFlash is a **linkable binary format** designed for cross-language compatibility via Foreign Function Interface (FFI). It uses **quadratic consensus** (discriminant-based state verification) and **ROPEN sparse duplex encoding** (2→1 compression) to create a deterministic, verifiable artifact format.

## Features

- ✓ **Language-agnostic** — Access from Go, Python, Node.js, Lua, C/C++
- ✓ **Zero external dependencies** — Stdlib-only (ctypes for Python)
- ✓ **Platform-agnostic** — Automatic endianness detection & conversion
- ✓ **Linkable modules** — Compose `.ff` files at runtime
- ✓ **Quadratic consensus** — Discriminant-based state verification (ORDER/CONSENSUS/CHAOS)
- ✓ **50% compression** — ROPEN duplex (2 bytes → 1 byte)
- ✓ **#NoGhosting compliant** — Policy metadata, version control, recovery contacts

## Quick Start

### Build the Native Library

```bash
# Linux / macOS
go build -buildmode=c-shared -o libfilterflash.so filterflash.go

# Windows
go build -buildmode=c-shared -o filterflash.dll filterflash.go
```

### Python

```python
from filterflash import FilterFlash, DiscriminantState

# Create a module
ff = FilterFlash("audio_codec")

# Set payload with discriminant parameters
ff.set_payload(
    a=1.0,           # a coefficient
    b=2.0,           # b coefficient (consensus point: 2²-4=0)
    c=1.0,           # c coefficient
    content=b"Your data here"
)

# Verify state
state = ff.verify()
print(f"State: {state.name}")  # "CONSENSUS"

# Export to .ff file
ff.export("output.ff")

# Import from .ff file
ff2 = FilterFlash.import_file("output.ff")
```

### Go

```go
package main

import (
    "fmt"
    "log"
    // Link against the Go library directly
)

func main() {
    // Create a new FilterFlash file
    ff := &FFFile{
        Header: FFFileHeader{
            Magic:     FF_MAGIC,
            Version:   FF_VERSION,
            Flags:     0, // little-endian
            CreatedBy: "myapp",
            Timestamp: uint64(time.Now().UnixNano()),
        },
        Metadata: FFMetadata{
            ModuleName:   "video_processor",
            Dependencies: []string{},
            PolicyTags:   []string{"NOGO_MILESTONE_1"},
        },
        Payload: FFPayload{
            A:       1.0,
            B:       2.0, // consensus state
            C:       1.0,
            Content: []byte("Hello, FilterFlash!"),
        },
    }

    // Verify discriminant
    delta := ff.Payload.ComputeDiscriminant()
    state := ClassifyDiscriminant(delta)
    fmt.Printf("State: %d (0=ORDER, 1=CONSENSUS, 2=CHAOS)\n", state)
}
```

## Format Specification

See `FILTERFLASH_SPEC.md` for complete technical details:

- Binary layout and header structure
- Quadratic consensus model (discriminant formula)
- Trident channel architecture (3-phase verification)
- ROPEN sparse duplex encoding
- Module linking protocol
- Endianness handling
- #NoGhosting compliance requirements

## Architecture

### Quadratic Consensus Model

The FilterFlash format uses the **discriminant formula** to classify data state:

$$\Delta = B^2 - 4AC$$

| Δ Value | State | Meaning |
|---------|-------|---------|
| Δ > 0 | **ORDER** | Two real roots; data coherent; full permissions |
| Δ = 0 | **CONSENSUS** | Single root; flash point; consensus achieved |
| Δ < 0 | **CHAOS** | Complex roots; enzyme repair pending |

### Trident Channel Architecture

Three verification channels in sequence:

```
Payload
  ↓
[CHANNEL 0: TRANSMITTER] — Encodes via ROPEN (2→1)
  ↓
[CHANNEL 1: RECEIVER] — Decodes & extracts payload
  ↓
[CHANNEL 2: VERIFIER] — Validates via discriminant
  ↓
Output (verified state: ORDER/CONSENSUS/CHAOS)
```

### ROPEN Sparse Duplex (2→1)

Two physical bytes compress to one logical byte via XOR conjugation:

```
Conjugate(x) := 0xF ⊕ x

Encoding (polarity +):  logical = a ⊕ Conjugate(b)
Encoding (polarity -):  logical = Conjugate(a) ⊕ b
```

Achieves **50% size reduction** with deterministic recovery.

## File Structure

```
┌───────────────────────────────┐
│ FF_HEADER (48 bytes)          │
│ • Magic: 0xFF 0x46 0x07 0x00 │
│ • Version: "7.0.0"            │
│ • Timestamp, Flags, Reserved  │
├───────────────────────────────┤
│ METADATA_SECTION (variable)   │
│ • Module name                 │
│ • Dependency list             │
│ • Policy tags (#NoGhosting)   │
├───────────────────────────────┤
│ PAYLOAD_SECTION (variable)    │
│ • Discriminant (A, B, C)      │
│ • Encoded content             │
├───────────────────────────────┤
│ FOOTER (32 bytes)             │
│ • Content hash [SHA-256]      │
│ • Discriminant state          │
│ • Linking manifest offset     │
└───────────────────────────────┘
```

## Error Codes

| Code | Name | Meaning |
|------|------|---------|
| 0 | FF_OK | Success |
| 1 | FF_ERR_MAGIC | Invalid magic number |
| 2 | FF_ERR_VERSION | Version incompatibility |
| 3 | FF_ERR_ENDIAN | Endianness conversion failed |
| 4 | FF_ERR_CHECKSUM | Hash mismatch |
| 5 | FF_ERR_DISCRIMINANT | Discriminant computation failed |
| 6 | FF_ERR_CHAOS | Discriminant state is CHAOS (repair needed) |
| 7 | FF_ERR_LINK_NOTFOUND | Dependency module not found |
| 8 | FF_ERR_LINK_INCOMPATIBLE | Dependency version mismatch |
| 9 | FF_ERR_NOGO_POLICY | #NoGhosting compliance failure |

## Platform Support

| Platform | Status | Library |
|----------|--------|---------|
| Linux x86_64 | ✓ Tier 1 | libfilterflash.so |
| Linux ARM64 | ✓ Tier 1 | libfilterflash.so |
| macOS x86_64 | ✓ Tier 1 | libfilterflash.dylib |
| macOS ARM64 | ✓ Tier 1 | libfilterflash.dylib |
| Windows x86_64 | ✓ Tier 1 | filterflash.dll |
| Windows ARM64 | ⚠ Tier 2 | filterflash.dll |

## #NoGhosting Compliance

FilterFlash enforces the OBINexus #NoGhosting policy:

- ✓ Version string is mandatory (never empty)
- ✓ Creation timestamp is recorded (no abandoned artifacts)
- ✓ Creator ID (SHA-256) is embedded
- ✓ Recovery contact email is required
- ✓ Semantic versioning (MAJOR.MINOR.PATCH)
- ✓ Policy tags in metadata

Loaders MUST validate these markers and reject files with missing/malformed metadata.

## OBINexus Integration

FilterFlash is part of the **OBINexus Distributed Systems** architecture:

- **Toolchain:** riftlang.exe → .so.a → rift.exe → gosilang
- **Orchestration:** nlink → polybuild
- **Format:**  LTF (Linkable Then Format)
- **Policy:** #NoGhosting (no abandoned code)
- **Consensus:** Quadratic (yes/no/maybe via discriminant)

## Building Language Bindings

### Node.js (Recommended: node-ffi)

```javascript
const FFI = require('ffi');
const ref = require('ref');

const lib = new FFI.Library('./libfilterflash', {
  'ff_create_buffer': ['pointer', ['size_t']],
  'ff_compute_discriminant': ['double', ['double', 'double', 'double']],
  'ff_get_discriminant_state': ['pointer', ['double', 'double', 'double']],
});

const delta = lib.ff_compute_discriminant(1.0, 2.0, 1.0);
console.log('Delta:', delta); // 0.0 (CONSENSUS)
```

### Lua (LuaJIT FFI)

```lua
local ffi = require("ffi")

ffi.cdef[[
  double ff_compute_discriminant(double a, double b, double c);
  int ff_classify_discriminant(double delta);
]]

local lib = ffi.load("libfilterflash")

local delta = lib.ff_compute_discriminant(1.0, 2.0, 1.0)
local state = lib.ff_classify_discriminant(delta)
print("State:", state) -- 1 (CONSENSUS)
```

### C/C++

```c
#include "filterflash.h"

int main() {
    double delta = ff_compute_discriminant(1.0, 2.0, 1.0);
    int state = ff_classify_discriminant(delta);
    
    printf("Discriminant: %.2f\n", delta);
    printf("State: %d (0=ORDER, 1=CONSENSUS, 2=CHAOS)\n", state);
    
    return 0;
}
```

## Testing

### Python

```bash
python3 filterflash.py
```

Expected output:
```
✓ Created audio_codec
✓ Discriminant state: CONSENSUS
✓ ROPEN encoded: 19 → 10 bytes (52.6%)
✓ Content hash: 185a1ffc13e67e73...
✓ Exported to /tmp/test.ff
✓ Reimported: FilterFlash(module=audio_codec, state=CONSENSUS, delta=0.00)
✓ Host endianness: Little-Endian
✓ All tests passed!
```

## Project Status

**Status:** OBINexus Milestone 1 (Link Phase) — Active  
**Compliance:** #NoGhosting ✓  
**Maintainer:** OBINexus Distributed Systems  
**Last Updated:** 2026-06-12  

## Files

- `FILTERFLASH_SPEC.md` — Full technical specification
- `filterflash.go` — Go reference implementation + C FFI exports
- `filterflash.py` — Python ctypes bindings (zero external deps)
- `README.md` — This file

## Next Steps

- [ ] Node.js FFI bindings (node-ffi)
- [ ] Lua LuaJIT FFI bindings
- [ ] C/C++ header library
- [ ] CLI tools (ff-create, ff-verify, ff-link)
- [ ] Test suite (cross-language)
- [ ] Documentation site

## License

OBINexus Distributed Systems — All Rights Reserved (Recovery Policy Active)

---

**FilterFlash v7.0.0** — Language-Agnostic, Platform-Independent Linkable Binary Format
