---
name: RIFF-aware sound dump diagnostics
overview: Adjust `dump_sounds` so MIDI-related magic scans skip the 12-byte RIFF container header (avoiding spurious hits on the form FourCC like `RMID`), and log the RIFF size field and form type explicitly per the RIFF layout.
todos:
  - id: riff-log
    content: "In dump_sounds.rs: log RIFF id, LE size at +4, form FourCC at +8; optional debug truncation check"
    status: completed
  - id: scan-payload
    content: Restrict magic scan to data[12..] when RIFF; adjust reported offsets; dedupe warn vs info
    status: completed
  - id: doc-claude
    content: One-line CLAUDE.md update under dump_sounds / Debugging Game Data
    status: completed
isProject: false
---

# RIFF-aware diagnostics in `dump_sounds`

## Context

The diagnostic block lives in [`openmm-data/src/bin/dump_sounds.rs`](openmm-data/src/bin/dump_sounds.rs) (lines 29–55). It currently scans the **entire** decompressed buffer for `MThd`, `XMID`, `XDIR`, `RMID`. That reports offset `0x8` for legitimate **RIFF/RMID** files because the form type at bytes 8–12 is literally `RMID` — noisy and not “embedded” MIDI.

[`find_chunk`](openmm-data/src/assets/snd.rs) already documents that RIFF payload starts at offset 12; the game’s WAV handling in [`openmm/src/game/sound/mod.rs`](openmm/src/game/sound/mod.rs) also assumes the same layout.

**Note:** `archive.get()` applies `SndExt::get()`, which may **decode IMA-ADPCM** and emit a fresh `RIFF/WAVE`. Diagnostics therefore reflect **post-`get()`** bytes, not always the raw archive payload. This plan does not change that; it only makes logging/scanning consistent with whatever `get()` returns.

## Proposed behavior

1. **RIFF header line (always when `len >= 12` and `RIFF` at 0)**  
   Log a single structured line, for example at `info!` level:
   - Bytes 0–3: `RIFF`
   - Bytes 4–7: chunk size **little-endian** (per spec: size of rest of file after this field, i.e. typically `file_len - 8`)
   - Bytes 8–11: form type FourCC (`WAVE`, `RMID`, `AVI `, etc.) using `String::from_utf8_lossy`

   Optionally add a **debug** line comparing `8 + riff_size` to `wav_bytes.len()` to spot truncated RIFFs (aligns with logic in [`snd.rs` `get_file`](openmm-data/src/assets/provider/archive/snd.rs) around the truncated-RIFF fix).

2. **Magic scan only after the RIFF header when applicable**  
   - If `wav_bytes.len() >= 12` and `&wav_bytes[0..4] == b"RIFF"`: search only in `&wav_bytes[12..]`, and report **absolute** offset as `12 + pos`.
   - Otherwise: search the full slice (raw non-RIFF payloads, e.g. MIDI starting with `MThd` at 0).

   Keep the same `magics` list unless you want to drop `RMID` from the scan entirely (after this change, `RMID` only appears if it occurs **inside** the RIFF payload, not as the form tag).

3. **Replace redundant warning**  
   The current `non-WAVE RIFF header` warning overlaps the new RIFF line. Prefer one clear log: e.g. `info!` for any form type, and `warn!` only when something is inconsistent (truncation, or unknown/weird form if you want stricter policy).

## Implementation shape

- Add a small local function or inline block in `dump_sounds.rs` to avoid duplicating slice logic, e.g. `fn riff_payload_scan_start(data: &[u8]) -> usize`.
- No changes required to [`snd.rs`](openmm-data/src/assets/provider/archive/snd.rs) gap scanner unless you want the same “skip first 12 if RIFF” rule there too (gaps are **raw** archive gaps; different context).

## Documentation

Per workspace Rule 1, add a **one-line** note where dump commands are documented ([`CLAUDE.md`](CLAUDE.md) “Debugging Game Data” / `make dump_sounds`) that `dump_sounds` logs RIFF form/size and scans for MIDI signatures only in the RIFF payload (after byte 12) when the file is RIFF.

## Verification

- Run `cargo run -p openmm-data --bin dump_sounds` (with `RUST_LOG=info` or `warn`) against real `Audio.snd` and confirm: RMID-form entries no longer spam “signature at 0x8”; any true in-payload hits still report correct offsets.

No new automated test is strictly required (developer-tool logging), unless you extract a pure helper and want a tiny unit test with a synthetic `RIFF` + `RMID` at 8 + dummy payload containing `XMID` at a known offset.
