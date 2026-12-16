"""Local-only persistence. Chat history is plaintext, not encrypted."""
import json
import os
import shutil
from pathlib import Path
from uuid import uuid4
from datetime import datetime
DATA = Path(__file__).resolve().parent / 'data'

def atomic_json(path, value):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_name(f'.{path.name}.{uuid4().hex}.tmp')
    try:
        tmp.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
        os.replace(tmp,path)
    finally:tmp.unlink(missing_ok=True)

def read_json(path, default):
    if not path.exists():return default
    return json.loads(path.read_text(encoding='utf-8'))

def settings():
    value=read_json(DATA/'settings.json',{})
    if not isinstance(value,dict):raise ValueError('Invalid settings object')
    return value

def save_settings(value):
    path=DATA/'settings.json'
    # Preserve the original bytes if an unreadable settings file is being replaced.
    if path.exists():
        try:settings()
        except (ValueError,UnicodeError):
            backup=path.with_name(f'settings.recovery-{uuid4().hex}.json')
            shutil.copyfile(path,backup)
    atomic_json(path,value)
def new_id():return uuid4().hex

def chat_path(id):
    if not isinstance(id,str) or len(id)!=32 or any(c not in '0123456789abcdef' for c in id):raise ValueError('Invalid chat ID')
    return DATA/'chats'/f'{id}.json'

def save_chat(id,profile,model,messages):
    if not messages:return
    atomic_json(chat_path(id),dict(id=id,profile=profile,model=model,messages=messages,updated=datetime.now().isoformat(timespec='seconds')))

def get_chat(id):
    item=read_json(chat_path(id),None)
    if item is None:return None
    if (not isinstance(item,dict) or item.get('id')!=id
            or item.get('profile') not in ('General','Creative')
            or not isinstance(item.get('updated'),str)
            or not isinstance(item.get('messages'),list)):
        raise ValueError('Invalid saved chat metadata')
    for message in item['messages']:
        if (not isinstance(message,dict) or message.get('role') not in ('user','assistant')
                or not isinstance(message.get('content'),str)
                or ('images' in message and (not isinstance(message['images'],list)
                    or not all(isinstance(image,str) for image in message['images'])))):
            raise ValueError('Invalid saved chat message')
    return item
def list_chats():
    result=[]
    for p in (DATA/'chats').glob('*.json'):
        try:
            item=get_chat(p.stem)
            if item and item.get('messages'):result.append(item)
        except (ValueError,OSError,TypeError):continue
    return sorted(result,key=lambda x:x.get('updated',''),reverse=True)

def attach_image(path):
    from PIL import Image,ImageOps
    path=Path(path)
    if path.stat().st_size>20*1024*1024:raise ValueError('Image limit: 20 MB')
    target=DATA/'attachments'/f'{uuid4().hex}.png';target.parent.mkdir(parents=True,exist_ok=True)
    with Image.open(path) as im:
        if im.width*im.height>40_000_000:raise ValueError('Image limit: 40 megapixels')
        im=ImageOps.exif_transpose(im).convert('RGB');im.thumbnail((1024,1024));im.save(target)
    return str(target)
