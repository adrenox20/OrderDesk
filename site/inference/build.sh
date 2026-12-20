#!/bin/sh
set -eu
"${CC:-clang}" --target=wasm32 -O3 -ffast-math -msimd128 -fno-builtin -nostdlib -c -o inference/qwen.o inference/qwen.c
"${ZIG:-zig}" wasm-ld --no-entry --export-all --allow-undefined -o public/v6/qwen.wasm inference/qwen.o
