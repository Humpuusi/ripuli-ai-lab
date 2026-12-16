"""Explicit, local-only diagnostic export. No network upload, no broad file scan."""
from datetime import datetime
from pathlib import Path
import json
import platform
import re
import subprocess
import os
import ctypes


def command(args):
    try:
        p = subprocess.run(args, capture_output=True, text=True, encoding='utf-8',
                           errors='replace', timeout=6, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        return p.stdout.strip() if p.returncode == 0 else f'Unavailable (exit {p.returncode})'
    except (OSError, subprocess.TimeoutExpired) as e:
        return f'Unavailable ({type(e).__name__})'


def hardware_snapshot():
    data = {'system': platform.system(), 'release': platform.release(),
            'logical_cpus': os.cpu_count()}
    if os.name == 'nt':
        class Memory(ctypes.Structure):
            _fields_ = [('length', ctypes.c_ulong), ('load', ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in ('total','available','page_total','page_available','virtual_total','virtual_available','extended')]
        try:
            mem = Memory(); mem.length = ctypes.sizeof(mem)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem)):
                data.update(ram_total_mib=round(mem.total/1048576),ram_available_mib=round(mem.available/1048576))
        except (OSError, AttributeError): pass
    data['gpu_snapshot'] = command(['nvidia-smi','--query-gpu=name,driver_version,memory.total,memory.used,utilization.gpu,temperature.gpu,power.draw','--format=csv'])
    data['ollama_ps'] = command(['ollama','ps'])
    return data


def redact_paths(text):
    # Best-effort masking of Windows profile paths only; NOT a secret scanner.
    return re.sub(r'(?i)([a-z]:[\\/]+users[\\/]+)[^\\/\r\n\s"\']+', r'\1<USER>', text)


def make_report(settings, metrics, *, messages=None, folder=None, hardware=None):
    sections = ['RIPULI AI LAB :D — MANUAL SUPPORT REPORT',
                f'Created: {datetime.now().astimezone().isoformat(timespec="seconds")}',
                'This export was requested by the user. No automatic upload.',
                'Current UI settings (not necessarily settings of earlier responses):\n'+json.dumps(settings, indent=2, ensure_ascii=False),
                'Displayed chat metrics: '+str(metrics)]
    if hardware is not None:
        sections.append('HARDWARE SNAPSHOT (at export time, not peak load)\n'+json.dumps(hardware, indent=2, ensure_ascii=False))
    if messages is not None:
        entries=[]
        for m in messages:
            entries.append(str(m.get('role','unknown')).upper()+'\n'+str(m.get('content','')) + ('\n[Image attachment omitted]' if m.get('images') else ''))
        sections.append('CURRENT CHAT (user selected; no attachment files)\n'+'\n\n'.join(entries))
    if folder is not None:
        folder=Path(folder)
        sections.append('SELECTED ASSET: '+folder.name)
        for name in ('rock_plan.json','nature_plan.json','report.json','build.log','preview.log','ai_review.txt','lineage.json','feedback.json','reference_analysis.json','knowledge_used.json'):
            p=folder/name
            if p.is_file():
                with p.open('r',encoding='utf-8',errors='replace') as f: content=f.read(200001)
                sections.append(name+'\n'+content[:200000]+ ('\n[truncated]' if len(content)>200000 else ''))
        sections.append('Preview image: '+('available; attach separately if desired' if (folder/'preview.png').is_file() else 'not available'))
    return redact_paths('\n\n'.join(sections)+'\n')
