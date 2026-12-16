"""AI Lab Desktop v0.9.0 — GUI only. Local services live in core.py."""
import ctypes
import os
import queue
import threading
import time
import traceback
from pathlib import Path
from tkinter import filedialog, messagebox
import customtkinter as ctk
import core
import storage
import iteration
import knowledge
from nature_panel import NaturePanel
from lab_panels import ScenePanel, EvaluationPanel
import report_export
from studio_shell import PAGES, VERSION, context_status, nav_icon
import re
from preview_widget import PreviewLabel, open_preview_window

BG='#10151D'; PANEL='#18212C'; FIELD='#111923'; TEXT='#E5EDF2'; MUTED='#9CAFC0'
ACCENT='#72DFC3'; PURPLE='#B6A2F0'; BORDER='#2A3A48'; BUTTON='#245E58'; HOVER='#31796E'
HERE=Path(__file__).resolve().parent
ctk.set_appearance_mode('dark')

class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title('Ripuli AI Lab :D')
        self.geometry('1360x880'); self.minsize(1100,760); self.configure(fg_color=BG)
        try: self.iconbitmap(str(HERE/'ai_lab.ico'))
        except Exception: pass
        self.events=queue.Queue(); self.busy=False; self.messages=[]; self.asset=None
        self.reference=None;self.pending_revision=None;self.plan_reference=None;self.plan_knowledge=None
        self.use_knowledge=ctk.BooleanVar(value=False)
        self.output=core.latest_output(); self.buttons=[]; self.status_text=ctk.StringVar(value='Starting local services…')
        self.model=ctk.StringVar(value=core.DEFAULT_MODEL); self.blender=ctk.StringVar(value=core.DEFAULT_BLENDER)
        self.temp=ctk.DoubleVar(value=.3); self.context=ctk.StringVar(value='4096'); self.predict=ctk.StringVar(value='1024')
        self.think=ctk.BooleanVar(value=False); self.small=ctk.BooleanVar(value=True)
        self.profile=ctk.StringVar(value='General'); self.active_profile='General'
        self.profile_prompts={'General':core.GENERAL_SYSTEM,'Creative':core.SYSTEM}
        self.chat_id=storage.new_id();self.attachment=None
        self.storage_warning=None
        self.last_chat_context=None; self.active_page='Chat'; self.pages={}; self.nav_buttons={}; self.nav_images={}
        try:self.restore_settings()
        except Exception as exc:self.storage_warning=str(exc)
        self.system_prompt=self.profile_prompts[self.active_profile]
        self.grid_columnconfigure(1, weight=1); self.grid_rowconfigure(1, weight=1)
        self.make_header(); self.make_sidebar(); self.make_workspace(); self.make_footer()
        self.show_page('Chat')
        self.redraw_chat()
        if self.storage_warning:self.after(100,lambda:messagebox.showwarning('Local storage',self.storage_warning,parent=self))
        self.protocol('WM_DELETE_WINDOW',self.on_close)
        self.after(40,self.drain)
        self.refresh()

    def label(self,parent,text,size=13,color=TEXT,weight='normal',**kw):
        return ctk.CTkLabel(parent,text=text,font=ctk.CTkFont('Segoe UI',size,weight),text_color=color,**kw)
    def button(self,parent,text,command,primary=False,lock=True,**kw):
        b=ctk.CTkButton(parent,text=text,command=command,height=34,corner_radius=7,
            fg_color=BUTTON if primary else '#253343',hover_color=HOVER if primary else '#34475A',
            text_color=TEXT,font=ctk.CTkFont('Segoe UI',13,'bold'),**kw)
        if lock:self.buttons.append(b)
        return b
    def textbox(self,parent,**kw):
        return ctk.CTkTextbox(parent,fg_color=FIELD,text_color=TEXT,border_color=BORDER,border_width=1,
            corner_radius=9,font=ctk.CTkFont('Segoe UI',15),wrap='word',**kw)
    def write(self,widget,text,tag=None,replace=False):
        widget.configure(state='normal')
        if replace:widget.delete('1.0','end')
        widget.insert('end',text,tag)
        widget.see('end');widget.configure(state='disabled')
    def make_header(self):
        h=ctk.CTkFrame(self,fg_color=BG,corner_radius=0);h.grid(row=0,column=0,columnspan=2,sticky='ew',padx=22,pady=(14,3));h.grid_columnconfigure(1,weight=1)
        self.label(h,'◈',28,ACCENT,'bold').grid(row=0,column=0,padx=(0,10))
        self.label(h,'RIPULI AI LAB :D',21,TEXT,'bold',anchor='w').grid(row=0,column=1,sticky='w')
        self.label(h,'LOCAL STUDIO',11,ACCENT,'bold').grid(row=0,column=2,padx=12)
        self.button(h,'Settings',lambda:self.show_page('Settings'),width=90,lock=False).grid(row=0,column=3)
        ctk.CTkFrame(h,height=1,fg_color=BORDER,corner_radius=0).grid(row=1,column=0,columnspan=4,sticky='ew',pady=(12,0))
    def make_sidebar(self):
        s=ctk.CTkFrame(self,fg_color=BG,width=185,corner_radius=0);s.grid(row=1,column=0,sticky='ns',padx=(14,7),pady=12);s.grid_columnconfigure(0,weight=1)
        self.label(s,'WORKSPACE',11,MUTED,'bold',anchor='w').grid(row=0,column=0,sticky='ew',padx=10,pady=(0,8))
        for row,(name,subtitle) in enumerate(PAGES,1):
            if name=='Settings':self.label(s,'SYSTEM',11,MUTED,'bold',anchor='w').grid(row=row*2-1,column=0,sticky='ew',padx=10,pady=(19,5))
            self.nav_images[name]={state:ctk.CTkImage(light_image=nav_icon(name,color),dark_image=nav_icon(name,color),size=(18,18)) for state,color in [('normal',MUTED),('active',ACCENT)]}
            b=ctk.CTkButton(s,text=name,image=self.nav_images[name]['normal'],compound='left',command=lambda n=name:self.show_page(n),width=170,height=39,anchor='w',corner_radius=7,fg_color='transparent',hover_color=PANEL,text_color=MUTED,font=ctk.CTkFont('Segoe UI',14))
            b.grid(row=row*2,column=0,sticky='ew',pady=2);self.nav_buttons[name]=b
        s.grid_rowconfigure(30,weight=1)
        self.label(s,'RESEARCH EDITION',10,MUTED,'bold',anchor='w').grid(row=31,column=0,sticky='w',padx=10,pady=(10,3))
        self.label(s,'Depth before scale.\nImagination before automation.',11,MUTED,justify='left',anchor='w',wraplength=164).grid(row=32,column=0,sticky='w',padx=10,pady=(0,8))
    def show_page(self,name):
        if name not in self.pages:raise ValueError('Unknown workspace: '+name)
        for page in self.pages.values():page.grid_remove()
        self.pages[name].grid(row=0,column=0,sticky='nsew')
        self.active_page=name
        for key,b in self.nav_buttons.items():
            b.configure(fg_color='#223B40' if key==name else 'transparent',text_color=ACCENT if key==name else MUTED,image=self.nav_images[key]['active' if key==name else 'normal'])
        if name=='Knowledge' and hasattr(self,'refresh_knowledge'):
            try:self.refresh_knowledge()
            except Exception as exc:messagebox.showerror('Knowledge',str(exc),parent=self)
    def make_settings(self,parent):
        parent.grid_columnconfigure(0,weight=1);parent.grid_rowconfigure(1,weight=1)
        self.label(parent,'Settings · local runtime',22,TEXT,'bold',anchor='w').grid(row=0,column=0,sticky='ew',padx=18,pady=(14,8))
        s=ctk.CTkScrollableFrame(parent,fg_color='transparent');s.grid(row=1,column=0,sticky='nsew',padx=10,pady=(0,10));s.grid_columnconfigure((0,1),weight=1,uniform='settings')
        def card(col,row,title,subtitle):
            f=ctk.CTkFrame(s,fg_color=FIELD,corner_radius=10,border_width=1,border_color=BORDER);f.grid(row=row,column=col,sticky='nsew',padx=6,pady=6);f.grid_columnconfigure(0,weight=1)
            self.label(f,title,16,TEXT,'bold',anchor='w').grid(row=0,column=0,sticky='ew',padx=14,pady=(14,0))
            self.label(f,subtitle,11,MUTED,anchor='w',justify='left',wraplength=370).grid(row=1,column=0,sticky='ew',padx=14,pady=(0,10));return f
        local=card(0,0,'Local model','Installed Ollama models · loopback connection')
        self.model_menu=ctk.CTkOptionMenu(local,variable=self.model,values=[core.DEFAULT_MODEL],fg_color=PANEL,button_color=BUTTON,button_hover_color=HOVER,dynamic_resizing=False)
        self.model_menu.grid(row=2,column=0,sticky='ew',padx=14,pady=4);self.buttons.append(self.model_menu)
        self.model_status=self.label(local,'Checking Ollama…',12,MUTED,wraplength=350,justify='left');self.model_status.grid(row=3,column=0,sticky='w',padx=14)
        self.button(local,'Refresh models',self.refresh).grid(row=4,column=0,sticky='ew',padx=14,pady=6)
        self.button(local,'Unload model / free VRAM',self.free_model).grid(row=5,column=0,sticky='ew',padx=14,pady=(2,14))
        chat=card(1,0,'Generation','Requested settings, not measured memory usage')
        self.temp_label=self.label(chat,f'Temperature  {self.temp.get():.2f}',13,TEXT,anchor='w');self.temp_label.grid(row=2,column=0,sticky='ew',padx=14)
        slider=ctk.CTkSlider(chat,from_=0,to=1.2,number_of_steps=24,variable=self.temp,progress_color=ACCENT,button_color=ACCENT,button_hover_color=HOVER,command=lambda v:self.temp_label.configure(text=f'Temperature  {v:.2f}'));slider.grid(row=3,column=0,sticky='ew',padx=14,pady=(5,9));self.buttons.append(slider)
        for row,title,var,values in [(4,'Context window',self.context,['2048','4096','8192','16384','32768']),(6,'Max response tokens',self.predict,['512','1024','2048','4096','8192','16384'])]:
            self.label(chat,title,12,MUTED,anchor='w').grid(row=row,column=0,sticky='ew',padx=14)
            menu=ctk.CTkOptionMenu(chat,variable=var,values=values,fg_color=PANEL,button_color=BUTTON);menu.grid(row=row+1,column=0,sticky='ew',padx=14,pady=4);self.buttons.append(menu)
        check=ctk.CTkCheckBox(chat,text='Thinking mode',variable=self.think,fg_color=BUTTON,hover_color=HOVER);check.grid(row=8,column=0,sticky='w',padx=14,pady=14);self.buttons.append(check)
        blend=card(0,1,'Blender','Local executable used by asset and scene builders')
        self.blender_status=self.label(blend,'Executable found' if Path(self.blender.get()).is_file() else 'Select executable',12,ACCENT if Path(self.blender.get()).is_file() else MUTED,wraplength=350);self.blender_status.grid(row=2,column=0,sticky='w',padx=14)
        self.button(blend,'Choose blender.exe',self.choose_blender).grid(row=3,column=0,sticky='ew',padx=14,pady=(8,14))
        context=card(1,1,'Context & knowledge','Profile prompts and opt-in local retrieval')
        self.button(context,'Edit active system prompt',self.edit_prompt).grid(row=2,column=0,sticky='ew',padx=14,pady=4)
        self.button(context,'Inspect last chat context',self.inspect_context,lock=False).grid(row=3,column=0,sticky='ew',padx=14,pady=4)
        check=ctk.CTkCheckBox(context,text='Use local knowledge',variable=self.use_knowledge,fg_color=BUTTON);check.grid(row=4,column=0,sticky='w',padx=14,pady=6);self.buttons.append(check)
        self.label(context,'Opt-in · Creative chat and asset planning only.',11,MUTED,wraplength=350,anchor='w').grid(row=5,column=0,sticky='ew',padx=14,pady=(0,12))
        self.label(s,'Chats and settings are stored locally in plaintext. No automatic support uploads.',12,MUTED,anchor='w',wraplength=700).grid(row=2,column=0,columnspan=2,sticky='ew',padx=6,pady=12)
    def inspect_context(self):
        snapshot=self.last_chat_context
        win=ctk.CTkToplevel(self);win.title('Context Inspector');win.geometry('820x680');win.transient(self);win.grab_set();win.grid_columnconfigure(0,weight=1);win.grid_rowconfigure(2,weight=1)
        self.label(win,'Last chat request · system context',20,TEXT,'bold').grid(row=0,column=0,sticky='w',padx=16,pady=(14,4))
        summary=context_status(snapshot)
        self.label(win,summary,12,MUTED,anchor='w',justify='left',wraplength=780).grid(row=1,column=0,sticky='ew',padx=16,pady=4)
        body=self.textbox(win,state='disabled');body.grid(row=2,column=0,sticky='nsew',padx=16,pady=8)
        self.write(body,snapshot['system'] if snapshot else 'Send a chat message first. This view does not fabricate a previous request.',replace=True)
        row=ctk.CTkFrame(win,fg_color='transparent');row.grid(row=3,column=0,sticky='ew',padx=16,pady=(0,12))
        if snapshot:
            def copy():self.clipboard_clear();self.clipboard_append(snapshot['system'])
            self.button(row,'Copy system context',copy,lock=False).pack(side='left')
        self.button(row,'Close',win.destroy,lock=False).pack(side='right')
    def make_knowledge(self,win):
        self.label(win,'Knowledge Lab',20,TEXT,'bold').pack(pady=8)
        self.label(win,'Explicitly saved notes only. No chat mining, training or upload. Search is lexical, not semantic.',12,MUTED,wraplength=790).pack(pady=4)
        check=ctk.CTkCheckBox(win,text='Use local knowledge · this session',variable=self.use_knowledge,fg_color=BUTTON);check.pack(anchor='w',padx=12,pady=4);self.buttons.append(check)
        guide=self.textbox(win,height=105);guide.pack(fill='x',padx=12,pady=4);
        try:guide.insert('1.0',knowledge.load()['guide'])
        except Exception as exc:self.storage_warning='Knowledge could not be loaded: '+str(exc)
        def save_guide():
            if self.busy:return
            try:knowledge.set_guide(guide.get('1.0','end-1c'));messagebox.showinfo('Knowledge','Guide saved.',parent=self)
            except Exception as e:messagebox.showerror('Knowledge',str(e),parent=self)
        self.button(win,'Save editable Creative guide',save_guide,lock=False).pack(pady=4)
        entry=self.textbox(win,height=80);entry.pack(fill='x',padx=12,pady=4)
        tags=ctk.CTkEntry(win,placeholder_text='Tags e.g. aurora magical stone');tags.pack(fill='x',padx=12,pady=4)
        actions=ctk.CTkFrame(win,fg_color='transparent');actions.pack(fill='x',padx=12)
        query=ctk.CTkEntry(win,placeholder_text='Search notes (keywords)');query.pack(fill='x',padx=12,pady=5)
        scroll=ctk.CTkScrollableFrame(win);scroll.pack(fill='both',expand=True,padx=12,pady=5);scroll.grid_columnconfigure(0,weight=1)
        def show(search=False):
            for w in scroll.winfo_children():w.destroy()
            notes=knowledge.retrieve(query.get(),enabled=True)['notes'] if search else knowledge.load()['notes'][::-1]
            for i,n in enumerate(notes):
                self.label(scroll,n['id']+' · '+n['tags']+'\n'+n['text']+('\nAsset: '+n['asset_id'] if n.get('asset_id') else ''),12,TEXT,wraplength=620,justify='left',anchor='w').grid(row=i,column=0,sticky='ew',pady=4)
                def remove(id=n['id']):
                    if self.busy:return
                    if messagebox.askyesno('Delete note','Delete this saved note?',parent=self):knowledge.delete_note(id);show()
                self.button(scroll,'Delete',remove,width=65,lock=False).grid(row=i,column=1,padx=4)
            if not notes:self.label(scroll,'No matching saved notes.',12,MUTED).grid(row=0,column=0)
        def add(from_asset=False):
            if self.busy:return
            try:
                text=entry.get('1.0','end-1c').strip();folder=self.output if from_asset else None
                if from_asset:
                    if not folder:raise ValueError('Select a built rock first.')
                    text=text or storage.read_json(folder/'feedback.json',{}).get('feedback','')
                plan=storage.read_json(folder/'rock_plan.json',{}) if folder else None
                knowledge.add_note(text,tags.get(),source='asset_feedback' if folder else 'user',asset_id=folder.name if folder else None,plan=plan);entry.delete('1.0','end');show()
            except Exception as e:messagebox.showerror('Knowledge',str(e),parent=self)
        self.button(actions,'Save note',add,primary=True,lock=False).pack(side='left',padx=3)
        self.button(actions,'Save selected rock feedback',lambda:add(True),lock=False).pack(side='left',padx=3)
        self.button(actions,'Search',lambda:show(True),lock=False).pack(side='left',padx=3)
        self.button(actions,'Show all',show,lock=False).pack(side='left',padx=3)
        self.refresh_knowledge=show
        try:show()
        except Exception as exc:self.storage_warning='Knowledge could not be loaded: '+str(exc)
    def make_workspace(self):
        workspace=ctk.CTkFrame(self,fg_color=PANEL,corner_radius=12);workspace.grid(row=1,column=1,sticky='nsew',padx=(4,18),pady=10);workspace.grid_columnconfigure(0,weight=1);workspace.grid_rowconfigure(0,weight=1)
        for name,_ in PAGES:self.pages[name]=ctk.CTkFrame(workspace,fg_color=PANEL,corner_radius=12)
        chat,worker,nature_tab,scene_tab,eval_tab=(self.pages[n] for n in ('Chat','Asset Studio','Nature Studio','Scenes','Evaluation'))
        self.make_settings(self.pages['Settings']);self.make_knowledge(self.pages['Knowledge'])
        chat.grid_columnconfigure(0,weight=1);chat.grid_rowconfigure(1,weight=1)
        top=ctk.CTkFrame(chat,fg_color='transparent');top.grid(row=0,column=0,sticky='ew',padx=8,pady=(6,10));top.grid_columnconfigure(0,weight=1)
        self.label(top,'Research workspace',20,TEXT,'bold',anchor='w').grid(row=0,column=0,sticky='w')
        self.profile_menu=ctk.CTkSegmentedButton(top,variable=self.profile,values=['General','Creative'],command=self.change_profile,fg_color=FIELD,selected_color=BUTTON,selected_hover_color=HOVER,unselected_color='#253343',unselected_hover_color='#34475A',dynamic_resizing=False,width=175)
        self.profile_menu.grid(row=0,column=1,padx=4);self.buttons.append(self.profile_menu)
        self.button(top,'New chat',self.clear_chat,width=95).grid(row=0,column=2,padx=4)
        self.button(top,'Copy chat',self.copy_chat,width=85,lock=False).grid(row=0,column=3,padx=4)
        self.button(top,'History',self.open_history,width=75).grid(row=0,column=4,padx=4)
        self.chat=self.textbox(chat,state='disabled');self.chat.grid(row=1,column=0,sticky='nsew',padx=8)
        self.chat._textbox.tag_config('user',foreground=ACCENT,font=('Segoe UI',11,'bold'),spacing1=12,spacing3=5,background='#223B40');self.chat._textbox.tag_config('ai',foreground=PURPLE,font=('Segoe UI',11,'bold'),spacing1=12,spacing3=5,background='#262E40');self.chat.tag_config('muted',foreground=MUTED)
        self.chat._textbox.tag_config('heading',foreground=ACCENT,font=('Segoe UI',17,'bold'),spacing1=8,spacing3=4)
        self.chat._textbox.tag_config('bold',font=('Segoe UI',15,'bold'))
        self.chat._textbox.tag_config('code',foreground='#C9D9F0',background='#202D3B',font=('Consolas',13))
        self.chat._textbox.configure(padx=16,pady=12,spacing1=2,spacing3=3)
        self.chat._textbox.tag_config('user_body',background='#19262F',lmargin1=12,lmargin2=12,rmargin=12,spacing1=4,spacing3=4)
        self.chat._textbox.tag_config('ai_body',background='#171F2B',lmargin1=12,lmargin2=12,rmargin=12,spacing1=4,spacing3=4)
        self.chat._textbox.tag_lower('ai_body');self.chat._textbox.tag_lower('user_body')
        self.write(self.chat,'Welcome to AI Lab.\nYour local model is ready when Ollama is running.\n\n', 'muted')
        compose=ctk.CTkFrame(chat,fg_color='transparent');compose.grid(row=2,column=0,sticky='ew',padx=8,pady=(8,3));compose.grid_columnconfigure(1,weight=1)
        self.label(compose,'MESSAGE · Ctrl+Enter',11,MUTED,'bold').grid(row=0,column=0,padx=(0,8))
        self.attachment_label=self.label(compose,'',11,MUTED,anchor='w');self.attachment_label.grid(row=0,column=1,sticky='ew')
        self.button(compose,'Attach image',self.attach,width=100).grid(row=0,column=2,padx=4)
        self.button(compose,'Remove',self.remove_attachment,width=70).grid(row=0,column=3)
        self.prompt=self.textbox(chat,height=95);self.prompt.grid(row=3,column=0,sticky='ew',padx=8)
        self.prompt.bind('<Control-Return>',self.send_key)
        bar=ctk.CTkFrame(chat,fg_color='transparent');bar.grid(row=4,column=0,sticky='ew',padx=8,pady=(8,5));bar.grid_columnconfigure(0,weight=1)
        self.chat_metrics=self.label(bar,'Waiting for first message',12,MUTED,anchor='w',wraplength=460,justify='left');self.chat_metrics.grid(row=0,column=0,sticky='w')
        self.button(bar,'Send message  →',self.send,primary=True,width=150).grid(row=0,column=2)
        self.button(bar,'Context',self.inspect_context,width=85,lock=False).grid(row=0,column=1,padx=(6,8))
        self.context_line=self.label(chat,'Context: active profile + runtime settings · no chat request yet',11,MUTED,anchor='w');self.context_line.grid(row=5,column=0,sticky='ew',padx=8,pady=(0,8))
        worker.grid_columnconfigure((0,1),weight=1);worker.grid_rowconfigure(3,weight=3);worker.grid_rowconfigure(5,weight=1)
        self.label(worker,'Asset studio · reference & iteration',20,TEXT,'bold',anchor='w').grid(row=0,column=0,sticky='w',padx=8,pady=(6,2))
        self.label(worker,'01  PLAN     /     02  REVIEW     /     03  BUILD',11,ACCENT,'bold',anchor='e').grid(row=0,column=1,sticky='e',padx=8)
        request=ctk.CTkFrame(worker,fg_color='transparent');request.grid(row=1,column=0,columnspan=2,sticky='ew',padx=8,pady=6);request.grid_columnconfigure(0,weight=1)
        self.task=self.textbox(request,height=64);self.task.grid(row=0,column=0,sticky='ew');self.task.insert('1.0','Design a small rainbow-colored rock for the shore of a Finnish lake.')
        presets=ctk.CTkFrame(request,fg_color='transparent');presets.grid(row=1,column=0,sticky='ew',pady=(5,0));presets.grid_columnconfigure(1,weight=1)
        self.label(presets,'NEXT PLAN STYLE',10,MUTED,'bold').grid(row=0,column=0,padx=(0,8))
        self.style_choice=ctk.StringVar(value='Auto')
        self.style_menu=ctk.CTkSegmentedButton(presets,values=['Auto',*core.STYLES],variable=self.style_choice,fg_color=FIELD,selected_color=BUTTON,selected_hover_color=HOVER,unselected_color='#253343',unselected_hover_color='#34475A',dynamic_resizing=False,font=ctk.CTkFont('Segoe UI',11))
        self.style_menu.grid(row=0,column=1,sticky='ew');self.buttons.append(self.style_menu)
        self.label(request,'Surface presets only · no animal shapes, flowers, moss geometry or true iridescence',10,MUTED,anchor='w').grid(row=2,column=0,sticky='ew',pady=(3,0))
        actions=ctk.CTkFrame(worker,fg_color='transparent');actions.grid(row=2,column=0,columnspan=2,sticky='ew',padx=8,pady=(0,7));actions.grid_columnconfigure(3,weight=1)
        self.button(actions,'01  Plan asset',self.generate_plan,primary=True,width=130).grid(row=0,column=0,padx=(0,6))
        self.button(actions,'Load saved plan',self.load_plan,width=130).grid(row=0,column=1,padx=6)
        self.button(actions,'03  Build in Blender',self.build,primary=True,width=150).grid(row=0,column=2,padx=6)
        ctk.CTkCheckBox(actions,text='Small rock limits',variable=self.small,fg_color=BUTTON,hover_color=HOVER).grid(row=0,column=3,sticky='e',padx=5)
        left=ctk.CTkFrame(worker,fg_color='transparent');left.grid(row=3,column=0,sticky='nsew',padx=(8,4));left.grid_columnconfigure(0,weight=1);left.grid_rowconfigure(1,weight=1)
        plan_head=ctk.CTkFrame(left,fg_color='transparent');plan_head.grid(row=0,column=0,sticky='ew',pady=(0,4));plan_head.grid_columnconfigure(0,weight=1)
        self.label(plan_head,'02  CURRENT PLAN  /  JSON',11,MUTED,'bold',anchor='w').grid(row=0,column=0,sticky='w')
        self.button(plan_head,'Edit plan',self.edit_plan,width=82).grid(row=0,column=1)
        self.plan_note=self.label(left,'No plan loaded',11,MUTED,anchor='w',wraplength=390,justify='left');self.plan_note.grid(row=2,column=0,sticky='ew',pady=(4,0))
        self.plan_box=self.textbox(left,state='disabled',height=170);self.plan_box.configure(font=ctk.CTkFont('Consolas',13));self.plan_box.grid(row=1,column=0,sticky='nsew')
        right=ctk.CTkFrame(worker,fg_color=FIELD,corner_radius=9);right.grid(row=3,column=1,sticky='nsew',padx=(4,8));right.grid_columnconfigure(0,weight=1)
        self.label(right,'SELECTED BUILT ASSET · INSPECTOR',11,ACCENT,'bold',anchor='w').grid(row=0,column=0,sticky='ew',padx=12,pady=(10,4))
        self.output_label=self.label(right,'',12,TEXT,wraplength=390,justify='left',anchor='w');self.output_label.grid(row=1,column=0,sticky='ew',padx=12,pady=2)
        self.preview_label=PreviewLabel(right,bg=FIELD,fg=MUTED);self.preview_label.grid(row=2,column=0,sticky='nsew',padx=8,pady=3)
        right.grid_rowconfigure(2,weight=1)
        preview_actions=ctk.CTkFrame(right,fg_color='transparent');preview_actions.grid(row=3,column=0,sticky='ew',padx=8,pady=3);preview_actions.grid_columnconfigure((0,1,2),weight=1)
        self.button(preview_actions,'Render preview',self.render_selected,width=110).grid(row=0,column=0,sticky='ew',padx=3)
        self.button(preview_actions,'View preview',self.show_full_preview,width=95).grid(row=0,column=1,sticky='ew',padx=3)
        self.button(preview_actions,'AI review',self.review_selected,width=85).grid(row=0,column=2,sticky='ew',padx=3)
        files=ctk.CTkFrame(right,fg_color='transparent');files.grid(row=4,column=0,sticky='ew',padx=8,pady=3);files.grid_columnconfigure((0,1,2),weight=1)
        self.button(files,'Library',self.open_library,width=80).grid(row=0,column=0,sticky='ew',padx=2)
        self.button(files,'Folder',self.open_output,width=70,lock=False).grid(row=0,column=1,sticky='ew',padx=2)
        self.button(files,'Open .blend',self.open_blend,width=92,lock=False).grid(row=0,column=2,sticky='ew',padx=2)
        self.auto_preview=ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(right,text='Auto-render after build',variable=self.auto_preview,fg_color=BUTTON,hover_color=HOVER).grid(row=5,column=0,sticky='w',padx=12,pady=(2,6))
        iterbar=ctk.CTkFrame(right,fg_color='transparent');iterbar.grid(row=6,column=0,sticky='ew',padx=8,pady=(0,5));iterbar.grid_columnconfigure((0,1,2),weight=1)
        self.button(iterbar,'Reference',self.reference_dialog,width=80).grid(row=0,column=0,sticky='ew',padx=2)
        self.button(iterbar,'Improve asset',self.improve_dialog,width=100).grid(row=0,column=1,sticky='ew',padx=2)
        self.button(iterbar,'Compare',self.compare_assets,width=80).grid(row=0,column=2,sticky='ew',padx=2)
        self.reference_label=self.label(request,'No active reference',11,MUTED,anchor='w');self.reference_label.grid(row=3,column=0,sticky='ew')
        self.label(worker,'BUILD LOG',11,MUTED,'bold',anchor='w').grid(row=4,column=0,columnspan=2,sticky='ew',padx=10,pady=(10,4))
        self.log=self.textbox(worker,state='disabled',height=125);self.log.configure(font=ctk.CTkFont('Consolas',12));self.log.grid(row=5,column=0,columnspan=2,sticky='nsew',padx=8,pady=(0,5))
        self.update_output()
        self.write(self.plan_box,'Generate or load a plan. Edit plan to change the material without another AI request.\nThe inspector shows a previously built asset until you build again.')
        self.nature_panel=NaturePanel(self,nature_tab)
        self.scene_panel=ScenePanel(self,scene_tab);self.eval_panel=EvaluationPanel(self,eval_tab)
    def make_footer(self):
        f=ctk.CTkFrame(self,fg_color=BG);f.grid(row=2,column=0,columnspan=2,sticky='ew',padx=24,pady=(0,10));f.grid_columnconfigure(1,weight=1)
        self.dot=self.label(f,'●',14,ACCENT);self.dot.grid(row=0,column=0,padx=(0,7));ctk.CTkLabel(f,textvariable=self.status_text,text_color=MUTED,anchor='w').grid(row=0,column=1,sticky='w')
        self.button(f,'Export report',self.export_report,width=115).grid(row=0,column=2,padx=(0,12))
        ctk.CTkLabel(f,textvariable=self.model,text_color=MUTED,font=ctk.CTkFont('Segoe UI',11)).grid(row=0,column=3,padx=12)
        self.label(f,'v'+VERSION+'  ·  127.0.0.1',11,ACCENT).grid(row=0,column=4)
    def export_report(self):
        if self.busy:return
        win=ctk.CTkToplevel(self);win.title('Export local report');win.geometry('530x345');win.transient(self);win.grab_set()
        self.label(win,'Export report',20,TEXT,'bold').pack(pady=(15,5))
        self.label(win,'Choose what to include. Nothing is sent automatically.',13,MUTED,wraplength=460).pack(pady=5)
        hw=ctk.BooleanVar(value=True);chat=ctk.BooleanVar(value=False);asset=ctk.BooleanVar(value=False)
        for label,var in [('Current hardware + Ollama snapshot',hw),('Current conversation (may contain private data)',chat),('Selected asset plan, logs, reference analysis and feedback',asset)]:
            ctk.CTkCheckBox(win,text=label,variable=var,fg_color=BUTTON).pack(anchor='w',padx=28,pady=8)
        self.label(win,'Settings and visible chat metrics are always included. System prompts and image files are not included. Selected asset may contain private reference analysis or feedback. Review the report for private data before sharing.',11,MUTED,wraplength=465,justify='left').pack(padx=20,pady=7)
        def save():
            path=filedialog.asksaveasfilename(parent=win,title='Save support report',defaultextension='.txt',initialfile='ripuli_ai_lab_report.txt',filetypes=[('Text report','*.txt')])
            if not path:return
            settings=dict(version=VERSION,model=self.model.get(),profile=self.active_profile,temperature=self.temp.get(),context=int(self.context.get()),generation_budget=int(self.predict.get()),thinking_requested=self.think.get())
            metrics=self.chat_metrics.cget('text');msgs=[dict(m) for m in self.messages] if chat.get() else None
            folder=self.output if asset.get() else None;include_hw=hw.get();win.destroy()
            def work():
                snapshot=report_export.hardware_snapshot() if include_hw else None
                report=report_export.make_report(settings,metrics,messages=msgs,folder=folder,hardware=snapshot)
                Path(path).write_text(report,encoding='utf-8');self.events.put(('exported',path))
            self.start('Exporting local report…',work)
        self.button(win,'Save report',save,primary=True,lock=False).pack(pady=8)

    def start(self,status,fn):
        if self.busy:return False
        self.busy=True;self.status_text.set(status);self.dot.configure(text_color=PURPLE)
        for b in self.buttons:b.configure(state='disabled')
        def run():
            try:fn()
            except Exception as exc:self.events.put(('error',f'{type(exc).__name__}: {exc}'))
            finally:self.events.put(('idle',None))
        threading.Thread(target=run,daemon=True).start();return True
    def drain(self):
        # A failed UI event must not stop polling or strand the following idle event.
        try:
            for _ in range(250):
                try:
                    kind,data=self.events.get_nowait()
                except queue.Empty:
                    break
                try:
                    self.handle_event(kind,data)
                except Exception:
                    self.record_event_error(kind)
        finally:
            self.after(40,self.drain)
    def record_event_error(self,kind):
        detail=f"{time.strftime('%Y-%m-%d %H:%M:%S')} | UI event: {kind}\n{traceback.format_exc()}\n"
        try:
            with (HERE/'ui_error.log').open('a',encoding='utf-8') as f:f.write(detail)
        except OSError:
            pass
        try:self.status_text.set('Error — see ui_error.log')
        except Exception:pass
        try:self.write(self.log,'\nUI event failed: '+kind+' — see desktop_app/ui_error.log\n')
        except Exception:pass
    def handle_event(self,kind,data):
        if kind=='models':
            self.model_menu.configure(values=data or [core.DEFAULT_MODEL]);
            if data and self.model.get() not in data:self.model.set(data[0])
            self.model_status.configure(text=f'Ollama online • {len(data)} local model(s)',text_color=ACCENT)
            if hasattr(self,'eval_panel'):self.eval_panel.update_models(data)
        elif kind=='chunk':self.write(self.chat,data,'ai_body')
        elif kind=='thinking':self.write(self.chat,data,'muted')
        elif kind=='chat_done':
            answer,metrics=data;self.messages.append({'role':'assistant','content':answer});self.persist();self.redraw_chat();self.chat_metrics.configure(text=metrics)
        elif kind=='chat_failed':
            if self.messages and self.messages[-1]['role']=='user':
                failed=self.messages.pop()
                # Preserve a new draft typed during generation. Never overwrite it.
                if not self.prompt.get('1.0','end-1c').strip() and not self.attachment:
                    self.prompt.insert('1.0',failed['content'])
                    if failed.get('images'):
                        self.attachment=failed['images'][0]
                        self.attachment_label.configure(text=Path(self.attachment).name)
                    self.write(self.chat,'\n[Original message restored to composer for retry.]\n','muted')
            self.write(self.chat,'\n[Incomplete response — not saved to chat history]\n\n','muted')
        elif kind=='plan':self.set_plan(data)
        elif kind=='knowledge_plan':
            asset,reference,goal,model,snapshot=data;self.set_plan(asset);self.plan_reference=reference;self.pending_revision={'goal':goal,'model':model};self.plan_knowledge=snapshot
            self.write(self.log,'\nKnowledge: '+knowledge.summary(snapshot)+'\n')
        elif kind=='reference_plan':
            asset,reference,goal,model=data;self.set_plan(asset);self.plan_reference=reference;self.pending_revision={'goal':goal,'model':model}
        elif kind=='reference_analysis':
            self.reference,record=data;self.reference_label.configure(text='Active reference · '+self.reference.name+' (used for new plans until cleared)');self.show_reference(record)
        elif kind=='revision':self.show_revision(*data)
        elif kind=='log':self.write(self.log,data)
        elif kind=='built':
            self.output=data;self.update_output();self.plan_note.configure(text='Built current plan. Inspector shows new asset.',text_color=ACCENT);self.write(self.log,'\nBuild verified: .blend, .glb and report exist.\n')
        elif kind=='exported':messagebox.showinfo('Report saved',f'Saved locally:\n{data}\nReview the text before uploading it.',parent=self)
        elif kind in ('preview','manual_preview'):
            self.update_output()
            self.write(self.log,f'\nPreview saved: {data.name}/preview.png\n')
            if kind=='manual_preview':self.show_full_preview(data)
        elif kind=='review':self.write(self.log,'\n=== AI VISUAL REVIEW ===\n'+data+'\n');self.show_review(data)
        elif kind.startswith('nature_'):self.nature_panel.handle(kind,data)
        elif kind.startswith('scene_'):self.scene_panel.handle(kind,data)
        elif kind.startswith('eval_'):self.eval_panel.handle(kind,data)
        elif kind=='error':
            self.status_text.set('Error — see dialog');self.write(self.log,'\n'+data+'\n');messagebox.showerror('AI Lab',data,parent=self)
        elif kind=='idle':
            self.busy=False;self.dot.configure(text_color=ACCENT)
            for b in self.buttons:b.configure(state='normal')
            if not self.status_text.get().startswith('Error'):self.status_text.set('Ready')
    def refresh(self):
        def work():self.events.put(('models',core.local_models()))
        self.start('Checking local models…',work)
    def send_key(self,event):self.send();return 'break'
    def send(self):
        if self.busy:return
        text=self.prompt.get('1.0','end-1c').strip()
        if not text:return
        model=self.model.get();temp=self.temp.get();ctx=int(self.context.get());predict=int(self.predict.get());think=self.think.get()
        if predict >= ctx:
            messagebox.showinfo('Token budget','Choose a larger context window or a smaller response budget. The prompt and history also need space.',parent=self);return
        system=core.chat_system_prompt(self.system_prompt,model,temp,ctx,predict,think)
        snapshot=None
        if self.use_knowledge.get() and self.active_profile=='Creative':
            snapshot=knowledge.retrieve(text,enabled=True);system+=knowledge.context(snapshot)
            self.write(self.chat,'[Knowledge: '+knowledge.summary(snapshot)+']\n','muted')
        self.last_chat_context=dict(system=system,model=model,profile=self.active_profile,context=ctx,budget=predict,knowledge=knowledge.summary(snapshot) if snapshot is not None else 'Not retrieved')
        self.context_line.configure(text=f'Last request · {self.active_profile} · {model} · {len(system):,} system characters (not tokens)')
        message={'role':'user','content':text}
        if self.attachment:message['images']=[self.attachment]
        self.messages.append(message);history=[{'role':'system','content':system},*self.messages]
        if self.attachment:self.write(self.chat,'[Image attached]\n','muted');self.remove_attachment()
        self.prompt.delete('1.0','end');self.write(self.chat,'KOHAI\n','user');self.write(self.chat,text+'\n','user_body');self.write(self.chat,'\n');self.write(self.chat,'LOCAL AI · '+model+'\n','ai')
        def work():
            chunks=[];last=None;t0=time.perf_counter();thought=False
            try:
                for chunk in core.stream_chat(model,history,temp,ctx,predict,think):
                    last=chunk
                    if getattr(chunk.message,'thinking',None):
                        if not thought:self.events.put(('thinking','[Thinking…]\n'));thought=True
                    if chunk.message.content:chunks.append(chunk.message.content);self.events.put(('chunk',chunk.message.content))
                if last is None or not getattr(last,'done',False):raise RuntimeError('No completed model response.')
                if not ''.join(chunks).strip():
                    reason=getattr(last,'done_reason',None) or 'unknown'
                    count=getattr(last,'eval_count',None) or 0
                    raise RuntimeError(f'No visible answer (done_reason={reason}, generated={count}, budget={predict}). Try a new chat, disable thinking, or increase the context and generation budget.')
                count=last.eval_count or 0;duration=last.eval_duration or 0
                rate=count/(duration/1e9) if duration else 0
                prompt_count=getattr(last,'prompt_eval_count',None)
                metrics=f'{count} generated  •  {rate:.1f} tok/s  •  {time.perf_counter()-t0:.2f} s'
                if prompt_count is not None:metrics+=f'  •  {prompt_count} prompt tokens'
                if getattr(last,'done_reason',None)=='length':
                    metrics+='  •  limit reached'
                    self.events.put(('thinking','\n[Generation limit reached; answer may be truncated.]'))
                self.events.put(('chat_done',(''.join(chunks),metrics)))
            except Exception:self.events.put(('chat_failed',None));raise
        self.start('Generating locally…',work)
    def change_profile(self, profile):
        if profile == self.active_profile:return
        if self.busy or (self.messages and not messagebox.askyesno('Change profile','Start a new chat with this profile? Your current conversation will be saved locally.',parent=self)):
            self.profile.set(self.active_profile);return
        self.persist()
        self.active_profile=profile;self.system_prompt=self.profile_prompts[profile]
        self.messages=[];self.chat_id=storage.new_id();self.remove_attachment();self.redraw_chat();self.chat_metrics.configure(text='Waiting for first message');self.persist()
    def clear_chat(self):
        self.persist();self.messages=[];self.chat_id=storage.new_id();self.remove_attachment();self.redraw_chat();self.chat_metrics.configure(text='Waiting for first message');self.persist()
    def copy_chat(self):
        self.clipboard_clear();self.clipboard_append('\n\n'.join(m['role'].upper()+'\n'+m['content'] for m in self.messages) if self.messages and not self.busy else self.chat.get('1.0','end-1c'))
    def edit_prompt(self):
        win=ctk.CTkToplevel(self);win.title('System prompt');win.geometry('680x500');win.transient(self);win.grab_set();win.grid_columnconfigure(0,weight=1);win.grid_rowconfigure(1,weight=1)
        self.label(win,f'System prompt — {self.active_profile} (chat only)',18,TEXT,'bold').grid(row=0,column=0,pady=12)
        box=self.textbox(win);box.grid(row=1,column=0,sticky='nsew',padx=15);box.insert('1.0',self.system_prompt)
        def save():self.system_prompt=box.get('1.0','end-1c');self.profile_prompts[self.active_profile]=self.system_prompt;self.persist();win.destroy()
        self.button(win,'Save prompt',save,primary=True,lock=False).grid(row=2,column=0,pady=15)
    def free_model(self):
        model=self.model.get();self.start('Unloading model…',lambda:core.unload(model))
    def choose_blender(self):
        path=filedialog.askopenfilename(parent=self,title='Choose Blender executable',filetypes=[('Blender executable','blender.exe'),('Executable','*.exe')])
        if path:self.blender.set(path);self.blender_status.configure(text='Executable selected',text_color=ACCENT)
    def set_plan(self,asset):
        self.pending_revision=None;self.plan_reference=None;self.plan_knowledge=None
        self.asset=asset;self.write(self.plan_box,asset.model_dump_json(indent=4),replace=True)
        self.plan_note.configure(text=f'Validated: {asset.material_style} / {asset.base_color}. Build to apply.',text_color=ACCENT)
    def edit_plan(self):
        if self.busy or self.asset is None:
            messagebox.showinfo('Edit plan','Generate or load a plan first.',parent=self);return
        win=ctk.CTkToplevel(self);win.title('Edit current plan');win.geometry('660x530');win.transient(self);win.grab_set()
        self.label(win,'Edit plan JSON — changes do not modify an existing asset',14,TEXT,'bold').pack(pady=(12,5))
        self.label(win,'Styles: '+', '.join(core.STYLES)+'\nBase colors: '+', '.join(core.BASE_COLORS),12,MUTED,wraplength=610,justify='left').pack(padx=12,pady=5)
        box=self.textbox(win);box.pack(fill='both',expand=True,padx=12,pady=6);box.insert('1.0',self.asset.model_dump_json(indent=4))
        def save():
            try:
                asset=core.RockAsset.model_validate_json(box.get('1.0','end-1c'))
                core.validate_small(asset,self.small.get())
                provenance=self.pending_revision;reference=self.plan_reference;snapshot=self.plan_knowledge
                if provenance and provenance.get('parent') is not None:
                    iteration.verify_approved_plan(provenance['parent'],asset,provenance['proposal'],self.small.get())
                self.set_plan(asset);self.pending_revision=provenance;self.plan_reference=reference;self.plan_knowledge=snapshot;win.destroy()
            except Exception as exc:messagebox.showerror('Invalid plan',str(exc),parent=win)
        self.button(win,'Validate and use plan',save,primary=True,lock=False).pack(pady=12)
    def generate_plan(self):
        task=self.task.get('1.0','end-1c').strip();model=self.model.get();small=self.small.get();style=self.style_choice.get()
        if not task:return
        reference=self.reference
        snapshot=knowledge.retrieve(task,enabled=self.use_knowledge.get())
        self.plan_knowledge=None
        self.asset=None;self.pending_revision=None;self.plan_reference=None;self.write(self.plan_box,'Planning…',replace=True);self.plan_note.configure(text='Planning…',text_color=MUTED)
        def work():
            enriched=task+knowledge.context(snapshot)
            asset=iteration.plan_from_reference(model,enriched,reference,small,style) if reference else core.plan_asset(model,enriched,small,style)
            self.events.put(('knowledge_plan',(asset,reference,task,model,snapshot)));self.events.put(('log',f'\nPlan validated: {asset.material_style} / {asset.base_color}. Inspector still shows selected built asset.\n'))
            for warning in core.plan_warnings(task,asset):self.events.put(('log','Plan note: '+warning+'\n'))
        self.start('Generating structured asset plan…',work)
    def load_plan(self):
        try:
            path=self.output/'rock_plan.json' if self.output and (self.output/'rock_plan.json').is_file() else core.PLAN
            self.set_plan(core.RockAsset.model_validate_json(path.read_text(encoding='utf-8')))
        except Exception as e:messagebox.showerror('Cannot load plan',str(e),parent=self)
    def build(self):
        if self.asset is None:messagebox.showinfo('Asset studio','Generate or load a valid plan first.',parent=self);return
        asset=self.asset;blender=self.blender.get();model=self.model.get();small=self.small.get();auto=self.auto_preview.get()
        revision=self.pending_revision;reference=self.plan_reference;snapshot=self.plan_knowledge
        if revision and revision.get('parent') is not None:
            try:iteration.verify_approved_plan(revision['parent'],asset,revision['proposal'],small)
            except Exception as exc:messagebox.showerror('Revision not buildable',str(exc),parent=self);return
        self.plan_note.configure(text=f'Building: {asset.name} · {asset.material_style}',text_color=MUTED)
        self.write(self.log,'',replace=True)
        def work():
            try:core.unload(model);self.events.put(('log','Local model unloaded before Blender build.\n'))
            except Exception as e:self.events.put(('log',f'Could not unload model: {e}\n'))
            folder=core.build_studio(asset,blender,lambda s:self.events.put(('log',s)),small)
            if revision or reference:
                try:iteration.record_provenance(folder,reference=reference,**(revision or {}))
                except Exception as exc:self.events.put(('log',f'Lineage save failed; build intact: {exc}\n'))
            if snapshot and (snapshot.get('guide') or snapshot.get('notes')):
                try:storage.atomic_json(folder/'knowledge_used.json',snapshot)
                except Exception as exc:self.events.put(('log',f'Knowledge snapshot save failed; build intact: {exc}\n'))
            self.events.put(('built',folder))
            if auto:
                try:core.render_preview(folder,blender,lambda s:self.events.put(('log',s)));self.events.put(('preview',folder))
                except Exception as e:self.events.put(('log',f'Preview failed; asset build is intact: {e}\n'))
        self.start('Building asset in Blender…',work)
    def update_output(self):
        if not self.output:
            self.output_label.configure(text='No completed assets yet')
            self.preview_label.set_preview(None)
            return
        info=self.output.name+'  •  GLB + BLEND'
        try:
            import json
            report=json.loads((self.output/'report.json').read_text(encoding='utf-8'))
            info=report['name']+'\n'+f"{report['vertices']} mesh vertices · {report['triangles']} triangles · "+' × '.join(f'{v:.2f}' for v in report['dimensions'])+' m'
            info+='\n'+report.get('material_style','solid')+' / '+report.get('base_color',report.get('color','unknown'))
            if 'glb_vertices' in report:info+=f" · GLB {report['glb_vertices']} vertices"
            if report.get('glb_embedded_base_color'):info+=' · embedded PNG'
        except (OSError,ValueError,KeyError):pass
        self.output_label.configure(text=info)
        error=self.preview_label.set_preview(self.output/'preview.png')
        if error:self.write(self.log,'\nPreview display failed: '+error+'\n')
    def open_output(self):
        path=self.output or core.OUTPUTS
        if path.exists():os.startfile(str(path))
        else:messagebox.showinfo('Output','No output folder yet.',parent=self)
    def open_blend(self):
        if self.output and (self.output/'rock.blend').is_file():
            import subprocess
            try:subprocess.Popen([self.blender.get(),str(self.output/'rock.blend')])
            except OSError as e:messagebox.showerror('Blender',str(e),parent=self)
        else:messagebox.showinfo('Output','No completed Blender file yet.',parent=self)
    def restore_settings(self):
        cfg=storage.settings()
        for var,key,allowed in [(self.context,'context',{'2048','4096','8192','16384','32768'}),(self.predict,'predict',{'512','1024','2048','4096','8192','16384'}),(self.profile,'profile',{'General','Creative'})]:
            if isinstance(cfg.get(key),str) and cfg[key] in allowed:var.set(cfg[key])
        for var,key in [(self.model,'model'),(self.blender,'blender')]:
            if isinstance(cfg.get(key),str):var.set(cfg[key])
        try:
            value=float(cfg.get('temperature',.3))
            if not 0<=value<=1.2:raise ValueError('Temperature out of range')
            self.temp.set(value)
        except (ValueError,TypeError,OverflowError):
            self.storage_warning='Invalid saved temperature; default retained.'
        self.think.set(bool(cfg.get('think',False)));self.small.set(bool(cfg.get('small',True)))
        self.active_profile=self.profile.get()
        for profile in self.profile_prompts:
            prompts=cfg.get('prompts',{})
            value=prompts.get(profile) if isinstance(prompts,dict) else None
            if isinstance(value,str):self.profile_prompts[profile]=value
        if cfg.get('chat_id'):
            try:
                saved=storage.get_chat(cfg['chat_id'])
                if saved and saved.get('profile')==self.active_profile:
                    self.chat_id=saved['id'];self.messages=saved['messages']
            except (ValueError,TypeError,OSError) as exc:
                self.storage_warning='Previous chat could not be loaded; its file was left untouched: '+str(exc)
    def persist(self):
        try:
            storage.save_chat(self.chat_id,self.active_profile,self.model.get(),self.messages)
            storage.save_settings(dict(chat_id=self.chat_id,profile=self.active_profile,model=self.model.get(),blender=self.blender.get(),temperature=self.temp.get(),context=self.context.get(),predict=self.predict.get(),think=self.think.get(),small=self.small.get(),prompts=self.profile_prompts))
        except Exception as exc:messagebox.showwarning('Local storage',f'Could not save locally: {exc}',parent=self)
    def redraw_chat(self):
        self.chat.configure(state='normal');self.chat.delete('1.0','end')
        if not self.messages:self.chat.insert('end','Welcome to AI Lab.\nYour local model is ready when Ollama is running.\n','muted')
        for m in self.messages:
            self.chat.insert('end',('KOHAI' if m['role']=='user' else 'LOCAL AI')+'\n','user' if m['role']=='user' else 'ai')
            start=self.chat._textbox.index('end-1c')
            if m.get('images'):self.chat.insert('end','[Image attached]\n','muted')
            if m['role']=='assistant':self.markdown(m['content'])
            else:self.chat.insert('end',m['content']+'\n')
            self.chat._textbox.tag_add('user_body' if m['role']=='user' else 'ai_body',start,'end-1c')
            self.chat.insert('end','\n')
        self.chat.configure(state='disabled');self.chat.see('end')
    def markdown(self,text):
        fenced=False
        for line in text.splitlines():
            if line.lstrip().startswith('```'):
                fenced=not fenced
                continue
            if fenced:self.chat.insert('end',line+'\n','code');continue
            if re.match(r'^#{1,6}\s',line):self.chat.insert('end',line.lstrip('#').strip()+'\n','heading');continue
            if line.startswith(('- ','* ')):line='• '+line[2:]
            for part in re.split(r'(\*\*.+?\*\*|`[^`]+`)',line):
                if part.startswith('**') and part.endswith('**'):self.chat.insert('end',part[2:-2],'bold')
                elif part.startswith('`') and part.endswith('`'):self.chat.insert('end',part[1:-1],'code')
                else:self.chat.insert('end',part)
            self.chat.insert('end','\n')
    def attach(self):
        path=filedialog.askopenfilename(parent=self,title='Attach local image',filetypes=[('Images','*.png *.jpg *.jpeg *.webp *.bmp')])
        if not path:return
        try:self.attachment=storage.attach_image(path);self.attachment_label.configure(text=Path(path).name[:38])
        except Exception as exc:messagebox.showerror('Image',str(exc),parent=self)
    def remove_attachment(self):
        self.attachment=None;self.attachment_label.configure(text='')
    def open_history(self):
        self.persist();win=ctk.CTkToplevel(self);win.title('Local conversation history');win.geometry('650x460');win.transient(self);win.grab_set()
        scroll=ctk.CTkScrollableFrame(win);scroll.pack(fill='both',expand=True,padx=12,pady=12);scroll.grid_columnconfigure(0,weight=1)
        items=storage.list_chats()
        if not items:self.label(scroll,'No saved conversations yet').grid(row=0,column=0,pady=12)
        def load(item):
            self.persist();self.chat_id=item['id'];self.messages=item['messages'];self.active_profile=item['profile'];self.profile.set(self.active_profile);self.system_prompt=self.profile_prompts[self.active_profile];self.remove_attachment();self.redraw_chat();self.chat_metrics.configure(text='Saved conversation');self.persist();win.destroy()
        for i,item in enumerate(items):
            title=item['messages'][0]['content'].replace('\n',' ')[:65]
            self.button(scroll,f"{item['updated']} · {item['profile']} · {title}",lambda x=item:load(x),lock=False).grid(row=i,column=0,sticky='ew',pady=4)
    def open_library(self):
        win=ctk.CTkToplevel(self);win.title('Local asset library');win.geometry('610x460');win.transient(self);win.grab_set()
        scroll=ctk.CTkScrollableFrame(win);scroll.pack(fill='both',expand=True,padx=12,pady=12);scroll.grid_columnconfigure(0,weight=1)
        def select(folder):
            self.output=folder;self.update_output()
            try:self.set_plan(core.RockAsset.model_validate_json((folder/'rock_plan.json').read_text(encoding='utf-8')))
            except Exception:self.asset=None;self.pending_revision=None;self.plan_reference=None;self.write(self.plan_box,'No saved plan available for this asset.',replace=True)
            win.destroy()
        items=core.asset_library()
        if not items:self.label(scroll,'No completed assets yet').grid(row=0,column=0)
        for i,folder in enumerate(items):
            try:
                saved=core.RockAsset.model_validate_json((folder/'rock_plan.json').read_text(encoding='utf-8'));name=f'{saved.name} · {saved.material_style}'
            except Exception:name='Legacy rock'
            self.button(scroll,f'{name}   ·   {folder.name}',lambda x=folder:select(x),lock=False).grid(row=i,column=0,sticky='ew',pady=4)
    def render_selected(self):
        if not self.output:messagebox.showinfo('Preview','Choose a completed asset first.',parent=self);return
        folder=self.output;blender=self.blender.get();model=self.model.get()
        def work():
            try:core.unload(model)
            except Exception as exc:self.events.put(('log',f'Unload warning: {exc}\n'))
            core.render_preview(folder,blender,lambda s:self.events.put(('log',s)));self.events.put(('manual_preview',folder))
        self.start('Rendering local preview…',work)
    def show_full_preview(self,folder=None):
        folder=folder if folder is not None else self.output
        if not folder or not (folder/'preview.png').is_file():
            messagebox.showinfo('Preview','No saved preview yet. Use Render preview first.',parent=self);return
        try:open_preview_window(self,folder/'preview.png')
        except Exception as exc:messagebox.showerror('Preview',f'Could not open preview: {exc}',parent=self)
    def review_selected(self):
        if not self.output or not (self.output/'preview.png').is_file():messagebox.showinfo('AI review','Render an asset preview first.',parent=self);return
        folder=self.output;model=self.model.get()
        self.start('Analyzing asset preview…',lambda:self.events.put(('review',core.review_asset(model,folder))))
    def show_review(self,text):
        win=ctk.CTkToplevel(self);win.title('AI visual review — advisory');win.geometry('650x480');win.transient(self)
        box=self.textbox(win);box.pack(fill='both',expand=True,padx=14,pady=14);box.insert('1.0',text);box.configure(state='disabled')
    def reference_dialog(self):
        if self.busy:return
        win=ctk.CTkToplevel(self);win.title('Reference image — local');win.geometry('600x360');win.transient(self);win.grab_set()
        self.label(win,'Reference image',20,TEXT,'bold').pack(pady=(15,5))
        self.label(win,'Analyze a drawing or photo. Analysis is advisory. Only rock-compatible features can be built. Images are stored locally, not uploaded.',12,MUTED,wraplength=550,justify='left').pack(padx=15,pady=8)
        def choose():
            path=filedialog.askopenfilename(parent=win,title='Choose reference',filetypes=[('Images','*.png *.jpg *.jpeg *.webp *.bmp')])
            if not path:return
            model=self.model.get();task=self.task.get('1.0','end-1c').strip();ctx=int(self.context.get());budget=int(self.predict.get())
            if budget>=ctx:messagebox.showerror('Token budget','Choose a larger context than generation budget.',parent=win);return
            win.destroy()
            self.start('Analyzing reference locally…',lambda:self.events.put(('reference_analysis',iteration.analyze_reference(model,path,task,ctx,budget))))
        self.button(win,'Choose image & analyze',choose,primary=True,lock=False).pack(pady=8)
        if self.reference:
            def view():
                record=iteration.read_reference(self.reference);win.destroy();self.show_reference(record)
            self.button(win,'View active analysis',view,lock=False).pack(pady=5)
        def clear():
            self.reference=None;self.reference_label.configure(text='No active reference');win.destroy()
        self.button(win,'Clear active reference',clear,lock=False).pack(pady=5)
        self.label(win,'Uses sidebar context and generation budget; thinking off. Try 8192 / 2048 or more if needed.',11,MUTED,wraplength=540).pack(pady=5)
    def show_reference(self,record):
        win=ctk.CTkToplevel(self);win.title('Reference analysis — advisory');win.geometry('840x650');win.transient(self)
        frame=ctk.CTkFrame(win,fg_color=FIELD);frame.pack(fill='both',expand=True,padx=12,pady=12);frame.grid_columnconfigure(1,weight=1);frame.grid_rowconfigure(0,weight=1)
        preview=PreviewLabel(frame,bg=FIELD,fg=MUTED);preview.grid(row=0,column=0,sticky='n',padx=8,pady=8);preview.set_preview(self.reference/'reference.png')
        box=self.textbox(frame);box.grid(row=0,column=1,sticky='nsew',padx=8,pady=8)
        text='\n\n'.join(k.replace('_',' ').upper()+'\n'+'\n'.join('• '+v for v in values) for k,values in record['analysis'].items())
        box.insert('1.0',text);box.configure(state='disabled')
        self.label(win,'Active for new plans until cleared. Close this window and describe the rock you want. Clear reference to stop using it.',12,MUTED,wraplength=760).pack(pady=5)
        self.button(win,'Close',win.destroy,lock=False).pack(pady=8)
    def improve_dialog(self):
        if self.busy:return
        if not self.output or not (self.output/'preview.png').is_file():messagebox.showinfo('Improve asset','Select a built asset with a rendered preview first.',parent=self);return
        folder=self.output
        try:original=core.RockAsset.model_validate_json((folder/'rock_plan.json').read_text(encoding='utf-8'))
        except Exception as exc:messagebox.showerror('Missing or invalid asset plan',str(exc),parent=self);return
        win=ctk.CTkToplevel(self);win.title('Propose next revision');win.geometry('760x510');win.transient(self);win.grab_set()
        self.label(win,'Improve selected asset',20,TEXT,'bold').pack(pady=(15,5))
        self.label(win,'Parent: '+folder.name+' · current preview, saved plan and optional review are used. No files are overwritten.',12,MUTED,wraplength=570).pack(pady=5)
        goal=self.textbox(win,height=135);goal.pack(fill='x',padx=15,pady=10);goal.insert('1.0','Improve the visual material while preserving the dimensions and seed. Keep unchanged parameters unless improvement requires them.')
        self.label(win,'Material constraint · current: '+original.material_style,12,TEXT,'bold').pack(pady=(5,2))
        target=ctk.StringVar(master=win,value='Keep current')
        ctk.CTkSegmentedButton(win,values=list(iteration.STYLE_CHOICES),variable=target,fg_color=FIELD,selected_color=BUTTON,selected_hover_color=HOVER,unselected_color='#253343',unselected_hover_color='#34475A',dynamic_resizing=False,font=ctk.CTkFont('Segoe UI',11)).pack(fill='x',padx=15,pady=5)
        self.label(win,'Choose a target explicitly to change style, or Auto to let AI choose. This control overrides the text goal.',11,MUTED,wraplength=700).pack(pady=3)
        allow_geometry=ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(win,text='Allow geometry changes (dimensions and seed)',variable=allow_geometry,fg_color=BUTTON).pack(pady=5)
        def propose():
            text=goal.get('1.0','end-1c').strip()
            if not text:return
            model=self.model.get();small=self.small.get();ctx=int(self.context.get());budget=int(self.predict.get())
            if budget>=ctx:messagebox.showerror('Token budget','Choose a larger context than generation budget.',parent=win);return
            allow=allow_geometry.get();target_style=target.get();snapshot=knowledge.retrieve(text+' '+original.name+' '+original.material_style,enabled=self.use_knowledge.get());win.destroy()
            self.start('Proposing a revision locally…',lambda:self.events.put(('revision',(folder,text,model,iteration.propose_revision(model,folder,text,small,ctx,budget,allow,target_style,knowledge_context=knowledge.context(snapshot)),snapshot))))
        self.button(win,'Generate revision proposal',propose,primary=True,lock=False).pack(pady=8)
        self.label(win,'Only supported rock parameters can change. You review the proposal and click Build separately. Uses sidebar context/budget; thinking off.',11,MUTED,wraplength=570).pack(pady=5)
    def show_revision(self,parent,goal,model,proposal,snapshot=None):
        win=ctk.CTkToplevel(self);win.title('Review revision proposal');win.geometry('760x680');win.transient(self);win.grab_set()
        self.label(win,'Proposed revision — not built',20,TEXT,'bold').pack(pady=12)
        box=self.textbox(win);box.pack(fill='both',expand=True,padx=12,pady=6)
        old=core.RockAsset.model_validate_json((parent/'rock_plan.json').read_text(encoding='utf-8'))
        diffs=iteration.parameter_changes(old,proposal.plan)
        constraint=iteration.selected_style(old,proposal.target_style) or 'Auto'
        self.label(win,'Validated parameters only · free-text intent still needs your review',12,MUTED,wraplength=700).pack(pady=4)
        box.insert('1.0','KNOWLEDGE: '+knowledge.summary(snapshot or {})+'\n\nVALIDATED CONSTRAINTS (checked by code)\nMaterial: '+constraint+'\nGeometry: '+('changes allowed' if proposal.allow_geometry else 'dimensions and seed locked')+'\n\nACTUAL PARAMETER CHANGES (computed from JSON)\n'+'\n'.join(diffs)+'\n\nSUPPORTED LIMITATIONS (application facts)\n'+'\n'.join(proposal.limitations)+'\n\nPROPOSED PLAN — WHAT WILL BE BUILT\n'+proposal.plan.model_dump_json(indent=2));box.configure(state='disabled')
        def accept():
            try:iteration.verify_approved_plan(parent,proposal.plan,proposal.model_dump(),self.small.get())
            except Exception as exc:messagebox.showerror('Invalid plan',str(exc),parent=win);return
            self.set_plan(proposal.plan);self.plan_knowledge=snapshot;self.pending_revision={'parent':parent,'goal':goal,'model':model,'proposal':proposal.model_dump()};self.plan_note.configure(text='Revision accepted. Build separately to create a new version.');win.destroy()
        self.button(win,'Accept plan (does not build)',accept,primary=True,lock=False).pack(pady=6)
        self.button(win,'Reject proposal',win.destroy,lock=False).pack(pady=(0,12))
    def compare_assets(self):
        if self.busy or not self.output:return
        child=self.output;parent=iteration.parent_asset(child)
        win=ctk.CTkToplevel(self);win.title('Version comparison & feedback');win.geometry('860x590');win.transient(self);win.grab_set()
        self.label(win,'Version comparison',20,TEXT,'bold').pack(pady=10)
        frame=ctk.CTkFrame(win,fg_color=FIELD);frame.pack(fill='both',expand=True,padx=12,pady=6);frame.grid_columnconfigure((0,1),weight=1)
        for col,folder,title in [(0,parent,'PARENT'),(1,child,'SELECTED VERSION')]:
            self.label(frame,title,12,ACCENT,'bold').grid(row=0,column=col,pady=5)
            self.label(frame,folder.name if folder else 'No recorded parent',12,MUTED).grid(row=1,column=col,pady=3)
            preview=PreviewLabel(frame,bg=FIELD,fg=MUTED);preview.grid(row=2,column=col,padx=8,pady=8);preview.set_preview(folder/'preview.png' if folder else None)
            if folder:
                self.button(frame,'View full preview',lambda f=folder:self.show_full_preview(f),lock=False).grid(row=3,column=col,pady=5)
        feedback=self.textbox(win,height=100);feedback.pack(fill='x',padx=12,pady=8)
        existing=storage.read_json(child/'feedback.json',{}).get('feedback','');feedback.insert('1.0',existing)
        self.label(win,'Your feedback is saved locally on the selected version. It does not train the model.',11,MUTED).pack()
        def save():
            try:iteration.save_feedback(child,feedback.get('1.0','end-1c').strip());win.destroy()
            except Exception as exc:messagebox.showerror('Feedback',str(exc),parent=win)
        self.button(win,'Save feedback',save,primary=True,lock=False).pack(pady=8)

    def on_close(self):
        if self.busy:messagebox.showinfo('AI Lab','A local job is running. Close the window after it finishes.',parent=self);return
        self.persist();self.destroy()

if __name__=='__main__':
    try:
        if os.name=='nt':ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('Hamppu.AILab.Desktop')
        App().mainloop()
    except Exception:
        (HERE/'startup_error.log').write_text(traceback.format_exc(),encoding='utf-8')
        raise
