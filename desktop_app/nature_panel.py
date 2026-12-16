"""Nature Studio UI, using the existing app's queue and worker thread."""
import os
import subprocess
from tkinter import messagebox, filedialog
import customtkinter as ctk
import core, nature, knowledge, storage, report_export
from preview_widget import PreviewLabel, open_preview_window

class NaturePanel:
    def __init__(self, app, tab):
        self.app=app;self.tab=tab;self.output=None;self.snapshot=None;self.ai_plan=None
        tab.grid_columnconfigure((0,1),weight=1);tab.grid_rowconfigure(3,weight=2);tab.grid_rowconfigure(5,weight=1)
        app.label(tab,'Nature Studio · first generators',20,weight='bold',anchor='w').grid(row=0,column=0,columnspan=2,sticky='w',padx=8,pady=5)
        header=ctk.CTkFrame(tab,fg_color='transparent');header.grid(row=1,column=0,columnspan=2,sticky='ew',padx=8,pady=4);header.grid_columnconfigure(1,weight=1)
        self.kind=ctk.StringVar(master=tab,value='flower')
        ctk.CTkSegmentedButton(header,values=['flower','mushroom'],variable=self.kind,command=lambda _:self.preset()).grid(row=0,column=0,padx=3)
        app.label(header,'Stylized prototypes · not species identification',11,anchor='w').grid(row=0,column=1,sticky='w',padx=8)
        self.task=app.textbox(tab,height=58);self.task.grid(row=2,column=0,columnspan=2,sticky='ew',padx=8,pady=4);self.task.insert('1.0','Design a small peaceful woodland flower with natural colors.')
        left=ctk.CTkFrame(tab,fg_color='transparent');left.grid(row=3,column=0,sticky='nsew',padx=8,pady=4);left.grid_columnconfigure(0,weight=1);left.grid_rowconfigure(2,weight=1)
        row=ctk.CTkFrame(left,fg_color='transparent');row.grid(row=0,column=0,sticky='ew');row.grid_columnconfigure((0,1),weight=1)
        app.button(row,'AI plan',self.generate,primary=True,width=105).grid(row=0,column=0,sticky='ew',padx=2)
        app.button(row,'Reset preset',self.preset,width=105).grid(row=0,column=1,sticky='ew',padx=2)
        app.label(left,'EDITABLE JSON · meters · detail = petals / half cap segments',11,anchor='w',wraplength=390).grid(row=1,column=0,sticky='ew',pady=4)
        self.plan=app.textbox(left);self.plan.grid(row=2,column=0,sticky='nsew')
        app.button(left,'Build in Blender',self.build,primary=True).grid(row=3,column=0,sticky='ew',pady=4)
        right=ctk.CTkFrame(tab,fg_color='#111923');right.grid(row=3,column=1,sticky='nsew',padx=8,pady=4);right.grid_columnconfigure(0,weight=1);right.grid_rowconfigure(1,weight=1)
        self.info=app.label(right,'No nature asset selected',12,anchor='w',wraplength=390,justify='left');self.info.grid(row=0,column=0,sticky='ew',padx=8,pady=5)
        self.preview=PreviewLabel(right,bg='#111923',fg='#9CAFC0');self.preview.grid(row=1,column=0,sticky='nsew',padx=6,pady=4)
        for ri,buttons in enumerate([[('Library',self.library),('Render',self.render),('View',self.view)],[('Folder',self.folder),('Open .blend',self.open_blend),('Report',self.report)],[('Save feedback to Knowledge',self.feedback)]],2):
            row=ctk.CTkFrame(right,fg_color='transparent');row.grid(row=ri,column=0,sticky='ew',padx=5,pady=2)
            row.grid_columnconfigure(tuple(range(len(buttons))),weight=1)
            for i,(title,fn) in enumerate(buttons):app.button(row,title,fn,width=70).grid(row=0,column=i,sticky='ew',padx=2)
        app.label(tab,'BUILD LOG · independent nature output folder',11,anchor='w').grid(row=4,column=0,columnspan=2,sticky='w',padx=8,pady=(5,0))
        self.log=app.textbox(tab,height=105,state='disabled');self.log.grid(row=5,column=0,columnspan=2,sticky='nsew',padx=8,pady=4)
        self.preset()
    def set_plan(self,plan,snapshot=None):
        self.kind.set(plan.asset_type);self.plan.delete('1.0','end');self.plan.insert('1.0',plan.model_dump_json(indent=2));self.snapshot=snapshot;self.ai_plan=plan.model_dump() if snapshot is not None else None
    def preset(self):
        if self.app.busy:return
        self.set_plan(nature.default_plan(self.kind.get()))
    def generate(self):
        if self.app.busy:return
        task=self.task.get('1.0','end-1c').strip()
        if not task:return
        model=self.app.model.get();kind=self.kind.get();ctx=int(self.app.context.get());budget=int(self.app.predict.get());enabled=self.app.use_knowledge.get()
        def work():
            snapshot=knowledge.retrieve(task+' '+kind,enabled=enabled);plan=nature.plan_asset(model,task,kind,ctx,budget,snapshot)
            self.app.events.put(('nature_plan',(plan,snapshot)))
        self.app.start('Planning nature asset…',work)
    def emit(self,text):self.app.events.put(('nature_log',text))
    def build(self):
        if self.app.busy:return
        try:
            plan=nature.NaturePlan.model_validate_json(self.plan.get('1.0','end-1c'))
            if plan.asset_type!=self.kind.get():raise ValueError('JSON asset_type differs from selected generator.')
        except Exception as e:messagebox.showerror('Invalid nature plan',str(e),parent=self.app);return
        snapshot=self.snapshot if self.ai_plan==plan.model_dump() else None
        exe=self.app.blender.get();model=self.app.model.get()
        self.app.write(self.log,'',replace=True)
        def work():
            try:core.unload(model)
            except Exception as e:self.emit('Unload warning: '+str(e)+'\n')
            folder=nature.build(plan,exe,self.emit,snapshot);self.app.events.put(('nature_built',folder))
            try:nature.render(folder,exe,self.emit);self.app.events.put(('nature_preview',folder))
            except Exception as e:self.emit('Preview failed; completed build is intact: '+str(e)+'\n')
        self.app.start('Building nature asset…',work)
    def update_output(self):
        if not self.output:return
        r=storage.read_json(self.output/'report.json',{});dims=' × '.join(f'{x:.2f}' for x in r.get('dimensions',[]))
        self.info.configure(text=f"SELECTED BUILT ASSET\n{r.get('name',self.output.name)} · {r.get('palette','')}\n{dims} m · {r.get('triangles','?')} triangles · {r.get('glb_primitives','?')} GLB primitives")
        error=self.preview.set_preview(self.output/'preview.png')
        if error:self.app.write(self.log,error+'\n')
    def handle(self,kind,data):
        if kind=='nature_plan':self.set_plan(*data);self.app.write(self.log,'Validated plan. '+knowledge.summary(data[1])+'\n')
        elif kind=='nature_log':self.app.write(self.log,data)
        elif kind in ('nature_built','nature_preview','nature_manual_preview'):
            self.output=data;self.update_output()
            if kind=='nature_built':self.app.write(self.log,'Build verified.\n')
            if kind=='nature_manual_preview':self.view()
    def library(self):
        if self.app.busy:return
        win=ctk.CTkToplevel(self.app);win.title('Nature library');win.geometry('580x420');win.transient(self.app);win.grab_set()
        scroll=ctk.CTkScrollableFrame(win);scroll.pack(fill='both',expand=True,padx=12,pady=12);scroll.grid_columnconfigure(0,weight=1)
        def select(folder,plan):
            self.output=folder;self.set_plan(plan);self.update_output();win.destroy()
        for i,folder in enumerate(nature.library()):
            try:plan=nature.NaturePlan.model_validate_json((folder/'nature_plan.json').read_text(encoding='utf-8'))
            except (ValueError,OSError):continue
            self.app.button(scroll,f'{plan.name} · {plan.palette} · {folder.name}',lambda f=folder,p=plan:select(f,p),lock=False).grid(row=i,column=0,sticky='ew',pady=3)
        if not nature.library():self.app.label(scroll,'No completed nature assets.').grid(row=0,column=0)
    def render(self):
        if self.app.busy or not self.output:return
        folder=self.output;exe=self.app.blender.get();model=self.app.model.get()
        def work():
            try:core.unload(model)
            except Exception as e:self.emit('Unload warning: '+str(e)+'\n')
            nature.render(folder,exe,self.emit);self.app.events.put(('nature_manual_preview',folder))
        self.app.start('Rendering nature preview…',work)
    def view(self):
        if self.output and (self.output/'preview.png').is_file():open_preview_window(self.app,self.output/'preview.png')
        else:messagebox.showinfo('Preview','No saved preview yet.',parent=self.app)
    def folder(self):
        if self.output:os.startfile(str(self.output))
    def open_blend(self):
        if self.output:
            try:subprocess.Popen([self.app.blender.get(),str(self.output/'nature.blend')])
            except OSError as e:messagebox.showerror('Blender',str(e),parent=self.app)
    def report(self):
        if not self.output:return
        path=filedialog.asksaveasfilename(parent=self.app,defaultextension='.txt',initialfile='ripuli_nature_report.txt',filetypes=[('Text','*.txt')]);folder=self.output
        if path:
            from pathlib import Path
            Path(path).write_text(report_export.make_report({'version':'0.8.0','studio':'nature'},'No chat metrics',folder=folder),encoding='utf-8')
            messagebox.showinfo('Report','Saved locally. Review before sharing.',parent=self.app)
    def feedback(self):
        if not self.output:return
        folder=self.output;plan=nature.NaturePlan.model_validate_json((folder/'nature_plan.json').read_text(encoding='utf-8'))
        win=ctk.CTkToplevel(self.app);win.title('Save nature feedback');win.geometry('560x300');win.transient(self.app);win.grab_set()
        self.app.label(win,'Save a user-approved note for future retrieval',14,weight='bold').pack(pady=8)
        entry=self.app.textbox(win,height=120);entry.pack(fill='both',expand=True,padx=12,pady=5)
        tags=ctk.CTkEntry(win);tags.insert(0,plan.asset_type+' '+plan.palette);tags.pack(fill='x',padx=12,pady=4)
        def save():
            try:knowledge.add_note(entry.get('1.0','end-1c'),tags.get(),'nature_feedback',folder.name,plan.model_dump());win.destroy()
            except Exception as e:messagebox.showerror('Feedback',str(e),parent=win)
        self.app.button(win,'Save note',save,primary=True,lock=False).pack(pady=6)
