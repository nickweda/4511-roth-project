"""Restore the optimization overlay from a checksum-verified embedded ZIP.
No installation or code execution is performed; only files are written.
Usage: python reports/optimization/restore_optimization.py --destination . --overwrite
"""
from pathlib import Path
import argparse,base64,hashlib,io,zipfile
SHA256 = 'd8f14cedf23a98cbe0d3e9a4ae7d5fafcc7676fb905a6b04e1c2f1d8864fef11'
PARTS = ['optimization_bundle.part01.b64', 'optimization_bundle.part02.b64', 'optimization_bundle.part03.b64', 'optimization_bundle.part04.b64']
DATA = "".join(Path(__file__).with_name(name).read_text() for name in PARTS)
def restore(destination,overwrite=False):
    payload=base64.b64decode(DATA)
    if hashlib.sha256(payload).hexdigest()!=SHA256:raise ValueError('Archive checksum mismatch')
    target=Path(destination).resolve();archive=zipfile.ZipFile(io.BytesIO(payload));items=[]
    for entry in archive.infolist():
        p=(target/entry.filename).resolve()
        if not p.is_relative_to(target):raise ValueError('Unsafe archive path')
        content=archive.read(entry)
        if p.exists() and p.read_bytes()!=content and not overwrite:raise FileExistsError(str(p)+'; pass --overwrite to replace')
        items.append((p,content))
    for p,content in items:p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(content)
    bundle=target/'reports/optimization/optimization_snapshot.zip';bundle.parent.mkdir(parents=True,exist_ok=True);bundle.write_bytes(payload)
    print('Restored',len(items),'files to',target)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--destination',default='optimization-restored');p.add_argument('--overwrite',action='store_true');a=p.parse_args();restore(a.destination,a.overwrite)
