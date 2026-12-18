import os, sys, subprocess, threading, queue, re, webbrowser, tkinter as tk, json, shutil, importlib.metadata
from tkinter import ttk, messagebox
from pathlib import Path
from urllib.parse import urlsplit

BASE = Path(__file__).resolve().parent
q = queue.Queue()
proc = None
updating = False
searching = False
install_pending = None
install_active = False
root = tk.Tk()
root.title('Sherlock Trace')
root.geometry('900x600')
root.minsize(650, 400)

LANG = 'en'
CONFIG = BASE / 'sherlock_gui_settings.json'
menu = tk.Menu(root)
settings_menu = tk.Menu(menu, tearoff=False)
menu.add_cascade(label=('设置' if LANG == 'zh' else 'Settings'), menu=settings_menu)
settings_menu.add_command(label=('语言 / Language' if LANG == 'zh' else 'Language / 语言'), command=lambda: language_dialog())
settings_menu.add_command(label=('自定义 Python 软件包源' if LANG == 'zh' else 'Custom Python package index'), command=lambda: source_dialog())
settings_menu.add_command(label=('源码更新源' if LANG == 'zh' else 'Source update repository'), command=lambda: git_source_dialog())
menu.add_command(label=('关于' if LANG == 'zh' else 'About'), command=lambda: about_dialog())
root.config(menu=menu)

def read_settings():
    try:
        value = json.loads(CONFIG.read_text(encoding='utf-8'))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}

def set_auto_updates():
    try:
        settings = read_settings()
        settings['auto_update'] = bool(auto_update_var.get())
        CONFIG.write_text(json.dumps(settings, ensure_ascii=False, indent=2), encoding='utf-8')
    except OSError as error:
        auto_update_var.set(not auto_update_var.get())
        messagebox.showerror('Sherlock', str(error), parent=root)

auto_update_var = tk.BooleanVar(value=read_settings().get('auto_update', True))
settings_menu.add_checkbutton(label=('启动时自动检查并安装更新' if LANG == 'zh' else 'Automatically check and install updates at startup'), variable=auto_update_var, command=set_auto_updates)

def git_source_dialog():
    dialog = tk.Toplevel(root)
    dialog.title('源码更新源' if LANG == 'zh' else 'Source update repository')
    dialog.transient(root)
    ttk.Label(dialog, text=('输入 HTTPS Git 镜像地址，留空使用官方 GitHub。' if LANG == 'zh' else 'Enter an HTTPS Git mirror URL; leave blank for official GitHub.'), padding=12).pack(anchor='w')
    source = ttk.Entry(dialog, width=72); source.pack(fill='x', padx=12)
    source.insert(0, read_settings().get('git_mirror', ''))
    ttk.Label(dialog, text=('第三方镜像可能滞后或被修改，更新会运行其代码，请只使用可信源。' if LANG == 'zh' else 'Third-party mirrors may be stale or modified. Updating runs their code; use a trusted source.'), padding=12, wraplength=480).pack(anchor='w')
    def save():
        url = source.get().strip()
        try:
            parsed = urlsplit(url)
            if url and (parsed.scheme.lower() != 'https' or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment or any(c.isspace() for c in url)):
                raise ValueError('请输入不含账号、密码和参数的 HTTPS 地址。' if LANG == 'zh' else 'Enter an HTTPS URL without credentials, query parameters or fragments.')
            settings = read_settings(); settings['git_mirror'] = url
            CONFIG.write_text(json.dumps(settings, ensure_ascii=False, indent=2), encoding='utf-8')
        except (OSError, ValueError) as error:
            messagebox.showerror('Sherlock', str(error), parent=dialog); return
        dialog.destroy()
    ttk.Button(dialog, text=('填入 GitHub 加速地址（第三方）' if LANG == 'zh' else 'Fill GitHub accelerator (third-party)'), command=lambda: (source.delete(0, 'end'), source.insert(0, 'https://gh-proxy.com/https://github.com/sherlock-project/sherlock.git'))).pack(anchor='w', padx=12, pady=(0, 8))
    buttons = ttk.Frame(dialog); buttons.pack(fill='x', padx=12, pady=(0,12))
    ttk.Button(buttons, text=('恢复官方源' if LANG == 'zh' else 'Use official source'), command=lambda: (source.delete(0, 'end'), save())).pack(side='left')
    ttk.Button(buttons, text=('保存' if LANG == 'zh' else 'Save'), command=save).pack(side='right')

