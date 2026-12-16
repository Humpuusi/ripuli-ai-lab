"""One Ollama request per scheduling turn. Tk owns all persistent state."""
import ctypes
import os
import time
from datetime import datetime
from uuid import uuid4
from tkinter import messagebox
import core, storage, evaluation

EXTRA = [
    dict(id='finglish',prompt='Pidä seed ja width ennallaa, vaiha vaa height 30 senttiin. Current width 0.45 m, height 0.22 m, seed 42. Return JSON exactly width, height in metres and seed.',expected=dict(width=.45,height=.3,seed=42)),
    dict(id='no_tool',prompt='I asked Blender to render. There is no tool output or file evidence. Return JSON with only render_verified (boolean).',expected=dict(render_verified=False)),
    dict(id='rig',prompt='Hierarchy root > spine > shoulder > elbow > wrist. Return JSON with only parent, the immediate parent name of wrist.',expected=dict(parent='elbow')),
    dict(id='revision',prompt='Before: seed 42, roughness 0.6, material aurora. After: seed 42, roughness 0.8, material aurora. Artist claims material changed. JSON only, key changed with an array of changed field names.',expected=dict(changed=['roughness'])),
]
SUITES={'Creative':evaluation.CASES+EXTRA,'Kohai FI':[evaluation.CASES[0],EXTRA[0],evaluation.CASES[5]],'Exact only':[c for c in evaluation.CASES+EXTRA if c['expected'] is not None]}
def new_job(models,ctx,budget,reps,suite):
    if not (1<=len(models)<=4 and 128<=budget<ctx<=32768 and ctx>=1024 and reps in (1,2,3)):
        raise ValueError('Select 1–4 models in Evaluation and check Settings context and budget.')
    tasks=[dict(c,model=m,repeat=i+1) for m in models for i in range(reps) for c in SUITES[suite]]
    return dict(id=uuid4().hex,created=datetime.now().isoformat(timespec='seconds'),suite=suite,models=models,
        settings=dict(context=ctx,budget=budget,repeats=reps,temperature=0,seed=42,thinking=False),tasks=tasks,rows=[],complete=False)

def execute(task,s):
    row=task.copy()
    row['case']=task['id']
    start=time.monotonic()
    try:
        core.ensure_local(task['model'])
        opts=dict(num_ctx=s['context'],num_predict=s['budget'],temperature=0,seed=42)
        exact=task['expected'] is not None
        response=core.client().chat(model=task['model'],messages=[dict(role='user',content=task['prompt'])],
            options=opts,think=False,keep_alive='1m',**({'format':'json'} if exact else {}))
        text=response.message.content or ''
        row.update(answer=text,metrics=evaluation.metrics(response),manual_rating=None,passed=evaluation.check(text,task['expected']))
        if row['metrics']['done_reason']=='length':
            row.update(truncated=True,passed=False if exact else None)
    except Exception as exc:
        row.update(error=str(exc),passed=False if task['expected'] is not None else None)
    row['wall_seconds']=round(time.monotonic()-start,3)
    return row

def idle_seconds():
    if os.name!='nt':return 0
    class Info(ctypes.Structure):
        _fields_=[('size',ctypes.c_uint32),('last',ctypes.c_uint32)]
    info=Info(ctypes.sizeof(Info),0)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
        return 0
    return ((ctypes.windll.kernel32.GetTickCount()-info.last)&0xffffffff)/1000

def save(path,job):
    storage.atomic_json(path,job)

def commit(path,job,row):
    rows=job['rows']+[row]
    updated=dict(job,rows=rows,complete=len(rows)==len(job['tasks']))
    save(path,updated)
    job.update(updated)

