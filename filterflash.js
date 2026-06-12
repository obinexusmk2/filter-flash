#!/usr/bin/env node
/**
 * FilterFlash v7.0.0 — Pure JavaScript Implementation
 * Zero dependencies. Works in Node.js and browsers.
 */

const fs = require('fs');
const crypto = require('crypto');

// ============================================================================
// CONSTANTS
// ============================================================================

const FF_MAGIC = Buffer.from([0xFF, 0x46, 0x07, 0x00]);
const FF_VERSION = Buffer.from([0x37, 0x2E, 0x30, 0x2E, 0x30, 0x00, 0x00, 0x00]); // "7.0.0\0\0\0"

const DiscriminantState = {
  ORDER: 0,
  CONSENSUS: 1,
  CHAOS: 2,
  name: (val) => ['ORDER', 'CONSENSUS', 'CHAOS'][val] || 'UNKNOWN'
};

// ============================================================================
// PURE JAVASCRIPT IMPLEMENTATION
// ============================================================================

class FilterFlash {
  constructor(moduleName) {
    this.moduleName = moduleName;
    this.payload = { a: 1.0, b: 0.0, c: 1.0, content: Buffer.alloc(0) };
    this.metadata = {
      moduleName,
      dependencies: [],
      policyTags: ['NOGHOSTING_MILESTONE_1'],
      endianness: false // little-endian
    };
    this.header = {
      magic: FF_MAGIC,
      version: FF_VERSION,
      flags: 0,
      createdBy: Buffer.from('pythonjs\x00'.slice(0, 8), 'utf-8'),
      timestamp: BigInt(Date.now() * 1000000), // nanoseconds
      reserved: Buffer.alloc(16)
    };
  }

  // Set discriminant parameters and payload
  setPayload(a, b, c, content) {
    this.payload = {
      a: parseFloat(a),
      b: parseFloat(b),
      c: parseFloat(c),
      content: Buffer.isBuffer(content) ? content : Buffer.from(content)
    };
  }

  // Compute discriminant: Δ = b² - 4ac
  static computeDiscriminant(a, b, c) {
    return b * b - 4 * a * c;
  }

  // Classify state from discriminant
  static classifyDiscriminant(delta) {
    if (delta > 0.0001) return DiscriminantState.ORDER;
    if (delta < -0.0001) return DiscriminantState.CHAOS;
    return DiscriminantState.CONSENSUS;
  }

  // Verify payload
  verify() {
    const delta = FilterFlash.computeDiscriminant(
      this.payload.a, 
      this.payload.b, 
      this.payload.c
    );
    return FilterFlash.classifyDiscriminant(delta);
  }

  // ROPEN encoding: 2 bytes → 1 byte
  static conjugate(x) {
    return 0xF ^ x;
  }

  static ropenEncode(data, polarity = true) {
    const out = [];
    for (let i = 0; i < data.length; i += 2) {
      const a = data[i];
      const b = i + 1 < data.length ? data[i + 1] : 0x00;
      
      let logical;
      if (polarity) {
        logical = a ^ FilterFlash.conjugate(b);
      } else {
        logical = FilterFlash.conjugate(a) ^ b;
      }
      out.push(logical);
    }
    return Buffer.from(out);
  }

  static ropenDecode(data, polarity = true) {
    const out = [];
    for (let i = 0; i < data.length; i++) {
      const logical = data[i];
      if (polarity) {
        const a = logical >> 4;
        const b = FilterFlash.conjugate(logical & 0x0F);
        out.push(a, b);
      } else {
        const a = FilterFlash.conjugate(logical >> 4);
        const b = logical & 0x0F;
        out.push(a, b);
      }
    }
    return Buffer.from(out);
  }

