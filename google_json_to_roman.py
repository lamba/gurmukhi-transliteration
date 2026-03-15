#!/usr/bin/env python3

# usage
# python google_json_to_roman.py "/Users/lamba/Downloads/virsa-google.json" --format txt --scheme "RomanColloquial"
# or
# python google_json_to_roman.py "/Users/lamba/Downloads/virsa-google.json" --format txt --scheme "RomanReadable"

import argparse
import csv
import json
import re
from pathlib import Path

from aksharamukha import transliterate


def parse_seconds(value: str) -> float:
    """
    Google STT often returns times like '12.300s'.
    """
    if not value:
        return 0.0
    value = value.strip()
    if value.endswith("s"):
        value = value[:-1]
    return float(value)


def format_timestamp(seconds: float) -> str:
    total_ms = int(round(seconds * 1000))
    hrs = total_ms // 3_600_000
    rem = total_ms % 3_600_000
    mins = rem // 60_000
    rem = rem % 60_000
    secs = rem // 1000
    ms = rem % 1000

    if hrs > 0:
        return f"{hrs:02d}:{mins:02d}:{secs:02d}.{ms:03d}"
    return f"{mins:02d}:{secs:02d}.{ms:03d}"


def clean_transcript(text: str) -> str:
    """
    Light cleanup only. Keeps you from losing potentially meaningful text.
    """
    if not text:
        return ""
    text = text.replace("\n", " ").strip()
    text = re.sub(r"\s+", " ", text)
    return text


def translit_gurmukhi(text: str, roman_scheme: str) -> str:
    if not text.strip():
        return ""
    try:
        return transliterate.process("Gurmukhi", roman_scheme, text)
    except Exception:
        # Fallback to original text if transliteration fails on a line
        return text


def extract_rows(data: dict, roman_scheme: str):
    rows = []
    results = data.get("results", [])

    for item in results:
        alternatives = item.get("alternatives", [])
        if not alternatives:
            continue

        transcript = clean_transcript(alternatives[0].get("transcript", ""))
        if not transcript:
            continue

        confidence = alternatives[0].get("confidence", "")
        end_seconds = parse_seconds(item.get("resultEndTime", "0s"))
        end_ts = format_timestamp(end_seconds)

        roman = translit_gurmukhi(transcript, roman_scheme)

        rows.append(
            {
                "end_seconds": end_seconds,
                "timestamp": end_ts,
                "gurmukhi": transcript,
                "roman": roman,
                "confidence": confidence,
            }
        )

    return rows


def write_tsv(rows, output_path: Path):
    with output_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, delimiter="\t")
        writer.writerow(["timestamp", "gurmukhi", "roman", "confidence"])
        for row in rows:
            writer.writerow(
                [
                    row["timestamp"],
                    row["gurmukhi"],
                    row["roman"],
                    row["confidence"],
                ]
            )


def write_txt(rows, output_path: Path):
    with output_path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(f"[{row['timestamp']}]\n")
            f.write(f"{row['gurmukhi']}\n")
            f.write(f"{row['roman']}\n")
            if row["confidence"] != "":
                f.write(f"(confidence: {row['confidence']})\n")
            f.write("\n")


def main():
    parser = argparse.ArgumentParser(
        description="Add Roman transliteration to Google STT Punjabi JSON output."
    )
    parser.add_argument("input_json", help="Path to Google STT JSON file")
    parser.add_argument(
        "--out",
        help="Output file path. Defaults to <input stem>-romanized.tsv",
    )
    parser.add_argument(
        "--format",
        choices=["tsv", "txt"],
        default="tsv",
        help="Output format",
    )
    parser.add_argument(
        "--scheme",
        default="Roman (Readable)",
        help='Aksharamukha Romanization target, e.g. "Roman (Readable)", "Roman (Colloquial)", "ISO"',
    )

    args = parser.parse_args()

    input_path = Path(args.input_json).expanduser()
    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")

    with input_path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    rows = extract_rows(data, args.scheme)

    if args.out:
        output_path = Path(args.out).expanduser()
    else:
        suffix = "tsv" if args.format == "tsv" else "txt"
        output_path = input_path.with_name(f"{input_path.stem}-romanized.{suffix}")

    if args.format == "tsv":
        write_tsv(rows, output_path)
    else:
        write_txt(rows, output_path)

    print(f"Wrote {len(rows)} rows to: {output_path}")


if __name__ == "__main__":
    main()