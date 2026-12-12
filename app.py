"""BuilderMaster 建筑导入工具（桌面版）

拖入或选择建筑文件 -> 解析预览 -> 一键写进存档的 resources/BuilderMaster/build，
省掉手动挪文件那一步。纯本地运行，不联网、不需要登录任何账号。

命令行模式：
    BuilderMasterImporter.exe --cli <建筑文件> --save <存档根目录> [--name 名字]
"""

import json
import os
import sys
import traceback

import core

APP_NAME = "BuilderMaster 建筑导入工具"
APP_VER = "1.0"
CONFIG_NAME = "bm_importer_config.json"

BG = "#0d0e12"
CARD = "#15171d"
LINE = "#262a33"
FG = "#e9e9ee"
SUB = "#9a9aa4"
DIM = "#6b6b76"
ACCENT = "#ffffff"

COLOR_RULES = [
    ("water", (58, 110, 200)), ("lava", (220, 110, 30)), ("glass", (176, 208, 214)),
    ("leaves", (66, 128, 62)), ("grass_block", (104, 156, 78)), ("dirt", (134, 96, 67)),
    ("sand", (222, 208, 158)), ("gravel", (136, 130, 127)), ("stone_brick", (122, 122, 120)),
    ("cobblestone", (128, 128, 126)), ("stone", (140, 140, 138)), ("deepslate", (80, 80, 84)),
    ("brick", (150, 80, 66)), ("terracotta", (152, 94, 67)), ("concrete", (150, 150, 150)),
    ("wool", (222, 222, 216)), ("planks", (166, 130, 78)), ("log", (120, 90, 58)),
    ("_wood", (140, 105, 70)), ("fence", (150, 116, 74)), ("glowstone", (228, 190, 110)),
    ("lantern", (214, 178, 108)), ("copper", (184, 116, 92)), ("iron", (196, 196, 200)),
    ("gold", (228, 196, 96)), ("diamond", (130, 220, 214)), ("emerald", (86, 200, 122)),
    ("netherrack", (130, 66, 66)), ("quartz", (230, 228, 220)), ("snow", (238, 242, 246)),
    ("ice", (166, 208, 236)), ("obsidian", (38, 32, 56)), ("bedrock", (72, 72, 76)),
    ("pumpkin", (206, 138, 48)), ("hay", (204, 176, 72)), ("clay", (158, 164, 176)),
]


def block_color(block_id):
    name = str(block_id).replace("minecraft:", "")
    for key, rgb in COLOR_RULES:
        if key in name:
            h = 0
            for ch in name:
                h = (h * 31 + ord(ch)) & 0xFFFFFF
            j = (h >> 3) % 17 - 8
            return tuple(max(0, min(255, c + j)) for c in rgb)
    h = 0
    for ch in name:
        h = (h * 31 + ord(ch)) & 0xFFFFFF
    hue = h % 360
    sat, lig = 0.42, 0.52
    import colorsys
    r, g, b = colorsys.hls_to_rgb(hue / 360.0, lig, sat)
    return (int(r * 255), int(g * 255), int(b * 255))


def load_config():
    path = os.path.join(os.path.dirname(os.path.abspath(sys.argv[0])), CONFIG_NAME)
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh), path
    except Exception:
        return {}, path


def save_config(cfg, path):
    try:
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(cfg, fh, ensure_ascii=False, indent=2)
    except Exception:
        pass


def find_save_dirs():
    """在常见位置找带 resources 的存档目录。"""
    found = []
    roots = []
    home = os.path.expanduser("~")
    if os.name == "nt":
        la = os.environ.get("LOCALAPPDATA", "")
        ad = os.environ.get("APPDATA", "")
        for base in (la, ad, os.path.join(home, "Documents"), os.path.join(home, "Desktop")):
            if base and os.path.isdir(base):
                roots.append(base)
        for letter in "DEFGH":
            d = letter + ":\\"
            if os.path.isdir(d):
                roots.append(d)
    else:
        roots += [home, "/sdcard", "/storage/emulated/0", os.path.join(home, "Documents")]
    seen = set()
    for root in roots:
        depth_limit = 3 if root.endswith(":\\\\") or root == "/" else 5
        for cur, dirs, _files in os.walk(root):
            if cur.count(os.sep) - root.count(os.sep) > depth_limit:
                dirs[:] = []
                continue
            dirs[:] = [d for d in dirs if not d.startswith(".") and d not in
                       ("Windows", "Program Files", "Program Files (x86)", "$Recycle.Bin", "node_modules")]
            if "resources" in dirs and os.path.isdir(os.path.join(cur, "resources", "script")):
                key = os.path.normcase(cur)
                if key not in seen:
                    seen.add(key)
                    found.append(cur)
            if len(found) >= 40:
                return found
    return found


