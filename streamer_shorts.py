import os, sys, json, shutil, subprocess, threading, queue, tempfile, traceback
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

ROOT = Path(__file__).resolve().parent
INBOX, OUTPUT, ARCHIVE = [ROOT / n for n in ('01_Input_Clips','02_Finished_Shorts','03_Used_Originals')]
PROFILES = ROOT / 'profiles.json'
EXTS = {'.mp4','.mov','.mkv','.webm','.avi','.m4v','.ts'}
DEFAULT = {'face':[0.0,0.0,.25,.28], 'game':[0,0,1,1], 'mode':'fit','face_height':640,'fps':'source'}
CREATE_FLAGS = getattr(subprocess,'CREATE_NO_WINDOW',0)
for d in (INBOX, OUTPUT, ARCHIVE): d.mkdir(exist_ok=True)

def locate(name):
    suffix = '.exe' if os.name == 'nt' else ''
    for p in (ROOT/'ffmpeg'/'bin'/(name+suffix), ROOT/'bin'/(name+suffix), ROOT/(name+suffix)):
        if p.is_file(): return str(p)
    return shutil.which(name)

def run(args):
    return subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=CREATE_FLAGS, check=True)

def probe(path, ffprobe):
    data = json.loads(run([ffprobe,'-v','error','-show_streams','-show_format','-of','json',str(path)]).stdout)
    v = next(s for s in data['streams'] if s['codec_type']=='video')
    from fractions import Fraction
    try: fps = float(Fraction(v.get('avg_frame_rate','0/1')))
    except (ValueError,ZeroDivisionError): fps=30
    rotation = next((s.get('rotation',0) for s in v.get('side_data_list',[]) if 'rotation' in s),0)
    w,h=int(v['width']),int(v['height'])
    if abs(rotation)%180==90: w,h=h,w
    return {'w':w,'h':h,'fps':fps or 30,'duration':float(data.get('format',{}).get('duration') or v.get('duration') or 0),'audio':any(s['codec_type']=='audio' for s in data['streams'])}

