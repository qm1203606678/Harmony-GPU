#!/usr/bin/env python3
"""Export GPU counter samples from a Perfetto trace to Excel-friendly CSV wide tables.

Only Python 3 standard-library modules are needed. Preserves every raw GPU counter
sample in the long CSV. Exact-timestamp wide files are generated in a streaming
way without loading the whole trace/query result into browser or RAM.
"""
from __future__ import annotations

import argparse
import csv
import subprocess
import sys
from pathlib import Path

MAX_EXCEL_ROWS = 1_048_576
MAX_EXCEL_COLS = 16_384
SQL_FILE = Path(__file__).with_name("gpu_counters.sql")


def query_to_csv(trace: Path, processor: Path, sql_file: Path, out_csv: Path) -> None:
    if not trace.is_file():
        raise FileNotFoundError(f"Trace not found: {trace}")
    if not processor.is_file():
        raise FileNotFoundError(f"trace_processor not found: {processor}")
    if not sql_file.is_file():
        raise FileNotFoundError(f"SQL file not found: {sql_file}")
    if processor.suffix.lower() == ".exe":
        command = [str(processor)]
    else:
        command = [sys.executable, str(processor)]
    command += ["query", "--format", "csv", "-f", str(sql_file), str(trace)]
    print("[1/3] Exporting all GPU counter samples using native Trace Processor ...", flush=True)
    with out_csv.open("wb") as out:
        result = subprocess.run(command, stdout=out, stderr=subprocess.PIPE)
    if result.returncode != 0:
        out_csv.unlink(missing_ok=True)
        raise RuntimeError(
            f"Trace Processor failed (exit={result.returncode}):\n"
            + result.stderr.decode("utf-8", errors="replace")[-4000:]
        )
    print(f"      Long/raw CSV saved: {out_csv} ({out_csv.stat().st_size:,} bytes)")


def metadata(csv_path: Path) -> tuple[dict[str, str], int]:
    tracks: dict[str, str] = {}
    sample_count = 0
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        required = {"relative_ns", "track_id", "counter_name", "unit", "value"}
        if not reader.fieldnames or not required.issubset(reader.fieldnames):
            raise ValueError(f"Wrong long CSV header: {reader.fieldnames!r}")
        for row in reader:
            tid = row["track_id"]
            if tid not in tracks:
                name = row["counter_name"] or "Unnamed Counter"
                unit = row["unit"] or ""
                label = f"{name} ({unit}) [track_{tid}]" if unit else f"{name} [track_{tid}]"
                if label[:1] in ("=", "+", "-", "@"):
                    label = "'" + label  # Prevent Excel treating a header as a formula.
                tracks[tid] = label
            sample_count += 1
    return tracks, sample_count


def export_wide(raw_path: Path, output_dir: Path, tracks: dict[str, str], sample_count: int) -> None:
    # Track IDs are stable string identifiers; use numeric order where possible.
    tids = sorted(tracks, key=lambda s: (not s.isdigit(), int(s) if s.isdigit() else s))
    headings = ["relative_ns", "time_s"] + [tracks[t] for t in tids]
    if len(headings) > MAX_EXCEL_COLS:
        raise ValueError(
            f"{len(headings)} columns exceed Excel's {MAX_EXCEL_COLS}-column limit. "
            "Split by GPU/group or export a long table instead."
        )
    lookup = {t: i + 2 for i, t in enumerate(tids)}
    print(f"[2/3] Found {len(tids)} distinct GPU counters and {sample_count:,} samples.")
    print("[3/3] Writing exact-timestamp wide CSV(s), streaming by timestamp ...", flush=True)

    dest_idx = 0
    rows_in_current_file = 0
    writer = None
    out = None
    total_rows = 0
    paths: list[Path] = []

    def ensure_writer():
        nonlocal dest_idx, rows_in_current_file, writer, out
        if writer is None or rows_in_current_file >= MAX_EXCEL_ROWS - 1:
            if out is not None:
                out.close()
            dest_idx += 1
            path = output_dir / f"gpu_counters_wide_part{dest_idx:03d}.csv"
            out = path.open("w", encoding="utf-8-sig", newline="")
            writer = csv.writer(out)
            writer.writerow(headings)
            paths.append(path)
            rows_in_current_file = 0
        return writer

    def write_timestamp(ts: str | None, values: dict[str, list[str]]):
        nonlocal rows_in_current_file, total_rows
        if ts is None:
            return
        # If one track has multiple samples at the exact same timestamp,
        # produce duplicate-time rows to avoid silently dropping them.
        repeat = max((len(v) for v in values.values()), default=0)
        ns = int(ts)
        sign = "-" if ns < 0 else ""
        abs_ns = abs(ns)
        secs = f"{sign}{abs_ns // 1_000_000_000}.{abs_ns % 1_000_000_000:09d}"
        for j in range(repeat):
            row = [ts, secs] + [""] * len(tids)
            for track_id, vs in values.items():
                if j < len(vs):
                    row[lookup[track_id]] = vs[j]
            ensure_writer().writerow(row)
            rows_in_current_file += 1
            total_rows += 1

    current_ns: str | None = None
    samples: dict[str, list[str]] = {}
    try:
        with raw_path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                timestamp = row["relative_ns"]
                tid = row["track_id"]
                if current_ns is not None and timestamp != current_ns:
                    write_timestamp(current_ns, samples)
                    samples = {}
                current_ns = timestamp
                samples.setdefault(tid, []).append(row["value"])
            write_timestamp(current_ns, samples)
    finally:
        if out is not None:
            out.close()

    print(f"      Done: {total_rows:,} time rows, {len(tids)} GPU counter columns.")
    for path in paths:
        print(f"      {path}")
    if not paths:
        print("      No GPU counter samples found; check the trace and recording settings.")
    if len(paths) > 1:
        print("      The wide table was split to respect Excel's per-sheet row limit.")
    print("      Open a wide CSV in Excel -> Save As -> Excel Workbook (*.xlsx).")
    print("      Blank cells mean no sample at that precise timestamp, not zero.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Export all Perfetto GPU Counters to Excel-compatible wide CSV")
    parser.add_argument("--trace", type=Path, help="Input .perfetto-trace file")
    parser.add_argument("--processor", type=Path, default=Path(__file__).with_name("trace_processor"),
                        help="Path to downloaded trace_processor wrapper or .exe")
    parser.add_argument("--out", type=Path, default=Path.cwd(), help="Output directory")
    parser.add_argument("--from-long", type=Path,
                        help="Skip the Perfetto query; pivot an existing gpu_counters_long.csv")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    long_csv = args.from_long if args.from_long else args.out / "gpu_counters_long.csv"
    try:
        if not args.from_long:
            if args.trace is None:
                parser.error("--trace is required unless --from-long is supplied")
            query_to_csv(args.trace.resolve(), args.processor.resolve(), SQL_FILE, long_csv)
        tracks, n = metadata(long_csv)
        export_wide(long_csv, args.out, tracks, n)
        return 0
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
