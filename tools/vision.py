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


@tool("vision.desk","Start local camera monitoring for absence or an open palm.",{},True,True)
def desk(ctx):
    import threading
    o = ctx["orchestrator"]
    if o.camera_worker and o.camera_worker.is_alive():
        return "Desk mode is already active."
    o.camera_stop.clear()
    o.camera_worker = threading.Thread(target=monitor,args=(o.camera_stop,),daemon=True)
    o.camera_worker.start()
    return "Starting the camera. Say stop desk mode to end monitoring."


def monitor(stop):
    from core.bus import BUS
    from tools.workstation import media
    cap = None
    try:
        import cv2
        import mediapipe as mp
        options = mp.tasks.vision.GestureRecognizerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path="models/gesture.task"))
        face = cv2.CascadeClassifier(cv2.data.haarcascades+"haarcascade_frontalface_default.xml")
        cap = cv2.VideoCapture(0)
        seen, absent, palm = False, 0, 0
        with mp.tasks.vision.GestureRecognizer.create_from_options(options) as detector:
            BUS.emit("notice","Camera on · say stop desk mode to end.")
            while not stop.wait(.3):
                ok, frame = cap.read()
                if not ok:
                    raise RuntimeError("No camera frames")
                frame = cv2.resize(frame,(480,320))
                if len(face.detectMultiScale(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY),1.2,5)):
                    seen, absent = True, 0
                elif seen:
                    absent += 1
                img = mp.Image(image_format=mp.ImageFormat.SRGB,data=cv2.cvtColor(frame,cv2.COLOR_BGR2RGB))
                hands = detector.recognize(img).gestures
                palm = palm+1 if hands and hands[0][0].category_name=="Open_Palm" else 0
                if absent==30 or palm==3:
                    BUS.emit("notice",media("pause"))
    except Exception as exc:
        BUS.emit("notice","Desk mode unavailable: "+str(exc))
    finally:
        if cap is not None:
            cap.release()
        BUS.emit("tool","Camera off")