def source_dialog():
    dialog = tk.Toplevel(root)
    dialog.title('自定义软件包源' if LANG == 'zh' else 'Custom package index')
    dialog.transient(root)
    ttk.Label(dialog, text=('Python 依赖下载源（HTTPS）。留空使用默认源。' if LANG == 'zh' else 'Python dependency index (HTTPS). Leave blank for the default.'), padding=12).pack(anchor='w')
    source = ttk.Entry(dialog, width=65)
    source.pack(fill='x', padx=12)
    source.insert(0, read_settings().get('package_index', ''))
    ttk.Label(dialog, text=('示例：https://pypi.tuna.tsinghua.edu.cn/simple' if LANG == 'zh' else 'Example: https://pypi.tuna.tsinghua.edu.cn/simple'), padding=12).pack(anchor='w')
    def save():
        url = source.get().strip()
        parsed = urlsplit(url)
        if url and (parsed.scheme.lower() != 'https' or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment or any(c.isspace() for c in url)):
            messagebox.showerror('Sherlock', '请输入不含账号、密码及参数的 HTTPS 地址。' if LANG == 'zh' else 'Enter an HTTPS URL without credentials, query parameters or fragment.', parent=dialog)
            return
        try:
            settings = read_settings()
            settings['package_index'] = url
            CONFIG.write_text(json.dumps(settings, ensure_ascii=False, indent=2), encoding='utf-8')
        except OSError as error:
            messagebox.showerror('Sherlock', str(error), parent=dialog)
            return
        dialog.destroy()
    buttons = ttk.Frame(dialog); buttons.pack(fill='x', padx=12, pady=(0,12))
    ttk.Button(buttons, text=('恢复默认' if LANG == 'zh' else 'Use default'), command=lambda: (source.delete(0, 'end'), save())).pack(side='left')
    ttk.Button(buttons, text=('保存' if LANG == 'zh' else 'Save'), command=save).pack(side='right')

def language_dialog():
    dialog = tk.Toplevel(root)
    dialog.title('语言 / Language')
    dialog.transient(root)
    ttk.Label(dialog, text='选择语言 / Select language', padding=12).pack()
    def apply_language(language):
        if language == LANG:
            dialog.destroy()
            return
        if updating or (proc and proc.poll() is None):
            messagebox.showinfo('Sherlock', '请等查询或更新结束后再切换语言。' if LANG == 'zh' else 'Wait for the search or update to finish before switching languages.', parent=dialog)
            return
        try:
            settings = read_settings()
            settings['language'] = language
            CONFIG.write_text(json.dumps(settings, ensure_ascii=False, indent=2), encoding='utf-8')
            subprocess.Popen([sys.executable, str(BASE / 'Sherlock Launcher.pyw')], cwd=BASE, creationflags=subprocess.CREATE_NO_WINDOW)
        except Exception as error:
            messagebox.showerror('Sherlock', str(error), parent=dialog)
            return
        root.destroy()
    ttk.Button(dialog, text='中文', command=lambda: apply_language('zh')).pack(fill='x', padx=12, pady=4)
    ttk.Button(dialog, text='English', command=lambda: apply_language('en')).pack(fill='x', padx=12, pady=(4,12))

def about_dialog():
    try:
        version = importlib.metadata.version('sherlock-project')
    except importlib.metadata.PackageNotFoundError:
        version = 'unknown'
    title = '关于 Sherlock' if LANG == 'zh' else 'About Sherlock Trace'
    if LANG == 'zh':
        text = f'Sherlock {version}\n\nSherlock 项目创建者：Siddharth Dushantha\n开发：Sherlock Project 和开源贡献者\n图形界面：由 Codex 根据用户需求制作\n\n项目地址：https://github.com/sherlock-project/sherlock\n许可证：MIT'
    else:
        text = f'Sherlock Trace\nGraphical interface based on Sherlock Project\nSherlock {version}\n\nSherlock creator: Siddharth Dushantha\nDeveloped by: Sherlock Project and open-source contributors\nGraphical interface: created by Codex for the user\n\nProject: https://github.com/sherlock-project/sherlock\nLicense: MIT'
    messagebox.showinfo(title, text, parent=root)

frame = ttk.Frame(root, padding=14)
frame.pack(fill='both', expand=True)
ttk.Label(frame, text='Sherlock Trace', font=('Microsoft YaHei UI', 18, 'bold')).pack(anchor='w')
ttk.Label(frame, text='Separate usernames with spaces, commas or new lines. Verify matches on the website.').pack(anchor='w', pady=(3, 12))
row = ttk.Frame(frame); row.pack(fill='x')
ttk.Label(row, text='Username').pack(side='left')
entry = tk.Text(row, height=3, wrap='word'); entry.pack(side='left', fill='x', expand=True, padx=8); entry.focus()
site_row = ttk.Frame(frame); site_row.pack(fill='x', pady=(8, 0))
ttk.Label(site_row, text='Website').pack(side='left')
with open(BASE / 'sherlock_project' / 'resources' / 'data.json', encoding='utf-8') as data_file:
    data = json.load(data_file)