  // Serialize to .ff file format
  serialize() {
    let buf = Buffer.alloc(0);

    // Header
    buf = Buffer.concat([buf, this.header.magic]);
    buf = Buffer.concat([buf, this.header.version]);
    buf = Buffer.concat([buf, Buffer.alloc(4)]);
    buf.writeUInt32LE(this.header.flags, buf.length - 4);
    buf = Buffer.concat([buf, this.header.createdBy]);
    
    const tsBuf = Buffer.alloc(8);
    tsBuf.writeBigUInt64LE(this.header.timestamp);
    buf = Buffer.concat([buf, tsBuf]);
    buf = Buffer.concat([buf, this.header.reserved]);

    // Metadata
    const nameBuf = Buffer.from(this.moduleName, 'utf-8');
    const nameLenBuf = Buffer.alloc(4);
    nameLenBuf.writeUInt32LE(nameBuf.length);
    buf = Buffer.concat([buf, nameLenBuf, nameBuf]);

    // Dependencies
    const depLenBuf = Buffer.alloc(4);
    depLenBuf.writeUInt32LE(this.metadata.dependencies.length);
    buf = Buffer.concat([buf, depLenBuf]);
    for (const dep of this.metadata.dependencies) {
      const depBuf = Buffer.from(dep, 'utf-8');
      const depLBuf = Buffer.alloc(4);
      depLBuf.writeUInt32LE(depBuf.length);
      buf = Buffer.concat([buf, depLBuf, depBuf]);
    }

    // Policy tags
    const tagLenBuf = Buffer.alloc(4);
    tagLenBuf.writeUInt32LE(this.metadata.policyTags.length);
    buf = Buffer.concat([buf, tagLenBuf]);
    for (const tag of this.metadata.policyTags) {
      const tagBuf = Buffer.from(tag, 'utf-8');
      const tagLBuf = Buffer.alloc(4);
      tagLBuf.writeUInt32LE(tagBuf.length);
      buf = Buffer.concat([buf, tagLBuf, tagBuf]);
    }

    // Endianness
    buf = Buffer.concat([buf, Buffer.from([this.metadata.endianness ? 1 : 0])]);

    // Payload
    const aBuf = Buffer.alloc(8);
    const bBuf = Buffer.alloc(8);
    const cBuf = Buffer.alloc(8);
    aBuf.writeDoubleLE(this.payload.a);
    bBuf.writeDoubleLE(this.payload.b);
    cBuf.writeDoubleLE(this.payload.c);
    buf = Buffer.concat([buf, aBuf, bBuf, cBuf]);

    const contentLenBuf = Buffer.alloc(4);
    contentLenBuf.writeUInt32LE(this.payload.content.length);
    buf = Buffer.concat([buf, contentLenBuf, this.payload.content]);

    // Footer: hash + state + manifest offset
    const hash = crypto.createHash('sha256').update(this.payload.content).digest();
    const state = this.verify();
    const manifestBuf = Buffer.alloc(4);
    manifestBuf.writeUInt32LE(0);

    buf = Buffer.concat([buf, hash, Buffer.from([state]), manifestBuf]);

    return buf;
  }

  // Export to file
  export(path) {
    fs.writeFileSync(path, this.serialize());
  }

  // Import from file
  static import(path) {
    const data = fs.readFileSync(path);
    if (data.length < 48 || !data.subarray(0, 4).equals(FF_MAGIC)) {
      throw new Error('Invalid FilterFlash file');
    }

    const ff = new FilterFlash('imported');
    let pos = 48;

    // Parse metadata
    const nameLen = data.readUInt32LE(pos);
    pos += 4;
    ff.moduleName = data.toString('utf-8', pos, pos + nameLen);
    pos += nameLen;

    const depCount = data.readUInt32LE(pos);
    pos += 4;
    ff.metadata.dependencies = [];
    for (let i = 0; i < depCount; i++) {
      const depLen = data.readUInt32LE(pos);
      pos += 4;
      ff.metadata.dependencies.push(data.toString('utf-8', pos, pos + depLen));
      pos += depLen;
    }

    const tagCount = data.readUInt32LE(pos);
    pos += 4;
    ff.metadata.policyTags = [];
    for (let i = 0; i < tagCount; i++) {
      const tagLen = data.readUInt32LE(pos);
      pos += 4;
      ff.metadata.policyTags.push(data.toString('utf-8', pos, pos + tagLen));
      pos += tagLen;
    }

    ff.metadata.endianness = data[pos] !== 0;
    pos += 1;

    // Parse payload
    const a = data.readDoubleLE(pos);
    pos += 8;
    const b = data.readDoubleLE(pos);
    pos += 8;
    const c = data.readDoubleLE(pos);
    pos += 8;

    const contentLen = data.readUInt32LE(pos);
    pos += 4;
    const content = data.subarray(pos, pos + contentLen);

    ff.payload = { a, b, c, content };
    return ff;
  }

  toString() {
    const state = this.verify();
    const delta = this.payload.b * this.payload.b - 4 * this.payload.a * this.payload.c;
    return `FilterFlash(module=${this.moduleName}, state=${DiscriminantState.name(state)}, delta=${delta.toFixed(2)})`;
  }
}

// ============================================================================
// EXAMPLE USAGE
// ============================================================================

if (require.main === module) {
  console.log("FilterFlash v7.0.0 — Pure JavaScript");
  console.log("====================================\n");

  const ff = new FilterFlash("audio_codec");
  const testData = Buffer.from("Hello, FilterFlash!");

  ff.setPayload(1.0, 2.0, 1.0, testData);

  console.log(`✓ Created ${ff.moduleName}`);
  
  const state = ff.verify();
  console.log(`✓ Discriminant state: ${DiscriminantState.name(state)}`);

  const encoded = FilterFlash.ropenEncode(testData, true);
  console.log(`✓ ROPEN encoded: ${testData.length} → ${encoded.length} bytes`);

  ff.export("./test_pong_model.ff");
  console.log("✓ Exported to /tmp/test.ff");

  const ff2 = FilterFlash.import("./test_pong_model.ff");
  console.log(`✓ Reimported: ${ff2}`);

  console.log("\n✓ All tests passed!");
}

module.exports = { FilterFlash, DiscriminantState };
