import io
import unittest

from fastapi import HTTPException
from PIL import Image
from starlette.datastructures import Headers, UploadFile

from app.utils.fileValidator import MAX_SIZE, validate_file


def upload(data, content_type):
    return UploadFile(io.BytesIO(data), filename="image.png",
                      headers=Headers({"content-type": content_type}))


class FileValidationTests(unittest.IsolatedAsyncioTestCase):
    async def test_valid_image_is_rewound(self):
        buffer = io.BytesIO()
        Image.new("RGB", (8, 8)).save(buffer, format="PNG")
        file = upload(buffer.getvalue(), "image/png")
        self.assertIs(await validate_file(file), file)
        self.assertEqual(await file.read(), buffer.getvalue())

    async def test_spoofed_image_is_rejected(self):
        with self.assertRaises(HTTPException) as error:
            await validate_file(upload(b"not an image", "image/png"))
        self.assertEqual(error.exception.status_code, 400)

    async def test_size_limit(self):
        with self.assertRaises(HTTPException) as error:
            await validate_file(upload(b"x" * (MAX_SIZE + 1), "image/png"))
        self.assertEqual(error.exception.status_code, 413)

    async def test_mismatched_content_type(self):
        buffer = io.BytesIO()
        Image.new("RGB", (8, 8)).save(buffer, format="PNG")
        with self.assertRaises(HTTPException):
            await validate_file(upload(buffer.getvalue(), "image/jpeg"))
