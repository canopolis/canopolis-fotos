import hashlib,hmac,io,os,time,base64
import numpy as np, onnxruntime as ort, requests, pillow_heif
from PIL import Image, ImageOps
pillow_heif.register_heif_opener()
L=os.environ["LLAVE"].strip(); U="https://www.canopolis.info/tmp_p337_8d316930cb92a126542b.cfm"
f=lambda t: hmac.new(L.encode(),t.encode(),hashlib.sha256).hexdigest().upper()
ts=str(int(time.time())); r=requests.get(U,params={"ts":ts,"firma":f("heicget|"+ts)},timeout=60); print(r.status_code,len(r.content))
im=ImageOps.exif_transpose(Image.open(io.BytesIO(r.content))).convert("RGB"); print(im.size)
s=open("proceso.py").read(); exec(s[s.index("def enderezar"):s.index("giro = 0\ntry")])
im,g=enderezar(im); print("giro",g); im.thumbnail((1600,1600))
b=io.BytesIO(); im.save(b,"JPEG",quality=90); t=base64.b64encode(b.getvalue()).decode(); ts=str(int(time.time()))
r=requests.post(U,data={"foto":t,"ts":ts,"firma":f("heicput|"+ts+"|"+hashlib.sha256(t.encode()).hexdigest().upper())},timeout=60); print(r.status_code,r.text.strip()[:80])