site_names = sorted((n for n, v in data.items() if isinstance(v, dict) and 'url' in v and 'urlMain' in v), key=str.casefold)
site_choice = ttk.Combobox(site_row, values=['All websites'] + site_names, width=32)
site_choice.set('All websites'); site_choice.pack(side='left', padx=8)
ttk.Label(site_row, text='Select or enter a full website name, e.g. GitHub').pack(side='left')
update_status = tk.StringVar(value='Update: ready to check')
ttk.Label(frame, textvariable=update_status).pack(anchor='w', pady=(6, 0))
status = tk.StringVar(value='Ready')
ttk.Label(frame, textvariable=status).pack(anchor='w', pady=8)
columns = ('username', 'site', 'url', 'cn_access')
tree = ttk.Treeview(frame, columns=columns, show='headings', selectmode='browse')
tree.heading('username', text='Username'); tree.column('username', width=140, stretch=False)
tree.heading('site', text='Website'); tree.heading('url', text='Profile link (double-click to open)')
tree.column('site', width=180, stretch=False); tree.column('url', width=600)
tree.heading('cn_access', text=('国内直连' if LANG == 'zh' else 'China direct access')); tree.column('cn_access', width=155, stretch=False)
scroll = ttk.Scrollbar(frame, orient='vertical', command=tree.yview); tree.configure(yscrollcommand=scroll.set)
scroll.pack(side='right', fill='y'); tree.pack(fill='both', expand=True)
ttk.Label(frame, text='Results are saved in sherlock\\results. Network or site restrictions can affect results.').pack(anchor='w', pady=(8,0))

