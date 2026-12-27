"""Original-photo storage and deterministic orientation; no generated PCB images."""
from pathlib import Path
from dataclasses import dataclass,asdict
from io import BytesIO
import hashlib,json,base64,html
from PIL import Image,ImageOps,UnidentifiedImageError
from workstation import Rejected

MAX_BYTES=20*1024*1024;MAX_PIXELS=40_000_000

@dataclass(frozen=True)
class PhotoView:
    original_sha256:str
    original_format:str
    raw_width:int
    raw_height:int
    orientation:int
    width:int
    height:int
    view_sha256:str
    png:bytes
    def manifest(self):return {k:v for k,v in asdict(self).items() if k!='png'}

def decode_original(data):
    if not data or len(data)>MAX_BYTES:raise Rejected('Photo exceeds the 20 MiB import limit or is empty')
    try:
        with Image.open(BytesIO(data)) as probe:
            if probe.format not in ('JPEG','PNG') or getattr(probe,'n_frames',1)!=1:raise Rejected('Only single-frame original JPEG/PNG accepted')
            w,h=probe.size
            if w*h>MAX_PIXELS:raise Rejected('Photo exceeds the 40 megapixel decode limit')
            fmt=probe.format;orientation=int(probe.getexif().get(274,1))
            if orientation not in range(1,9):raise Rejected('Invalid EXIF orientation')
        with Image.open(BytesIO(data)) as checker:checker.verify()
        with Image.open(BytesIO(data)) as image:
            oriented=ImageOps.exif_transpose(image)
            # Decode/orientation only, no resize, crop, retouching or JPEG re-encoding.
            oriented=oriented.convert('RGBA' if 'A' in oriented.getbands() or 'transparency' in oriented.info else 'RGB')
            out=BytesIO();oriented.save(out,format='PNG');png=out.getvalue();width,height=oriented.size
    except (UnidentifiedImageError,OSError,ValueError,TypeError,RuntimeError,Image.DecompressionBombError) as exc:raise Rejected('Invalid or unsafe original photo') from exc
    return PhotoView(hashlib.sha256(data).hexdigest(),fmt,w,h,orientation,width,height,hashlib.sha256(png).hexdigest(),png)

def photo_view(path):return decode_original(Path(path).read_bytes())

def raw_to_view(x,y,orientation):
    if not 0<=x<=1 or not 0<=y<=1 or orientation not in range(1,9):raise Rejected('Invalid original-image coordinate')
    return {1:(x,y),2:(1-x,y),3:(1-x,1-y),4:(x,1-y),5:(y,x),6:(1-y,x),7:(1-y,1-x),8:(y,1-x)}[orientation]

PHOTO_SOURCES=('FILE_UPLOAD','CAMERA_STILL')

def store_original(data,directory,filename='original',source='FILE_UPLOAD'):
    if source not in PHOTO_SOURCES:raise Rejected('Unknown photo source')
    view=decode_original(data);directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    ext='.jpg' if view.original_format=='JPEG' else '.png';path=directory/(view.original_sha256+ext)
    if path.exists():
        if path.read_bytes()!=data:raise Rejected('Stored original conflicts with its identity')
    else:path.write_bytes(data)
    manifest=view.manifest()|{'file':path.name,'source_filename':Path(filename).name[:200],
                           'coordinate_frame':'EXIF_ORIENTED_ORIGINAL_VIEW_NORMALIZED',
                           'original_bytes_preserved':True,'AI_generated_or_reconstructed':False,'capture_source':source}
    (directory/(view.original_sha256+'.json')).write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    return path,manifest

def review_svg(path):
    v=photo_view(path);encoded=base64.b64encode(v.png).decode('ascii')
    meta=html.escape(json.dumps(v.manifest()|{'coordinate_frame':'EXIF_ORIENTED_ORIGINAL_VIEW_NORMALIZED'}))
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {v.width} {v.height}" width="{v.width}" height="{v.height}"><metadata>{meta}</metadata><image width="{v.width}" height="{v.height}" href="data:image/png;base64,{encoded}"/><title>Original photo review; no verified probe points</title></svg>'
