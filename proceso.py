# canopolis.info: baja la foto con candado, le quita el fondo con BiRefNet, recorta al animal y la devuelve con candado.
# No imprime nada de la foto ni del cliente.
import base64, hashlib, hmac, io, os, re, sys, time
import numpy as np, onnxruntime as ort, requests
from PIL import Image, ImageOps
from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

SITIO = "https://www.canopolis.info/fotocola/"
job = os.environ.get("JOB", "")
llave = os.environ.get("LLAVE", "").strip()
if not re.fullmatch(r"[A-Za-z0-9\-]{10,80}", job) or not llave:
    sys.exit("datos invalidos")
clave = base64.b64decode(llave)

def firma(texto):
    return hmac.new(llave.encode(), texto.encode(), hashlib.sha256).hexdigest().upper()

def abrir1(iv, c):
    x = Cipher(algorithms.AES(clave), modes.CBC(iv)).decryptor()
    p = x.update(c) + x.finalize()
    u = padding.PKCS7(128).unpadder()
    return u.update(p) + u.finalize()

def abrir_imagen(d):
    # 2026-12-11: prueba las dos formas de candado y se queda con la que da una imagen de verdad
    # (antes, si la primera "abria" por casualidad, la foto salia danada y el trabajo fallaba).
    for iv, c in ((d[:16], d[16:]), (d[16:32], d[32:])):
        try:
            b = abrir1(iv, c)
            im = Image.open(io.BytesIO(b)); im.load()
            return im
        except Exception:
            pass
    return None

def cerrar(d):
    iv = os.urandom(16)
    pd = padding.PKCS7(128).padder()
    p = pd.update(d) + pd.finalize()
    x = Cipher(algorithms.AES(clave), modes.CBC(iv)).encryptor()
    return iv + x.update(p) + x.finalize()

ts = str(int(time.time()))
r = requests.get(SITIO + "foto.cfm", params={"job": job, "ts": ts, "firma": firma(f"foto|{job}|{ts}")}, timeout=60)
if r.status_code != 200:
    sys.exit(f"no se pudo bajar la foto ({r.status_code})")
t = r.text
if "INICIO" not in t or "FIN" not in t:
    sys.exit("respuesta del sitio sin marcas")
# solo lo que esta entre el primer INICIO y el ULTIMO FIN; el texto cifrado puede traer "FIN" por casualidad
payload = t.split("INICIO", 1)[1].rsplit("FIN", 1)[0]
payload = re.sub(r"[^A-Za-z0-9+/=]", "", payload)
payload = payload.rstrip("=")
payload += "=" * (-len(payload) % 4)
datos = base64.b64decode(payload)
try:
    import pillow_heif; pillow_heif.register_heif_opener()  # fotos HEIC de iPhone
except Exception:
    pass
im = abrir_imagen(datos)
if im is None:
    sys.exit("la foto no es una imagen que se pueda leer")
# 2026-12-25 (NUEVO337, aprobado por Arturo): si la foto llego en HEIC, WEBP u otro formato, se devuelve tambien en JPG para el sitio
convertir = (im.format or "") not in ("JPEG", "MPO", "PNG", "GIF")
img = ImageOps.exif_transpose(im).convert("RGB")

