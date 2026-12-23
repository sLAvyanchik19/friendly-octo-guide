# -*- coding: utf-8 -*-
import ctypes
from ctypes import wintypes
import hashlib, os, shutil, subprocess, sys, threading, time, winreg
import tkinter as tk
from tkinter import messagebox, ttk

def ensure_admin_and_debug():
    try:
        ver = sys.getwindowsversion()
        if ver.major >= 6 and not ctypes.windll.shell32.IsUserAnAdmin():
            params = " ".join(['"{0}"'.format(a) for a in sys.argv[1:]])
            res = ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, params, None, 1)
            if res > 32:
                os._exit(0)
    except Exception:
        pass
    try:
        hToken = ctypes.c_void_p()
        if ctypes.windll.advapi32.OpenProcessToken(ctypes.windll.kernel32.GetCurrentProcess(), 0x0020 | 0x0008, ctypes.byref(hToken)):
            luid = ctypes.c_int64()
            if ctypes.windll.advapi32.LookupPrivilegeValueW(None, "SeDebugPrivilege", ctypes.byref(luid)):
                class LUID_AND_ATTRIBUTES(ctypes.Structure):
                    _fields_ = [("Luid", ctypes.c_int64), ("Attributes", ctypes.c_uint32)]
                class TOKEN_PRIVILEGES(ctypes.Structure):
                    _fields_ = [("PrivilegeCount", ctypes.c_uint32), ("Privileges", LUID_AND_ATTRIBUTES * 1)]
                tp = TOKEN_PRIVILEGES(1, (LUID_AND_ATTRIBUTES(luid.value, 0x00000002),))
                ctypes.windll.advapi32.AdjustTokenPrivileges(hToken, False, ctypes.byref(tp), 0, None, None)
            ctypes.windll.kernel32.CloseHandle(hToken)
    except Exception:
        pass

ensure_admin_and_debug()

class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD), ("th32DefaultHeapID", ctypes.POINTER(ctypes.c_ulong)),
        ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
        ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", ctypes.c_long),
        ("dwFlags", wintypes.DWORD), ("szExeFile", ctypes.c_wchar * 260)
    ]

class MODULEENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD), ("th32ModuleID", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD), ("GlblcntUsage", wintypes.DWORD),
        ("ProccntUsage", wintypes.DWORD), ("modBaseAddr", ctypes.POINTER(wintypes.BYTE)),
        ("modBaseSize", wintypes.DWORD), ("hModule", wintypes.HMODULE),
        ("szModule", ctypes.c_wchar * 256), ("szExePath", ctypes.c_wchar * 260)
    ]

def tcl_safe(text):
    s = str(text).replace('"', "'").replace("{", "(").replace("}", ")")
    while s.endswith("\\"):
        s = s[:-1]
    return s

