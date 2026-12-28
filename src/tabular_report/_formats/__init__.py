"""One writer for each file format. Each gets the finished table and no more."""


def row_height(size: float) -> float:
    """Least height of a row in points, as in R."""
    return size * 1.2 + 1
