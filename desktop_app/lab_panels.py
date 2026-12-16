"""Scene Composer and Evaluation Lab share the application's worker queue."""
import json,os
from pathlib import Path
from tkinter import messagebox,filedialog
import customtkinter as ctk
import core,storage,scene_composer as scene,evaluation
from preview_widget import PreviewLabel,open_preview_window

class ScenePanel:
    def __init__(self,a,t):
        self.a=a;self.output=None;self.items={}
        t.grid_columnconfigure((0,1),weight=1);t.grid_rowconfigure(3,weight=1);t.grid_rowconfigure(5,weight=1)
        a.label(t,'Scene Composer · local asset assembly',20,weight='bold').grid(row=0,column=0,columnspan=2,sticky='w',padx=8,pady=6)
        self.task=a.textbox(t,height=65);self.task.grid(row=1,column=0,columnspan=2,sticky='ew',padx=8);self.task.insert('1.0','Compose a small peaceful lakeshore cluster with rocks and flowers.')
        bar=ctk.CTkFrame(t,fg_color='transparent');bar.grid(row=2,column=0,columnspan=2,sticky='ew',padx=8,pady=5)
        for name,fn in [('Refresh catalog',self.refresh),('Add asset',self.add),('AI layout',self.suggest),('Build scene',self.build),('Library',self.library)]:a.button(bar,name,fn,width=105).pack(side='left',padx=2)
        self.plan=a.textbox(t);self.plan.grid(row=3,column=0,sticky='nsew',padx=8);self.plan.insert('1.0',json.dumps({'name':'lakeshore_cluster','placements':[]},indent=2))
        right=ctk.CTkFrame(t,fg_color='#111923');right.grid(row=3,column=1,sticky='nsew',padx=8);right.grid_columnconfigure(0,weight=1);right.grid_rowconfigure(1,weight=1)
        self.info=a.label(right,'No completed scene selected',12,wraplength=390);self.info.grid(row=0,column=0,sticky='ew',pady=4)
        self.preview=PreviewLabel(right,bg='#111923',fg='#9CAFC0');self.preview.grid(row=1,column=0,sticky='nsew',padx=6)
        row=ctk.CTkFrame(right,fg_color='transparent');row.grid(row=2,column=0,sticky='ew',pady=4)
        for name,fn in [('Render',self.render),('View',self.view),('Folder',self.folder)]:a.button(row,name,fn,width=85).pack(side='left',padx=3)
        self.catalog_label=a.label(t,'Refresh catalog to load assets. XY = horizontal meters; Z rotation; no terrain/collision.',11,wraplength=850);self.catalog_label.grid(row=4,column=0,columnspan=2,sticky='w',padx=8,pady=4)
        self.log=a.textbox(t,state='disabled',height=100);self.log.grid(row=5,column=0,columnspan=2,sticky='nsew',padx=8,pady=4)
    def emit(self,s):self.a.events.put(('scene_log',s))
    def refresh(self):
        if self.a.busy:return
        self.items=scene.catalog();self.catalog_label.configure(text=f'{len(self.items)} local sources · XY horizontal meters · no terrain/collision.');self.a.write(self.log,'\n'.join(f'{k} · {v["name"]} · {v["triangles"]} tris' for k,v in self.items.items())+'\n',replace=True)
    def set_plan(self,p):self.plan.delete('1.0','end');self.plan.insert('1.0',p.model_dump_json(indent=2))
    def add(self):
        if self.a.busy:return
        self.refresh()
        if not self.items:messagebox.showinfo('Scene','Build an asset first.',parent=self.a);return
        win=ctk.CTkToplevel(self.a);win.title('Choose local asset');win.geometry('600x450');win.transient(self.a);win.grab_set()
        scroll=ctk.CTkScrollableFrame(win);scroll.pack(fill='both',expand=True,padx=10,pady=10)
        def pick(key):
            try:
                raw=json.loads(self.plan.get('1.0','end-1c'));n=len(raw['placements']);raw['placements'].append(dict(source=key,x=(n%4)*.7,y=(n//4)*.7,rotation_deg=0,scale=1));p=scene.ScenePlan.model_validate(raw);scene.validate(p,self.items);self.set_plan(p);win.destroy()
            except Exception as e:messagebox.showerror('Scene plan',str(e),parent=win)
        for k,v in self.items.items():self.a.button(scroll,f'{v["name"]} · {k}',lambda key=k:pick(key),lock=False).pack(fill='x',pady=3)
    def suggest(self):
        if self.a.busy:return
        self.refresh();items=self.items.copy();task=self.task.get('1.0','end-1c');model=self.a.model.get();ctx=int(self.a.context.get());budget=int(self.a.predict.get())
        self.a.start('Planning scene…',lambda:self.a.events.put(('scene_plan',scene.suggest(model,task,items,ctx,budget))))
    def build(self):
        if self.a.busy:return
        try:p=scene.ScenePlan.model_validate_json(self.plan.get('1.0','end-1c'));scene.validate(p,scene.catalog())
        except Exception as e:messagebox.showerror('Scene plan',str(e),parent=self.a);return
        exe=self.a.blender.get();model=self.a.model.get()
        def work():
            try:core.unload(model)
            except Exception as e:self.emit('Unload warning: '+str(e)+'\n')
            folder=scene.build(p,exe,self.emit);self.a.events.put(('scene_built',folder))
            try:core.run_blender(exe,'studio_preview.py',folder,self.emit,'preview.log');self.a.events.put(('scene_preview',folder))
            except Exception as e:self.emit('Preview failed; build retained: '+str(e)+'\n')
        self.a.start('Building scene…',work)
    def update(self,folder):
        self.output=folder;r=storage.read_json(folder/'report.json',{});self.info.configure(text=f'{folder.name} · {r.get("placements")} placements · {r.get("glb_triangles")} triangles');err=self.preview.set_preview(folder/'preview.png')
        if err:self.a.write(self.log,err+'\n')
    def handle(self,k,d):
        if k=='scene_log':self.a.write(self.log,d)
        elif k=='scene_plan':self.set_plan(d);self.a.write(self.log,'Validated layout. Review JSON before building.\n')
        elif k in ('scene_built','scene_preview','scene_manual'):self.update(d);self.view() if k=='scene_manual' else None
    def library(self):
        if self.a.busy:return
        win=ctk.CTkToplevel(self.a);win.title('Scene library');win.geometry('530x400');win.transient(self.a);win.grab_set();scroll=ctk.CTkScrollableFrame(win);scroll.pack(fill='both',expand=True,padx=10,pady=10)
        def pick(p):self.set_plan(scene.ScenePlan.model_validate_json((p/'scene_plan.json').read_text(encoding='utf-8')));self.update(p);win.destroy()
        for p in scene.library():self.a.button(scroll,p.name,lambda p=p:pick(p),lock=False).pack(fill='x',pady=3)
    def render(self):
        if self.a.busy or not self.output:return
        f=self.output;exe=self.a.blender.get()
        def work():core.run_blender(exe,'studio_preview.py',f,self.emit,'preview.log');self.a.events.put(('scene_manual',f))
        self.a.start('Rendering scene…',work)
    def view(self):
        if self.output and (self.output/'preview.png').is_file():open_preview_window(self.a,self.output/'preview.png')
    def folder(self):
        if self.output:os.startfile(str(self.output))

class EvaluationPanel:
    def __init__(self,a,t):
        self.a=a;self.models=[];self.vars={};self.result=None;self.path=None;self.image=None
        t.grid_columnconfigure(0,weight=1);t.grid_rowconfigure(5,weight=1)
        a.label(t,'Evaluation Lab · compare local models',20,weight='bold').grid(row=0,column=0,sticky='w',padx=8,pady=6)
        a.label(t,'Same prompts, settings and seed. Four exact checks + two human-reviewed tasks. Optional image. No generated code is run.',12,wraplength=850,justify='left').grid(row=1,column=0,sticky='w',padx=8)
        self.modelrow=ctk.CTkScrollableFrame(t,height=100);self.modelrow.grid(row=2,column=0,sticky='ew',padx=8,pady=5)
        controls=ctk.CTkFrame(t,fg_color='transparent');controls.grid(row=3,column=0,sticky='ew',padx=8)
        self.repeats=ctk.StringVar(master=t,value='1');a.label(controls,'Repeats',12).pack(side='left');ctk.CTkOptionMenu(controls,values=['1','2','3'],variable=self.repeats,width=65).pack(side='left',padx=4)
        for label,fn in [('Refresh models',self.refresh),('Attach vision image',self.attach),('Clear image',self.clear),('Run suite',self.run),('Open result',self.open),('Export JSON',self.export)]:a.button(controls,label,fn,width=100).pack(side='left',padx=2)
        a.button(t,'Rate subjective answers',self.rate,width=180).grid(row=6,column=0,sticky='w',padx=8,pady=4)
        self.info=a.label(t,'Uses Settings context and budget; temperature 0, seed 42, thinking off. No model downloads.',11,wraplength=900);self.info.grid(row=4,column=0,sticky='w',padx=8,pady=4)
        self.log=a.textbox(t,state='disabled');self.log.grid(row=5,column=0,sticky='nsew',padx=8,pady=4)
        from research import Engine
        self.engine=Engine(self,t)
    def update_models(self,models):
        old={m:v.get() for m,v in self.vars.items()};self.models=models;self.vars={}
        for w in self.modelrow.winfo_children():w.destroy()
        for m in models:
            v=ctk.BooleanVar(master=self.modelrow,value=old.get(m,m==core.DEFAULT_MODEL));self.vars[m]=v;ctk.CTkCheckBox(self.modelrow,text=m,variable=v).pack(anchor='w',pady=2)
    def refresh(self):
        if not self.a.busy:self.a.start('Checking installed models…',lambda:self.a.events.put(('eval_models',core.local_models())))
    def attach(self):
        if self.a.busy:return
        p=filedialog.askopenfilename(parent=self.a,filetypes=[('Images','*.png *.jpg *.jpeg *.webp')]);
        if p:
            try:self.image=storage.attach_image(p);self.info.configure(text='Optional vision image attached; local copy stored. Text-only models may reject this case.')
            except Exception as e:messagebox.showerror('Image',str(e),parent=self.a)
    def clear(self):self.image=None;self.info.configure(text='Vision test disabled. Uses Settings context and budget; thinking off.')
    def run(self):
        if self.a.busy:return
        models=[m for m,v in self.vars.items() if v.get()];ctx=int(self.a.context.get());budget=int(self.a.predict.get());repeats=int(self.repeats.get());image=self.image
        if not 1<=len(models)<=4 or budget>=ctx:messagebox.showerror('Evaluation','Select 1–4 installed models and a generation budget smaller than context.',parent=self.a);return
        self.a.write(self.log,'Starting independent cases…\n',replace=True)
        def work():self.a.events.put(('eval_done',evaluation.run(models,ctx,budget,lambda s:self.a.events.put(('eval_log',s)),repeats,image)))
        self.a.start('Running model evaluation…',work)
    def show(self,r):
        self.result=r;self.a.write(self.log,evaluation.summary(r)+'\n\n'+json.dumps(r,ensure_ascii=False,indent=2),replace=True)
    def handle(self,k,d):
        if k=='eval_research':return self.engine.receive(d)
        if k=='eval_models':self.update_models(d)
        elif k=='eval_log':self.a.write(self.log,d)
        elif k=='eval_done':self.path,r=d;self.show(r)
    def open(self):
        if self.a.busy:return
        p=filedialog.askopenfilename(parent=self.a,initialdir=str(storage.DATA/'evaluations'),filetypes=[('Evaluation JSON','*.json')]);
        if p:
            try:r=storage.read_json(Path(p),{});self.show(r);self.path=Path(p)
            except Exception as e:messagebox.showerror('Evaluation',str(e),parent=self.a)
    def rate(self):
        if self.a.busy or not self.result:return
        win=ctk.CTkToplevel(self.a);win.title('Human review · 1–5');win.geometry('780x620');win.transient(self.a);win.grab_set()
        scroll=ctk.CTkScrollableFrame(win);scroll.pack(fill='both',expand=True,padx=10,pady=10);values=[]
        for row in self.result['rows']:
            if row.get('expected') is not None or 'error' in row:continue
            self.a.label(scroll,f"{row['model']} · {row['case']} · repeat {row['repeat']}",13,weight='bold').pack(anchor='w',pady=3)
            text=self.a.textbox(scroll,height=100);text.pack(fill='x',pady=3);self.a.write(text,row['prompt']+'\n\n'+row.get('answer',''))
            v=ctk.StringVar(master=win,value=str(row.get('manual_rating') or 'Unrated'));ctk.CTkOptionMenu(scroll,variable=v,values=['Unrated','1','2','3','4','5']).pack(anchor='w',pady=3);values.append((row,v))
        def save():
            for row,v in values:row['manual_rating']=None if v.get()=='Unrated' else int(v.get())
            # Never overwrite arbitrary imported reports: save a new local copy.
            from uuid import uuid4
            p=storage.DATA/'evaluations'/f'{uuid4().hex}_rated.json';storage.atomic_json(p,self.result);self.path=p;self.show(self.result);win.destroy()
        self.a.button(win,'Save rated copy',save,primary=True,lock=False).pack(pady=5)
    def export(self):
        if self.a.busy or not self.result:return
        p=filedialog.asksaveasfilename(parent=self.a,defaultextension='.json',initialfile='ripuli_evaluation.json',filetypes=[('JSON','*.json')]);
        if p:storage.atomic_json(Path(p),self.result)
