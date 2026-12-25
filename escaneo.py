# revision temporal: solo imprime numeros
import hashlib,hmac,io,os,time,re,sys
import numpy as np, onnxruntime as ort, requests
from PIL import Image, ImageOps
from concurrent.futures import ThreadPoolExecutor
L=os.environ["LLAVE"].strip();SH=int(os.environ["SH"]);TOT=8
U="https://www.canopolis.info/tmp_p336_3898e7ad7093ea0cfcf7.cfm"
def f(t): return hmac.new(L.encode(),t.encode(),hashlib.sha256).hexdigest().upper()
def baja(n):
    e="?"
    for i in range(4):
        try:
            ts=str(int(time.time())); r=requests.get(U,params={"n":n,"ts":ts,"firma":f(f"prueba|{n}|{ts}")},timeout=60)
            if r.status_code==410: return n,None,"fin"
            if r.status_code==200:
                return n,ImageOps.exif_transpose(Image.open(io.BytesIO(r.content))).convert("RGB"),""
            e=r.status_code
        except Exception as x: e=type(x).__name__
        time.sleep(2+3*i)
    return n,None,e
src=open("proceso.py").read(); src=src[src.index("def enderezar"):src.index("giro = 0\ntry")]
src=src.replace('    s = ort.InferenceSession("orientacion.onnx", providers=["CPUExecutionProvider"])\n','    s = SES\n').replace("    if c and q[c] >= 0.85:","    return c,float(q[c]),float(q[0])\n    if c and q[c] >= 0.85:")
SES=ort.InferenceSession("orientacion.onnx",providers=["CPUExecutionProvider"])
exec(src)
n=SH+1; ok=0; fin=False
with ThreadPoolExecutor(3) as ex:
    while not fin:
        for k,im,e in ex.map(baja,[n+TOT*i for i in range(12)]):
            if e=="fin": fin=True; continue
            if im is None: print("F",k,e,flush=True); continue
            c,p,p0=enderezar(im); ok+=1
            if c: print("R",k,c,round(p,3),flush=True)
        n+=TOT*12
print("OK",SH,ok)
