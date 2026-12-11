"""Resample the eight-by-eight paver sample on a regular grid."""

from pathlib import Path

from PIL import Image


# Opening centers measured from the dark runs of the source luminance profiles.
# The first and last coordinates put the image boundary halfway into a web.
SOURCE_X = (26, 101, 253.5, 403.5, 554, 703.5, 853, 1003.5, 1154.5, 1230)
SOURCE_Y = (24, 101, 263.5, 423.5, 581, 736.5, 887, 1032.5, 1167.5, 1244)
TARGET = (0, 64, 192, 320, 448, 576, 704, 832, 960, 1024)


def main():
    folder = Path(__file__).resolve().parent
    mesh = []
    for row, (top, bottom) in enumerate(zip(TARGET, TARGET[1:])):
        y0, y1 = SOURCE_Y[row : row + 2]
        for col, (left, right) in enumerate(zip(TARGET, TARGET[1:])):
            x0, x1 = SOURCE_X[col : col + 2]
            mesh.append(
                ((left, top, right, bottom), (x0, y0, x0, y1, x1, y1, x1, y0))
            )

    with Image.open(folder / "raw_base.png") as source:
        aligned = source.convert("RGB").transform(
            (1024, 1024), Image.Transform.MESH, mesh, Image.Resampling.BICUBIC
        )
    output = folder / "aligned" / "tile.png"
    output.parent.mkdir(exist_ok=True)
    aligned.save(output)


if __name__ == "__main__":
    main()
