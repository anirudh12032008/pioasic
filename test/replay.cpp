// Replays model traces into the Verilated design and compares, at every clock, the three pad
// buses and a CRC32 of all engine registers plus the shared state. Traces come from
// tools/mktraces.py. Exit status 0 = every clock of every trace equal.
//
// Trace file: "PIOT", uint32 clock count, then per clock 9 bytes:
//   ui_in, uio_in, uo_out, uio_out, uio_oe (model pads before the edge), uint32 state CRC.
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <vector>
#include <zlib.h>
#include "Vvtop.h"
#include "verilated.h"

static void tick(Vvtop* t) {
  t->clk = 1; t->eval();
  t->clk = 0; t->eval();
}

static uint32_t state_crc(Vvtop* t) {
  uint8_t buf[4 * 28 + 8];
  std::memcpy(buf, t->dbg_eng0.data(), 28);
  std::memcpy(buf + 28, t->dbg_eng1.data(), 28);
  std::memcpy(buf + 56, t->dbg_eng2.data(), 28);
  std::memcpy(buf + 84, t->dbg_eng3.data(), 28);
  uint64_t top = t->dbg_top;
  std::memcpy(buf + 112, &top, 8);
  return crc32(0L, buf, sizeof buf);
}

static long replay(const char* path, bool pads_only) {
  FILE* f = std::fopen(path, "rb");
  if (!f) { std::printf("%s: cannot open\n", path); return -1; }
  char magic[4]; uint32_t n = 0;
  if (std::fread(magic, 1, 4, f) != 4 || std::memcmp(magic, "PIOT", 4) || std::fread(&n, 4, 1, f) != 1) {
    std::printf("%s: not a trace\n", path); std::fclose(f); return -1;
  }
  std::vector<uint8_t> rec(9u * n);
  size_t got = std::fread(rec.data(), 9, n, f);
  std::fclose(f);
  if (got != n) { std::printf("%s: truncated\n", path); return -1; }

  Vvtop* t = new Vvtop;
  t->clk = 0; t->rst_n = 0; t->ui_in = 4; t->uio_in = 0xFF; t->eval();
  for (int i = 0; i < 4; i++) tick(t);
  t->rst_n = 1;
  tick(t); tick(t);                       // the reset synchroniser releases the design after two clocks
  long bad = -1;
  for (uint32_t i = 0; i < n; i++) {
    const uint8_t* r = &rec[9u * i];
    uint32_t want; std::memcpy(&want, r + 5, 4);
    bool pads = t->uo_out == r[2] && t->uio_out == r[3] && t->uio_oe == r[4];
    if (!pads || (!pads_only && state_crc(t) != want)) {
      std::printf("%s: MISMATCH at clock %u (%s)\n", path, i, pads ? "internal state" : "pads");
      bad = i;
      break;
    }
    t->ui_in = r[0]; t->uio_in = r[1];
    tick(t);
  }
  t->final();
  delete t;
  return bad >= 0 ? -1 : (long)n;
}

int main(int argc, char** argv) {
  Verilated::commandArgs(argc, argv);
  bool pads_only = false;
  long total = 0; int failed = 0, files = 0;
  for (int i = 1; i < argc; i++) {
    if (!std::strcmp(argv[i], "--pads-only")) { pads_only = true; continue; }
    long n = replay(argv[i], pads_only);
    files++;
    if (n < 0) failed++; else total += n;
  }
  std::printf("%d trace(s), %ld clocks equal, %d failed\n", files, total, failed);
  return failed ? 1 : 0;
}
