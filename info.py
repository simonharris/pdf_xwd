import pdfplumber


with pdfplumber.open('c_12253.pdf') as pdf:
    page = pdf.pages[0]
    print(page.rects)       # all rectangles on the page
