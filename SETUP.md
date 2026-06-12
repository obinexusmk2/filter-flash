# FilterFlash v7.0.0 — Setup Guide

## Quick Start (No Build Required)

FilterFlash works **out of the box** with pure Python and JavaScript implementations:

### Python

```bash
python3 filterflash.py
```

✓ Creates `test.ff` with pure Python (no native library needed)

### Node.js

```bash
node filterflash.js
```

✓ Zero npm dependencies, pure JavaScript

---

## Building the Native Library (Optional)

For **maximum performance**, build the Go FFI library:

### Prerequisites

- **Go 1.18+** (from https://golang.org/)
- **GCC/Clang** (for cgo)
  - **Windows**: MinGW-w64 or MSVC
  - **Linux**: `apt-get install gcc`
  - **macOS**: Xcode Command Line Tools

### Linux / macOS

```bash
./build.sh
```

Output: `libfilterflash.so` (Linux) or `libfilterflash.dylib` (macOS)

### Windows

```bash
build.bat
```

Output: `filterflash.dll`

If MinGW/GCC is not found, install:

- **Option 1:** MSYS2 MinGW (recommended)
  ```powershell
  # Via Chocolatey
  choco install mingw
  ```

- **Option 2:** Install Go with mingw-w64 bundled
  - Download from https://golang.org/dl/ and select mingw variant

### Verify Build

After building, test with:

```bash
python3 filterflash.py
```

You should see:
```
✓ Discriminant state: CONSENSUS
```

If you see "Using pure Python implementation", the native library wasn't found. That's fine—Python will use the pure version.

---

## Language Examples

### Python (Pure or Native)

```python
from filterflash import FilterFlash, DiscriminantState

ff = FilterFlash("my_module")
ff.set_payload(1.0, 2.0, 1.0, b"data")
print(ff.verify())  # DiscriminantState.CONSENSUS

ff.export("output.ff")
ff2 = FilterFlash.import_file("output.ff")
```

### JavaScript/Node.js (Pure)

```javascript
const { FilterFlash, DiscriminantState } = require('./filterflash.js');

const ff = new FilterFlash("my_module");
ff.setPayload(1.0, 2.0, 1.0, Buffer.from("data"));
console.log(ff.verify());  // 1 (CONSENSUS)

ff.export("output.ff");
const ff2 = FilterFlash.import("output.ff");
```

### Go (Native Library or Direct)

```go
package main

import "fmt"

func main() {
    // Use filterflash.go directly or link the compiled library
    delta := ComputeDiscriminant(1.0, 2.0, 1.0)
    state := ClassifyDiscriminant(delta)
    fmt.Println(state)  // 1 (CONSENSUS)
}
```

---

## Troubleshooting

### Problem: "Cannot find module 'ffi-napi'"
**Solution:** Use `filterflash.js` (pure JavaScript) instead of `example_nodejs.js`
```bash
node filterflash.js
```

### Problem: "cc1.exe: 64-bit mode not compiled in" (Windows)
**Solution:** GCC is misconfigured. Install MinGW-w64:
```powershell
choco install mingw
```
Then re-run `build.bat`

### Problem: "go: command not found" (WSL/Linux)
**Solution:** Install Go:
```bash
# Ubuntu/Debian
sudo apt-get install golang-go

# macOS
brew install go
```

### Problem: Native library builds but Python doesn't use it
**Check:**
1. Library in same directory as `filterflash.py`?
2. Correct filename? (`.so`, `.dylib`, `.dll`)
3. Check console output for "Using pure Python implementation"

---

## File Compatibility

All formats are compatible:

- `output.ff` created by Python can be read by JavaScript ✓
- `output.ff` created by JavaScript can be read by Python ✓
- `.ff` files are platform-independent (endianness handled automatically)

---

## Platform Matrix

| Platform | Python | Node.js | Go Lib |
|----------|--------|---------|--------|
| Linux x64 | ✓ Pure + Native | ✓ Pure | ✓ Build |
| macOS x64 | ✓ Pure + Native | ✓ Pure | ✓ Build |
| macOS ARM | ✓ Pure + Native | ✓ Pure | ✓ Build |
| Windows x64 | ✓ Pure + Native | ✓ Pure | ✓ Build |
| Windows ARM | ✓ Pure | ✓ Pure | ⚠ Tier 2 |

**Pure** = Works without building native library  
**Native** = Faster if you build with Go  
**Build** = Can build native library

---

## Next: Use FilterFlash

See `README.md` for examples and API documentation.

```bash
python3 filterflash.py           # Test Python
node filterflash.js              # Test JavaScript
./build.sh && python3 filterflash.py  # Test with native library
```

---

## Support

For issues, check:
1. Do you have Go 1.18+? (`go version`)
2. Do you have GCC? (`gcc --version`)
3. Is the native library in the same directory?
4. Run the example scripts to diagnose

FilterFlash works **without** the native library—it's just faster with it.

