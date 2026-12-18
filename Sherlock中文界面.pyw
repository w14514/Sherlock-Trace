import os, sys, subprocess, threading, queue, re, webbrowser, tkinter as tk, json, shutil, importlib.metadata
from tkinter import ttk, messagebox
from pathlib import Path
from urllib.parse import urlsplit
from concurrent.futures import ThreadPoolExecutor
import direct_access

BASE = Path(__file__).resolve().parent
q = queue.Queue()
proc = None
updating = False
searching = False
install_pending = None
install_active = False
network_executor = ThreadPoolExecutor(max_workers=6)
search_generation = 0
root = tk.Tk()
root.title('Sherlock 寻迹')
root.geometry('900x600')
root.minsize(650, 400)

LANG = 'zh'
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
    title = '关于 Sherlock 寻迹' if LANG == 'zh' else 'About Sherlock'
    if LANG == 'zh':
        text = f'Sherlock 寻迹\n基于 Sherlock Project 的图形界面\nSherlock {version}\n\nSherlock 项目创建者：Siddharth Dushantha\n开发：Sherlock Project 和开源贡献者\n图形界面：由 Codex 根据用户需求制作\n\n项目地址：https://github.com/sherlock-project/sherlock\n许可证：MIT'
    else:
        text = f'Sherlock {version}\n\nSherlock creator: Siddharth Dushantha\nDeveloped by: Sherlock Project and open-source contributors\nGraphical interface: created by Codex for the user\n\nProject: https://github.com/sherlock-project/sherlock\nLicense: MIT'
    messagebox.showinfo(title, text, parent=root)

frame = ttk.Frame(root, padding=14)
frame.pack(fill='both', expand=True)
ttk.Label(frame, text='Sherlock 寻迹', font=('Microsoft YaHei UI', 18, 'bold')).pack(anchor='w')
ttk.Label(frame, text='多个用户名用空格、逗号或换行分隔。结果为可能的同名账号，请打开网页核实。').pack(anchor='w', pady=(3, 12))
row = ttk.Frame(frame); row.pack(fill='x')
ttk.Label(row, text='用户名').pack(side='left')
entry = tk.Text(row, height=3, wrap='word'); entry.pack(side='left', fill='x', expand=True, padx=8); entry.focus()
site_row = ttk.Frame(frame); site_row.pack(fill='x', pady=(8, 0))
ttk.Label(site_row, text='查询网站').pack(side='left')
with open(BASE / 'sherlock_project' / 'resources' / 'data.json', encoding='utf-8') as data_file:
    data = json.load(data_file)
site_names = sorted((n for n, v in data.items() if isinstance(v, dict) and 'url' in v and 'urlMain' in v), key=str.casefold)
site_choice = ttk.Combobox(site_row, values=['全部网站'] + site_names, width=32)
site_choice.set('全部网站'); site_choice.pack(side='left', padx=8)
ttk.Label(site_row, text='可选择或输入完整网站名称，例如 GitHub').pack(side='left')
update_status = tk.StringVar(value='更新：准备检查')
ttk.Label(frame, textvariable=update_status).pack(anchor='w', pady=(6, 0))
direct_info = tk.StringVar(value='国内直连：等待检测网络')
ttk.Label(frame, textvariable=direct_info).pack(anchor='w')
status = tk.StringVar(value='准备就绪')
ttk.Label(frame, textvariable=status).pack(anchor='w', pady=8)
columns = ('username', 'site', 'url', 'cn_access')
tree = ttk.Treeview(frame, columns=columns, show='headings', selectmode='browse')
tree.heading('username', text='用户名'); tree.column('username', width=140, stretch=False)
tree.heading('site', text='网站'); tree.heading('url', text='账号链接（双击打开）')
tree.column('site', width=180, stretch=False); tree.column('url', width=600)
tree.heading('cn_access', text=('国内直连' if LANG == 'zh' else 'China direct access')); tree.column('cn_access', width=155, stretch=False)
scroll = ttk.Scrollbar(frame, orient='vertical', command=tree.yview); tree.configure(yscrollcommand=scroll.set)
scroll.pack(side='right', fill='y'); tree.pack(fill='both', expand=True)
ttk.Label(frame, text='结果自动保存到 sherlock\\results 文件夹。网络错误或网站限制可能导致漏报。').pack(anchor='w', pady=(8,0))

def run():
    global proc, search_generation, searching
    search_generation += 1
    generation = search_generation
    names = list(dict.fromkeys(filter(None, re.split(r'[\s,，]+', entry.get('1.0', 'end').strip()))))
    if not names or any(not re.fullmatch(r'[\w][\w.-]{0,99}', name, flags=re.UNICODE) for name in names):
        messagebox.showerror('输入无效', '请输入用户名，多个用户名用空格、逗号或换行分隔。用户名可包含文字、数字、下划线、点和连字符。'); return
    selected = site_choice.get().strip()
    if selected and selected != '全部网站':
        selected = next ( (site for site in site_names if site.casefold() == selected.casefold()), None )
        if not selected:
            messagebox.showerror('网站名称无效', '请选择列表中的网站，或输入完整的网站名称。'); return
    else:
        selected = None
    for item in tree.get_children(): tree.delete(item)
    searching = True
    start.config(state='disabled'); stop.config(state='normal'); status.set('正在查询，请稍候……')
    def worker():
        global proc
        try:
            direct_future = network_executor.submit(direct_access.network_status)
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
                if match:
                    direct = direct_future.result()
                    q.put(('direct_network', (generation, direct)))
                    q.put(('result', (generation, current_name, *match.groups(), direct)))
                elif line: q.put(('log', line))
            direct = direct_future.result()
            q.put(('direct_network', (generation, direct)))
            q.put(('done', proc.wait()))
        except Exception as e: q.put(('error', str(e)))
    threading.Thread(target=worker, daemon=True).start()

