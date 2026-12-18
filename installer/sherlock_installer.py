import json, os, sys, shutil, subprocess, tempfile, threading, urllib.request, zipfile, hashlib
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox

BASE = Path(getattr(sys, '_MEIPASS', Path(__file__).parent))
TARGET = Path(os.environ['LOCALAPPDATA']) / 'SherlockTrace'
PYTHON_URL = 'https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe'
GIT_URL = 'https://github.com/git-for-windows/git/releases/download/v2.56.1.windows.2/MinGit-2.56.1.2-64-bit.zip'
GIT_SHA = 'e9a9cad9be796c049d2bf709aadb728d85615011675b8e0c67548bda66f30d28'
ROOT = tk.Tk(); ROOT.title('Sherlock 寻迹安装程序 / Sherlock Trace Setup'); ROOT.geometry('620x310')
status=tk.StringVar(value='将联网安装 Sherlock 和中英文界面。 / Installs Sherlock and its bilingual interface online.')
ttk.Label(ROOT,text='Sherlock 寻迹 / Sherlock Trace',font=('Microsoft YaHei UI',17,'bold')).pack(pady=14)
ttk.Label(ROOT,textvariable=status,wraplength=570).pack(pady=10)
bar=ttk.Progressbar(ROOT,mode='indeterminate'); bar.pack(fill='x',padx=28,pady=10)
log=tk.Text(ROOT,height=6); log.pack(fill='both',expand=True,padx=25,pady=8)

def update(msg):
    ROOT.after(0,lambda: (status.set(msg),log.insert('end',msg+'\n'),log.see('end')))
def download(url, dest):
    req=urllib.request.Request(url, headers={'User-Agent':'SherlockTrace-Installer'})
    with urllib.request.urlopen(req, timeout=90) as src, dest.open('wb') as dst: shutil.copyfileobj(src,dst)
def execute(args, env=None):
    res=subprocess.run([str(a) for a in args],env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',creationflags=subprocess.CREATE_NO_WINDOW)
    if res.returncode: raise RuntimeError(res.stdout[-1800:] or f'Exit code {res.returncode}')
    return res.stdout

def install():
 try:
    if TARGET.exists(): raise RuntimeError('安装目录已存在，未覆盖：'+str(TARGET))
    TARGET.mkdir(parents=True)
    env=os.environ.copy(); env['GIT_TERMINAL_PROMPT']='0'; env['PSModulePath']=str(Path(os.environ['WINDIR']) / 'System32' / 'WindowsPowerShell' / 'v1.0' / 'Modules')
    with tempfile.TemporaryDirectory(prefix='sherlock-trace-') as t:
        temp=Path(t)
        update('正在部署内置 Python / Installing bundled Python…')
        python_dir=TARGET/'python'; python_dir.mkdir()
        with zipfile.ZipFile(BASE/'runtime.zip') as z:
            z.extractall(python_dir)
        shutil.copy2(BASE/'uv.exe', TARGET/'uv.exe')
        python=python_dir/'python.exe'
        if not python.exists(): raise RuntimeError('Python installation did not create python.exe')
        update('正在下载并验证 Git / Downloading and verifying Git…')
        git_zip=temp/'git.zip'; download(GIT_URL,git_zip)
        if hashlib.sha256(git_zip.read_bytes()).hexdigest()!=GIT_SHA: raise RuntimeError('Git SHA-256 verification failed')
        with zipfile.ZipFile(git_zip) as z:
            for entry in z.infolist():
                if not (TARGET/'git'/entry.filename).resolve().is_relative_to((TARGET/'git').resolve()): raise RuntimeError('Invalid Git archive path')
            z.extractall(TARGET/'git')
        git=TARGET/'git'/'cmd'/'git.exe'
        update('正在下载 Sherlock 官方源码 / Downloading Sherlock source…')
        repo=TARGET/'sherlock'; execute([git,'clone','--depth','1','https://github.com/sherlock-project/sherlock.git',repo],env)
        update('正在安装依赖 / Installing dependencies…')
        index='https://pypi.tuna.tsinghua.edu.cn/simple'
        uv=TARGET/'uv.exe'
        execute([uv,'venv','--python',python,repo/'.venv'],env)
        python=repo/'.venv'/'Scripts'/'python.exe'
        execute([uv,'pip','install','--python',python,'--index-url',index,repo],env)
        for name in ('Sherlock中文界面.pyw','Sherlock English.pyw','Sherlock Launcher.pyw','sherlock_gui_runner.py','direct_access.py'):
            shutil.copy2(BASE/name,repo/name)
        for name in ('Sherlock中文界面.pyw','Sherlock English.pyw'):
            path=repo/name; text=path.read_text(encoding='utf-8-sig')
            text=text.replace("git = shutil.which('git')", "git = str(BASE.parent / 'git' / 'cmd' / 'git.exe')")
            text=text.replace("uv = shutil.which('uv')", "uv = str(BASE.parent / 'uv.exe')")
            path.write_text(text,encoding='utf-8-sig')
        (repo/'sherlock_gui_settings.json').write_text(json.dumps({'language':'zh','package_index':index,'auto_update':True}),encoding='utf-8')
        update('正在验证安装 / Verifying installation…')
        execute([python,'-m','sherlock_project','--help'],env)
        execute([python,'-c','import tkinter,requests,pandas,openpyxl; print("ok")'],env)
        desktop=Path(os.environ['USERPROFILE'])/'Desktop'
        link=desktop/'Sherlock 寻迹.lnk'
        if link.exists(): link=desktop/'Sherlock 寻迹 (新安装).lnk'
        def vb(value): return '"'+str(value).replace('"','""')+'"'
        script=temp/'shortcut.vbs'
        script.write_text('Set w = CreateObject("WScript.Shell")\nSet s = w.CreateShortcut('+vb(link)+')\ns.TargetPath = '+vb(repo/'.venv'/'Scripts'/'pythonw.exe')+'\ns.Arguments = '+vb('"'+str(repo/'Sherlock Launcher.pyw')+'"')+'\ns.WorkingDirectory = '+vb(repo)+'\ns.Save\n', encoding='utf-16')
        execute(['cscript.exe','//nologo',script],env)
    update('安装完成，桌面已创建快捷方式。 / Installation complete.')
    ROOT.after(0,lambda: (bar.stop(), button.config(text='关闭 / Close', command=ROOT.destroy, state='normal')))
 except Exception as exc:
    update('安装失败 / Installation failed: '+str(exc)); ROOT.after(0,lambda: (bar.stop(), button.config(text='关闭 / Close', command=ROOT.destroy, state='normal')))

def start():
    button.config(state='disabled'); bar.start(); threading.Thread(target=install,daemon=True).start()
button=ttk.Button(ROOT,text='一键安装 / Install',command=start); button.pack(pady=(0,12))
ROOT.mainloop()

