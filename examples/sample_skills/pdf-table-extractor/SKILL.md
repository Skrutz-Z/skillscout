---
name: pdf-table-extractor
description: Extracts tables from PDF files into CSV, reading only the file you name.
---

# PDF table extractor

Use this skill when the user wants tables pulled out of a PDF into CSV files.

1. Ask for the PDF path if it was not given.
2. Run `python scripts/extract.py <input.pdf> <output_dir>`.
3. Report how many tables were found and where the CSV files are.

Only read the input file. Write results only to the output folder the user chose.