def cancel():
    if proc and proc.poll() is None: proc.terminate(); status.set('正在停止查询……')

def update():
    global proc, searching, install_pending, install_active
    try:
        while True:
            kind, value = q.get_nowait()
            if kind == 'result':
                generation, username, site, url, direct = value
                if generation != search_generation: continue
                item = tree.insert('', 'end', values=(username, site, url, '检测中' if direct else '无法确定（网络经代理或隧道）'))
                if direct:
                    def test_link(item=item, url=url, generation=generation):
                        q.put(('direct_result', (generation, item, direct_access.check(url))))
                    network_executor.submit(test_link)
                status.set(f'查询中，已发现 {len(tree.get_children())} 个可能的账号')
            elif kind == 'direct_result':
                generation, item, result = value
                if generation == search_generation and tree.exists(item): tree.set(item, 'cn_access', result)
            elif kind == 'direct_network':
                generation, direct = value
                if generation == search_generation:
                    direct_info.set('检测基于当前直连网络，地区未验证；超时和拒绝访问不代表永久无法打开。' if direct else '当前存在代理或隧道路由，无法可靠判断国内直连。')
            elif kind == 'progress': status.set(f'正在查询 {value}，已发现 {len(tree.get_children())} 个可能的账号')
            elif kind == 'done':
                status.set(f'查询结束，发现 {len(tree.get_children())} 个可能的账号' if value == 0 else f'查询已停止或失败（退出码 {value}），已显示部分结果')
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
                    site_choice.config(values=['全部网站'] + site_names)
                except Exception: pass
            elif kind == 'error': searching = False; status.set('启动失败'); start.config(state='normal'); stop.config(state='disabled'); messagebox.showerror('查询出错', value)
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
        messagebox.showinfo('正在更新', '请等待更新检查或安装完成后再关闭窗口。')
        return
    if proc and proc.poll() is None: proc.terminate()
    network_executor.shutdown(wait=False, cancel_futures=True)
    root.destroy()
def check_updates():
    global updating
    if updating:
        return
    updating = True
    package_index = read_settings().get('package_index', '')
    git_source = read_settings().get('git_mirror', '') or 'https://github.com/sherlock-project/sherlock.git'
    update_button.config(state='disabled')
    update_status.set('更新：正在检查选定的源码源……')
    def work():
        env = os.environ.copy()
        env['GIT_TERMINAL_PROMPT'] = '0'
        env['PYTHONIOENCODING'] = 'utf-8'
        def command(args, timeout=120):
            result = subprocess.run(args, cwd=BASE, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace', timeout=timeout, creationflags=subprocess.CREATE_NO_WINDOW)
            if result.returncode:
                raise RuntimeError(result.stdout.strip()[-600:] or f'退出码 {result.returncode}')
            return result.stdout.strip()
        try:
            git = shutil.which('git')
            uv = shutil.which('uv')
            if not git or not uv: raise RuntimeError('找不到 Git 或 uv，无法自动更新。')
            if command([git, 'remote', 'get-url', 'origin']) != 'https://github.com/sherlock-project/sherlock.git':
                raise RuntimeError('仓库地址与官方地址不符，已停止更新。')
            if command([git, 'status', '--porcelain', '--untracked-files=no']):
                raise RuntimeError('Sherlock 源码存在本地修改，已停止更新以保护这些修改。')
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
                q.put(('update_status', '更新：发现新提交，正在安装……'))
                command([git, 'merge', '--ff-only', latest])
            # Keep dependency installation in sync with the checked-out source.
            q.put(('update_status', '更新：正在检查安装和依赖……'))
            install_args = [uv, 'pip', 'install', '--python', sys.executable]
            if package_index: install_args.extend(['--index-url', package_index])
            command(install_args + [str(BASE)], timeout=300)
            command([sys.executable, '-X', 'utf8', '-m', 'sherlock_project', '--help'], timeout=30)
            q.put(('update_done', '更新：已安装最新版本 ' + latest[:8] if current != latest else '更新：已是最新版本 ' + latest[:8]))
        except Exception as error:
            q.put(('update_done', '更新失败：' + str(error)))
    threading.Thread(target=work, daemon=True).start()

start = ttk.Button(row, text='开始查询', command=run); start.pack(side='left')
stop = ttk.Button(row, text='停止', command=cancel, state='disabled'); stop.pack(side='left', padx=(8,0))
update_button = ttk.Button(site_row, text='检查更新', command=check_updates); update_button.pack(side='right')
tree.bind('<Double-1>', open_link)
root.protocol('WM_DELETE_WINDOW', close)
root.after(100, update)
if auto_update_var.get(): root.after(250, check_updates)
root.mainloop()