def rect_pixels(rect,w,h):
    x,y,rw,rh=rect
    x=max(0,min(w-2,int(x*w)//2*2));y=max(0,min(h-2,int(y*h)//2*2))
    rw=max(2,min(w-x,int(rw*w)//2*2));rh=max(2,min(h-y,int(rh*h)//2*2))
    return f'crop={rw}:{rh}:{x}:{y}'

def make_filter(profile,w,h,fps):
    fh=int(profile['face_height'])//2*2; gh=1920-fh
    face=rect_pixels(profile['face'],w,h); game=rect_pixels(profile['game'],w,h)
    # Fit uses blurred gameplay behind a complete, undistorted gameplay crop.
    f = f'[0:v]split=2[fr][gr];[fr]{face},scale=1080:{fh}:force_original_aspect_ratio=increase,crop=1080:{fh},setsar=1[face];[gr]{game}[game];'
    if profile['mode']=='fill':
        f+=f'[game]scale=1080:{gh}:force_original_aspect_ratio=increase,crop=1080:{gh},setsar=1[g];'
    else:
        f+=f'[game]split=2[bg0][fg0];[bg0]scale=270:{gh//4}:force_original_aspect_ratio=increase,crop=270:{gh//4},gblur=sigma=12,scale=1080:{gh},setsar=1[bg];[fg0]scale=1080:{gh}:force_original_aspect_ratio=decrease:force_divisible_by=2,setsar=1[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2:shortest=1[g];'
    return f+f'[face][g]vstack=inputs=2,fps={fps},format=yuv420p[out]'

def unique(folder, name):
    p=folder/name
    i=2
    while p.exists():
        p=folder/f'{Path(name).stem}_{i}{Path(name).suffix}';i+=1
    return p

def encode(source, profile, ffmpeg, ffprobe, notify):
    meta=probe(source,ffprobe)
    if meta['duration']<=0: raise RuntimeError('Could not determine clip duration.')
    if meta['w']<=meta['h']: raise RuntimeError('Input is not horizontal; skipped to avoid incorrect crop.')
    fps = min(60, max(1,round(meta['fps']))) if profile['fps']=='source' else int(profile['fps'])
    final=unique(OUTPUT,source.stem+'_short.mp4')
    temp=final.with_name(final.stem+'.partial.mp4')
    cmd=[ffmpeg,'-hide_banner','-loglevel','error','-nostdin','-y','-i',str(source),'-filter_complex_threads','2','-filter_complex',make_filter(profile,meta['w'],meta['h'],fps),'-map','[out]','-map','0:a:0?','-c:v','libx264','-threads','4','-preset','fast','-crf','19','-c:a','aac','-b:a','192k','-movflags','+faststart','-progress','pipe:1','-nostats',str(temp)]
    try:
        with tempfile.TemporaryFile(mode='w+b') as err:
            proc=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=err,text=True,creationflags=CREATE_FLAGS)
            for line in proc.stdout:
                if line.startswith('out_time_us='):
                    try: notify(min(99, int(int(line.split('=')[1])/1e6/meta['duration']*100)))
                    except ValueError: pass
            if proc.wait()!=0:
                err.seek(0);raise RuntimeError(err.read().decode(errors='replace')[-1800:])
        out=probe(temp,ffprobe)
        if (out['w'],out['h'])!=(1080,1920) or abs(out['duration']-meta['duration'])>max(.5,meta['duration']*.025) or (meta['audio'] and not out['audio']):
            raise RuntimeError('Output validation failed; original retained.')
        temp.rename(final)
    except Exception:
        temp.unlink(missing_ok=True);raise
    return final

class Studio:
    def __init__(self,root):
        self.root=root;root.title('Streamer Shorts Studio');root.geometry('1000x780');root.minsize(800,650)
        self.ffmpeg=locate('ffmpeg');self.ffprobe=locate('ffprobe');self.q=queue.Queue();self.busy=False;self.source=None;self.loaded=False;self.drag=None;self.photo=None;self.previewsize=(1,1);self.offset=(0,0)
        try: self.profiles=json.loads(PROFILES.read_text(encoding='utf-8'))
        except (OSError,ValueError): self.profiles={}
        self.profile=json.loads(json.dumps(DEFAULT));self.name=tk.StringVar(value='Default');self.mode=tk.StringVar(value='fit');self.fps=tk.StringVar(value='source');self.height=tk.StringVar(value='640');self.pick=tk.StringVar(value='face');self.status=tk.StringVar(value='Add clips, load a sample, and draw the facecam crop.');self.count=tk.StringVar();self.progress=tk.DoubleVar()
        wrap=ttk.Frame(root,padding=15);wrap.pack(fill='both',expand=True)
        ttk.Label(wrap,text='Streamer Shorts Studio',font=('Segoe UI',20,'bold')).pack(anchor='w')
        ttk.Label(wrap,text='Batch 16:9 → 9:16  •  Facecam above gameplay  •  Original audio preserved').pack(anchor='w',pady=(0,10))
        row=ttk.Frame(wrap);row.pack(fill='x');self.buttons=[]
        for title, cmd in [('Add clips',self.add),('Open input',lambda:self.open_dir(INBOX)),('Open Shorts',lambda:self.open_dir(OUTPUT)),('Open used originals',lambda:self.open_dir(ARCHIVE)),('Load sample',self.sample)]:
            b=ttk.Button(row,text=title,command=cmd);b.pack(side='left',padx=(0,5));self.buttons.append(b)
        ttk.Label(wrap,textvariable=self.count).pack(anchor='w',pady=5)
        options=ttk.Frame(wrap);options.pack(fill='x',pady=4)
        ttk.Label(options,text='Streamer profile:').pack(side='left');self.combo=ttk.Combobox(options,textvariable=self.name,values=list(self.profiles),width=18);self.combo.pack(side='left',padx=5);self.combo.bind('<<ComboboxSelected>>',lambda _:self.load_profile());
        for title,cmd in [('Load profile',self.load_profile),('Save profile',self.save_profile)]:
            b=ttk.Button(options,text=title,command=cmd);b.pack(side='left',padx=3);self.buttons.append(b)
        ttk.Label(options,text='  FPS:').pack(side='left');self.fc=ttk.Combobox(options,textvariable=self.fps,values=['source','30','60'],state='readonly',width=7);self.fc.pack(side='left')
        settings=ttk.Frame(wrap);settings.pack(fill='x',pady=5)
        ttk.Radiobutton(settings,text='Draw facecam',variable=self.pick,value='face').pack(side='left');ttk.Radiobutton(settings,text='Draw gameplay region',variable=self.pick,value='game').pack(side='left',padx=8)
        b=ttk.Button(settings,text='Reset gameplay to full frame',command=self.reset_game);b.pack(side='left',padx=4);self.buttons.append(b)
        ttk.Label(settings,text='   Face height:').pack(side='left');self.hc=ttk.Combobox(settings,textvariable=self.height,values=['480','640','800'],state='readonly',width=5);self.hc.pack(side='left')
        self.canvas=tk.Canvas(wrap,bg='#171b24',height=360,highlightthickness=0);self.canvas.pack(fill='both',expand=True,pady=5)
        self.canvas.bind('<ButtonPress-1>',self.start_drag);self.canvas.bind('<B1-Motion>',self.move_drag);self.canvas.bind('<ButtonRelease-1>',self.end_drag);self.canvas.bind('<Configure>',lambda _:self.redraw())
        bottom=ttk.Frame(wrap);bottom.pack(fill='x')
        ttk.Radiobutton(bottom,text='Full gameplay (blurred background)',variable=self.mode,value='fit').pack(side='left');ttk.Radiobutton(bottom,text='Fill screen (cropped gameplay)',variable=self.mode,value='fill').pack(side='left',padx=8)
        b=ttk.Button(bottom,text='Preview edited frame',command=self.edit_preview);b.pack(side='right');self.buttons.append(b)
        self.log=tk.Text(wrap,height=5,wrap='word',state='disabled');self.log.pack(fill='x',pady=5)
        ttk.Progressbar(wrap,variable=self.progress,maximum=100).pack(fill='x');ttk.Label(wrap,textvariable=self.status,wraplength=850).pack(anchor='w',pady=4)
        self.go=ttk.Button(wrap,text='Convert all input clips',command=self.batch);self.go.pack(fill='x',ipady=7)
        self.refresh();self.root.after(100,self.poll);self.root.protocol('WM_DELETE_WINDOW',self.close)
        if not self.ffmpeg or not self.ffprobe:self.status.set('FFmpeg / FFprobe not found. Run Install_FFmpeg.ps1 or follow README.')
    def close(self):
        if self.busy: messagebox.showinfo('Conversion active','Wait for the current batch to finish before closing.');return
        self.root.destroy()
    def files(self):return sorted((p for p in INBOX.iterdir() if p.is_file() and p.suffix.lower() in EXTS),key=lambda p:p.name.lower())
    def refresh(self):self.count.set(f'{len(self.files())} input clips  |  {len(list(OUTPUT.glob("*_short*.mp4")))} output files  |  {len([p for p in ARCHIVE.iterdir() if p.is_file()])} archived originals')
    def open_dir(self,p):
        if os.name=='nt':os.startfile(str(p))
        else:subprocess.Popen(['xdg-open',str(p)])
    def add(self):
        files=filedialog.askopenfilenames(title='Add gaming clips',filetypes=[('Video','*.mp4 *.mov *.mkv *.webm *.avi *.m4v *.ts'),('All files','*.*')]);
        for f in files:
            p=Path(f)
            if p.parent.resolve()!=INBOX.resolve():shutil.copy2(p,unique(INBOX,p.name))
        self.refresh()
        if files and not self.source:self.sample()
    def check_tools(self):
        if self.ffmpeg and self.ffprobe:return True
        messagebox.showerror('FFmpeg missing','Run Install_FFmpeg.ps1 or install FFmpeg and restart this app.');return False
    def sample(self):
        if not self.check_tools():return
        files=self.files()
        if not files:messagebox.showinfo('No clips','Add video clips to the input folder first.');return
        file=filedialog.askopenfilename(initialdir=INBOX,title='Choose sample from the input folder',filetypes=[('Video','*.mp4 *.mov *.mkv *.webm *.avi *.m4v *.ts')])
        if not file:return
        try:
            self.source=Path(file);m=probe(self.source,self.ffprobe)
            if m['w']<=m['h']:raise ValueError('Choose a horizontal clip.')
            with tempfile.TemporaryDirectory() as d:
                img=Path(d)/'frame.png';run([self.ffmpeg,'-v','error','-ss',str(min(1,m['duration']/2)),'-i',str(self.source),'-frames:v','1','-vf','scale=800:450:force_original_aspect_ratio=decrease','-y',str(img)])
                self.photo=tk.PhotoImage(file=str(img))
            self.loaded=True;self.redraw();self.status.set('Draw a tight rectangle around the facecam. Green = facecam; blue = gameplay.')
        except Exception as e:self.source=None;self.loaded=False;messagebox.showerror('Sample error',str(e))
    def redraw(self):
        self.canvas.delete('all');cw=self.canvas.winfo_width();ch=self.canvas.winfo_height()
        if not self.photo:self.canvas.create_text(cw/2,ch/2,text='Load a sample clip to select the facecam',fill='white');return
        factor=max(1, int(max(self.photo.width()/max(1,cw),self.photo.height()/max(1,ch))+.999))
        self.display=self.photo.subsample(factor,factor);w,h=self.display.width(),self.display.height();ox=(cw-w)/2;oy=(ch-h)/2;self.offset=(ox,oy);self.previewsize=(w,h)
        self.canvas.create_image(ox,oy,image=self.display,anchor='nw')
        for key,color in [('game','#38aaff'),('face','#49f28b')]:
            x,y,rw,rh=self.profile[key];self.canvas.create_rectangle(ox+x*w,oy+y*h,ox+(x+rw)*w,oy+(y+rh)*h,outline=color,width=2)
    def norm(self,e):
        x,y=self.offset;w,h=self.previewsize;return max(0,min(1,(e.x-x)/w)),max(0,min(1,(e.y-y)/h))
    def start_drag(self,e):
        if self.loaded and not self.busy:self.drag=self.norm(e)
    def move_drag(self,e):
        if self.drag is None:return
        a,b=self.drag;c,d=self.norm(e);self.profile[self.pick.get()]=[min(a,c),min(b,d),abs(a-c),abs(b-d)];self.redraw()
    def end_drag(self,e):
        if self.drag is None:return
        a,b=self.drag;c,d=self.norm(e);self.drag=None
        if abs(a-c)<.02 or abs(b-d)<.02:self.profile[self.pick.get()]=list(DEFAULT[self.pick.get()]);self.status.set('Selection too small; draw again.')
        else:self.status.set('Crop selected. Preview or save this streamer profile.')
        self.redraw()
    def reset_game(self):self.profile['game']=[0,0,1,1];self.redraw()
    def settings(self):
        p=json.loads(json.dumps(self.profile));p.update(mode=self.mode.get(),fps=self.fps.get(),face_height=int(self.height.get()));return p
    def load_profile(self):
        if self.name.get() not in self.profiles:messagebox.showinfo('Profiles','No saved profile with this name.');return
        self.profile=json.loads(json.dumps(self.profiles[self.name.get()]));self.mode.set(self.profile['mode']);self.fps.set(self.profile['fps']);self.height.set(str(self.profile['face_height']));self.redraw();self.status.set('Profile loaded. Check it on a sample before batch conversion.')
    def save_profile(self):
        n=self.name.get().strip()
        if not n:return
        self.profiles[n]=self.settings();PROFILES.write_text(json.dumps(self.profiles,indent=2),encoding='utf-8');self.combo['values']=list(self.profiles);self.status.set(f'Saved profile: {n}')
    def edit_preview(self):
        if not self.check_tools() or not self.source or not self.source.exists():messagebox.showinfo('Preview','Load a sample first.');return
        try:
            p=self.settings();m=probe(self.source,self.ffprobe)
            with tempfile.TemporaryDirectory() as d:
                img=Path(d)/'preview.png';graph=make_filter(p,m['w'],m['h'],30).replace('[out]','[full];[full]scale=324:576[out]');run([self.ffmpeg,'-v','error','-ss',str(min(1,m['duration']/2)),'-i',str(self.source),'-filter_complex_threads','2','-filter_complex',graph,'-map','[out]','-frames:v','1','-y',str(img)])
                photo=tk.PhotoImage(file=str(img))
            w=tk.Toplevel(self.root);w.title('Edited layout preview');label=ttk.Label(w,image=photo);label.image=photo;label.pack(padx=10,pady=10)
        except Exception as e:messagebox.showerror('Preview failed',str(e))
    def append(self,s):self.log.configure(state='normal');self.log.insert('end',s+'\n');self.log.see('end');self.log.configure(state='disabled')
    def batch(self):
        if not self.check_tools():return
        files=self.files()
        if not files:messagebox.showinfo('No clips','Add clips first.');return
        if not self.loaded:messagebox.showinfo('Select facecam','Load a sample and confirm the crop before converting.');return
        if not messagebox.askyesno('Start batch',f'Convert {len(files)} clips using this same facecam/gameplay layout? Successfully processed originals will be moved into the archive. Only use clips with the same layout.'):return
        p=self.settings();self.busy=True;self.go.configure(state='disabled')
        for b in self.buttons:b.configure(state='disabled')
        self.progress.set(0);threading.Thread(target=self.worker,args=(files,p),daemon=True).start()
    def worker(self,files,p):
        good=bad=0
        for i,s in enumerate(files):
            self.q.put(('status',f'Processing {i+1}/{len(files)}: {s.name}'))
            try:
                final=encode(s,p,self.ffmpeg,self.ffprobe,lambda pct:self.q.put(('progress',(i+pct/100)*100/len(files))))
                try: shutil.move(str(s),str(unique(ARCHIVE,s.name)))
                except Exception as e:
                    # Roll back export if archiving fails, preventing accidental duplicates on retry.
                    final.unlink(missing_ok=True);raise RuntimeError(f'Could not archive original; output rolled back: {e}')
                good+=1;self.q.put(('log',f'OK: {final.name}'))
            except Exception as e:
                bad+=1;self.q.put(('log',f'FAILED: {s.name}: {e}'))
            self.q.put(('progress',(i+1)*100/len(files)))
        self.q.put(('done',(good,bad)))
    def poll(self):
        while True:
            try: key,val=self.q.get_nowait()
            except queue.Empty:break
            if key=='status':self.status.set(val)
            elif key=='progress':self.progress.set(val)
            elif key=='log':self.append(val)
            elif key=='done':
                self.busy=False;self.go.configure(state='normal')
                for b in self.buttons:b.configure(state='normal')
                self.loaded=False;self.source=None;self.photo=None;self.redraw();self.refresh();self.status.set(f'Finished: {val[0]} converted, {val[1]} failed. Failed clips remain in input. Load a new sample for the next batch.')
        self.root.after(100,self.poll)

if __name__=='__main__':
    root=tk.Tk();Studio(root);root.mainloop()
