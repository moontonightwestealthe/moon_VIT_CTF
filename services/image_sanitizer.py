"""Re-encode untrusted uploaded images so only fresh pixel data is ever stored.

Checking magic bytes is not enough: a polyglot file can start with a valid PNG or JPEG
header and still carry HTML, JavaScript, a PHP/JSP shell, a ZIP archive or EXIF data
after it. Decoding the pixels and writing a brand-new file drops everything except the
image itself, so nothing from the upload except its pixels reaches disk.
"""
import io
import warnings

from PIL import Image, ImageOps, UnidentifiedImageError

FORMATS = {'PNG': 'png', 'JPEG': 'jpg', 'WEBP': 'webp'}
MAX_SOURCE_PIXELS = 4096 * 4096  # refuse decompression bombs before decoding
MAX_SIDE = 512


class InvalidImage(ValueError):
    pass


def sanitize_image(data, max_side=MAX_SIDE):
    """Return (clean_bytes, extension) for a PNG, JPEG or WebP upload, or raise InvalidImage."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data), formats=tuple(FORMATS)) as source:
                extension = FORMATS.get(source.format)
                if extension is None:
                    raise InvalidImage('Unsupported image format.')
                width, height = source.size
                if not (0 < width <= 4096 and 0 < height <= 4096) or width * height > MAX_SOURCE_PIXELS:
                    raise InvalidImage('The picture dimensions are too large.')
                if getattr(source, 'n_frames', 1) != 1:
                    raise InvalidImage('Animated pictures are not supported.')
                source.load()
                image = ImageOps.exif_transpose(source)
    except InvalidImage:
        raise
    except (UnidentifiedImageError, Image.DecompressionBombError, Image.DecompressionBombWarning,
            OSError, SyntaxError, ValueError) as error:
        raise InvalidImage('The file is not a valid picture.') from error

    image.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    has_alpha = image.mode in ('RGBA', 'LA', 'PA') or (image.mode == 'P' and 'transparency' in image.info)
    if extension == 'jpg':
        image = image.convert('RGB')
    else:
        image = image.convert('RGBA' if has_alpha else 'RGB')

    # A fresh image object carries no EXIF, ICC, text chunks or trailing bytes from the upload.
    clean = Image.new(image.mode, image.size)
    clean.paste(image)
    output = io.BytesIO()
    if extension == 'png':
        clean.save(output, 'PNG', optimize=True)
    elif extension == 'jpg':
        clean.save(output, 'JPEG', quality=88)
    else:
        clean.save(output, 'WEBP', quality=88)
    return output.getvalue(), extension
