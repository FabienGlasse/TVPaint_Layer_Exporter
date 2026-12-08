"""Compare TVPaint's 8-bit RGB/RGBA PNGs without third-party dependencies."""
import hashlib
from pathlib import Path
import struct
import zlib


def read_png(path):
    data = Path(path).read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("Not a PNG file.")
    offset, compressed, dimensions = 8, bytearray(), None
    while offset < len(data):
        length = struct.unpack_from(">I", data, offset)[0]
        kind = data[offset + 4:offset + 8]
        chunk = data[offset + 8:offset + 8 + length]
        crc = data[offset + 8 + length:offset + 12 + length]
        if len(crc) != 4 or zlib.crc32(kind + chunk) & 0xFFFFFFFF != struct.unpack(">I", crc)[0]:
            raise ValueError("Damaged PNG chunk.")
        if kind == b"IHDR":
            width, height, depth, colour, compression, filtering, interlace = struct.unpack(">IIBBBBB", chunk)
            if depth != 8 or colour not in (2, 6) or compression or filtering or interlace:
                raise ValueError("Pixel comparison supports non-interlaced 8-bit RGB/RGBA PNGs.")
            if not 0 < width * height <= 20_000_000:
                raise ValueError("PNG dimensions exceed the test kit limit.")
            dimensions = width, height, 4 if colour == 6 else 3
        elif kind == b"IDAT":
            compressed.extend(chunk)
        elif kind == b"IEND":
            break
        offset += 12 + length
    if dimensions is None:
        raise ValueError("Missing PNG dimensions.")
    width, height, channels = dimensions
    stride = width * channels
    size = (stride + 1) * height
    inflater = zlib.decompressobj()
    raw = inflater.decompress(compressed, size + 1)
    if len(raw) != size or not inflater.eof:
        raise ValueError("Invalid PNG image data length.")
    rgba = bytearray()
    previous = bytearray(stride)
    for y in range(height):
        position = y * (stride + 1)
        filter_type = raw[position]
        row = bytearray(raw[position + 1:position + 1 + stride])
        if filter_type not in range(5):
            raise ValueError("Unknown PNG filter.")
        if filter_type:
            for x in range(stride):
                left = row[x - channels] if x >= channels else 0
                above = previous[x]
                corner = previous[x - channels] if x >= channels else 0
                if filter_type == 1:
                    predictor = left
                elif filter_type == 2:
                    predictor = above
                elif filter_type == 3:
                    predictor = (left + above) // 2
                else:
                    p = left + above - corner
                    distances = abs(p - left), abs(p - above), abs(p - corner)
                    predictor = (left, above, corner)[distances.index(min(distances))]
                row[x] = (row[x] + predictor) & 255
        if channels == 4:
            rgba.extend(row)
        else:
            for x in range(0, stride, 3):
                rgba.extend(row[x:x + 3])
                rgba.append(255)
        previous = row
    # Fully transparent RGB can differ between encoders without changing the image.
    for position in range(0, len(rgba), 4):
        if rgba[position + 3] == 0:
            rgba[position:position + 3] = b"\0\0\0"
    return width, height, bytes(rgba)


def write_png(path, width, height, rgba):
    def chunk(kind, content):
        return struct.pack(">I", len(content)) + kind + content + struct.pack(">I", zlib.crc32(kind + content) & 0xFFFFFFFF)
    stride = width * 4
    raw = b"".join(b"\0" + rgba[y * stride:(y + 1) * stride] for y in range(height))
    Path(path).write_bytes(b"\x89PNG\r\n\x1a\n" +
                          chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)) +
                          chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def compare(actual, reference, difference):
    width, height, pixels = read_png(actual)
    rw, rh, expected = read_png(reference)
    if (width, height) != (rw, rh):
        return dict(verdict="FAIL", reason="Dimensions differ", actual=[width, height], expected=[rw, rh])
    if pixels == expected:
        return dict(verdict="PASS", pixels="exact", sha256=hashlib.sha256(pixels).hexdigest())
    changed, alpha, maximum = 0, 0, 0
    heatmap = bytearray(width * height * 4)
    for position in range(0, len(pixels), 4):
        delta = [abs(a - b) for a, b in zip(pixels[position:position + 4], expected[position:position + 4])]
        if any(delta):
            changed += 1
            alpha += bool(delta[3])
            maximum = max(maximum, *delta)
            heatmap[position:position + 4] = bytes((255, 0 if delta[3] else 100, 100, 255))
    write_png(difference, width, height, heatmap)
    return dict(verdict="REVIEW" if maximum <= 1 and not alpha else "FAIL",
                changed_pixels=changed, alpha_pixels=alpha, maximum_channel_difference=maximum,
                difference=str(Path(difference).name))
