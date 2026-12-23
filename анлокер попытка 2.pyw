# -*- coding: utf-8 -*-
import ctypes, hashlib, os, subprocess, sys, threading, time, webbrowser, winreg
import tkinter as tk
from tkinter import messagebox, ttk

def check_admin_modern_windows():
    try:
        if sys.getwindowsversion().major >= 6 and not ctypes.windll.shell32.IsUserAnAdmin():
            params = " ".join(['"{0}"'.format(arg) for arg in sys.argv])
            ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, params, None, 1)
            sys.exit(0)
    except Exception:
        pass

def tcl_safe(text):
    """Защита старого Tcl/Tk (Python 3.3 XP) от падения на кавычках и слешах в конце строки"""
    s = str(text).replace('"', "'").replace("{", "(").replace("}", ")")
    while s.endswith("\\"):
        s = s[:-1]
    return s

class SystemUnlockerApp:
    def __init__(self, root):
        self.root = root
        self.os_name = self.detect_windows_version()
        self.pc_name = os.environ.get("COMPUTERNAME", "PC-XP")
        self.root.title("SysHelper Ultimate — Аварийный реаниматор ({0})".format(self.os_name))
        self.root.geometry("780x590")
        self.root.resizable(False, False)

        if getattr(sys, "frozen", False):
            self.self_launch_cmd = '"{0}"'.format(os.path.abspath(sys.executable))
        else:
            self.self_launch_cmd = '"{0}" "{1}"'.format(os.path.abspath(sys.executable), os.path.abspath(__file__))

        self.my_pid = str(os.getpid())
        self.audit_events = []
        self.record_event("INFO", "Запуск SysHelper Ultimate в среде {0} (ПК: {1})".format(self.os_name, self.pc_name))

        self.shield_active = False
        self.known_pids = set()
        self.honeypot_dir = r"C:\!000_AntiCrypt_Trap"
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

        self.notebook.add(self.tab_restrictions, text=" Разблокировка ")
        self.notebook.add(self.tab_tools, text=" Восстановление ")
        self.notebook.add(self.tab_boot, text=" Userinit / Utilman ")
        self.notebook.add(self.tab_ransom, text=" Анти-Шифратор ")
        self.notebook.add(self.tab_startup, text=" Автозагрузка ")
        self.notebook.add(self.tab_tasks, text=" Процессы ")

        bottom_panel = tk.Frame(root, bd=1, relief=tk.SUNKEN)
        bottom_panel.pack(side=tk.BOTTOM, fill=tk.X)

        self.status_var = tk.StringVar()
        self.status_var.set(" Готов к работе | {0} | Навигация: Ползунки / Tab / Пробел".format(self.os_name))
        tk.Label(bottom_panel, textvariable=self.status_var, anchor=tk.W, font=("Tahoma", 8)).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=4)
        tk.Button(bottom_panel, text="Сохранить отчёт (HTML + TXT)", bg="#1565C0", fg="white", font=("Tahoma", 8, "bold"), padx=10, command=self.generate_reports).pack(side=tk.RIGHT, padx=4, pady=2)

        self.setup_restrictions_tab()
        self.setup_tools_tab()
        self.setup_boot_tab()
        self.setup_ransom_tab()
        self.setup_startup_tab()
        self.setup_tasks_tab()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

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
        self.root.bind("<Prior>", lambda e: canvas.yview_scroll(-1, "pages"))
        self.root.bind("<Next>", lambda e: canvas.yview_scroll(1, "pages"))
        return scroll_frame, canvas

    def record_event(self, level, message):
        self.audit_events.append((time.strftime("%Y-%m-%d %H:%M:%S"), level, message))

    def detect_windows_version(self):
        try:
            v = sys.getwindowsversion()
            if v.major == 5: return "Windows XP"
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

    # ================= 1. РАЗБЛОКИРОВКА =================
    def setup_restrictions_tab(self):
        tk.Label(self.tab_restrictions, text="Выберите ограничения для снятия (используйте ползунок справа или Tab + Пробел):", font=("Tahoma", 9, "bold")).pack(pady=(8, 4), anchor="w", padx=15)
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
        tk.Label(self.tab_tools, text="Быстрое лечение критических системных сбоев (крутите ползунок справа):", font=("Tahoma", 9, "bold")).pack(pady=(8, 4), anchor="w", padx=15)
        scroll_frame, _ = self.create_scrollable_area(self.tab_tools)
        tools = [
            ("1. Восстановить Безопасный режим (SafeBoot)", "Возвращает ветки реестра Minimal и Network, если вирус заблокировал Safe Mode.", self.restore_safeboot),
            ("2. Перезапустить проводник (Explorer.exe)", "Применяет настройки реестра и возвращает пропавший рабочий стол / панель задач.", self.restart_explorer),
            ("3. Восстановить запуск .EXE и .BAT файлов", "Лечит вирусную подмену ассоциаций, когда программы перестают открываться.", self.fix_exe_assoc),
            ("4. Сбросить файл HOSTS к заводскому виду", "Очищает блокировку антивирусных сайтов в System32\\drivers\\etc\\hosts.", self.reset_hosts),
            ("5. Очистить пользовательскую папку TEMP", "Удаляет временные файлы, куда чаще всего прячутся исполняемые файлы вирусов.", self.clean_temp),
            ("6. Включить службу восстановления и планировщик", "Запускает базовые системные службы, отключенные вирусами.", self.enable_sys_services),
            ("7. Запустить Редактор реестра (Regedit)", "Принудительный запуск regedit.exe для ручной проверки.", lambda: subprocess.Popen("regedit.exe")),
        ]
        for title, desc, cmd in tools:
            frame = tk.Frame(scroll_frame, bd=1, relief=tk.GROOVE)
            frame.pack(fill="x", padx=10, pady=4)
            tk.Button(frame, text=title, font=("Tahoma", 9, "bold"), width=42, anchor="w", command=cmd).pack(side="left", padx=8, pady=5)
            tk.Label(frame, text=desc, font=("Tahoma", 8), fg="#444444", wraplength=340, justify="left").pack(side="left", padx=5, pady=4)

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
        tk.Label(p_row, text="Логин:", font=("Tahoma", 8)).pack(side="left")
        self.ent_user = tk.Entry(p_row, width=18, font=("Tahoma", 9))
        self.ent_user.insert(0, os.environ.get("USERNAME", "Администратор"))
        self.ent_user.pack(side="left", padx=5)
        tk.Label(p_row, text="Новый пароль (пусто = убрать):", font=("Tahoma", 8)).pack(side="left")
        self.ent_pass = tk.Entry(p_row, width=16, font=("Tahoma", 9))
        self.ent_pass.pack(side="left", padx=5)
        tk.Button(p_row, text="Применить пароль", bg="#C62828", fg="white", font=("Tahoma", 8, "bold"), command=self.reset_user_password).pack(side="left", padx=8)
        self.refresh_userinit_label()

    def refresh_userinit_label(self):
        try:
            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon", 0, winreg.KEY_READ)
            val, _ = winreg.QueryValueEx(key, "Userinit")
            winreg.CloseKey(key)
            self.lbl_userinit_val.config(text="Текущий Userinit: " + str(val))
        except Exception as e:
            self.lbl_userinit_val.config(text="Ошибка чтения Userinit: " + str(e))

    def bind_ifeo_debugger(self, target_exe):
        try:
            ifeo_path = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options\\" + target_exe
            key = winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, ifeo_path)
            winreg.SetValueEx(key, "Debugger", 0, winreg.REG_SZ, self.self_launch_cmd)
            winreg.CloseKey(key)
            self.record_event("SHIELD", "SysHelper привязан к {0} для экстренного запуска на экране входа".format(target_exe))
            self.set_status("Привязано к {0}: вызов на экране входа готов!".format(target_exe))
            messagebox.showinfo("Готово", "Утилита успешно привязана к {0}!\nНажмите 5 раз SHIFT (sethc.exe) или «Специальные возможности» (utilman.exe) на экране входа.".format(target_exe))
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    def unbind_ifeo_debuggers(self):
        for target in ("utilman.exe", "sethc.exe"):
            try: winreg.DeleteKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options\\" + target)
            except OSError: pass
        self.record_event("INFO", "Удалена привязка экстренного запуска (Utilman / Sethc)")
        self.set_status("Привязки Utilman.exe и Sethc.exe удалены")
        messagebox.showinfo("Готово", "Экстренные перехваты очищены!")

    def fix_winlogon_defaults(self):
        try:
            sys32 = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "system32")
            std_userinit = os.path.join(sys32, "userinit.exe") + ","
            key = winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon")
            winreg.SetValueEx(key, "Userinit", 0, winreg.REG_SZ, std_userinit)
            winreg.SetValueEx(key, "Shell", 0, winreg.REG_SZ, "explorer.exe")
            winreg.CloseKey(key)
            self.refresh_userinit_label()
            self.record_event("FIX", "Восстановлены заводские параметры Winlogon (Userinit и Shell)")
            self.set_status("Winlogon (Userinit и Shell) восстановлены")
            messagebox.showinfo("Готово", "Параметры Userinit и Shell сброшены к стандартным значениям!")
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    def inject_userinit(self):
        try:
            sys32 = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "system32")
            std_userinit = os.path.join(sys32, "userinit.exe")
            new_val = "{0},{1},".format(std_userinit, self.self_launch_cmd)
            key = winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon")
            winreg.SetValueEx(key, "Userinit", 0, winreg.REG_SZ, new_val)
            winreg.CloseKey(key)
            self.refresh_userinit_label()
            self.record_event("SHIELD", "SysHelper добавлен в цепочку загрузки Winlogon\\Userinit")
            self.set_status("SysHelper добавлен в Userinit")
            messagebox.showinfo("Готово", "Программа добавлена в ключ Userinit!")
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    def reset_user_password(self):
        user = self.ent_user.get().strip()
        pwd = self.ent_pass.get().strip()
        if not user: return
        try:
            if subprocess.call('net user "{0}" "{1}"'.format(user, pwd), shell=True) == 0:
                self.record_event("FIX", "Изменён/сброшен пароль для пользователя: {0}".format(user))
                self.set_status("Пароль для '{0}' обновлён".format(user))
                messagebox.showinfo("Успех", "Пароль для пользователя '{0}' изменён!".format(user))
            else:
                messagebox.showerror("Ошибка", "Не удалось сменить пароль.")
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
        tk.Button(btn_row1, text="Вакцинировать реестр (Запрет запуска из Temp / Защита теневых копий)", font=("Tahoma", 9), width=62, command=self.apply_vaccine).pack(side="left", padx=3)
        tk.Button(btn_row1, text="Снять вакцину", font=("Tahoma", 9), width=16, command=self.remove_vaccine).pack(side="right", padx=3)

        tk.Label(self.tab_ransom, text="Журнал перехвата атак и мониторинга папок-приманок:", font=("Tahoma", 9, "bold")).pack(anchor="w", padx=15, pady=(6, 2))
        log_frame = tk.Frame(self.tab_ransom)
        log_frame.pack(fill="both", expand=True, padx=15, pady=(0, 10))
        scroll = tk.Scrollbar(log_frame, width=22)
        scroll.pack(side="right", fill="y")
        self.ransom_log = tk.Listbox(log_frame, font=("Courier New", 8), bg="#1E1E1E", fg="#00E676", yscrollcommand=scroll.set)
        self.ransom_log.pack(side="left", fill="both", expand=True)
        scroll.config(command=self.ransom_log.yview)
        self.log_ransom("Модуль Анти-Шифратора готов ({0}). Нажмите 'Включить защиту'.".format(self.os_name))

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
            self.log_ransom("Монитор процессов и приманок запущен!")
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
        try:
            p = subprocess.Popen("wmic process get Name,ProcessId,ExecutablePath /FORMAT:CSV", shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            out, _ = p.communicate()
            for line in out.decode("cp866", errors="ignore").strip().splitlines():
                parts = [x.strip() for x in line.split(",")]
                if len(parts) >= 4 and parts[3].isdigit(): procs.append((parts[3], parts[2], parts[1]))
            if procs: return procs
        except Exception: pass
        try:
            ps_cmd = 'powershell -NoProfile -Command "Get-CimInstance Win32_Process | ForEach-Object { $_.ProcessId.ToString() + \'|\' + $_.Name + \'|\' + $_.ExecutablePath }"'
            p = subprocess.Popen(ps_cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            out, _ = p.communicate()
            for line in out.decode("cp866", errors="ignore").strip().splitlines():
                parts = line.split("|")
                if len(parts) >= 3 and parts[0].strip().isdigit(): procs.append((parts[0].strip(), parts[1].strip(), parts[2].strip()))
            if procs: return procs
        except Exception: pass
        try:
            p = subprocess.Popen("tasklist /FO CSV /NH", shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            out, _ = p.communicate()
            for line in out.decode("cp866", errors="ignore").splitlines():
                parts = line.replace('"', "").split(",")
                if len(parts) >= 2 and parts[1].isdigit(): procs.append((parts[1], parts[0], ""))
        except Exception: pass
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
                    msg = "БЛОКИРОВКА! Убит процесс {0} (PID {1}) — {2}".format(proc_name, pid, reason)
                    self.record_event("BLOCK", msg)
                    self.root.after(0, self.log_ransom, msg)
            time.sleep(0.5)

    def emergency_kill_suspects(self):
        for pid, proc_name, exe_path in self.get_process_list_universal():
            if pid == self.my_pid: continue
            exe_low = exe_path.lower()
            if "_mei" in exe_low: continue
            if "\\temp\\" in exe_low or "application data" in exe_low or "appdata\\local\\temp" in exe_low:
                subprocess.call("taskkill /F /PID {0}".format(pid), shell=True)
                msg = "Экстренно завершен подозрительный процесс: {0}".format(proc_name)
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

    # ================= 5. АВТОЗАГРУЗКА =================
    def setup_startup_tab(self):
        tree_frame = tk.Frame(self.tab_startup)
        tree_frame.pack(fill="both", expand=True, padx=10, pady=10)
        scroll_y = tk.Scrollbar(tree_frame, width=22)
        scroll_y.pack(side="right", fill="y")
        self.tree_startup = ttk.Treeview(tree_frame, columns=("hive", "name", "path"), show="headings", height=17, yscrollcommand=scroll_y.set)
        scroll_y.config(command=self.tree_startup.yview)
        self.tree_startup.heading("hive", text="Раздел")
        self.tree_startup.heading("name", text="Имя параметра")
        self.tree_startup.heading("path", text="Путь к запускаемому файлу")
        self.tree_startup.column("hive", width=70, anchor="center")
        self.tree_startup.column("name", width=160)
        self.tree_startup.column("path", width=490)
        self.tree_startup.pack(side="left", fill="both", expand=True)

        btn_frame = tk.Frame(self.tab_startup)
        btn_frame.pack(pady=5)
        tk.Button(btn_frame, text="Обновить список", width=18, command=self.load_startup).pack(side="left", padx=5)
        tk.Button(btn_frame, text="Удалить выбранную запись", bg="#c62828", fg="white", width=24, command=self.delete_startup).pack(side="left", padx=5)
        self.load_startup()

    def get_startup_items(self):
        items = []
        run_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
        for hive_name, hive_const in [("HKCU", winreg.HKEY_CURRENT_USER), ("HKLM", winreg.HKEY_LOCAL_MACHINE)]:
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
        return items

    def load_startup(self):
        for item in self.tree_startup.get_children(): self.tree_startup.delete(item)
        for hive_name, name, value in self.get_startup_items():
            self.tree_startup.insert("", "end", values=(tcl_safe(hive_name), tcl_safe(name), tcl_safe(value)))

    def delete_startup(self):
        selected = self.tree_startup.selection()
        if not selected: return
        values = self.tree_startup.item(selected[0])["values"]
        hive_name, name, path_val = values[0], values[1], values[2]
        hive_const = winreg.HKEY_CURRENT_USER if hive_name == "HKCU" else winreg.HKEY_LOCAL_MACHINE
        if not messagebox.askyesno("Подтверждение", "Удалить '{0}' из раздела {1}?".format(name, hive_name)): return
        try:
            key = winreg.OpenKey(hive_const, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE)
            winreg.DeleteValue(key, name)
            winreg.CloseKey(key)
            self.load_startup()
            self.record_event("FIX", "Удалена запись автозагрузки [{0}] {1} ({2})".format(hive_name, name, path_val))
            self.set_status("Удалено из автозагрузки: {0}".format(name))
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    # ================= 6. ДИСПЕТЧЕР ЗАДАЧ =================
    def setup_tasks_tab(self):
        legend_frame = tk.Frame(self.tab_tasks)
        legend_frame.pack(fill="x", padx=10, pady=(8, 2))
        tk.Label(legend_frame, text="  Системные (не трогать!)  ", bg="#FFCDD2", fg="#8B0000", font=("Tahoma", 8, "bold"), relief=tk.GROOVE).pack(side="left", padx=4)
        tk.Label(legend_frame, text="  Обычные запущенные  ", bg="#C8E6C9", fg="#1B5E20", font=("Tahoma", 8, "bold"), relief=tk.GROOVE).pack(side="left", padx=4)
        tk.Label(legend_frame, text="  Подозрительные / Вирусы (Temp / корень диска)  ", bg="#FFE082", fg="#8D4004", font=("Tahoma", 8, "bold"), relief=tk.GROOVE).pack(side="left", padx=4)

        tree_frame = tk.Frame(self.tab_tasks)
        tree_frame.pack(fill="both", expand=True, padx=10, pady=6)
        scroll_y = tk.Scrollbar(tree_frame, width=22)
        scroll_y.pack(side="right", fill="y")
        self.tree_tasks = ttk.Treeview(tree_frame, columns=("pid", "name", "path"), show="headings", height=16, yscrollcommand=scroll_y.set)
        scroll_y.config(command=self.tree_tasks.yview)
        self.tree_tasks.heading("pid", text="PID")
        self.tree_tasks.heading("name", text="Имя процесса")
        self.tree_tasks.heading("path", text="Путь к исполняемому файлу")
        self.tree_tasks.column("pid", width=65, anchor="center")
        self.tree_tasks.column("name", width=165)
        self.tree_tasks.column("path", width=490)
        self.tree_tasks.tag_configure("system", background="#FFCDD2", foreground="#8B0000")
        self.tree_tasks.tag_configure("normal", background="#E8F5E9", foreground="#1B5E20")
        self.tree_tasks.tag_configure("suspect", background="#FFE082", foreground="#8D4004")
        self.tree_tasks.pack(side="left", fill="both", expand=True)

        btn_frame = tk.Frame(self.tab_tasks)
        btn_frame.pack(pady=5)
        tk.Button(btn_frame, text="Обновить процессы", width=18, command=self.load_tasks).pack(side="left", padx=5)
        tk.Button(btn_frame, text="Перезапустить Explorer", width=20, command=self.restart_explorer).pack(side="left", padx=5)
        tk.Button(btn_frame, text="Завершить процесс", bg="#c62828", fg="white", width=20, command=self.kill_task).pack(side="left", padx=5)
        self.load_tasks()

    def classify_process(self, name, path):
        name_low, path_low = name.lower(), path.lower()
        sys_names = ("system", "system idle process", "smss.exe", "csrss.exe", "winlogon.exe", "services.exe", "lsass.exe", "svchost.exe", "spoolsv.exe", "explorer.exe", "alg.exe", "ctfmon.exe", "dwm.exe", "wininit.exe", "taskhostw.exe", "sihost.exe")
        if name_low in sys_names: return "system"
        if "_mei" in path_low or "syshelper" in name_low: return "normal"
        for marker in ("\\temp\\", "\\tmp\\", "application data", "appdata\\local\\temp", "recycler", "$recycle.bin", "autorun"):
            if marker in path_low: return "suspect"
        if len(path_low) > 3 and path_low[1:3] == ":\\" and path_low.count("\\") == 1: return "suspect"
        return "normal"

    def load_tasks(self):
        for item in self.tree_tasks.get_children(): self.tree_tasks.delete(item)
        procs = self.get_process_list_universal()
        if not procs:
            self.tree_tasks.insert("", "end", values=("—", "Ошибка", "Не удалось получить процессы"))
            return
        for pid, proc_name, exe_path in procs:
            self.tree_tasks.insert("", "end", values=(tcl_safe(pid), tcl_safe(proc_name), tcl_safe(exe_path or "Системный процесс")), tags=(self.classify_process(proc_name, exe_path),))

    def kill_task(self):
        selected = self.tree_tasks.selection()
        if not selected: return
        item = self.tree_tasks.item(selected[0])
        pid, proc_name = item["values"][0], item["values"][1]
        if "system" in item["tags"] and not messagebox.askyesno("ОПАСНО!", "Процесс '{0}' СИСТЕМНЫЙ! Завершение вызовет BSOD.\nВсё равно завершить?".format(proc_name)):
            return
        subprocess.call("taskkill /F /PID {0}".format(pid), shell=True)
        self.load_tasks()
        self.record_event("FIX", "Вручную завершен процесс: {0} (PID: {1})".format(proc_name, pid))
        self.set_status("Процесс завершен: {0}".format(proc_name))

    # ================= ГЕНЕРАЦИЯ ОТЧЁТА (HTML + TXT) =================
    def generate_reports(self):
        base_dir = os.path.dirname(os.path.abspath(sys.executable)) if getattr(sys, "frozen", False) else os.path.dirname(os.path.abspath(__file__))
        stamp = time.strftime("%Y%m%d_%H%M%S")
        txt_path = os.path.join(base_dir, "SysHelper_Report_{0}.txt".format(stamp))
        html_path = os.path.join(base_dir, "SysHelper_Report_{0}.html".format(stamp))
        report_time = time.strftime("%d.%m.%Y %H:%M:%S")
        shield_str = "ВКЛЮЧЕН" if self.shield_active else "ВЫКЛЮЧЕН"
        startup_list = self.get_startup_items()
        procs_list = self.get_process_list_universal()
        suspect_count = sum(1 for _, pname, ppath in procs_list if self.classify_process(pname, ppath) == "suspect")

        try:
            with open(txt_path, "w", encoding="utf-8") as f:
                f.write("ОТЧЁТ АУДИТА БЕЗОПАСНОСТИ — SYSHELPER ULTIMATE\nДата: {0} | ПК: {1} | ОС: {2} | Щит: {3}\n\n".format(report_time, self.pc_name, self.os_name, shield_str))
                for ts, lvl, msg in self.audit_events: f.write("[{0}] [{1}] {2}\n".format(ts, lvl, msg))
                f.write("\nАВТОЗАГРУЗКА:\n")
                for hive, name, val in startup_list: f.write("[{0}] {1} -> {2}\n".format(hive, name, val))
                f.write("\nПРОЦЕССЫ:\n")
                for pid, pname, ppath in procs_list: f.write("[{0}] PID:{1} {2} | {3}\n".format(self.classify_process(pname, ppath).upper(), pid, pname, ppath or "Системный"))
        except Exception as e:
            messagebox.showerror("Ошибка TXT", str(e))
            return

        try:
            events_rows = "".join("<tr><td>{0}</td><td><b>{1}</b></td><td>{2}</td></tr>".format(ts, lvl, msg) for ts, lvl, msg in self.audit_events)
            startup_rows = "".join("<tr><td><b>{0}</b></td><td>{1}</td><td>{2}</td></tr>".format(h, n, v) for h, n, v in startup_list) or "<tr><td colspan='3'>Нет записей</td></tr>"
            proc_rows = ""
            for pid, pname, ppath in procs_list:
                cat = self.classify_process(pname, ppath)
                cls = "row-system" if cat == "system" else ("row-suspect" if cat == "suspect" else "row-normal")
                proc_rows += "<tr class='{0}'><td>{1}</td><td><b>{2}</b></td><td>{3}</td><td>{4}</td></tr>".format(cls, pid, pname, cat.upper(), ppath or "Системный")

            html_content = (
                "<!DOCTYPE html><html lang='ru'><head><meta charset='utf-8'><title>Отчёт SysHelper Ultimate</title><style>"
                "body{{font-family:Tahoma,Arial,sans-serif;background:#F0F2F5;margin:20px}}.container{{max-width:960px;margin:auto;background:#fff;padding:25px;border:1px solid #ccc}}"
                ".header{{background:#0054E3;color:#fff;padding:15px}}.summary{{display:flex;gap:15px;margin:15px 0}}.card{{flex:1;background:#F8F9FA;border:1px solid #DDD;padding:10px}}"
                "table{{width:100%;border-collapse:collapse;font-size:12px;margin-top:8px}}th,td{{border:1px solid #DDD;padding:6px;text-align:left}}th{{background:#ECE9D8}}"
                ".row-system{{background:#FFEBEE;color:#8B0000}}.row-normal{{background:#E8F5E9;color:#1B5E20}}.row-suspect{{background:#FFF8E1;color:#8D4004;font-weight:bold}}"
                "</style></head><body><div class='container'><div class='header'><h2>Отчёт аудита безопасности — SysHelper Ultimate</h2><p>{rtime}</p></div>"
                "<div class='summary'><div class='card'><b>ОС:</b> {os}</div><div class='card'><b>ПК:</b> {pc}</div><div class='card'><b>Щит:</b> {shield}</div><div class='card'><b>Угроз:</b> {suspects}</div></div>"
                "<h3>1. Журнал действий</h3><table><tr><th>Время</th><th>Тип</th><th>Событие</th></tr>{events}</table>"
                "<h3>2. Автозагрузка</h3><table><tr><th>Раздел</th><th>Имя</th><th>Путь</th></tr>{startup}</table>"
                "<h3>3. Процессы</h3><table><tr><th>PID</th><th>Процесс</th><th>Статус</th><th>Путь</th></tr>{procs}</table></div></body></html>"
            ).format(rtime=report_time, os=self.os_name, pc=self.pc_name, shield=shield_str, suspects=suspect_count, events=events_rows, startup=startup_rows, procs=proc_rows)

            with open(html_path, "w", encoding="utf-8") as f: f.write(html_content)
            self.set_status("Отчёт сохранён: SysHelper_Report_{0}.html".format(stamp))
            webbrowser.open("file:///" + html_path.replace("\\", "/"))
            messagebox.showinfo("Отчёт сформирован", "Файлы сохранены:\n1. {0}\n2. {1}".format(os.path.basename(html_path), os.path.basename(txt_path)))
        except Exception as e:
            messagebox.showerror("Ошибка HTML", str(e))

if __name__ == "__main__":
    try:
        check_admin_modern_windows()
        root = tk.Tk()
        app = SystemUnlockerApp(root)
        root.mainloop()
    except Exception:
        import traceback
        with open("syshelper_crash.txt", "w") as f: f.write(traceback.format_exc())
