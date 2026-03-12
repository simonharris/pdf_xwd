import argparse
import json
import re

import pdfplumber


def cluster_positions(values, tolerance=0.5):
    if not values:
        return []

    ordered = sorted(values)
    groups = [[ordered[0]]]

    for value in ordered[1:]:
        current_group = groups[-1]
        current_center = sum(current_group) / len(current_group)

        if abs(value - current_center) <= tolerance:
            current_group.append(value)
        else:
            groups.append([value])

    return [sum(group) / len(group) for group in groups]


def nearest_index(points, value):
    return min(range(len(points)), key=lambda index: abs(points[index] - value))


def is_black_fill(color):
    if color is None:
        return False
    if color == 0:
        return True
    if isinstance(color, (tuple, list)):
        return all(component == 0 for component in color)
    return False


def extract_grid(pdf_path, page_number=0, tolerance=0.5, empty_char="_", black_char="#"):
    with pdfplumber.open(pdf_path) as pdf:
        page = pdf.pages[page_number]
        rects = page.rects

    row_tops = cluster_positions([rectangle["top"] for rectangle in rects], tolerance=tolerance)
    col_lefts = cluster_positions([rectangle["x0"] for rectangle in rects], tolerance=tolerance)

    grid = [[empty_char for _ in col_lefts] for _ in row_tops]

    for rectangle in rects:
        row = nearest_index(row_tops, rectangle["top"])
        col = nearest_index(col_lefts, rectangle["x0"])

        if is_black_fill(rectangle.get("non_stroking_color")):
            grid[row][col] = black_char

    return grid


def grid_to_text(grid):
    return "\n".join("".join(row) for row in grid)


def enumerate_slots(grid, black_char="#"):
    rows = len(grid)
    cols = len(grid[0]) if rows else 0
    numbering = {}
    across = []
    down = []
    clue_number = 1

    for row in range(rows):
        for col in range(cols):
            if grid[row][col] == black_char:
                continue

            starts_across = col == 0 or grid[row][col - 1] == black_char
            starts_down = row == 0 or grid[row - 1][col] == black_char

            if not starts_across and not starts_down:
                continue

            numbering[(row, col)] = clue_number

            if starts_across:
                length = 0
                cursor = col
                while cursor < cols and grid[row][cursor] != black_char:
                    length += 1
                    cursor += 1
                if length > 1:
                    across.append({"number": clue_number, "row": row, "col": col, "length": length})

            if starts_down:
                length = 0
                cursor = row
                while cursor < rows and grid[cursor][col] != black_char:
                    length += 1
                    cursor += 1
                if length > 1:
                    down.append({"number": clue_number, "row": row, "col": col, "length": length})

            clue_number += 1

    return numbering, across, down


def _words_to_lines(words, top_tolerance=3):
    if not words:
        return []

    ordered = sorted(words, key=lambda word: (word["top"], word["x0"]))
    lines = []
    current_line = [ordered[0]]
    current_top = ordered[0]["top"]

    for word in ordered[1:]:
        if abs(word["top"] - current_top) <= top_tolerance:
            current_line.append(word)
            continue

        lines.append(sorted(current_line, key=lambda item: item["x0"]))
        current_line = [word]
        current_top = word["top"]

    lines.append(sorted(current_line, key=lambda item: item["x0"]))
    return lines


def _parse_clue_lines(lines):
    clues = {}
    current_number = None
    current_text_parts = []
    clue_pattern = re.compile(r"^(\d+)\s+(.*)$")

    for line_words in lines:
        line_text = " ".join(word["text"] for word in line_words).strip()
        if not line_text:
            continue

        match = clue_pattern.match(line_text)
        if match:
            if current_number is not None:
                clues[str(current_number)] = " ".join(current_text_parts).strip()

            current_number = int(match.group(1))
            current_text_parts = [match.group(2).strip()]
        elif current_number is not None:
            current_text_parts.append(line_text)

    if current_number is not None:
        clues[str(current_number)] = " ".join(current_text_parts).strip()

    return clues


def extract_clues(pdf_path, page_number=0):
    with pdfplumber.open(pdf_path) as pdf:
        page = pdf.pages[page_number]
        words = page.extract_words(use_text_flow=True, keep_blank_chars=False)

    across_heading = next((word for word in words if word["text"].strip().lower() == "across"), None)
    down_heading = next((word for word in words if word["text"].strip().lower() == "down"), None)

    if across_heading is None:
        return {"across": {}, "down": {}}

    across_words = [
        word
        for word in words
        if word["top"] >= across_heading["top"] and word["x0"] < 170 and word["text"].strip().lower() != "across"
    ]
    across_clues = _parse_clue_lines(_words_to_lines(across_words))

    if down_heading is None:
        return {"across": across_clues, "down": {}}

    down_words = [
        word
        for word in words
        if word["top"] >= down_heading["top"] and word["x0"] >= 170 and word["text"].strip().lower() != "down"
    ]
    down_left_words = [word for word in down_words if word["x0"] < 300]
    down_middle_words = [word for word in down_words if 300 <= word["x0"] < 430]
    down_right_words = [word for word in down_words if word["x0"] >= 430]

    down_clues = {}
    down_clues.update(_parse_clue_lines(_words_to_lines(down_left_words)))
    down_clues.update(_parse_clue_lines(_words_to_lines(down_middle_words)))
    down_clues.update(_parse_clue_lines(_words_to_lines(down_right_words)))

    return {
        "across": across_clues,
        "down": down_clues,
    }


