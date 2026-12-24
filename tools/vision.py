"""One-shot Windows OCR. Images stay in memory."""
import asyncio
import io
from PIL import Image, ImageGrab
from tools.registry import tool
from tools.workstation import S


async def read(image):
    from winrt.windows.graphics.imaging import SoftwareBitmap, BitmapPixelFormat, BitmapAlphaMode
    from winrt.windows.security.cryptography import CryptographicBuffer
    from winrt.windows.media.ocr import OcrEngine
    engine = OcrEngine.try_create_from_user_profile_languages()
    if not engine:
        return "Install a Windows OCR language pack."
    image.thumbnail((3000,3000))
    buf = CryptographicBuffer.create_from_byte_array(bytearray(image.convert("RGBA").tobytes("raw","BGRA")))
    bmp = SoftwareBitmap.create_copy_from_buffer(buf, BitmapPixelFormat.BGRA8, *image.size, BitmapAlphaMode.IGNORE)
    return (await engine.recognize_async(bmp)).text


def analyze(image,question,ctx):
    text = asyncio.run(read(image))
    if not text:
        return "No text detected."
    if question.lower().startswith(("read","scan")) or not ctx["llm"].online:
        return text[:3500]
    return ctx["llm"].local_answer(question,text)


@tool("vision.analyze_screen","Read or explain visible text locally.",{"question":S},privileged=True)
def screen(question,ctx):
    return analyze(ImageGrab.grab(),question,ctx)


@tool("vision.camera","Read a document or identify an object.",{"question":S},True,True)
def camera(question,ctx):
    import cv2
    cap = cv2.VideoCapture(0)
    try:
        ok, frame = cap.read()
        if not ok:
            return "Camera unavailable."
        image = Image.fromarray(cv2.cvtColor(frame,cv2.COLOR_BGR2RGB))
        if question.lower().startswith(("identify","what")):
            buf = io.BytesIO()
            image.save(buf,"JPEG")
            return ctx["llm"].local_answer(question,model=ctx["llm"].c["vision_model"],image=buf.getvalue())
        return analyze(image,question,ctx)
    finally:
        cap.release()
