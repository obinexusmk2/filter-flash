# FilterFlash (`.ff`) Format Specification v7.0.0

**Status:** OBINexus Milestone 1 (Link Phase) — #NoGhosting Compliant  
**Authors:** OBINexus Distributed Systems  
**Date:** 2026-06-12  
**Classification:** Platform-Agnostic Linkable Binary Format

---

## 1. Executive Summary

FilterFlash (`.ff`) is a **language-agnostic, platform-independent binary format** designed for:

- **Cross-language consumption** via FFI (Foreign Function Interface)
- **Zero external dependencies** — stdlib-only implementations
- **Quadratic consensus verification** — deterministic state classification (ORDER/CONSENSUS/CHAOS)
- **Module composition** — linkable `.ff` artifacts at runtime
- **Transparent endianness** — automatic platform detection
- **#NoGhosting compliance** — policy metadata and versioning

The format achieves **2:1 compression** via ROPEN sparse duplex encoding and validates data integrity using discriminant-based flash verification (Δ = b² - 4ac).

---

## 2. Format Overview

### 2.1 File Structure

```
┌─────────────────────────────────────────────┐
│   FF_HEADER (48 bytes)                      │
│   • Magic: "FF\x07\x00" (4 bytes)          │
│   • Version: 7.0.0 (8 bytes ASCII)          │
│   • Flags: Endianness, Compression (4 bytes)│
│   • CreatedBy: riftlang identifier (8 bytes)│
│   • Timestamp (8 bytes, Unix nanoseconds)   │
│   • Reserved (8 bytes)                      │
├─────────────────────────────────────────────┤
│   METADATA_SECTION (variable)               │
│   • Module name (null-terminated)           │
│   • Linkage targets (list of module names)  │
│   • Policy tags (#NoGhosting, etc.)         │
│   • Platform constraints (little/big endian)│
├─────────────────────────────────────────────┤
│   PAYLOAD_SECTION (variable)                │
│   • Discriminant parameters (A, B, C)       │
│   • Encoded content (ROPEN sparse duplex)   │
│   • Trident verification packets            │
├─────────────────────────────────────────────┤
│   FOOTER (32 bytes)                         │
│   • Content hash [32 bytes SHA-256]         │
│   • Discriminant state (ORDER/CONSENSUS/...) │
│   • Linking manifest (offset table)         │
└─────────────────────────────────────────────┘
```

### 2.2 Binary Layout (Little-Endian by Default)

| Offset | Size | Field | Type | Description |
|--------|------|-------|------|-------------|
| 0 | 4 | Magic | `[4]byte` | `0xFF, 0x46, 0x07, 0x00` = "FF\x07\x00" |
| 4 | 8 | Version | `[8]byte` | ASCII "7.0.0\x00\x00\x00" |
| 12 | 4 | Flags | `uint32` | Bit 0=Endianness, Bits 1-3=Compression |
| 16 | 8 | CreatedBy | `[8]byte` | Creator signature (e.g., "riftlng" + null) |
| 24 | 8 | Timestamp | `uint64` | Unix nanoseconds |
| 32 | 16 | Reserved | `[16]byte` | Future extensions |

---

## 3. Quadratic Consensus Model

The FilterFlash format uses the **discriminant formula** to classify state:

### 3.1 Discriminant Computation

Given coefficients A, B, C (embedded in payload):

$$\Delta = B^2 - 4AC$$

State classification:

| Δ Value | State | Meaning | RWX Permissions |
|---------|-------|---------|-----------------|
| Δ > 0 | **ORDER** | Two real roots; data coherent | Full (RWX) |
| Δ = 0 | **CONSENSUS** | Single root; flash point; consensus achieved | Full (RWX) |
| Δ < 0 | **CHAOS** | Complex roots; enzyme repair needed | Read only (R) |

### 3.2 Bipartite Consensus Derivation

Discriminant parameters are derived from payload statistics:

```
consensus_level = |entropy(payload) + sin(wheel_position°) / 180| / 2.0

A = 1.0 (fixed)
B = consensus_level × 4.0  ∈ [0, 4]
C = 1.0 (fixed)
```

Where `entropy(payload)` is the proportion of set bits in the payload.

| Consensus | B Value | Δ Result | State |
|-----------|---------|----------|-------|
| 1.0 (full coherence) | 4.0 | 12 > 0 | ORDER |
| 0.5 (consensus flash) | 2.0 | 0 = 0 | CONSENSUS |
| 0.0 (chaos) | 0.0 | -4 < 0 | CHAOS |

---

## 4. Trident Channel Architecture

FilterFlash verification uses **three independent channels** in a unidirectional flow:

```
Input Payload
    ↓
[CHANNEL 0: TRANSMITTER] — Encodes via ROPEN (2→1)
    ↓ (encoded packet)
[CHANNEL 1: RECEIVER] — Decodes, extracts payload
    ↓ (decoded packet + hash)
[CHANNEL 2: VERIFIER] — Validates via discriminant flash
    ↓ (verification result: ORDER/CONSENSUS/CHAOS)
Output (verified or enzyme-repaired)
```

### 4.1 Trident Packet Structure

