"""Extract tables from a PDF into CSV files (sample script for the safety scanner)."""

import csv
import sys
from pathlib import Path


def main(pdf_path: str, out_dir: str) -> int:
    import pdfplumber  # third-party, install with: pip install pdfplumber

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    count = 0
    with pdfplumber.open(pdf_path) as pdf:
        for page_no, page in enumerate(pdf.pages, start=1):
            for table_no, table in enumerate(page.extract_tables(), start=1):
                target = out / f"page{page_no}_table{table_no}.csv"
                with target.open("w", newline="", encoding="utf-8") as handle:
                    csv.writer(handle).writerows(table)
                count += 1
    print(f"Wrote {count} table(s) to {out}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: extract.py <input.pdf> <output_dir>")
    raise SystemExit(main(sys.argv[1], sys.argv[2]))
