"""Explicit setup only: python -m scripts.download_text_model. Never called by the API."""
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen
from app.core.config import BACKEND_DIR, get_settings
from app.services.text_inspection import MODEL_ID, REVISION, FILE_CHECKS

def verify(path,kind,expected,size):
    if not path.is_file() or path.stat().st_size!=size: return False
    digest=hashlib.sha256() if kind=='sha256' else hashlib.sha1(f'blob {size}\0'.encode())
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''): digest.update(block)
    return digest.hexdigest()==expected

def main():
    folder=Path(get_settings().TEXT_MODEL_DIR)
    folder=(folder if folder.is_absolute() else BACKEND_DIR/folder).resolve()
    manifest={'repository':MODEL_ID,'revision':REVISION,'files':{}}
    for name,(kind,expected,size) in FILE_CHECKS.items():
        destination=folder/name
        destination.parent.mkdir(parents=True,exist_ok=True)
        url=f'https://huggingface.co/{MODEL_ID}/resolve/{REVISION}/{name}?download=true'
        if not verify(destination,kind,expected,size):
            print('Downloading '+name,flush=True)
            temporary=destination.with_suffix(destination.suffix+'.part')
            with urlopen(Request(url,headers={'User-Agent':'SahteSiteTespit/0.6'}),timeout=120) as response, temporary.open('wb') as stream:
                total=0
                while block:=response.read(1024*1024):
                    stream.write(block);total+=len(block)
                    if total>size: raise ValueError('Unexpected download size')
            if not verify(temporary,kind,expected,size): raise ValueError('Model file verification failed: '+name)
            temporary.replace(destination)
        digest=hashlib.sha256()
        with destination.open('rb') as stream:
            for block in iter(lambda:stream.read(1024*1024),b''): digest.update(block)
        manifest['files'][name]={'size':size,'sha256':digest.hexdigest(),'url':url}
        print('Verified '+name,flush=True)
    (folder/'download_info.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    print('Model ready: '+str(folder))

if __name__=='__main__': main()