# 2026-12-25 (NUEVO333, aprobado por Arturo): endereza la foto antes de quitar el fondo si esta claramente de lado o de cabeza.
# Mira la foto en sus 4 giros y de 2 formas; solo la gira si la seguridad promedio llega a 0.85. Si duda o algo falla, queda como llego.
def enderezar(img):
    s = ort.InferenceSession("orientacion.onnx", providers=["CPUExecutionProvider"])
    ent = s.get_inputs()[0].name; T = 384
    med = np.array([0.485, 0.456, 0.406], np.float32); des = np.array([0.229, 0.224, 0.225], np.float32)
    chica = img.copy(); chica.thumbnail((1000, 1000))
    giros = [None, Image.ROTATE_90, Image.ROTATE_180, Image.ROTATE_270]
    q = np.zeros(4)
    for k, g in enumerate(giros):
        f = chica if g is None else chica.transpose(g)
        for v in (f.resize((T + 32, T + 32), Image.BILINEAR).crop((16, 16, 16 + T, 16 + T)),
                  ImageOps.pad(f, (T, T), Image.BILINEAR, color=(124, 116, 104))):
            x = ((np.asarray(v, np.float32) / 255 - med) / des).transpose(2, 0, 1)[None]
            z = s.run(None, {ent: x})[0][0]
            p = np.exp(z - z.max()); p /= p.sum()
            for c in range(4):
                q[(c - k) % 4] += p[c] / 8
    c = int(q.argmax())
    if c and q[c] >= 0.85:
        return img.transpose([None, Image.ROTATE_270, Image.ROTATE_180, Image.ROTATE_90][c]), [0, 90, 180, 270][c]
    return img, 0

giro = 0
try:
    img, giro = enderezar(img)
    print("giro", giro)
except Exception as e:
    print("sin revisar la posicion:", type(e).__name__)

jpg = ""
if convertir:
    try:
        g = img.copy(); g.thumbnail((2400, 2400), Image.LANCZOS)
        bj = io.BytesIO(); g.save(bj, "JPEG", quality=92, optimize=True)
        jpg = base64.b64encode(cerrar(bj.getvalue())).decode()
        giro = 0  # el JPG ya va derecho
        print("convertida a jpg")
    except Exception as e:
        print("sin convertir:", type(e).__name__)

so = ort.SessionOptions(); so.enable_cpu_mem_arena = False; so.enable_mem_pattern = False
s = ort.InferenceSession("m.onnx", so, providers=["CPUExecutionProvider"])
x = np.asarray(img.resize((1024, 1024), Image.LANCZOS), dtype=np.float32) / 255.0
x = (x - [0.485, 0.456, 0.406]) / [0.229, 0.224, 0.225]
x = x.transpose(2, 0, 1)[None].astype(np.float32)
m = s.run(None, {s.get_inputs()[0].name: x})[0][0, 0]
m = 1 / (1 + np.exp(-m))
m = (m - m.min()) / max(m.max() - m.min(), 1e-6)
mask = Image.fromarray((m * 255).astype(np.uint8)).resize(img.size, Image.LANCZOS)
a = np.asarray(mask)
a = np.where(a < 13, 0, a).astype(np.uint8)
out = img.convert("RGBA"); out.putalpha(Image.fromarray(a))

# recorte al animal, con un margen pequeno
ys, xs = np.where(a > 128)
if len(xs) > 50:
    w, h = img.size; mg = int(0.02 * max(w, h))
    out = out.crop((max(0, xs.min() - mg), max(0, ys.min() - mg), min(w, xs.max() + mg + 1), min(h, ys.max() + mg + 1)))
out.thumbnail((900, 900), Image.LANCZOS)
b = io.BytesIO(); out.save(b, "PNG", optimize=True)

foto = base64.b64encode(cerrar(b.getvalue())).decode()
ts = str(int(time.time()))
h = hashlib.sha256(foto.encode()).hexdigest().upper()
extra = {}
if jpg:
    hj = hashlib.sha256(jpg.encode()).hexdigest().upper()
    extra = {"jpg": jpg, "firmaj": firma(f"jpg|{job}|{ts}|{hj}")}
r = requests.post(SITIO + "recibir.cfm", data={**extra, "job": job, "ts": ts, "foto": foto, "firma": firma(f"recibir|{job}|{ts}|{h}"),
    "giro": str(giro), "firmag": firma(f"giro|{job}|{ts}|{giro}")}, timeout=120)
print("listo" if r.status_code == 200 else f"el sitio respondio {r.status_code}")
sys.exit(0 if r.status_code == 200 else 1)