# ---------------------------------------------------------------- CLI


def run_cli(argv):
    args = {}
    i = 0
    while i < len(argv):
        a = argv[i]
        if a.startswith("--"):
            key = a[2:]
            val = argv[i + 1] if i + 1 < len(argv) and not argv[i + 1].startswith("--") else "1"
            args[key] = val
            i += 2 if val != "1" else 1
        else:
            i += 1
    src = args.get("cli")
    save = args.get("save")
    if not src or not save:
        print(__doc__)
        return 2
    name = args.get("name") or os.path.splitext(os.path.basename(src))[0]
    with open(src, "rb") as fh:
        data = fh.read()
    fmt, model = core.parse_bytes(os.path.basename(src), data)
    bp = core.to_blueprint(model, name)
    if not bp["blocks"]:
        print("解析结果为空")
        return 1
    out_dir = os.path.join(save, "resources", "BuilderMaster", "build")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, name + ".json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(bp, fh, ensure_ascii=False)
    print("格式: %s" % fmt)
    print("尺寸: %sx%sx%s" % tuple(bp["size"]))
    print("方块: %d  调色板: %d" % (bp["stats"]["blocks"], bp["stats"]["palette"]))
    print("已写入: %s" % out)
    return 0


# ---------------------------------------------------------------- GUI


