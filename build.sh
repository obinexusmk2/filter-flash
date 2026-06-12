#!/bin/bash
# FilterFlash Build Script

set -e

echo "FilterFlash v7.0.0 Build"
echo "========================"

# Detect platform
OS=$(uname -s)
ARCH=$(uname -m)

if [ "$OS" = "Linux" ]; then
    LIBNAME="libfilterflash.so"
    BUILDMODE="c-shared"
elif [ "$OS" = "Darwin" ]; then
    LIBNAME="libfilterflash.dylib"
    BUILDMODE="c-shared"
else
    echo "Unsupported OS: $OS"
    exit 1
fi

echo "Target: $OS / $ARCH"
echo "Library: $LIBNAME"

# Build Go library
echo "Building Go FFI library..."
go build -buildmode=$BUILDMODE -o $LIBNAME filterflash.go

if [ -f "$LIBNAME" ]; then
    echo "✓ Built: $LIBNAME"
    ls -lh $LIBNAME
else
    echo "✗ Build failed"
    exit 1
fi

# Create symlink for Python
echo "Creating symlink for Python ctypes..."
if [ -L "libfilterflash" ]; then
    rm libfilterflash
fi
ln -s $LIBNAME libfilterflash

echo "✓ Ready to use:"
echo "  Python: python3 filterflash.py"
echo "  Go:     import 'filterflash'"
echo "  C/FFI:  dlopen('$LIBNAME')"
