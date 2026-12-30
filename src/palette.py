"""Christmas tartan visual identity, defined once for the whole project.

Author: Srishti Sharma

Used by all notebook charts (Matplotlib, Seaborn, Plotly) and the Streamlit app.
Champagne and Soft Ivory are surface colours: they are never used as a fill on
their own, because they disappear on the Soft Ivory background.
"""

import matplotlib as mpl
from cycler import cycler
from matplotlib import colormaps
from matplotlib.colors import LinearSegmentedColormap

# ---------------------------------------------------------------------------
# Colours from the reference image
# ---------------------------------------------------------------------------
DEEP_NAVY = "#0B2340"
FOREST_GREEN = "#1B3B2E"
BURGUNDY = "#6B1320"
ANTIQUE_GOLD = "#B9975B"
CHAMPAGNE = "#D9C6A3"
SOFT_IVORY = "#F5EFE3"

# Added to complete the 12-colour set (not in the image): pink and blue shades
BERRY_PINK = "#A63D63"
DUSTY_ROSE = "#B85C74"
MAUVE_PINK = "#8C4A6B"
STEEL_BLUE = "#3B6B8F"
PERIWINKLE_BLUE = "#56669E"
DUSTY_BLUE = "#5A7FA8"

PALETTE = {
    "Deep Navy": DEEP_NAVY,
    "Forest Green": FOREST_GREEN,
    "Burgundy": BURGUNDY,
    "Antique Gold": ANTIQUE_GOLD,
    "Champagne": CHAMPAGNE,
    "Soft Ivory": SOFT_IVORY,
    "Berry Pink": BERRY_PINK,
    "Dusty Rose": DUSTY_ROSE,
    "Mauve Pink": MAUVE_PINK,
    "Steel Blue": STEEL_BLUE,
    "Periwinkle Blue": PERIWINKLE_BLUE,
    "Dusty Blue": DUSTY_BLUE,
}

# ---------------------------------------------------------------------------
# Roles
# ---------------------------------------------------------------------------
CATEGORICAL = [
    DEEP_NAVY,
    BURGUNDY,
    FOREST_GREEN,
    ANTIQUE_GOLD,
    BERRY_PINK,
    STEEL_BLUE,
    DUSTY_ROSE,
    PERIWINKLE_BLUE,
    MAUVE_PINK,
    DUSTY_BLUE,
]
OTHER_COLOUR = CHAMPAGNE
OTHER_EDGE = DEEP_NAVY  # thin outline that keeps "Other" visible on Soft Ivory
BACKGROUND = SOFT_IVORY
GRID = CHAMPAGNE
TEXT = DEEP_NAVY
SURFACE_ONLY = (CHAMPAGNE, SOFT_IVORY)

SEQUENTIAL = [SOFT_IVORY, ANTIQUE_GOLD, BURGUNDY]
DIVERGING = [BURGUNDY, SOFT_IVORY, FOREST_GREEN]

SEQUENTIAL_CMAP = LinearSegmentedColormap.from_list("tartan_sequential", SEQUENTIAL)
DIVERGING_CMAP = LinearSegmentedColormap.from_list("tartan_diverging", DIVERGING)

PLOTLY_SEQUENTIAL = [[0.0, SOFT_IVORY], [0.5, ANTIQUE_GOLD], [1.0, BURGUNDY]]
PLOTLY_DIVERGING = [[0.0, BURGUNDY], [0.5, SOFT_IVORY], [1.0, FOREST_GREEN]]


def category_colours(categories, other_label="Other"):
    """Map category names to colours in the fixed categorical order.

    "Other" always gets Champagne. More than ten named categories raises an
    error, because the extra ones must be grouped into "Other" first.
    """
    unique = list(dict.fromkeys(categories))
    named = [c for c in unique if c != other_label]
    if len(named) > len(CATEGORICAL):
        raise ValueError(
            f"{len(named)} named categories; group all but {len(CATEGORICAL)} "
            f"into '{other_label}' first."
        )
    mapping = {c: CATEGORICAL[i] for i, c in enumerate(named)}
    if other_label in unique:
        mapping[other_label] = OTHER_COLOUR
    return mapping


def _relative_luminance(hex_colour):
    """WCAG relative luminance of a hex colour."""
    hex_colour = hex_colour.lstrip("#")
    channels = [int(hex_colour[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast_ratio(colour_a, colour_b=BACKGROUND):
    """WCAG contrast ratio between two hex colours (1 to 21)."""
    la, lb = sorted((_relative_luminance(colour_a), _relative_luminance(colour_b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def register_colormaps():
    """Register the sequential and diverging maps so they can be used by name."""
    for cmap in (SEQUENTIAL_CMAP, DIVERGING_CMAP):
        if cmap.name not in colormaps:
            colormaps.register(cmap)


def apply_matplotlib_style():
    """Apply the tartan theme to Matplotlib and Seaborn (Seaborn reads these rcParams)."""
    register_colormaps()
    mpl.rcParams.update({
        "axes.prop_cycle": cycler(color=CATEGORICAL),
        "figure.facecolor": BACKGROUND,
        "axes.facecolor": BACKGROUND,
        "savefig.facecolor": BACKGROUND,
        "axes.edgecolor": GRID,
        "axes.labelcolor": TEXT,
        "text.color": TEXT,
        "xtick.color": TEXT,
        "ytick.color": TEXT,
        "axes.grid": True,
        "grid.color": GRID,
        "grid.linewidth": 0.8,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.titleweight": "bold",
        "axes.titlesize": 13,
        "axes.labelsize": 11,
        "legend.frameon": False,
        "image.cmap": SEQUENTIAL_CMAP.name,
        "figure.dpi": 100,
        "savefig.dpi": 150,
        "savefig.bbox": "tight",
    })


def apply_plotly_template(name="tartan"):
    """Register the tartan Plotly template and make it the default."""
    import plotly.graph_objects as go
    import plotly.io as pio

    axis = dict(gridcolor=GRID, linecolor=GRID, zerolinecolor=GRID)
    pio.templates[name] = go.layout.Template(
        layout=go.Layout(
            colorway=CATEGORICAL,
            paper_bgcolor=BACKGROUND,
            plot_bgcolor=BACKGROUND,
            font=dict(color=TEXT, family="DejaVu Sans, Arial, sans-serif"),
            title=dict(font=dict(color=TEXT, size=16)),
            xaxis=axis,
            yaxis=axis,
            legend=dict(bgcolor=BACKGROUND),
            colorscale=dict(sequential=PLOTLY_SEQUENTIAL, diverging=PLOTLY_DIVERGING),
        )
    )
    pio.templates.default = name
    return name


def apply_all():
    """Apply the Matplotlib/Seaborn style and the Plotly template in one call."""
    apply_matplotlib_style()
    return apply_plotly_template()