def run_gui():
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    cfg, cfg_path = load_config()
    state = {"bp": None, "fmt": "", "file": "", "canvas_data": None}

    root = tk.Tk()
    root.title("%s v%s" % (APP_NAME, APP_VER))
    root.geometry("980x700")
    root.minsize(860, 620)
    root.configure(bg=BG)

    style = ttk.Style()
    try:
        style.theme_use("clam")
    except Exception:
        pass
    style.configure("TFrame", background=BG)
    style.configure("Card.TFrame", background=CARD)
    style.configure("TLabel", background=BG, foreground=FG, font=("Microsoft YaHei UI", 10))
    style.configure("Sub.TLabel", background=BG, foreground=SUB, font=("Microsoft YaHei UI", 9))
    style.configure("Dim.TLabel", background=CARD, foreground=DIM, font=("Microsoft YaHei UI", 9))
    style.configure("Body.TLabel", background=CARD, foreground=FG, font=("Microsoft YaHei UI", 9))
    style.configure("H.TLabel", background=BG, foreground=FG, font=("Microsoft YaHei UI", 13, "bold"))
    style.configure("TButton", font=("Microsoft YaHei UI", 9), padding=(12, 7))
    style.configure("Accent.TButton", font=("Microsoft YaHei UI", 9, "bold"), padding=(12, 7))
    style.configure("TEntry", fieldbackground="#0b0c10", foreground=FG, insertcolor=FG, padding=6)
    style.configure("Horizontal.TProgressbar", background="#ffffff", troughcolor="#1b1e24")

    # 顶部
    head = ttk.Frame(root, padding=(20, 16, 20, 8))
    head.pack(fill="x")
    ttk.Label(head, text=APP_NAME, style="H.TLabel").pack(anchor="w")
    ttk.Label(head, text="选建筑文件，解析后直接写进存档的 build 目录，游戏里打开 BuilderMaster 就能导入",
              style="Sub.TLabel").pack(anchor="w", pady=(4, 0))

    body = ttk.Frame(root, padding=(20, 8, 20, 16))
    body.pack(fill="both", expand=True)
    body.columnconfigure(0, weight=3, minsize=420)
    body.columnconfigure(1, weight=2, minsize=300)
    body.rowconfigure(1, weight=1)

    # 存档目录
    savecard = ttk.Frame(body, style="Card.TFrame", padding=12)
    savecard.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
    savecard.columnconfigure(1, weight=1)
    ttk.Label(savecard, text="存档目录", style="Body.TLabel").grid(row=0, column=0, sticky="w")
    save_var = tk.StringVar(value=cfg.get("save_dir", ""))
    save_entry = ttk.Entry(savecard, textvariable=save_var)
    save_entry.grid(row=0, column=1, sticky="ew", padx=8)

    def pick_save():
        d = filedialog.askdirectory(title="选择存档根目录（里面应有 resources 文件夹）")
        if d:
            save_var.set(d)
            cfg["save_dir"] = d
            save_config(cfg, cfg_path)
            check_save()

    def auto_find():
        log("正在扫描常见位置…")
        root.update_idletasks()
        found = find_save_dirs()
        if not found:
            log("没扫到，手动点“浏览”选一下存档目录吧")
            messagebox.showinfo(APP_NAME, "没找到存档目录，请手动选择。\n\n提示：存档根目录里应该有一个 resources 文件夹。")
            return
        save_var.set(found[0])
        cfg["save_dir"] = found[0]
        save_config(cfg, cfg_path)
        check_save()
        log("找到 %d 个候选，已选第一个：%s" % (len(found), found[0]))
        if len(found) > 1:
            log("其他候选：" + "；".join(found[1:4]))

    def check_save():
        d = save_var.get().strip()
        if not d:
            save_state.config(text="还没选存档", foreground=DIM)
            return False
        bd = os.path.join(d, "resources", "BuilderMaster", "build")
        if os.path.isdir(d):
            save_state.config(text="✔ %s" % bd, foreground="#7ee0a3")
            return True
        save_state.config(text="路径不存在", foreground="#f08b8b")
        return False

    ttk.Button(savecard, text="浏览", command=pick_save).grid(row=0, column=2)
    ttk.Button(savecard, text="自动查找", command=auto_find).grid(row=0, column=3, padx=(6, 0))
    save_state = ttk.Label(savecard, text="", style="Dim.TLabel")
    save_state.grid(row=1, column=0, columnspan=4, sticky="w", pady=(6, 0))

    # 左：文件 + 预览
    left = ttk.Frame(body)
    left.grid(row=1, column=0, sticky="nsew", padx=(0, 10))
    left.rowconfigure(2, weight=1)
    left.columnconfigure(0, weight=1)

    filecard = ttk.Frame(left, style="Card.TFrame", padding=12)
    filecard.grid(row=0, column=0, sticky="ew")
    filecard.columnconfigure(0, weight=1)
    file_var = tk.StringVar(value="")
    ttk.Entry(filecard, textvariable=file_var, state="readonly").grid(row=0, column=0, columnspan=3, sticky="ew")
    ttk.Label(filecard, text="支持 .schem / .schematic / .mcstructure / .litematic / .json",
              style="Dim.TLabel").grid(row=1, column=0, columnspan=3, sticky="w", pady=(6, 8))

    def pick_file():
        f = filedialog.askopenfilename(
            title="选择建筑文件",
            filetypes=[("建筑文件", "*.schem *.schematic *.mcstructure *.litematic *.json"),
                       ("所有文件", "*.*")])
        if f:
            file_var.set(f)
            analyze(f)

    ttk.Button(filecard, text="选择文件", command=pick_file).grid(row=2, column=0, sticky="w")
    ttk.Button(filecard, text="导出到别处…", command=lambda: export_to()).grid(row=2, column=2, sticky="e")

    infocard = ttk.Frame(left, style="Card.TFrame", padding=12)
    infocard.grid(row=1, column=0, sticky="ew", pady=10)
    info_var = tk.StringVar(value="选个文件，这里显示尺寸、方块数和调色板")
    ttk.Label(infocard, textvariable=info_var, style="Body.TLabel", wraplength=520, justify="left").pack(anchor="w")

    pvcard = ttk.Frame(left, style="Card.TFrame", padding=8)
    pvcard.grid(row=2, column=0, sticky="nsew")
    canvas = tk.Canvas(pvcard, bg="#0b0d12", highlightthickness=0, height=300)
    canvas.pack(fill="both", expand=True)

    # 右：名字 + 操作 + 日志
    right = ttk.Frame(body)
    right.grid(row=1, column=1, sticky="nsew")
    right.rowconfigure(3, weight=1)
    right.columnconfigure(0, weight=1)

    namecard = ttk.Frame(right, style="Card.TFrame", padding=12)
    namecard.grid(row=0, column=0, sticky="ew")
    namecard.columnconfigure(1, weight=1)
    ttk.Label(namecard, text="导入名字", style="Body.TLabel").grid(row=0, column=0, sticky="w")
    name_var = tk.StringVar(value="")
    ttk.Entry(namecard, textvariable=name_var).grid(row=0, column=1, sticky="ew", padx=8)

    def do_import():
        if not state["bp"]:
            messagebox.showinfo(APP_NAME, "先选一个建筑文件")
            return
        if not check_save():
            messagebox.showwarning(APP_NAME, "存档目录不对，先选对再导入")
            return
        name = (name_var.get() or "未命名").strip()
        for ch in '\\/:*?"<>|':
            name = name.replace(ch, "_")
        bp = dict(state["bp"])
        bp["name"] = name
        out_dir = os.path.join(save_var.get(), "resources", "BuilderMaster", "build")
        os.makedirs(out_dir, exist_ok=True)
        out = os.path.join(out_dir, name + ".json")
        try:
            text = json.dumps(bp, ensure_ascii=False)
            with open(out, "w", encoding="utf-8") as fh:
                fh.write(text)
        except Exception as exc:
            log("写入失败：%s" % exc)
            messagebox.showerror(APP_NAME, "写入失败：%s" % exc)
            return
        log("已写入 %s.json（%d 块，%.1f KB）" % (name, bp["stats"]["blocks"], len(text) / 1024.0))
        log("去游戏里：BuilderMaster 面板 → 导入 → 选「%s」" % name)

    ttk.Button(right, text="写进存档 build", style="Accent.TButton", command=do_import).grid(row=1, column=0, sticky="ew", pady=8)

    logcard = ttk.Frame(right, style="Card.TFrame", padding=10)
    logcard.grid(row=3, column=0, sticky="nsew")
    logcard.rowconfigure(0, weight=1)
    logcard.columnconfigure(0, weight=1)
    logbox = tk.Text(logcard, bg="#0b0c10", fg=SUB, insertbackground=FG, relief="flat",
                     font=("Consolas", 9), wrap="word", height=14)
    logbox.grid(row=0, column=0, sticky="nsew")
    sb = ttk.Scrollbar(logcard, orient="vertical", command=logbox.yview)
    sb.grid(row=0, column=1, sticky="ns")
    logbox.configure(yscrollcommand=sb.set)

    def log(text):
        logbox.insert("end", text + "\n")
        logbox.see("end")

    # 预览绘制
    def draw_preview(bp):
        canvas.delete("all")
        w = max(canvas.winfo_width(), 300)
        h = max(canvas.winfo_height(), 240)
        blocks = bp["blocks"]
        palette = bp["palette"]
        if not blocks:
            return
        step = max(1, len(blocks) // 12000)
        sample = blocks[::step]
        sx, sy, sz = [max(1, v) for v in bp["size"]]
        tw = min(26, max(2, int((w - 30) / (sx + sz + 1))))
        hh = max(1, tw // 2)
        scale_y = min(1.0, (h - 40) / max(1, sy * hh))
        ox = w / 2 - (sx - sz) * tw / 2
        oy = h - 18

        def project(x, y, z):
            return (ox + (x - z) * tw / 2.0, oy - (x + z) * tw / 4.0 - y * hh * scale_y)

        sample.sort(key=lambda b: b[0] + b[2] + b[1] * 0.4)
        for b in sample:
            if b[3] >= len(palette):
                continue
            col = block_color(palette[b[3]]["id"])
            top = project(b[0], b[1] + 1, b[2])
            hm, vm = tw / 2.0, tw / 4.0
            # 顶面
            canvas.create_polygon(top[0], top[1], top[0] + hm, top[1] + vm,
                                  top[0], top[1] + vm * 2, top[0] - hm, top[1] + vm,
                                  fill=_hex(_shade(col, 1.12)), outline="")
            # 左面
            canvas.create_polygon(top[0] - hm, top[1] + vm, top[0], top[1] + vm * 2,
                                  top[0], top[1] + vm * 2 + hh * scale_y,
                                  top[0] - hm, top[1] + vm + hh * scale_y,
                                  fill=_hex(_shade(col, 0.75)), outline="")
            # 右面
            canvas.create_polygon(top[0] + hm, top[1] + vm, top[0], top[1] + vm * 2,
                                  top[0], top[1] + vm * 2 + hh * scale_y,
                                  top[0] + hm, top[1] + vm + hh * scale_y,
                                  fill=_hex(_shade(col, 0.6)), outline="")
        if step > 1:
            canvas.create_text(8, h - 8, anchor="sw", text="预览为抽样显示（1/%d）" % step,
                               fill="#8b8b95", font=("Microsoft YaHei UI", 8))

    def analyze(path):
        fn = os.path.basename(path)
        log("读取 %s …" % fn)
        try:
            with open(path, "rb") as fh:
                data = fh.read()
            fmt, model = core.parse_bytes(fn, data)
            bp = core.to_blueprint(model, os.path.splitext(fn)[0])
        except Exception as exc:
            log("解析失败：%s" % exc)
            messagebox.showerror(APP_NAME, "解析失败：%s" % exc)
            return
        if not bp["blocks"]:
            log("解析出来是空的，检查一下选区是不是只有空气")
            return
        state["bp"] = bp
        state["fmt"] = fmt
        info_var.set("格式 %s ｜ 尺寸 %d×%d×%d ｜ 方块 %d ｜ 调色板 %d ｜ 原文件 %.1f KB%s" % (
            fmt, bp["size"][0], bp["size"][1], bp["size"][2], bp["stats"]["blocks"],
            bp["stats"]["palette"], len(data) / 1024.0,
            "｜未识别 %d 块" % bp["stats"]["unsupported"] if bp["stats"]["unsupported"] else ""))
        name_var.set(os.path.splitext(fn)[0])
        draw_preview(bp)
        log("解析完成：%s，%d 块" % (fmt, bp["stats"]["blocks"]))

    def export_to():
        if not state["bp"]:
            messagebox.showinfo(APP_NAME, "先选一个建筑文件")
            return
        f = filedialog.asksaveasfilename(defaultextension=".json", initialfile=(name_var.get() or "build") + ".json",
                                         filetypes=[("BuilderMaster 蓝图", "*.json")])
        if not f:
            return
        try:
            with open(f, "w", encoding="utf-8") as fh:
                json.dump(state["bp"], fh, ensure_ascii=False)
            log("已导出到 %s" % f)
        except Exception as exc:
            log("导出失败：%s" % exc)

    def on_resize(_evt=None):
        if state["bp"]:
            draw_preview(state["bp"])

    canvas.bind("<Configure>", on_resize)

    # 底部状态条
    ttk.Label(root, text="纯本地运行 · 不联网 · 不收集任何信息 · v%s" % APP_VER,
              style="Sub.TLabel", padding=(20, 0, 20, 10)).pack(fill="x")

    check_save()
    log("就绪。先选存档目录（点“自动查找”或“浏览”），再选建筑文件。")
    if cfg.get("save_dir"):
        log("上次用的存档：%s" % cfg["save_dir"])

    root.mainloop()


def _shade(col, k):
    return tuple(max(0, min(255, int(c * k))) for c in col)


def _hex(col):
    return "#%02x%02x%02x" % col


def main():
    argv = sys.argv[1:]
    if any(a.startswith("--cli") for a in argv):
        try:
            return run_cli(argv)
        except Exception:
            traceback.print_exc()
            return 1
    try:
        return run_gui()
    except Exception:
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main() or 0)