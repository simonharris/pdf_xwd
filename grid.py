import pdfplumber

with pdfplumber.open("c_12253.pdf") as pdf:
    page = pdf.pages[0]
    rects = page.rects

# unique top/bottom coordinates → rows
row_tops = sorted(set([r['top'] for r in rects]))
col_lefts = sorted(set([r['x0'] for r in rects]))

grid = [['_' for _ in col_lefts] for _ in row_tops]

for r in rects:
    # find closest row and col
    row = min(range(len(row_tops)), key=lambda i: abs(row_tops[i] - r['top']))
    col = min(range(len(col_lefts)), key=lambda i: abs(col_lefts[i] - r['x0']))

    if r.get('non_stroking_color', 1) == 0:
        grid[row][col] = '#'
    else:
        grid[row][col] = 'white' # didn't happen

# print
for row in grid:
    print(''.join(row))