class SystemUnlockerApp:
    def __init__(self, root):
        self.root = root
        self.os_name = self.detect_windows_version()
        self.pc_name = os.environ.get("COMPUTERNAME", "PC-XP")
        self.root.title("SysHelper Ultimate v4.0 — Pro Security Edition ({0})".format(self.os_name))
        self.root.geometry("820x610")
        self.root.resizable(False, False)

        if getattr(sys, "frozen", False):
            self.self_launch_cmd = '"{0}"'.format(os.path.abspath(sys.executable))
        else:
            self.self_launch_cmd = '"{0}" "{1}"'.format(os.path.abspath(sys.executable), os.path.abspath(__file__))

        self.my_pid = str(os.getpid())
        self.audit_events = []
        self.record_event("INFO", "Запуск SysHelper Ultimate v4.0 в среде {0} (ПК: {1})".format(self.os_name, self.pc_name))

        self.shield_active = False
        self.known_pids = set()
        self.honeypot_dir = r"C:\!000_AntiCrypt_Trap"
        self.quarantine_dir = r"C:\SysHelper_Quarantine"
        self.honeypot_hashes = {}

        style = ttk.Style()
        style.map("Treeview", background=[("selected", "#316AC5")], foreground=[("selected", "white")])

        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill="both", expand=True, padx=10, pady=(10, 5))

        self.tab_restrictions = ttk.Frame(self.notebook)
        self.tab_tools = ttk.Frame(self.notebook)
        self.tab_boot = ttk.Frame(self.notebook)
        self.tab_ransom = ttk.Frame(self.notebook)
        self.tab_startup = ttk.Frame(self.notebook)
        self.tab_tasks = ttk.Frame(self.notebook)
        self.tab_net = ttk.Frame(self.notebook)

        self.notebook.add(self.tab_restrictions, text=" Разблокировка ")
        self.notebook.add(self.tab_tools, text=" Восстановление ")
        self.notebook.add(self.tab_boot, text=" Userinit / Utilman ")
        self.notebook.add(self.tab_ransom, text=" Анти-Шифратор ")
        self.notebook.add(self.tab_startup, text=" Автозагрузка+ ")
        self.notebook.add(self.tab_tasks, text=" Процессы и DLL ")
        self.notebook.add(self.tab_net, text=" Сеть (Netstat) ")

        bottom_panel = tk.Frame(root, bd=1, relief=tk.SUNKEN)
        bottom_panel.pack(side=tk.BOTTOM, fill=tk.X)

        self.status_var = tk.StringVar()
        self.status_var.set(" Готов к работе | {0} | SeDebugPrivilege: АКТИВЕН".format(self.os_name))
        tk.Label(bottom_panel, textvariable=self.status_var, anchor=tk.W, font=("Tahoma", 8)).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=4)
        tk.Button(bottom_panel, text="Карантин", bg="#455A64", fg="white", font=("Tahoma", 8), padx=8, command=self.open_quarantine_folder).pack(side=tk.RIGHT, padx=2, pady=2)
        tk.Button(bottom_panel, text="Сохранить отчёт (HTML + TXT)", bg="#1565C0", fg="white", font=("Tahoma", 8, "bold"), padx=10, command=self.generate_reports).pack(side=tk.RIGHT, padx=4, pady=2)

        self.setup_restrictions_tab()
        self.setup_tools_tab()
        self.setup_boot_tab()
        self.setup_ransom_tab()
        self.setup_startup_tab()
        self.setup_tasks_tab()
        self.setup_net_tab()

        self.show_nonblocking_splash()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def show_nonblocking_splash(self):
        try:
            sp = tk.Toplevel(self.root)
            sp.overrideredirect(True)
            sp.attributes("-topmost", True)
            w, h = 360, 115
            sw, sh = sp.winfo_screenwidth(), sp.winfo_screenheight()
            sp.geometry('%dx%d+%d+%d' % (w, h, (sw - w)//2, (sh - h)//2))
            sp.configure(bg='#ECE9D8', highlightbackground='#0054E3', highlightthickness=2)
            tk.Label(sp, text='SysHelper Ultimate v4.0 — Pro Edition', font=('Tahoma', 10, 'bold'), bg='#0054E3', fg='white', pady=6).pack(fill='x')
            tk.Label(sp, text='Модули WinAPI, Карантин и Сетевой монитор готовы', font=('Tahoma', 9), bg='#ECE9D8', fg='#222222').pack(pady=20)
            self.root.after(750, sp.destroy)
        except Exception:
            pass

    def create_scrollable_area(self, parent):
        container = tk.Frame(parent)
        container.pack(fill="both", expand=True, padx=8, pady=5)
        canvas = tk.Canvas(container, highlightthickness=0)
        scrollbar = tk.Scrollbar(container, orient="vertical", command=canvas.yview, width=22)
        scroll_frame = tk.Frame(canvas)
        scroll_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=scroll_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        def _on_mousewheel(event):
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        canvas.bind("<Enter>", lambda e: canvas.bind_all("<MouseWheel>", _on_mousewheel))
        canvas.bind("<Leave>", lambda e: canvas.unbind_all("<MouseWheel>"))
        return scroll_frame, canvas

    def record_event(self, level, message):
        self.audit_events.append((time.strftime("%Y-%m-%d %H:%M:%S"), level, message))

    def detect_windows_version(self):
        try:
            v = sys.getwindowsversion()
            if v.major == 5: return "Windows XP"
            elif v.major == 6 and v.minor == 0: return "Windows Vista"
            elif v.major == 6 and v.minor == 1: return "Windows 7"
            elif v.major == 6 and v.minor in (2, 3): return "Windows 8 / 8.1"
            elif v.major >= 10: return "Windows 11" if v.build >= 22000 else "Windows 10"
        except Exception:
            pass
        return "Windows"

    def set_status(self, msg):
        self.status_var.set(" " + msg)

    def on_close(self):
        self.shield_active = False
        self.root.destroy()

    def quarantine_file(self, filepath):
        if not filepath or not os.path.isfile(filepath):
            return False
        try:
            if not os.path.exists(self.quarantine_dir):
                os.makedirs(self.quarantine_dir)
                subprocess.call('attrib +h "{0}"'.format(self.quarantine_dir), shell=True)
            base_name = os.path.basename(filepath)
            dest = os.path.join(self.quarantine_dir, "{0}_{1}.vir".format(int(time.time()), base_name))
            shutil.move(filepath, dest)
            with open(os.path.join(self.quarantine_dir, "quarantine_log.txt"), "a", encoding="utf-8") as lf:
                lf.write("[{0}] {1} -> {2}\n".format(time.strftime("%Y-%m-%d %H:%M:%S"), filepath, dest))
            self.record_event("QUARANTINE", "Файл изолирован в карантин: {0}".format(filepath))
            return True
        except Exception:
            return False

    def open_quarantine_folder(self):
        if not os.path.exists(self.quarantine_dir):
            os.makedirs(self.quarantine_dir)
        subprocess.Popen('explorer "{0}"'.format(self.quarantine_dir), shell=True)

    # ================= 1. РАЗБЛОКИРОВКА =================
    def setup_restrictions_tab(self):
        tk.Label(self.tab_restrictions, text="Выберите ограничения для снятия:", font=("Tahoma", 9, "bold")).pack(pady=(8, 4), anchor="w", padx=15)
        scroll_frame, _ = self.create_scrollable_area(self.tab_restrictions)
        self.restrictions = {
            "Разблокировать Диспетчер задач (TaskMgr)": (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Policies\System", "DisableTaskMgr"),
            "Разблокировать Редактор реестра (Regedit)": (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Policies\System", "DisableRegistryTools"),
            "Разблокировать Командную строку (CMD)": (winreg.HKEY_CURRENT_USER, r"Software\Policies\Microsoft\Windows\System", "DisableCMD"),
            "Разблокировать Панель управления": (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Policies\Explorer", "NoControlPanel"),
            "Вернуть меню «Выполнить» (Win + R)": (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Policies\Explorer", "NoRun"),
            "Вернуть «Свойства папки» в Проводнике": (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Policies\Explorer", "NoFolderOptions"),
            "Разблокировать контекстное меню (правую кнопку мыши)": (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Policies\Explorer", "NoViewContextMenu"),
            "Разблокировать смену обоев рабочего стола": (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Policies\ActiveDesktop", "NoChangingWallPaper"),
            "Разблокировать смену пароля пользователя": (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Policies\System", "DisableChangePassword"),
            "Разблокировать блокировку компьютера (Win + L)": (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Policies\System", "DisableLockWorkstation"),
            "Вернуть кнопку «Завершение работы» в меню Пуск": (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Policies\Explorer", "NoClose"),
            "Включить отображение скрытых файлов и папок": (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced", "Hidden", 1),
            "Включить отображение расширений файлов (.exe, .txt)": (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced", "HideFileExt", 0, True),
        }
        self.vars = {}
        for text in self.restrictions:
            var = tk.BooleanVar(value=True)
            tk.Checkbutton(scroll_frame, text=text, variable=var, font=("Tahoma", 9), pady=2).pack(anchor="w", padx=15, pady=2)
            self.vars[text] = var

        btn_frame = tk.Frame(self.tab_restrictions)
        btn_frame.pack(pady=8)
        tk.Button(btn_frame, text="Выбрать всё", width=15, command=lambda: self.toggle_all(True)).pack(side="left", padx=5)
        tk.Button(btn_frame, text="Снять выделение", width=15, command=lambda: self.toggle_all(False)).pack(side="left", padx=5)
        tk.Button(btn_frame, text="Применить и разблокировать", bg="#2e7d32", fg="white", font=("Tahoma", 9, "bold"), width=28, command=self.unlock_selected).pack(side="left", padx=10)

    def toggle_all(self, state):
        for var in self.vars.values(): var.set(state)

    def unlock_selected(self):
        count = 0
        for text, var in self.vars.items():
            if var.get():
                data = self.restrictions[text]
                hkey, subkey, value_name = data[0], data[1], data[2]
                set_val = data[3] if len(data) > 3 else 0
                force_write = data[4] if len(data) > 4 else False
                try:
                    key = winreg.CreateKey(hkey, subkey)
                    if set_val == 0 and not force_write:
                        try: winreg.DeleteValue(key, value_name)
                        except OSError: pass
                    else:
                        winreg.SetValueEx(key, value_name, 0, winreg.REG_DWORD, set_val)
                    winreg.CloseKey(key)
                    count += 1
                    self.record_event("FIX", "Снято ограничение реестра: {0}".format(text))
                except Exception as e:
                    messagebox.showerror("Ошибка", "Не удалось изменить {0}: {1}".format(value_name, e))
        self.set_status("Разблокировано параметров: {0}".format(count))
        messagebox.showinfo("Готово", "Обработано пунктов: {0}.\nПерезапустите Explorer для применения.".format(count))

    # ================= 2. ВОССТАНОВЛЕНИЕ =================
    def setup_tools_tab(self):
        tk.Label(self.tab_tools, text="Быстрое лечение критических системных сбоев:", font=("Tahoma", 9, "bold")).pack(pady=(8, 4), anchor="w", padx=15)
        scroll_frame, _ = self.create_scrollable_area(self.tab_tools)
        tools = [
            ("1. Восстановить Безопасный режим (SafeBoot)", "Возвращает ветки реестра Minimal и Network, если вирус заблокировал Safe Mode.", self.restore_safeboot),
            ("2. Перезапустить проводник (Explorer.exe)", "Применяет настройки реестра и возвращает пропавший рабочий стол / панель задач.", self.restart_explorer),
            ("3. Восстановить запуск .EXE и .BAT файлов", "Лечит вирусную подмену ассоциаций, когда программы перестают открываться.", self.fix_exe_assoc),
            ("4. Сбросить файл HOSTS к заводскому виду", "Очищает блокировку антивирусных сайтов в System32\\drivers\\etc\\hosts.", self.reset_hosts),
            ("5. Починить интернет (Сброс Proxy, Winsock и DNS)", "Удаляет вирусный прокси-сервер из реестра, сбрасывает Winsock и кэш DNS.", self.repair_network),
            ("6. Очистить пользовательскую папку TEMP", "Удаляет временные файлы, куда чаще всего прячутся исполняемые файлы вирусов.", self.clean_temp),
            ("7. Включить службу планировщика задач", "Запускает системную службу планировщика (Schedule), отключенную вирусами.", self.enable_sys_services),
            ("8. Запустить Редактор реестра (Regedit)", "Принудительный запуск regedit.exe для ручной проверки.", lambda: subprocess.Popen("regedit.exe")),
        ]
        for title, desc, cmd in tools:
            frame = tk.Frame(scroll_frame, bd=1, relief=tk.GROOVE)
            frame.pack(fill="x", padx=10, pady=4)
            tk.Button(frame, text=title, font=("Tahoma", 9, "bold"), width=42, anchor="w", command=cmd).pack(side="left", padx=8, pady=5)
            tk.Label(frame, text=desc, font=("Tahoma", 8), fg="#444444", wraplength=370, justify="left").pack(side="left", padx=5, pady=4)

    def repair_network(self):
        try:
            k = winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Internet Settings")
            winreg.SetValueEx(k, "ProxyEnable", 0, winreg.REG_DWORD, 0)
            try: winreg.DeleteValue(k, "ProxyServer")
            except OSError: pass
            winreg.CloseKey(k)
            subprocess.call("ipconfig /flushdns", shell=True)
            subprocess.call("netsh winsock reset", shell=True)
            self.record_event("FIX", "Выполнен сброс прокси-сервера, DNS и каталога Winsock")
            self.set_status("Сетевой стек и настройки прокси восстановлены")
            messagebox.showinfo("Готово", "Вирусный прокси отключен, DNS и Winsock сброшены!")
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    def enable_sys_services(self):
        try:
            subprocess.call("sc config Schedule start= auto", shell=True)
            subprocess.call("net start Schedule", shell=True)
            self.record_event("FIX", "Перезапущен планировщик задач (Schedule)")
            self.set_status("Системные службы проверены и запущены")
            messagebox.showinfo("Готово", "Базовые службы восстановления активированы!")
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    def restore_safeboot(self):
        base_paths = [r"SYSTEM\CurrentControlSet\Control\SafeBoot\Minimal", r"SYSTEM\CurrentControlSet\Control\SafeBoot\Network"]
        minimal_items = {
            "Base": "Driver Group", "Boot Bus Extender": "Driver Group", "Boot file system": "Driver Group",
            "File system": "Driver Group", "Filter": "Driver Group", "PCI Configuration": "Driver Group",
            "PNP Filter": "Driver Group", "Primary disk": "Driver Group", "SCSI Class": "Driver Group",
            "System Bus Extender": "Driver Group", "vga.sys": "Driver", "vgasave.sys": "Driver",
            "dmadmin.exe": "Service", "dmserver": "Service", "Eventlog": "Service", "PlugPlay": "Service",
            "RpcSs": "Service", "WinMgmt": "Service",
            "{36FC9E60-C465-11CF-8056-444553540000}": "Universal Serial Bus controllers",
            "{4D36E965-E325-11CE-BFC1-08002BE10318}": "CD-ROM Drive", "{4D36E967-E325-11CE-BFC1-08002BE10318}": "DiskDrive",
            "{4D36E969-E325-11CE-BFC1-08002BE10318}": "Standard floppy disk controller", "{4D36E96A-E325-11CE-BFC1-08002BE10318}": "Hdc",
            "{4D36E96B-E325-11CE-BFC1-08002BE10318}": "Keyboard", "{4D36E96F-E325-11CE-BFC1-08002BE10318}": "Mouse",
            "{4D36E977-E325-11CE-BFC1-08002BE10318}": "PCMCIA Adapters", "{4D36E97B-E325-11CE-BFC1-08002BE10318}": "SCSIAdapter",
            "{4D36E97D-E325-11CE-BFC1-08002BE10318}": "System", "{4D36E980-E325-11CE-BFC1-08002BE10318}": "Floppy disk drive",
            "{71A27CDD-812A-11D0-BEC7-08002BE2092F}": "Volume", "{745A17A0-74D3-11D0-B6FE-00A0C90F57DA}": "Human Interface Devices",
        }
        network_extra = {
            "NDIS": "Driver Group", "NDIS Wrapper": "Driver Group", "NetBIOSGroup": "Driver Group", "NetDDEGroup": "Driver Group",
            "Network": "Driver Group", "NetworkProvider": "Driver Group", "TDI": "Driver Group", "afd.sys": "Driver",
            "ipsec.sys": "Driver", "netbt.sys": "Driver", "tcpip.sys": "Driver", "Browser": "Service", "Dhcp": "Service",
            "Dnscache": "Service", "LanmanServer": "Service", "LanmanWorkstation": "Service", "LmHosts": "Service",
            "Netlogon": "Service", "Netman": "Service", "Nla": "Service", "NtLmSsp": "Service", "Tcpip": "Service", "WZCSVC": "Service",
            "{4D36E972-E325-11CE-BFC1-08002BE10318}": "Net", "{4D36E973-E325-11CE-BFC1-08002BE10318}": "NetClient",
            "{4D36E974-E325-11CE-BFC1-08002BE10318}": "NetService", "{4D36E975-E325-11CE-BFC1-08002BE10318}": "NetTrans",
        }
        try:
            for base in base_paths:
                items = dict(minimal_items)
                if base.endswith("Network"): items.update(network_extra)
                for sub, val in items.items():
                    k = winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, base + "\\" + sub)
                    winreg.SetValueEx(k, "", 0, winreg.REG_SZ, val)
                    winreg.CloseKey(k)
            self.record_event("FIX", "Восстановлены ветки Безопасного режима (SafeBoot Minimal/Network)")
            self.set_status("Ветки Безопасного режима (SafeBoot) восстановлены")
            messagebox.showinfo("Готово", "Безопасный режим (Safe Mode) успешно восстановлен!")
        except Exception as e:
            messagebox.showerror("Ошибка", "Не удалось восстановить SafeBoot: {0}".format(e))

    def restart_explorer(self):
        subprocess.call("taskkill /f /im explorer.exe", shell=True)
        subprocess.Popen("explorer.exe")
        self.record_event("INFO", "Выполнен перезапуск проводника (explorer.exe)")
        self.set_status("Проводник (explorer.exe) перезапущен")

    def fix_exe_assoc(self):
        try:
            subprocess.call("assoc .exe=exefile", shell=True)
            subprocess.call('ftype exefile="%1" %*', shell=True)
            subprocess.call("assoc .bat=batfile", shell=True)
            subprocess.call('ftype batfile="%1" %*', shell=True)
            self.record_event("FIX", "Восстановлены системные ассоциации запуска .EXE и .BAT")
            self.set_status("Ассоциации .EXE и .BAT восстановлены")
            messagebox.showinfo("Готово", "Запуск файлов .EXE и .BAT успешно восстановлен!")
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    def reset_hosts(self):
        try:
            hosts_path = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), r"System32\drivers\etc\hosts")
            with open(hosts_path, "w") as f:
                f.write("# Восстановлено SysHelper Ultimate\n127.0.0.1       localhost\n")
            self.record_event("FIX", "Файл HOSTS очищен и сброшен к стандартному виду")
            self.set_status("Файл hosts очищен")
            messagebox.showinfo("Готово", "Файл hosts сброшен к стандартному состоянию!")
        except Exception as e:
            messagebox.showerror("Ошибка", "Ошибка доступа к hosts: {0}".format(e))

    def clean_temp(self):
        temp_dir = os.environ.get("TEMP")
        if not temp_dir or not os.path.exists(temp_dir): return
        deleted = 0
        for item in os.listdir(temp_dir):
            if item.startswith("_MEI"): continue
            full_path = os.path.join(temp_dir, item)
            try:
                if os.path.isfile(full_path):
                    os.unlink(full_path)
                    deleted += 1
            except Exception: pass
        self.record_event("FIX", "Очищена папка TEMP (удалено файлов: {0})".format(deleted))
        self.set_status("Очищено файлов из TEMP: {0}".format(deleted))
        messagebox.showinfo("Готово", "Удалено временных файлов: {0}".format(deleted))

    # ================= 3. USERINIT / UTILMAN / SETHC =================
    def setup_boot_tab(self):
        scroll_frame, _ = self.create_scrollable_area(self.tab_boot)
        tk.Label(scroll_frame, text="Запуск утилиты до входа в систему и лечение Winlogon (Userinit / Shell):", font=("Tahoma", 9, "bold")).pack(pady=(8, 6), anchor="w", padx=12)

        f_lock = tk.LabelFrame(scroll_frame, text=" 1. Вызов SysHelper на экране входа Windows (с правами SYSTEM) ", font=("Tahoma", 9, "bold"))
        f_lock.pack(fill="x", padx=12, pady=5)
        tk.Label(f_lock, text="Позволяет запустить эту программу прямо на экране приветствия / блокировки Windows:\n• Привязка к Utilman.exe: нажмите значок «Специальные возможности» (или Win + U).\n• Привязка к Sethc.exe: нажмите клавишу SHIFT 5 раз подряд.", font=("Tahoma", 8), fg="#333333", justify="left").pack(anchor="w", padx=10, pady=4)

        b_row1 = tk.Frame(f_lock)
        b_row1.pack(fill="x", padx=10, pady=6)
        tk.Button(b_row1, text="Привязать к Utilman.exe (Win + U)", bg="#1565C0", fg="white", font=("Tahoma", 8, "bold"), width=30, command=lambda: self.bind_ifeo_debugger("utilman.exe")).pack(side="left", padx=4)
        tk.Button(b_row1, text="Привязать к Sethc.exe (5x Shift)", bg="#1565C0", fg="white", font=("Tahoma", 8, "bold"), width=30, command=lambda: self.bind_ifeo_debugger("sethc.exe")).pack(side="left", padx=4)
        tk.Button(b_row1, text="Отвязать оба", width=14, command=self.unbind_ifeo_debuggers).pack(side="right", padx=4)

        f_winlogon = tk.LabelFrame(scroll_frame, text=" 2. Лечение и инъекция в Winlogon (Userinit.exe и Shell) ", font=("Tahoma", 9, "bold"))
        f_winlogon.pack(fill="x", padx=12, pady=6)
        self.lbl_userinit_val = tk.Label(f_winlogon, text="Текущий Userinit: чтение...", font=("Courier New", 8), fg="#004D40")
        self.lbl_userinit_val.pack(anchor="w", padx=10, pady=4)

        b_row2 = tk.Frame(f_winlogon)
        b_row2.pack(fill="x", padx=10, pady=6)
        tk.Button(b_row2, text="Восстановить стандартный Userinit и Shell", bg="#2E7D32", fg="white", font=("Tahoma", 8, "bold"), width=36, command=self.fix_winlogon_defaults).pack(side="left", padx=4)
        tk.Button(b_row2, text="Добавить SysHelper в Userinit (автостарт до входа)", font=("Tahoma", 8), width=40, command=self.inject_userinit).pack(side="left", padx=4)

        f_pass = tk.LabelFrame(scroll_frame, text=" 3. Сброс пароля локальной учётной записи Windows ", font=("Tahoma", 9, "bold"))
        f_pass.pack(fill="x", padx=12, pady=6)
        p_row = tk.Frame(f_pass)
        p_row.pack(fill="x", padx=10, pady=6)
        tk.Label(p_row, text="Логин:", font=("Tahoma", 9)).pack(side="left", padx=4)
        self.ent_user = tk.Entry(p_row, width=20, font=("Tahoma", 9))
        self.ent_user.insert(0, os.environ.get("USERNAME", "Admin"))
        self.ent_user.pack(side="left", padx=4)
        tk.Label(p_row, text="Новый пароль:", font=("Tahoma", 9)).pack(side="left", padx=4)
        self.ent_pass = tk.Entry(p_row, width=20, font=("Tahoma", 9))
        self.ent_pass.pack(side="left", padx=4)
        tk.Button(p_row, text="Сменить пароль", bg="#D84315", fg="white", font=("Tahoma", 8, "bold"), width=18, command=self.reset_user_password).pack(side="left", padx=8)
        self.refresh_userinit_label()

    def refresh_userinit_label(self):
        try:
            k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon", 0, winreg.KEY_READ)
            val, _ = winreg.QueryValueEx(k, "Userinit")
            winreg.CloseKey(k)
            self.lbl_userinit_val.config(text="Текущий Userinit: {0}".format(val))
        except Exception as e:
            self.lbl_userinit_val.config(text="Ошибка чтения Userinit: {0}".format(e))

    def bind_ifeo_debugger(self, target_exe):
        try:
            k = winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options\\" + target_exe)
            winreg.SetValueEx(k, "Debugger", 0, winreg.REG_SZ, self.self_launch_cmd)
            winreg.CloseKey(k)
            self.record_event("FIX", "Привязка IFEO Debugger для {0} -> SysHelper".format(target_exe))
            messagebox.showinfo("Готово", "SysHelper привязан к {0}!\nТеперь на экране входа в Windows нажмите нужную комбинацию для вызова с правами SYSTEM.".format(target_exe))
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    def unbind_ifeo_debuggers(self):
        for exe in ("utilman.exe", "sethc.exe"):
            try: winreg.DeleteKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options\\" + exe)
            except OSError: pass
        self.record_event("INFO", "Отвязаны отладчики Utilman.exe и Sethc.exe")
        messagebox.showinfo("Готово", "Привязки к экрану блокировки удалены.")

    def fix_winlogon_defaults(self):
        try:
            sys32 = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32")
            k = winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon")
            winreg.SetValueEx(k, "Userinit", 0, winreg.REG_SZ, os.path.join(sys32, "userinit.exe") + ",")
            winreg.SetValueEx(k, "Shell", 0, winreg.REG_SZ, "explorer.exe")
            winreg.CloseKey(k)
            self.refresh_userinit_label()
            self.record_event("FIX", "Восстановлены стандартные Userinit и Shell в Winlogon")
            messagebox.showinfo("Готово", "Стандартные параметры Winlogon восстановлены!")
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    def inject_userinit(self):
        try:
            sys32 = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32")
            default_ui = os.path.join(sys32, "userinit.exe") + ","
            k = winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon")
            winreg.SetValueEx(k, "Userinit", 0, winreg.REG_SZ, default_ui + self.self_launch_cmd + ",")
            winreg.CloseKey(k)
            self.refresh_userinit_label()
            self.record_event("FIX", "SysHelper добавлен в Userinit для запуска до рабочего стола")
            messagebox.showinfo("Готово", "SysHelper добавлен в ветку Userinit!")
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    def reset_user_password(self):
        user = self.ent_user.get().strip()
        pwd = self.ent_pass.get()
        if not user: return
        try:
            subprocess.call('net user "{0}" "{1}"'.format(user, pwd), shell=True)
            self.record_event("FIX", "Сброшен пароль учётной записи: {0}".format(user))
            messagebox.showinfo("Готово", "Пароль для пользователя '{0}' успешно изменён!".format(user))
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    # ================= 4. АНТИ-ШИФРАТОР =================
    def setup_ransom_tab(self):
        top_box = tk.Frame(self.tab_ransom, bd=2, relief=tk.GROOVE, bg="#F5F5F5")
        top_box.pack(fill="x", padx=15, pady=(10, 8))
        self.lbl_shield_state = tk.Label(top_box, text="АКТИВНЫЙ ЩИТ: ВЫКЛЮЧЕН", font=("Tahoma", 10, "bold"), fg="#B71C1C", bg="#F5F5F5")
        self.lbl_shield_state.pack(side="left", padx=12, pady=10)
        self.btn_shield = tk.Button(top_box, text="Включить защиту в реальном времени", bg="#2E7D32", fg="white", font=("Tahoma", 9, "bold"), width=34, command=self.toggle_shield)
        self.btn_shield.pack(side="right", padx=12, pady=8)

        vac_frame = tk.LabelFrame(self.tab_ransom, text=" Системная вакцинация Windows (работает даже при закрытой программе) ", font=("Tahoma", 9, "bold"))
        vac_frame.pack(fill="x", padx=15, pady=5)
        btn_row1 = tk.Frame(vac_frame)
        btn_row1.pack(fill="x", padx=10, pady=6)
        tk.Button(btn_row1, text="Вакцинировать реестр (Запрет запуска из Temp / Защита теневых копий)", font=("Tahoma", 9), width=64, command=self.apply_vaccine).pack(side="left", padx=3)
        tk.Button(btn_row1, text="Снять вакцину", font=("Tahoma", 9), width=16, command=self.remove_vaccine).pack(side="right", padx=3)

        tk.Label(self.tab_ransom, text="Журнал перехвата атак, карантина и мониторинга папок-приманок:", font=("Tahoma", 9, "bold")).pack(anchor="w", padx=15, pady=(6, 2))
        log_frame = tk.Frame(self.tab_ransom)
        log_frame.pack(fill="both", expand=True, padx=15, pady=(0, 10))
        scroll = tk.Scrollbar(log_frame, width=22)
        scroll.pack(side="right", fill="y")
        self.ransom_log = tk.Listbox(log_frame, font=("Courier New", 8), bg="#1E1E1E", fg="#00E676", yscrollcommand=scroll.set)
        self.ransom_log.pack(side="left", fill="both", expand=True)
        scroll.config(command=self.ransom_log.yview)
        self.log_ransom("Модуль Анти-Шифратора и Карантина готов ({0}).".format(self.os_name))

    def log_ransom(self, text):
        self.ransom_log.insert(tk.END, "[{0}] {1}".format(time.strftime("%H:%M:%S"), text))
        self.ransom_log.see(tk.END)

    def setup_honeypot(self):
        try:
            if not os.path.exists(self.honeypot_dir):
                os.makedirs(self.honeypot_dir)
                subprocess.call('attrib +h +s "{0}"'.format(self.honeypot_dir), shell=True)
            decoys = {"otchet_2026.doc": b"GUARD_001", "baza_klientov.xls": b"GUARD_002", "paroli.txt": b"GUARD_003", "foto.jpg": b"\xff\xd8\xff\xe0GUARD_004"}
            self.honeypot_hashes.clear()
            for fname, content in decoys.items():
                fpath = os.path.join(self.honeypot_dir, fname)
                with open(fpath, "wb") as f: f.write(content)
                self.honeypot_hashes[fpath] = hashlib.md5(content).hexdigest()
            self.log_ransom("Папка-приманка активна: {0}".format(self.honeypot_dir))
        except Exception as e:
            self.log_ransom("Ошибка приманки: {0}".format(e))

    def check_honeypot_compromised(self):
        for fpath, orig_hash in list(self.honeypot_hashes.items()):
            if not os.path.exists(fpath): return True
            try:
                with open(fpath, "rb") as f:
                    if hashlib.md5(f.read()).hexdigest() != orig_hash: return True
            except Exception: return True
        return False

    def toggle_shield(self):
        if not self.shield_active:
            self.shield_active = True
            self.lbl_shield_state.config(text="АКТИВНЫЙ ЩИТ: ВКЛЮЧЕН (ОХРАНА)", fg="#1B5E20")
            self.btn_shield.config(text="Остановить защиту", bg="#C62828")
            self.setup_honeypot()
            self.snapshot_current_pids()
            self.log_ransom("Монитор процессов WinAPI и приманок запущен!")
            self.record_event("SHIELD", "Включен активный щит Анти-Шифратора и папка-приманка Honeypot")
            self.set_status("Анти-Шифратор АКТИВЕН")
            t = threading.Thread(target=self.shield_worker)
            t.daemon = True
            t.start()
        else:
            self.shield_active = False
            self.lbl_shield_state.config(text="АКТИВНЫЙ ЩИТ: ВЫКЛЮЧЕН", fg="#B71C1C")
            self.btn_shield.config(text="Включить защиту в реальном времени", bg="#2E7D32")
            self.log_ransom("Активный щит остановлен.")
            self.record_event("INFO", "Активный щит Анти-Шифратора остановлен")
            self.set_status("Анти-Шифратор остановлен")

    def get_process_list_universal(self):
        procs = []
        is_vista_plus = False
        try:
            is_vista_plus = (sys.getwindowsversion().major >= 6)
        except Exception:
            pass
        hSnap = ctypes.windll.kernel32.CreateToolhelp32Snapshot(0x00000002, 0)
        if hSnap == -1 or hSnap == 0xFFFFFFFF:
            return procs
        pe = PROCESSENTRY32W()
        pe.dwSize = ctypes.sizeof(PROCESSENTRY32W)
        if ctypes.windll.kernel32.Process32FirstW(hSnap, ctypes.byref(pe)):
            while True:
                pid = pe.th32ProcessID
                name = pe.szExeFile
                if pid == 0:
                    name = "System Idle Process"
                exe_path = ""
                if pid > 4:
                    access = 0x1000 if is_vista_plus else (0x0400 | 0x0010)
                    hProc = ctypes.windll.kernel32.OpenProcess(access, False, pid)
                    if not hProc and is_vista_plus:
                        hProc = ctypes.windll.kernel32.OpenProcess(0x0400 | 0x0010, False, pid)
                    if hProc:
                        buf = ctypes.create_unicode_buffer(260)
                        if is_vista_plus and hasattr(ctypes.windll.kernel32, "QueryFullProcessImageNameW"):
                            sz = wintypes.DWORD(260)
                            if ctypes.windll.kernel32.QueryFullProcessImageNameW(hProc, 0, buf, ctypes.byref(sz)):
                                exe_path = buf.value
                        if not exe_path:
                            if ctypes.windll.psapi.GetModuleFileNameExW(hProc, None, buf, 260):
                                exe_path = buf.value
                        ctypes.windll.kernel32.CloseHandle(hProc)
                procs.append((str(pid), name, exe_path))
                if not ctypes.windll.kernel32.Process32NextW(hSnap, ctypes.byref(pe)):
                    break
        ctypes.windll.kernel32.CloseHandle(hSnap)
        return procs

    def snapshot_current_pids(self):
        self.known_pids.clear()
        self.known_pids.add(self.my_pid)
        for pid, _, _ in self.get_process_list_universal(): self.known_pids.add(pid)

    def shield_worker(self):
        bad_keywords = ("crypt", "locker", "ransom", "wannacry", "petya", "cerber", "locky", "teslacrypt", "vssadmin", "wbadmin", "bcdedit")
        while self.shield_active:
            if self.check_honeypot_compromised():
                alert_msg = "ТРЕВОГА! Зафиксирована модификация файлов-приманок Honeypot!"
                self.root.after(0, self.log_ransom, alert_msg)
                self.record_event("BLOCK", alert_msg)
                self.emergency_kill_suspects()
                self.root.after(0, self.setup_honeypot)
            for pid, proc_name, exe_path in self.get_process_list_universal():
                if pid in self.known_pids or pid == self.my_pid: continue
                self.known_pids.add(pid)
                exe_low = exe_path.lower()
                if "_mei" in exe_low or "syshelper" in proc_name.lower(): continue
                is_bad, reason = False, ""
                for kw in bad_keywords:
                    if kw in proc_name.lower():
                        is_bad, reason = True, "опасная сигнатура ({0})".format(kw)
                        break
                if not is_bad and exe_low:
                    if "\\temp\\" in exe_low or "\\tmp\\" in exe_low or "application data" in exe_low or "appdata\\local\\temp" in exe_low:
                        is_bad, reason = True, "запуск из временной папки"
                    elif len(exe_low) > 3 and exe_low[1:3] == ":\\" and exe_low.count("\\") == 1:
                        is_bad, reason = True, "запуск из корня диска"
                if is_bad:
                    subprocess.call("taskkill /F /PID {0}".format(pid), shell=True)
                    time.sleep(0.1)
                    q_ok = self.quarantine_file(exe_path)
                    q_str = " и помещён в Карантин" if q_ok else ""
                    msg = "БЛОКИРОВКА! Убит процесс {0} (PID {1}){2} — {3}".format(proc_name, pid, q_str, reason)
                    self.record_event("BLOCK", msg)
                    self.root.after(0, self.log_ransom, msg)
            time.sleep(0.4)

    def emergency_kill_suspects(self):
        for pid, proc_name, exe_path in self.get_process_list_universal():
            if pid == self.my_pid: continue
            exe_low = exe_path.lower()
            if "_mei" in exe_low: continue
            if "\\temp\\" in exe_low or "application data" in exe_low or "appdata\\local\\temp" in exe_low:
                subprocess.call("taskkill /F /PID {0}".format(pid), shell=True)
                time.sleep(0.1)
                self.quarantine_file(exe_path)
                msg = "Экстренно завершен и изолирован: {0}".format(proc_name)
                self.record_event("BLOCK", msg)
                self.root.after(0, self.log_ransom, msg)

    def apply_vaccine(self):
        try:
            safer_base = r"SOFTWARE\Policies\Microsoft\Windows\Safer\CodeIdentifiers"
            k = winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, safer_base)
            winreg.SetValueEx(k, "AuthenticodeEnabled", 0, winreg.REG_DWORD, 0)
            winreg.SetValueEx(k, "DefaultLevel", 0, winreg.REG_DWORD, 262144)
            winreg.SetValueEx(k, "TransparentEnabled", 0, winreg.REG_DWORD, 1)
            winreg.CloseKey(k)
            blocked_paths = ["%TEMP%\\*.exe", "%TEMP%\\*\\*.exe", "%APPDATA%\\*.exe", "%USERPROFILE%\\Local Settings\\Temp\\*.exe", "%USERPROFILE%\\AppData\\Local\\Temp\\*.exe", "%USERPROFILE%\\Application Data\\*.exe"]
            for idx, bpath in enumerate(blocked_paths):
                guid = "{{11111111-2222-3333-4444-55555555550{0}}}".format(idx)
                pk = winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, safer_base + r"\0\Paths\\" + guid)
                winreg.SetValueEx(pk, "ItemData", 0, winreg.REG_EXPAND_SZ, bpath)
                winreg.SetValueEx(pk, "SaferFlags", 0, winreg.REG_DWORD, 0)
                winreg.CloseKey(pk)
            ik = winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options\vssadmin.exe")
            winreg.SetValueEx(ik, "Debugger", 0, winreg.REG_SZ, "systray.exe")
            winreg.CloseKey(ik)
            self.log_ransom("ВАКЦИНА ПРИМЕНЕНА: запуск .exe из Temp заблокирован системой!")
            self.record_event("SHIELD", "Установлена системная вакцинация реестра (SRP блокировка Temp/AppData + защита vssadmin.exe)")
            self.set_status("Системная вакцина Анти-Шифратора установлена")
            messagebox.showinfo("Вакцинация завершена", "Защита установлена в реестр {0}!".format(self.os_name))
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    def remove_vaccine(self):
        try:
            for idx in range(6):
                try: winreg.DeleteKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Policies\Microsoft\Windows\Safer\CodeIdentifiers\0\Paths\{{11111111-2222-3333-4444-55555555550{0}}}".format(idx))
                except OSError: pass
            try: winreg.DeleteKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options\vssadmin.exe")
            except OSError: pass
            self.log_ransom("Вакцина снята: запуск из Temp разрешен.")
            self.record_event("INFO", "Системная вакцинация реестра снята")
            self.set_status("Системная вакцина снята")
            messagebox.showinfo("Готово", "Ограничения вакцины сняты.")
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    # ================= 5. ГЛУБОКАЯ АВТОЗАГРУЗКА+ =================
    def setup_startup_tab(self):
        tk.Label(self.tab_startup, text="Глубокий сканер точек автозапуска (Реестр Run, Папки Startup, Отладчики IFEO, Планировщик задач):", font=("Tahoma", 8, "bold")).pack(anchor="w", padx=10, pady=(8, 2))
        tree_frame = tk.Frame(self.tab_startup)
        tree_frame.pack(fill="both", expand=True, padx=10, pady=6)
        scroll_y = tk.Scrollbar(tree_frame, width=22)
        scroll_y.pack(side="right", fill="y")
        self.tree_startup = ttk.Treeview(tree_frame, columns=("source", "name", "path"), show="headings", height=17, yscrollcommand=scroll_y.set)
        scroll_y.config(command=self.tree_startup.yview)
        self.tree_startup.heading("source", text="Источник")
        self.tree_startup.heading("name", text="Имя / Объект")
        self.tree_startup.heading("path", text="Команда / Путь запуска")
        self.tree_startup.column("source", width=115, anchor="center")
        self.tree_startup.column("name", width=175)
        self.tree_startup.column("path", width=470)
        self.tree_startup.tag_configure("ifeo", background="#FFCDD2", foreground="#8B0000")
        self.tree_startup.pack(side="left", fill="both", expand=True)

        btn_frame = tk.Frame(self.tab_startup)
        btn_frame.pack(pady=5)
        tk.Button(btn_frame, text="Сканировать всё заново", width=22, command=self.load_startup).pack(side="left", padx=5)
        tk.Button(btn_frame, text="Удалить / Обезвредить запись", bg="#c62828", fg="white", width=28, command=self.delete_startup).pack(side="left", padx=5)
        self.load_startup()

    def get_startup_items(self):
        items = []
        run_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
        for hive_name, hive_const in [("HKCU Run", winreg.HKEY_CURRENT_USER), ("HKLM Run", winreg.HKEY_LOCAL_MACHINE)]:
            try:
                key = winreg.OpenKey(hive_const, run_path, 0, winreg.KEY_READ)
                i = 0
                while True:
                    try:
                        name, value, _ = winreg.EnumValue(key, i)
                        items.append((hive_name, name, value))
                        i += 1
                    except OSError: break
                winreg.CloseKey(key)
            except Exception: pass

        startup_dirs = [
            ("Startup User", os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs\Startup")),
            ("Startup Common", os.path.join(os.environ.get("ALLUSERSPROFILE", ""), r"Start Menu\Programs\Startup")),
            ("Startup Common", os.path.join(os.environ.get("ALLUSERSPROFILE", ""), r"Microsoft\Windows\Start Menu\Programs\Startup")),
        ]
        seen_dirs = set()
        for label, sdir in startup_dirs:
            if sdir and os.path.isdir(sdir) and sdir.lower() not in seen_dirs:
                seen_dirs.add(sdir.lower())
                for fn in os.listdir(sdir):
                    if fn.lower() == "desktop.ini": continue
                    items.append((label, fn, os.path.join(sdir, fn)))

        ifeo_base = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options"
        try:
            k_ifeo = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, ifeo_base, 0, winreg.KEY_READ)
            i = 0
            while True:
                try:
                    sub_name = winreg.EnumKey(k_ifeo, i)
                    i += 1
                    try:
                        sk = winreg.OpenKey(k_ifeo, sub_name, 0, winreg.KEY_READ)
                        dbg, _ = winreg.QueryValueEx(sk, "Debugger")
                        winreg.CloseKey(sk)
                        items.append(("IFEO Перехват", sub_name, dbg))
                    except OSError: pass
                except OSError: break
            winreg.CloseKey(k_ifeo)
        except Exception: pass

        try:
            p = subprocess.Popen("schtasks /query /fo CSV /nh", shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            out, _ = p.communicate()
            for line in out.decode("cp866", errors="ignore").splitlines():
                parts = [x.strip('"') for x in line.split('","')]
                if len(parts) >= 2 and parts[0].startswith("\\") and not parts[0].startswith("\\Microsoft\\"):
                    items.append(("Планировщик", parts[0], "Статус: {0}".format(parts[2] if len(parts) > 2 else parts[1])))
        except Exception: pass

        return items

    def load_startup(self):
        for item in self.tree_startup.get_children(): self.tree_startup.delete(item)
        for src, name, value in self.get_startup_items():
            tag = ("ifeo",) if src == "IFEO Перехват" else ()
            self.tree_startup.insert("", "end", values=(tcl_safe(src), tcl_safe(name), tcl_safe(value)), tags=tag)

    def delete_startup(self):
        selected = self.tree_startup.selection()
        if not selected: return
        values = self.tree_startup.item(selected[0])["values"]
        src, name, path_val = values[0], values[1], values[2]
        if not messagebox.askyesno("Подтверждение", "Удалить '{0}' из [{1}]?".format(name, src)): return
        try:
            if src in ("HKCU Run", "HKLM Run"):
                hive_const = winreg.HKEY_CURRENT_USER if src == "HKCU Run" else winreg.HKEY_LOCAL_MACHINE
                key = winreg.OpenKey(hive_const, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE)
                winreg.DeleteValue(key, name)
                winreg.CloseKey(key)
            elif src.startswith("Startup"):
                self.quarantine_file(path_val)
            elif src == "IFEO Перехват":
                winreg.DeleteKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options\\" + name)
            elif src == "Планировщик":
                subprocess.call('schtasks /delete /tn "{0}" /f'.format(name), shell=True)
            self.load_startup()
            self.record_event("FIX", "Обезврежена запись автозапуска [{0}] {1}".format(src, name))
            self.set_status("Удалено из автозапуска: {0}".format(name))
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    # ================= 6. ДИСПЕТЧЕР ЗАДАЧ И DLL-ИНСПЕКТОР =================
    def setup_tasks_tab(self):
        legend_frame = tk.Frame(self.tab_tasks)
        legend_frame.pack(fill="x", padx=10, pady=(8, 2))
        tk.Label(legend_frame, text="  Системные (не трогать!)  ", bg="#FFCDD2", fg="#8B0000", font=("Tahoma", 8, "bold"), relief=tk.GROOVE).pack(side="left", padx=4)
        tk.Label(legend_frame, text="  Обычные запущенные  ", bg="#C8E6C9", fg="#1B5E20", font=("Tahoma", 8, "bold"), relief=tk.GROOVE).pack(side="left", padx=4)
        tk.Label(legend_frame, text="  Подозрительные / Вирусы  ", bg="#FFE082", fg="#8D4004", font=("Tahoma", 8, "bold"), relief=tk.GROOVE).pack(side="left", padx=4)

        tree_frame = tk.Frame(self.tab_tasks)
        tree_frame.pack(fill="both", expand=True, padx=10, pady=6)
        scroll_y = tk.Scrollbar(tree_frame, width=22)
        scroll_y.pack(side="right", fill="y")
        self.tree_tasks = ttk.Treeview(tree_frame, columns=("pid", "name", "path"), show="headings", height=16, yscrollcommand=scroll_y.set)
        scroll_y.config(command=self.tree_tasks.yview)
        self.tree_tasks.heading("pid", text="PID")
        self.tree_tasks.heading("name", text="Имя процесса")
        self.tree_tasks.heading("path", text="Путь к исполняемому файлу (Двойной клик -> Модули DLL)")
        self.tree_tasks.column("pid", width=65, anchor="center")
        self.tree_tasks.column("name", width=165)
        self.tree_tasks.column("path", width=530)
        self.tree_tasks.tag_configure("system", background="#FFCDD2", foreground="#8B0000")
        self.tree_tasks.tag_configure("normal", background="#E8F5E9", foreground="#1B5E20")
        self.tree_tasks.tag_configure("suspect", background="#FFE082", foreground="#8D4004")
        self.tree_tasks.bind("<Double-1>", lambda e: self.inspect_process_dlls())
        self.tree_tasks.pack(side="left", fill="both", expand=True)

        btn_frame = tk.Frame(self.tab_tasks)
        btn_frame.pack(pady=5)
        tk.Button(btn_frame, text="Обновить процессы", width=17, command=self.load_tasks).pack(side="left", padx=4)
        tk.Button(btn_frame, text="Инспектор DLL", bg="#1565C0", fg="white", width=16, command=self.inspect_process_dlls).pack(side="left", padx=4)
        tk.Button(btn_frame, text="Убить + Карантин", bg="#E65100", fg="white", width=18, command=lambda: self.kill_task(quarantine=True)).pack(side="left", padx=4)
        tk.Button(btn_frame, text="Завершить процесс", bg="#c62828", fg="white", width=
