import json
import subprocess
from urllib.parse import urlsplit
import requests

# A normal physical default route is required. Do not bypass VPN or proxy controls.
def network_status():
    script = r"""
$ErrorActionPreference='Stop'
$r=Get-NetRoute -AddressFamily IPv4 -DestinationPrefix '0.0.0.0/0' | Sort-Object @{Expression={ $_.RouteMetric + (Get-NetIPInterface -InterfaceIndex $_.InterfaceIndex -AddressFamily IPv4).InterfaceMetric }} | Select-Object -First 1
if (!$r) { throw 'no default route' }
$a=Get-NetAdapter -InterfaceIndex $r.InterfaceIndex
$p=Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Internet Settings'
@{physical=[bool]$a.HardwareInterface; proxy=[bool]$p.ProxyEnable; pac=[bool]$p.AutoConfigURL; interface=$a.Name} | ConvertTo-Json -Compress
"""
    try:
        p=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',script],capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=12,creationflags=subprocess.CREATE_NO_WINDOW)
        if p.returncode: return False
        state=json.loads(p.stdout)
        return state.get('physical') is True and not state.get('proxy') and not state.get('pac')
    except Exception:
        return False

def check(url):
    try:
        parsed=urlsplit(url)
        if parsed.scheme not in ('http','https') or not parsed.hostname or parsed.username or parsed.password:
            return '无法检测（链接无效）'
        with requests.Session() as session:
            session.trust_env=False
            response=session.get(url, timeout=(5,8), allow_redirects=True, stream=True, headers={'User-Agent':'Mozilla/5.0'})
            code=response.status_code
            response.close()
        if 200 <= code < 400: return f'可连接（HTTP {code}）'
        if code in (401,403,429): return f'受限（HTTP {code}）'
        return f'网站返回 HTTP {code}'
    except requests.exceptions.Timeout:
        return '无法确定（超时）'
    except requests.exceptions.RequestException:
        return '无法确定（连接失败）'