def grid_to_payload(grid, black_char="#", empty_char="_", extracted_clues=None):
    rows = len(grid)
    cols = len(grid[0]) if rows else 0
    blocked = []
    numbering, across_slots, down_slots = enumerate_slots(grid, black_char=black_char)

    for row_index, row in enumerate(grid):
        for col_index, value in enumerate(row):
            if value == black_char:
                blocked.append([row_index, col_index])

    across_clues = {str(slot["number"]): "" for slot in across_slots}
    down_clues = {str(slot["number"]): "" for slot in down_slots}

    if extracted_clues:
        for number in across_clues:
            if number in extracted_clues.get("across", {}):
                across_clues[number] = extracted_clues["across"][number]
        for number in down_clues:
            if number in extracted_clues.get("down", {}):
                down_clues[number] = extracted_clues["down"][number]

        unmatched_across_numbers = [number for number, text in across_clues.items() if not text]
        unmatched_down_numbers = [number for number, text in down_clues.items() if not text]

        if unmatched_across_numbers:
            extracted_across_ordered = [
                extracted_clues["across"][number]
                for number in sorted(extracted_clues.get("across", {}), key=int)
                if extracted_clues["across"][number].strip()
            ]
            available = [text for text in extracted_across_ordered if text not in across_clues.values()]
            for number, text in zip(unmatched_across_numbers, available):
                across_clues[number] = text

        if unmatched_down_numbers:
            extracted_down_ordered = [
                extracted_clues["down"][number]
                for number in sorted(extracted_clues.get("down", {}), key=int)
                if extracted_clues["down"][number].strip()
            ]
            available = [text for text in extracted_down_ordered if text not in down_clues.values()]
            for number, text in zip(unmatched_down_numbers, available):
                down_clues[number] = text

    return {
        "rows": rows,
        "cols": cols,
        "black_char": black_char,
        "empty_char": empty_char,
        "grid": ["".join(row) for row in grid],
        "blocked": blocked,
        "numbering": [
            {"row": row, "col": col, "number": number}
            for (row, col), number in sorted(numbering.items(), key=lambda item: item[1])
        ],
        "slots": {
            "across": across_slots,
            "down": down_slots,
        },
        "clues": {
            "across": across_clues,
            "down": down_clues,
        },
    }


def drop_border_only_rows_and_cols(grid, black_char="#"):
    if not grid or not grid[0]:
        return grid

    cleaned = [row[:] for row in grid]

    def is_border_only_row(row):
        black_positions = [index for index, value in enumerate(row) if value == black_char]
        if not black_positions:
            return True
        return all(index in (0, len(row) - 1) for index in black_positions)

    def is_border_only_col(matrix, col_index):
        black_positions = [row_index for row_index, row in enumerate(matrix) if row[col_index] == black_char]
        if not black_positions:
            return True
        return all(index in (0, len(matrix) - 1) for index in black_positions)

    changed = True
    while changed and cleaned and cleaned[0]:
        changed = False

        rows_to_keep = [row for row in cleaned if not is_border_only_row(row)]
        if len(rows_to_keep) != len(cleaned):
            cleaned = rows_to_keep
            changed = True

        if not cleaned or not cleaned[0]:
            break

        cols_to_keep = [
            col_index
            for col_index in range(len(cleaned[0]))
            if not is_border_only_col(cleaned, col_index)
        ]

        if len(cols_to_keep) != len(cleaned[0]):
            cleaned = [[row[col_index] for col_index in cols_to_keep] for row in cleaned]
            changed = True

    return cleaned


def main():
    parser = argparse.ArgumentParser(description="Extract a rectangle-based grid from a PDF page")
    parser.add_argument("--pdf", default="c_12253.pdf", help="Path to the PDF file")
    parser.add_argument("--page", type=int, default=0, help="Zero-based page index")
    parser.add_argument("--tolerance", type=float, default=0.5, help="Coordinate clustering tolerance")
    parser.add_argument("--empty", default="_", help="Character for empty cells")
    parser.add_argument("--black", default="#", help="Character for black cells")
    parser.add_argument("--clean", action="store_true", help="Remove border-only rows and columns")
    parser.add_argument("--out", default=None, help="Optional output text file path")
    parser.add_argument("--json-out", default=None, help="Optional output JSON file path")

    args = parser.parse_args()

    grid = extract_grid(
        pdf_path=args.pdf,
        page_number=args.page,
        tolerance=args.tolerance,
        empty_char=args.empty,
        black_char=args.black,
    )

    if args.clean:
        grid = drop_border_only_rows_and_cols(grid, black_char=args.black)

    text_grid = grid_to_text(grid)
    print(text_grid)

    if args.out:
        with open(args.out, "w", encoding="utf-8") as output_file:
            output_file.write(text_grid + "\n")

    if args.json_out:
        extracted_clues = extract_clues(args.pdf, page_number=args.page)
        payload = grid_to_payload(
            grid,
            black_char=args.black,
            empty_char=args.empty,
            extracted_clues=extracted_clues,
        )
        with open(args.json_out, "w", encoding="utf-8") as output_file:
            json.dump(payload, output_file, indent=2)
            output_file.write("\n")


if __name__ == "__main__":
    main()