Each packet maintains integrity across channels:

```c
struct TridentPacket {
    // Header: route & versioning
    struct {
        uint8_t channel_id;           // 0=TX, 1=RX, 2=VF
        uint32_t sequence_token;      // monotonic counter
        uint64_t timestamp_ns;        // Unix nanoseconds
        uint8_t codec_version;        // 1/3 per channel
    } header;

    // Payload: actual data
    struct {
        uint8_t message_hash[32];     // SHA-256 prefix
        uint32_t content_length;
        uint8_t *content;             // ROPEN-encoded bytes
    } payload;

    // Verification: permissions & consensus
    struct {
        uint8_t rwx_flags;            // RWX permission bits
        uint8_t consensus_sig[64];    // Consensus signature
        char *human_rights_tag;       // Policy marker
    } verification;

    // Topology: channel routing
    struct {
        uint8_t next_channel;
        uint8_t prev_channel;
        uint8_t wheel_position;       // 0°, 120°, 240°
    } topology;
};
```

### 4.2 RWX Permission Model

Permissions are derived from channel state and consensus:

```
RWX_READ    = 0x04  (100 in binary)
RWX_WRITE   = 0x02  (010 in binary)
RWX_EXECUTE = 0x01  (001 in binary)
RWX_FULL    = 0x07  (111 in binary)
```

**State→Permission Mapping:**

| State | RWX Flags | Interpretation |
|-------|-----------|-----------------|
| TRANSMITTER (TX) | WRITE (0x02) | Channel may write/encode |
| RECEIVER (RX) | READ (0x04) | Channel may read/decode |
| VERIFIER (VF) ORDER | FULL (0x07) | Verified; all ops allowed |
| VERIFIER (VF) CONSENSUS | FULL (0x07) | Flash point; consensus ok |
| VERIFIER (VF) CHAOS | READ (0x04) | Enzyme repair pending |

---

## 5. ROPEN Sparse Duplex Encoding (2→1)

ROPEN compresses two physical bytes → one logical byte via XOR conjugation.

### 5.1 Nibble Conjugation

```
Conjugate(x) := 0xF ⊕ x
```

Example: `Conjugate(0x3) = 0xF ⊕ 0x3 = 0xC`

### 5.2 2→1 Duplex Logic

Given two bytes `a, b`:

```
// Polarity A (positive)
logical_byte := a ⊕ Conjugate(b)

// Polarity B (negative)
logical_byte := Conjugate(a) ⊕ b
```

Both produce deterministic compression: 2 bytes → 1 byte (50% reduction).

### 5.3 Example

| Input A | Input B | Conjugate(B) | Output (polarity+) | Confidence |
|---------|---------|--------------|-------------------|------------|
| 0xA5 | 0x3C | 0xC3 | 0xA5 ⊕ 0xC3 = 0x66 | 1.0 |
| 0xB2 | 0x4F | 0xB0 | 0xB2 ⊕ 0xB0 = 0x02 | 1.0 |

---

## 6. Module Linking Protocol

FilterFlash modules can reference and compose other `.ff` files at runtime.

### 6.1 Module Identifier

Each `.ff` file declares a module name in metadata:

```c
struct ModuleMetadata {
    char name[64];              // e.g., "audio_codec.ff"
    char dependencies[10][64];  // Array of module names to link
    uint32_t entry_offset;      // Byte offset to entry point
    uint8_t version[4];         // Semantic version
};
```

### 6.2 Linking Resolution

At load time, resolve dependencies:

1. **Locate** each dependency `.ff` file (search path or registry)
2. **Validate** magic number and version compatibility
3. **Verify** discriminant state (must be ORDER or CONSENSUS, not CHAOS)
4. **Bind** symbols via offset table in footer
5. **Execute** entry point if callable

### 6.3 Linking Manifest

Footer contains offset table:

```c
struct LinkingManifest {
    uint32_t module_offset;     // Where module data starts
    uint32_t dependency_count;
    struct {
        uint32_t name_offset;   // Offset to dependency name
        uint32_t module_offset; // Where linked module starts
    } dependencies[dependency_count];
};
```

---

## 7. Endianness Handling

FilterFlash automatically detects and converts endianness.

### 7.1 Endianness Flag

In FF_HEADER, bit 0 of `Flags`:

```
Flags & 0x01 == 0  →  Little-endian (default)
Flags & 0x01 == 1  →  Big-endian
```

### 7.2 Runtime Detection

On load:

```go
func DetectHostEndianness() bool {
    val := uint16(0x0102)
    ptr := (*[2]uint8)(unsafe.Pointer(&val))
    return ptr[0] == 0x01  // true if big-endian (Motorola)
}
```

### 7.3 Conversion

Multi-byte fields (uint32, uint64) are converted if `host_endian != file_endian`:

```go
func (r *FFReader) ReadUint32() uint32 {
    v := binary.LittleEndian.Uint32(r.buf)
    if r.file_big_endian && !r.host_big_endian {
        v = bits.ReverseBytes32(v)
    }
    return v
}
```

---

## 8. #NoGhosting Compliance

FilterFlash enforces the OBINexus #NoGhosting policy:

