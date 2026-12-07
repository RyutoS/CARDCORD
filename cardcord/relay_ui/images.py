# CardCord — Created by Ryuto.
"""Decode only on demand; resize for the Cardputer's landscape LCD."""
import io
from PIL import Image, ImageOps
from .errors import Problem

CARD_SIZE = (240, 135)
CARD_BG = (8, 8, 16)


def convert_image(data, small=False):
    try:
        with Image.open(io.BytesIO(data)) as source:
            if source.width * source.height > 24_000_000:
                raise Problem('Imagem excede o limite de pixels.', 413)
            image = ImageOps.exif_transpose(source).convert('RGB')
            if small:
                # Portrait photos fill more of the landscape display sideways.
                if image.height > image.width:
                    image = image.transpose(Image.Transpose.ROTATE_270)
                # Fit both large and small originals without distortion.
                image = ImageOps.contain(image, CARD_SIZE, Image.Resampling.LANCZOS)
                canvas = Image.new('RGB', CARD_SIZE, CARD_BG)
                canvas.paste(image, ((240-image.width)//2, (135-image.height)//2))
                image = canvas
                for quality in (82, 72, 60, 45, 30):
                    out = io.BytesIO()
                    image.save(out, format='JPEG', quality=quality)
                    if out.tell() <= 32767:
                        return out.getvalue()
                raise Problem('Imagem excede o limite do aparelho.', 413)
            # PC/phone keep the original orientation.
            image.thumbnail((1000, 1000), Image.Resampling.LANCZOS)
            out = io.BytesIO()
            image.save(out, format='JPEG', quality=82)
            return out.getvalue()
    except Problem:
        raise
    except Exception:
        raise Problem('Formato de imagem indisponível.', 415) from None
