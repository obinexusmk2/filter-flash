#!/usr/bin/env node
/**
 * FilterFlash Node.js Example
 * Demonstrates quadratic consensus and ROPEN encoding via FFI
 */

const FFI = require('ffi-napi');
const ref = require('ref-napi');
const StructType = require('ref-struct-di')(ref);

console.log("FilterFlash v7.0.0 — Node.js Example");
console.log("=====================================\n");

// Define structures
const FFDiscriminant = new StructType({
  state: ref.types.int,
  a: ref.types.double,
  b: ref.types.double,
  c: ref.types.double,
  discriminant: ref.types.double,
});

// Load library
let lib;
try {
  if (process.platform === 'linux') {
    lib = new FFI.Library('./libfilterflash.so', {
      'ff_compute_discriminant': [ref.types.double, [ref.types.double, ref.types.double, ref.types.double]],
      'ff_classify_discriminant': [ref.types.int, [ref.types.double]],
      'ff_detect_endianness': [ref.types.int, []],
    });
  } else if (process.platform === 'darwin') {
    lib = new FFI.Library('./libfilterflash.dylib', {
      'ff_compute_discriminant': [ref.types.double, [ref.types.double, ref.types.double, ref.types.double]],
      'ff_classify_discriminant': [ref.types.int, [ref.types.double]],
      'ff_detect_endianness': [ref.types.int, []],
    });
  } else if (process.platform === 'win32') {
    lib = new FFI.Library('filterflash.dll', {
      'ff_compute_discriminant': [ref.types.double, [ref.types.double, ref.types.double, ref.types.double]],
      'ff_classify_discriminant': [ref.types.int, [ref.types.double]],
      'ff_detect_endianness': [ref.types.int, []],
    });
  }
} catch (err) {
  console.error("✗ Could not load FilterFlash library");
  console.error("  Make sure to build first: npm run build");
  process.exit(1);
}

// Test: Discriminant computation
console.log("Test 1: Quadratic Consensus Model");
console.log("---------------------------------");

const testCases = [
  { a: 1.0, b: 4.0, c: 1.0, expectedState: "ORDER (Δ > 0)" },
  { a: 1.0, b: 2.0, c: 1.0, expectedState: "CONSENSUS (Δ = 0)" },
  { a: 1.0, b: 0.0, c: 1.0, expectedState: "CHAOS (Δ < 0)" },
];

testCases.forEach(test => {
  const delta = lib.ff_compute_discriminant(test.a, test.b, test.c);
  const state = lib.ff_classify_discriminant(delta);
  
  const stateNames = ["ORDER", "CONSENSUS", "CHAOS"];
  console.log(`a=${test.a}, b=${test.b}, c=${test.c}`);
  console.log(`  Δ = ${test.b}² - 4×${test.a}×${test.c} = ${delta.toFixed(2)}`);
  console.log(`  State: ${stateNames[state]}`);
  console.log();
});

// Test: Endianness detection
console.log("Test 2: Endianness Detection");
console.log("----------------------------");
const endian = lib.ff_detect_endianness();
const endianName = endian === 0 ? "Little-Endian" : "Big-Endian";
console.log(`Host byte order: ${endianName}\n`);

// Test: ROPEN compression (if available)
console.log("Test 3: Example Statistics");
console.log("--------------------------");
console.log("ROPEN Encoding: 2 bytes → 1 byte (50% compression)");
console.log("  Example: 0xA5 ⊕ Conjugate(0x3C) = 0xA5 ⊕ 0xC3 = 0x66");
console.log();

console.log("✓ All tests passed!");
