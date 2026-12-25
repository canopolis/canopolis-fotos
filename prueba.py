# prueba temporal: solo imprime numeros, nada de fotos ni datos
import hashlib,hmac,io,json,os,time,sys
import numpy as np, onnxruntime as ort, requests
from PIL import Image, ImageOps
from concurrent.futures import ThreadPoolExecutor
L=os.environ["LLAVE"].strip()
def f(t): return hmac.new(L.encode(),t.encode(),hashlib.sha256).hexdigest().upper()
U="https://www.canopolis.info/"+os.environ["PAG"]
def baja(n):
    for i in range(3):
        try:
            ts=str(int(time.time()))
            r=requests.get(U,params={"n":n,"ts":ts,"firma":f(f"prueba|{n}|{ts}")},timeout=60)
            if r.status_code!=200: return n,None,r.status_code
            return n,ImageOps.exif_transpose(Image.open(io.BytesIO(r.content))).convert("RGB"),200
        except Exception as e: err=type(e).__name__
    return n,None,err
s=ort.InferenceSession("o.onnx",providers=["CPUExecutionProvider"])
i=s.get_inputs()[0]; print("entrada",i.shape,"salida",s.get_outputs()[0].shape,flush=True)
S=i.shape[2] if isinstance(i.shape[2],int) else 384
M=np.array([.485,.456,.406],np.float32);D=np.array([.229,.224,.225],np.float32)
def pre(im,modo):
    if modo=="a":
        im=im.resize((S+32,S+32),Image.BILINEAR).crop((16,16,16+S,16+S))
    else:
        im=ImageOps.pad(im,(S,S),Image.BILINEAR,color=(124,116,104))
    return ((np.asarray(im,np.float32)/255-M)/D).transpose(2,0,1)[None]
def prob(im,m):
    z=s.run(None,{i.name:pre(im,m)})[0][0]; e=np.exp(z-z.max()); return [round(float(v),3) for v in e/e.sum()]
T=[None,Image.ROTATE_90,Image.ROTATE_180,Image.ROTATE_270]
with ThreadPoolExecutor(4) as ex: fs=list(ex.map(baja,range(0,201)))
t0=time.time();c=0
for n,im,cod in fs:
    if im is None: print("F",n,cod); continue
    im.thumbnail((1000,1000)); c+=1
    print("R",json.dumps({"n":n,"t":im.size,"a":[prob(im if t is None else im.transpose(t),"a") for t in T],"b":[prob(im if t is None else im.transpose(t),"b") for t in T]}),flush=True)
print("fotos",c,"seg por consulta",round((time.time()-t0)/max(c*8,1),2))
