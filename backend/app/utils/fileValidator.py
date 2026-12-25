from io import BytesIO
import warnings

from fastapi import HTTPException, UploadFile
from PIL import Image, UnidentifiedImageError

MAX_SIZE = 5 * 1024 * 1024
MAX_PIXELS = 25_000_000
IMAGE_TYPES = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}


async def validate_file(file: UploadFile) -> UploadFile:
    if not file.filename or file.content_type not in IMAGE_TYPES.values():
        raise HTTPException(status_code=400, detail="Upload a JPEG, PNG, or WEBP image.")

    data = await file.read(MAX_SIZE + 1)
    await file.seek(0)
    if len(data) > MAX_SIZE:
        raise HTTPException(status_code=413, detail="Image exceeds the 5 MB limit.")

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(data)) as image:
                if IMAGE_TYPES.get(image.format) != file.content_type:
                    raise ValueError("Image format does not match content type")
                if image.width * image.height > MAX_PIXELS:
                    raise ValueError("Image dimensions exceed the limit")
                image.verify()
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError,
            Image.DecompressionBombWarning):
        raise HTTPException(status_code=400, detail="Invalid or oversized image.") from None
    return file
