# ruff: noqa: E501  (HTML templates and colour tables read better unwrapped)
"""WCAG 2.x contrast ratios for the pairs quoted in docs/brand/DIRA-PRO-MAPPING.md. Run: python3 contrast.py"""


def lum(h):
    c = [int(h.lstrip("#")[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def ratio(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


PAIRS = [
    ("#FFFFFF", "#2CB34A"),
    ("#52B44B", "#FFFFFF"),
    ("#FFFFFF", "#1D7731"),
    ("#1D7731", "#F4F4F6"),
    ("#FFFFFF", "#185F27"),
    ("#249A40", "#F8FAFC"),
    ("#249A40", "#1A1D21"),
    ("#1D7731", "#E9F6EC"),
    ("#F4F4F6", "#1E3A26"),
    ("#000000", "#F4F4F6"),
    ("#6C757D", "#F4F4F6"),
    ("#5F676E", "#F4F4F6"),
    ("#C3C3C5", "#FFFFFF"),
    ("#767C84", "#FFFFFF"),
    ("#2CB34A", "#1A1D21"),
    ("#000000", "#2CB34A"),
    ("#2CB34A", "#F8FAFC"),
    ("#F4F4F6", "#1A1D21"),
    ("#B4BAC0", "#1A1D21"),
]
for a, b in PAIRS:
    print(f"{a} on {b}: {ratio(a, b):.2f}:1")