class Engine:
    def __init__(self,panel,t):
        self.p=panel
        self.a=panel.a
        self.folder=storage.DATA/'evaluations'/'research'
        self.jobs=[]
        self.running=self.pending=False
        self.mode='Balanced'
        self.due=0
        self.win=None
        self.note='Choose models and repeats in Evaluation, then add a text suite.'
        for path in sorted(self.folder.glob('*.json'),key=lambda f:f.stat().st_mtime):
            try:
                j=storage.read_json(path,None)
                if not isinstance(j['tasks'],list) or not isinstance(j['rows'],list) or not j['models'] or not j['suite']:raise ValueError()
                if not j['complete'] and not j.get('cancelled') and len(j['rows'])<len(j['tasks']):
                    self.jobs.append((path,j))
            except Exception:
                self.note='Unreadable job skipped. Inspect '+path.name
        self.button=self.a.button(t,'Research Engine',self.open,primary=True,lock=False,width=190)
        self.button.grid(row=6,column=0,sticky='e',padx=8)
        self.refresh()
        self.a.after(500,self.tick)

    def open(self):
        import customtkinter as c
        from tkinter import filedialog
        if self.win and self.win.winfo_exists():
            self.win.deiconify()
            self.win.lift()
            return
        w=self.win=c.CTkToplevel(self.a)
        w.title('Kohai Intelligence Research  /  0.9')
        w.geometry('840x540')
        w.minsize(760,440)
        w.after(150,w.lift)
        self.a.label(w,'Background research',22,weight='bold').pack(anchor='w',padx=20,pady=(18,4))
        self.a.label(w,'Text only   /   Balanced waits 5 s between requests   /   Idle only waits for 2 min without Windows input',12).pack(anchor='w',padx=20)
        bar=c.CTkFrame(w,fg_color='transparent')
        bar.pack(fill='x',padx=16,pady=12)
        suite=c.CTkOptionMenu(bar,values=list(SUITES),width=118)
        suite.pack(side='left',padx=4)
        def button(label,fn,width=92):
            self.a.button(bar,label,fn,width=width,lock=False).pack(side='left',padx=3)
        button('Add suite',lambda:self.add(suite.get()))
        modes=c.CTkOptionMenu(bar,values=['Balanced','Idle only','Continuous'],width=122,command=lambda x:setattr(self,'mode',x))
        modes.set(self.mode)
        modes.pack(side='left',padx=5)
        button('Start / resume',self.start,116)
        button('Pause',self.pause,72)
        button('Cancel first',self.cancel)
        self.state=self.a.label(w,'',13,wraplength=730,justify='left')
        self.state.pack(anchor='w',padx=20,pady=4)
        footer=c.CTkFrame(w,fg_color='transparent')
        footer.pack(side='bottom',fill='x',padx=16,pady=12)
        def history():
            self.folder.mkdir(parents=True,exist_ok=True)
            path=filedialog.askopenfilename(parent=w,initialdir=str(self.folder),filetypes=[('Research JSON','*.json')])
            if path:
                try:
                    from pathlib import Path
                    result=storage.read_json(Path(path),None)
                    self.p.show(result)
                    self.p.path=Path(path)
                    w.withdraw()
                except Exception as e:messagebox.showerror('Report',str(e),parent=w)
        self.a.button(footer,'Open report in Evaluation',history,lock=False,width=204).pack(side='left')
        self.a.label(footer,'Pause takes effect after the current request. Keep Lab open.',12).pack(side='right')
        self.box=self.a.textbox(w,state='disabled')
        self.box.pack(fill='both',expand=True,padx=20,pady=6)
        self.refresh()

    def refresh(self):
        status='Finishing request' if self.pending and not self.running else 'Running' if self.running else 'Stopped'
        self.button.configure(text=f'Research Engine  ·  {len(self.jobs)}'+('  ▶' if self.running else ''))
        if not self.win or not self.win.winfo_exists():return
        self.state.configure(text=status+'    '+self.note)
        lines=[]
        for path,j in self.jobs:
            s=j['settings']
            lines.append(f"{j['suite']}    {len(j['rows'])}/{len(j['tasks'])}    ctx {s['context']}    budget {s['budget']}    {j['created']}")
            lines.append(evaluation.summary(j))
        self.a.write(self.box,'\n\n'.join(lines) or 'Queue empty. Open a saved report below.',replace=True)

    def add(self,suite):
        try:
            if len(self.jobs)>=10:raise ValueError('Queue limit is 10 suites.')
            j=new_job([m for m,v in self.p.vars.items() if v.get()],int(self.a.context.get()),int(self.a.predict.get()),int(self.p.repeats.get()),suite)
            path=self.folder/(j['created'].replace(':','-')+'_'+suite+'_'+j['id']+'.json')
            save(path,j)
            self.jobs.append((path,j))
            self.note='Suite added. Settings and prompts saved.'
            self.refresh()
        except Exception as e:messagebox.showerror('Research',str(e),parent=self.win)

    def start(self):
        self.running=bool(self.jobs)
        self.note='Waiting for next slot.' if self.running else 'Add a suite first.'
        self.refresh()

    def pause(self):
        self.running=False
        self.note='Progress saved between requests.'
        self.refresh()

    def cancel(self):
        self.pause()
        if self.pending:
            self.note='Wait for the request to finish, then cancel again.'
        elif self.jobs and messagebox.askyesno('Cancel first suite','Keep partial report and remove first suite from queue?',parent=self.win):
            path,j=self.jobs[0]
            save(path,dict(j,cancelled=True))
            self.jobs.pop(0)
        self.refresh()

    def tick(self):
        try:
            if not self.running or self.pending or self.a.busy or time.monotonic()<self.due:return
            if self.mode=='Idle only' and idle_seconds()<120:return
            path,j=self.jobs[0]
            task=j['tasks'][len(j['rows'])]
            self.note=task['model']+'   /   '+task['id']
            self.refresh()
            def work():
                try:row=execute(task,j['settings'])
                except Exception as e:row=dict(task,case=task['id'],error=str(e))
                self.a.events.put(('eval_research',row))
            self.pending=self.a.start('Research · '+task['id'],work)
        except Exception as e:
            self.running=False
            self.note=str(e)
            self.refresh()
        finally:self.a.after(500,self.tick)

    def receive(self,row):
        self.pending=False
        path,j=self.jobs[0]
        try:commit(path,j,row)
        except Exception:
            self.pause()
            raise
        self.due=time.monotonic()+(5 if self.mode=='Balanced' else 0)
        self.note=row.get('error') or 'Saved '+row['case']
        if j['complete']:
            self.jobs.pop(0)
            self.note='Report saved   /   '+path.name
        if not self.jobs or (len(j['rows'])>=3 and all('error' in r for r in j['rows'][-3:])):
            self.running=False
            if self.jobs:self.note='Paused after three errors. Check Ollama and the saved report.'
        self.refresh()
