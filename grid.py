import argparse
import json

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


def grid_to_payload(grid, black_char="#", empty_char="_"):
    rows = len(grid)
    cols = len(grid[0]) if rows else 0
    blocked = []
    numbering, across_slots, down_slots = enumerate_slots(grid, black_char=black_char)

    for row_index, row in enumerate(grid):
        for col_index, value in enumerate(row):
            if value == black_char:
                blocked.append([row_index, col_index])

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
            "across": {str(slot["number"]): "" for slot in across_slots},
            "down": {str(slot["number"]): "" for slot in down_slots},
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
        payload = grid_to_payload(grid, black_char=args.black, empty_char=args.empty)
        with open(args.json_out, "w", encoding="utf-8") as output_file:
            json.dump(payload, output_file, indent=2)
            output_file.write("\n")


if __name__ == "__main__":
    main()