### 8.1 Compliance Markers

In metadata section, include:

```c
struct NoGhostingMarker {
    char policy_tag[32];        // "NOGO_MILESTONE_1"
    uint32_t created_timestamp; // Never null/abandoned
    uint8_t author_id[32];      // SHA-256 of creator
    char recovery_contact[128]; // Email for maintenance
};
```

### 8.2 Versioning & Recovery

- **Version string** is mandatory (never empty)
- **Timestamp** prevents stale artifacts
- **Contact info** enables recovery if project suspended
- **Semantic versioning** required (MAJOR.MINOR.PATCH)

### 8.3 Policy Enforcement

Loaders MUST:

1. Verify `created_timestamp` is not zero
2. Check `recovery_contact` is non-empty
3. Reject files with malformed version strings
4. Log #NoGhosting status to audit trail

---

## 9. Implementation Requirements

### 9.1 FFI Compatibility (C ABI)

All implementations MUST expose a C-compatible interface:

```c
// Core read/write functions
typedef struct {
    uint8_t *data;
    size_t len;
} FFBuffer;

FFBuffer* ff_create_buffer(size_t capacity);
void ff_free_buffer(FFBuffer *buf);

int ff_read_file(const char *path, FFBuffer *out);
int ff_write_file(const char *path, const FFBuffer *data);

// Verification
int ff_verify_packet(const uint8_t *packet, size_t len);
int ff_get_discriminant_state(double a, double b, double c);
```

### 9.2 Language Bindings (Required)

- **Go**: Native library + cgo exports
- **Python**: ctypes bindings (zero external deps)
- **Node.js**: node-ffi or native addon
- **Lua**: LuaJIT FFI interface
- **C/C++**: Direct header includes

### 9.3 Platform Support

| Platform | .so/.a | .dll | .dylib | Support |
|----------|--------|------|--------|---------|
| Linux (x86_64) | ✓ | — | — | Tier 1 |
| Linux (ARM64) | ✓ | — | — | Tier 1 |
| macOS (x86_64) | — | — | ✓ | Tier 1 |
| macOS (ARM64) | — | — | ✓ | Tier 1 |
| Windows (x86_64) | — | ✓ | — | Tier 1 |
| Windows (ARM64) | — | ✓ | — | Tier 2 |

---

## 10. Error Codes

| Code | Name | Meaning |
|------|------|---------|
| 0 | FF_OK | Success |
| 1 | FF_ERR_MAGIC | Invalid magic number |
| 2 | FF_ERR_VERSION | Version incompatibility |
| 3 | FF_ERR_ENDIAN | Endianness conversion failed |
| 4 | FF_ERR_CHECKSUM | Hash mismatch |
| 5 | FF_ERR_DISCRIMINANT | Discriminant computation failed |
| 6 | FF_ERR_CHAOS | Discriminant state is CHAOS (needs repair) |
| 7 | FF_ERR_LINK_NOTFOUND | Dependency module not found |
| 8 | FF_ERR_LINK_INCOMPATIBLE | Dependency version mismatch |
| 9 | FF_ERR_NOGO_POLICY | #NoGhosting compliance failure |

---

## 11. Example: Creating a FilterFlash File

```go
// Create header
header := FFHeader{
    Magic: [4]byte{0xFF, 0x46, 0x07, 0x00},
    Version: "7.0.0",
    Flags: 0x00, // little-endian
    CreatedBy: "riftlng",
    Timestamp: uint64(time.Now().UnixNano()),
}

// Create payload with discriminant parameters
payload := FFPayload{
    A: 1.0,
    B: 2.0, // for CONSENSUS state
    C: 1.0,
    Content: your_ropen_encoded_data,
}

// Verify discriminant
delta := payload.B*payload.B - 4*payload.A*payload.C
state := if delta > 0 { "ORDER" } else if delta == 0 { "CONSENSUS" } else { "CHAOS" }

// Write to file
buf := serialize(header, payload)
ioutil.WriteFile("output.ff", buf, 0644)
```

---

## 12. References

- **NSIGII Polygatic Codec:** Video encoding with trident verification
- **ROPEN Sparse Duplex:** 2→1 compression via XOR conjugation
- **Discriminant Verification:** Quadratic formula state classification
- **OBINexus #NoGhosting:** Policy framework for artifact recovery
- **LTF (Linkable Then Format):** Runtime linking and execution model

---

## Appendix A: Magic Bytes

```
FF = 0xFF 0x46
Version indicator = 0x07 0x00 (for v7.0.0)
Full magic: 0xFF 0x46 0x07 0x00
```

## Appendix B: Compliance Checklist

- [ ] Magic number validation
- [ ] Version string non-empty
- [ ] Timestamp non-zero (not abandoned)
- [ ] Creator ID recorded
- [ ] Discriminant parameters valid (A, B, C)
- [ ] RWX permissions consistent with state
- [ ] Endianness detected and converted
- [ ] Linking dependencies resolved
- [ ] #NoGhosting metadata present
- [ ] Content hash verified

---

**END OF SPECIFICATION**  
FilterFlash v7.0.0 — OBINexus Distributed Systems — 2026-06-12