def run():
    global proc, searching
    names = list(dict.fromkeys(filter(None, re.split(r'[\s,，]+', entry.get('1.0', 'end').strip()))))
    if not names or any(not re.fullmatch(r'[\w][\w.-]{0,99}', name, flags=re.UNICODE) for name in names):
        messagebox.showerror('Invalid input', 'Enter usernames separated by spaces, commas or new lines. Use letters, numbers, underscores, dots or hyphens.'); return
    selected = site_choice.get().strip()
    if selected and selected != 'All websites':
        selected = next ( (site for site in site_names if site.casefold() == selected.casefold()), None )
        if not selected:
            messagebox.showerror('Invalid website', 'Choose a website from the list or enter its full name.'); return
    else:
        selected = None
    for item in tree.get_children(): tree.delete(item)
    searching = True
    start.config(state='disabled'); stop.config(state='normal'); status.set('Searching, please wait…')
    def worker():
        global proc
        try:
            (BASE / 'results').mkdir(exist_ok=True)
            args = [sys.executable, '-X', 'utf8', '-u', str(BASE / 'sherlock_gui_runner.py'), *names, '--no-color', '--local', '--timeout', '8', '--txt', '--folderoutput', str(BASE / 'results')]
            if selected: args.extend(['--site', selected])
            child_env = os.environ.copy()
            child_env['PYTHONIOENCODING'] = 'utf-8'
            proc = subprocess.Popen(args, env=child_env, cwd=str(BASE), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace', creationflags=subprocess.CREATE_NO_WINDOW)
            current_name = ''
            for line in proc.stdout:
                line = re.sub(r'\x1b\[[0-9;]*m', '', line).strip()
                heading = re.search(r'Checking username\s+(.+?)\s+on:', line)
                if heading:
                    current_name = heading.group(1)
                    q.put(('progress', current_name))
                match = re.search(r'\[\+\]\s*(.+?):\s*(https?://\S+)', line)
                if match: q.put(('result', (current_name, *match.groups())))
                elif line: q.put(('log', line))
            q.put(('done', proc.wait()))
        except Exception as e: q.put(('error', str(e)))
    threading.Thread(target=worker, daemon=True).start()

def cancel():
    if proc and proc.poll() is None: proc.terminate(); status.set('Stopping search…')

def update():
    global proc, searching, install_pending, install_active
    try:
        while True:
            kind, value = q.get_nowait()
            if kind == 'result': tree.insert('', 'end', values=(*value, '未检测' if LANG == 'zh' else 'Not tested')); status.set(f'Searching. Possible accounts found: {len(tree.get_children())}')
            elif kind == 'progress': status.set(f'Searching {value}; possible accounts found: {len(tree.get_children())}')
            elif kind == 'done':
                status.set(f'Search complete. Possible accounts found: {len(tree.get_children())}' if value == 0 else f'Search stopped or failed (exit code {value}); partial results are shown')
                searching = False
                if not install_active: start.config(state='normal')
                stop.config(state='disabled'); proc = None
            elif kind == 'install_ready': install_pending = value
            elif kind == 'update_status': update_status.set(value)
            elif kind == 'update_done':
                global updating, site_names
                updating = False
                install_active = False
                if not searching: start.config(state='normal')
                update_button.config(state='normal')
                update_status.set(value)
                try:
                    with open(BASE / 'sherlock_project' / 'resources' / 'data.json', encoding='utf-8') as f: data = json.load(f)
                    site_names = sorted((n for n, v in data.items() if isinstance(v, dict) and 'url' in v and 'urlMain' in v), key=str.casefold)
                    site_choice.config(values=['All websites'] + site_names)
                except Exception: pass
            elif kind == 'error': searching = False; status.set('Could not start'); start.config(state='normal'); stop.config(state='disabled'); messagebox.showerror('Search error', value)
    except queue.Empty: pass
    if install_pending is not None and not searching:
        install_active = True
        start.config(state='disabled')
        install_pending.set()
        install_pending = None
    root.after(100, update)

def open_link(event=None):
    selected = tree.selection()
    if selected: webbrowser.open(tree.item(selected[0], 'values')[2])

def close():
    if updating:
        messagebox.showinfo('Update in progress', 'Please wait for the update check or installation to finish before closing.')
        return
    if proc and proc.poll() is None: proc.terminate()
    root.destroy()
def check_updates():
    global updating
    if updating:
        return
    updating = True
    package_index = read_settings().get('package_index', '')
    git_source = read_settings().get('git_mirror', '') or 'https://github.com/sherlock-project/sherlock.git'
    update_button.config(state='disabled')
    update_status.set('Update: checking the selected source repository…')
    def work():
        env = os.environ.copy()
        env['GIT_TERMINAL_PROMPT'] = '0'
        env['PYTHONIOENCODING'] = 'utf-8'
        def command(args, timeout=120):
            result = subprocess.run(args, cwd=BASE, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace', timeout=timeout, creationflags=subprocess.CREATE_NO_WINDOW)
            if result.returncode:
                raise RuntimeError(result.stdout.strip()[-600:] or f'Exit code {result.returncode}')
            return result.stdout.strip()
        try:
            git = shutil.which('git')
            uv = shutil.which('uv')
            if not git or not uv: raise RuntimeError('Git or uv was not found. Automatic update is unavailable.')
            if command([git, 'remote', 'get-url', 'origin']) != 'https://github.com/sherlock-project/sherlock.git':
                raise RuntimeError('Repository origin does not match the official address. Update stopped.')
            if command([git, 'status', '--porcelain', '--untracked-files=no']):
                raise RuntimeError('Local source changes detected. Update stopped to protect them.')
            command([git, 'fetch', '--no-tags', git_source, 'master'])
            current = command([git, 'rev-parse', 'HEAD'])
            latest = command([git, 'rev-parse', 'FETCH_HEAD'])
            permit_install = threading.Event()
            q.put(('install_ready', permit_install))
            permit_install.wait()
            if current != latest:
                ancestor = subprocess.run([git, 'merge-base', '--is-ancestor', latest, current], cwd=BASE, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
                if ancestor.returncode == 0:
                    raise RuntimeError('镜像版本落后于当前版本，请更换更新源或使用官方源。' if LANG == 'zh' else 'The mirror is behind your installed version. Choose another source or use the official repository.')
                command([git, 'merge-base', '--is-ancestor', current, latest])
                q.put(('update_status', 'Update: new revision found, installing…'))
                command([git, 'merge', '--ff-only', latest])
            # Keep dependency installation in sync with the checked-out source.
            q.put(('update_status', 'Update: checking installation and dependencies…'))
            install_args = [uv, 'pip', 'install', '--python', sys.executable]
            if package_index: install_args.extend(['--index-url', package_index])
            command(install_args + [str(BASE)], timeout=300)
            command([sys.executable, '-X', 'utf8', '-m', 'sherlock_project', '--help'], timeout=30)
            q.put(('update_done', 'Update: installed latest revision ' + latest[:8] if current != latest else 'Update: already up to date ' + latest[:8]))
        except Exception as error:
            q.put(('update_done', 'Update failed: ' + str(error)))
    threading.Thread(target=work, daemon=True).start()

start = ttk.Button(row, text='Search', command=run); start.pack(side='left')
stop = ttk.Button(row, text='Stop', command=cancel, state='disabled'); stop.pack(side='left', padx=(8,0))
update_button = ttk.Button(site_row, text='Check for updates', command=check_updates); update_button.pack(side='right')
tree.bind('<Double-1>', open_link)
root.protocol('WM_DELETE_WINDOW', close)
root.after(100, update)
if auto_update_var.get(): root.after(250, check_updates)
root.mainloop()


