#!/bin/sh
# Build the tinf decompressor from source.
set -e
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
gcc -O2 -o "$SCRIPT_DIR/tinf/tinf_decompress" \
    "$SCRIPT_DIR/tinf/tinf_decompress.c" \
    "$SCRIPT_DIR/tinf/tinflate.c"
echo "Built: $SCRIPT_DIR/tinf/tinf_decompress"
