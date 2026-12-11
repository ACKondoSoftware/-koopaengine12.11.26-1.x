#!/usr/bin/env python3
"""
Koopa Engine 0.1 (koopaengine0.1.py)
Single-file Mario Worker style engine & level editor (FILES = False).
Features:
- Pure Python standard library + Tkinter (60 FPS target, zero external assets)
- Native .kengine JSON level format (Save / Load / Built-in Presets)
- Content Packs: All-Stars, 3D Land, 3D World, SMB1, SMB3, SMW (distinct palettes & movement perks)
- Bilingual English / 中文 interface toggle
- UI Theme Switcher: Dark Mode, Blue Mode, and System Mode (auto OS dark/light detection)
- Live tile editor + Play mode (Goombas, kickable Koopa shells, ? blocks, springs, flagpole)
- Thunder Engine base physics (Mario Forever: Community Edition feel); Koopa Classic kept as an option
"""

import json
import math
import os
import pathlib
import subprocess
import sys
import tkinter as tk
from tkinter import filedialog, messagebox

APP_TITLE = "ac kondos's koopa engine 0.1 [c] ac kondo 1999-2026 nintendo [c] 1985-2026"
FILES = False  # Zero external sprites, audio files, or SMBX clutter

# UI Theme Palettes: Dark, Blue, and System (resolves to Dark or Light)
THEME_MODES = ("Dark", "Blue", "System")

THEMES = {
    "Dark": {
        "root_bg": "#111827",
        "top_bg": "#1f2937",
        "palette_bg": "#0f172a",
        "bottom_bg": "#111827",
        "btn_bg": "#000000",
        "btn_active_bg": "#000000",
        "text": "#3b9cff",
        "text_active": "#9fd0ff",
        "hud_bg": "#0f172a",
        "hud_outline": "#38bdf8",
        "hud_text": "#f8fafc",
        "banner_bg": "#090d16",
    },
    "Blue": {
        "root_bg": "#0a1d4a",
        "top_bg": "#102a6b",
        "palette_bg": "#08173d",
        "bottom_bg": "#0a1d4a",
        "btn_bg": "#0d3b8e",
        "btn_active_bg": "#1d4ed8",
        "text": "#bae6fd",
        "text_active": "#ffffff",
        "hud_bg": "#0b2559",
        "hud_outline": "#60a5fa",
        "hud_text": "#f0f9ff",
        "banner_bg": "#071840",
    },
    "Light": {
        "root_bg": "#f1f5f9",
        "top_bg": "#e2e8f0",
        "palette_bg": "#cbd5e1",
        "bottom_bg": "#e2e8f0",
        "btn_bg": "#ffffff",
        "btn_active_bg": "#dbeafe",
        "text": "#0f172a",
        "text_active": "#1d4ed8",
        "hud_bg": "#ffffff",
        "hud_outline": "#2563eb",
        "hud_text": "#0f172a",
        "banner_bg": "#f8fafc",
    },
}


def detect_system_dark() -> bool:
    """Detect OS dark mode on macOS, Windows, or Linux (falls back to True/Dark)."""
    try:
        if sys.platform == "darwin":
            res = subprocess.run(
                ["defaults", "read", "-g", "AppleInterfaceStyle"],
                capture_output=True, text=True, timeout=1
            )
            return "dark" in res.stdout.lower()
        if sys.platform == "win32":
            import winreg
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
            )
            val, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
            winreg.CloseKey(key)
            return val == 0
        # Linux / X11 / Wayland best-effort check
        gtk_theme = os.environ.get("GTK_THEME", "").lower()
        if "dark" in gtk_theme:
            return True
        res = subprocess.run(
            ["gsettings", "get", "org.gnome.desktop.interface", "color-scheme"],
            capture_output=True, text=True, timeout=1
        )
        if res.returncode == 0:
            return "dark" in res.stdout.lower()
    except Exception:
        pass
    return True


TILE = 32
COLS = 64
ROWS = 16
VIEW_W = 960
VIEW_H = ROWS * TILE  # 512
FPS_MS = 16  # ~60 FPS

# Thunder Engine base physics (the Godot Mario Forever engine behind Mario Forever: Community Edition).
# Values ported from Thunder Engine's PlayerConfig, GravityBody2D, EnemyAttacked, springboard and enemy
# scenes (BSD 2-Clause, (c) 2022 Thunder Engine Contributors). Units are px/s and px/s^2 on 32 px tiles,
# integrated per engine tick so they keep their real-time meaning at this engine's ~60 FPS.
THUNDER_DT = FPS_MS / 1000.0
THUNDER = {
    "walk_initial_speed": 50.0,
    "walk_acceleration": 312.5,
    "walk_deceleration": 312.5,
    "walk_turning_acce": 1250.0,
    "walk_max_walking_speed": 212.5,
    "walk_max_running_speed": 350.0,
    "jump_speed": 700.0,
    "jump_buff_static": 1000.0,
    "jump_buff_dynamic": 1250.0,
    "jump_coyote_time_sec": 0.05,
    "gravity": 2500.0,
    "max_falling_speed": 500.0,
    "stomp_jump_min": 450.0,
    "stomp_jump_max": 700.0,
    "spring_jump_min": 550.0,
    "spring_jump_max": 975.0,
    "enemy_walk_speed": 50.0,
    "enemy_gravity_scale": 0.5,
    "enemy_max_falling_speed": 625.0,
    "shell_speed": 350.0,
}
PHYSICS_MODES = ("Thunder", "Koopa Classic")

# Tile IDs
EMPTY = 0
GROUND = 1
BRICK = 2
QUESTION = 3
USED = 4
HARD = 5
PIPE_L = 6
PIPE_R = 7
COIN = 8
SPRING = 9
SPIKE = 10
FLAG = 11
SPAWN = 12
GOOMBA_TILE = 13
KOOPA_TILE = 14
CLOUD_BLOCK = 15

PACKS = {
    "All-Stars": {
        "sky": "#5c94fc",
        "sky_bottom": "#9cc4ff",
        "hill": "#2fa84f",
        "ground_top": "#43b047",
        "ground_fill": "#c84c0c",
        "brick": "#b84418",
        "brick_mortar": "#f8b888",
        "question": "#f8b800",
        "question_dot": "#7c2c00",
        "hard": "#788898",
        "pipe": "#00a800",
        "pipe_hi": "#80d010",
        "player_cap": "#e52521",
        "player_shirt": "#2048d8",
        "gravity": 0.56,
        "jump": -11.4,
        "perk_en": "Classic 16-bit physics & crisp bounce",
        "perk_zh": "经典16位手感与清脆跳跃",
    },
    "3D Land": {
        "sky": "#6ec6ff",
        "sky_bottom": "#d8f1ff",
        "hill": "#66bb6a",
        "ground_top": "#7cb342",
        "ground_fill": "#a1683a",
        "brick": "#d97724",
        "brick_mortar": "#ffe0b2",
        "question": "#ffca28",
        "question_dot": "#5d4037",
        "hard": "#90a4ae",
        "pipe": "#2e7d32",
        "pipe_hi": "#a5d6a7",
        "player_cap": "#d32f2f",
        "player_shirt": "#1565c0",
        "gravity": 0.52,
        "jump": -11.6,
        "perk_en": "Tanooki float: hold Jump in air to glide slowly",
        "perk_zh": "狸猫滑翔：空中按住跳跃缓慢飘落",
    },
    "3D World": {
        "sky": "#4aa3ff",
        "sky_bottom": "#b8e4ff",
        "hill": "#4db6ac",
        "ground_top": "#26a69a",
        "ground_fill": "#8d6e63",
        "brick": "#e65100",
        "brick_mortar": "#ffcc80",
        "question": "#ffd54f",
        "question_dot": "#4e342e",
        "hard": "#78909c",
        "pipe": "#00897b",
        "pipe_hi": "#80cbc4",
        "player_cap": "#f9a825",  # Super Bell / Cat Mario gold accent
        "player_shirt": "#e53935",
        "gravity": 0.54,
        "jump": -11.8,
        "perk_en": "Cat Bell perk: press Up/Jump on a wall to scramble up!",
        "perk_zh": "猫咪铃铛：贴墙按跳跃键可向上攀爬！",
    },
    "SMB1": {
        "sky": "#5c94fc",
        "sky_bottom": "#7ca8fc",
        "hill": "#00a800",
        "ground_top": "#fcbcb0",
        "ground_fill": "#c84c0c",
        "brick": "#c84c0c",
        "brick_mortar": "#000000",
        "question": "#fc9838",
        "question_dot": "#7c0800",
        "hard": "#9c4a00",
        "pipe": "#00a800",
        "pipe_hi": "#b8f818",
        "player_cap": "#b13425",
        "player_shirt": "#6a6b04",
        "gravity": 0.60,
        "jump": -11.8,
        "perk_en": "NES 1985 original: pure run & jump, no tricks",
        "perk_zh": "1985红白机原版：纯粹的奔跑与跳跃",
    },
    "SMB3": {
        "sky": "#a4e4fc",
        "sky_bottom": "#d8f8f8",
        "hill": "#00a800",
        "ground_top": "#58d854",
        "ground_fill": "#d8a038",
        "brick": "#c06000",
        "brick_mortar": "#f0d0b0",
        "question": "#f8b800",
        "question_dot": "#a00000",
        "hard": "#c08850",
        "pipe": "#00a800",
        "pipe_hi": "#b8f818",
        "player_cap": "#d82800",
        "player_shirt": "#3c3c3c",
        "gravity": 0.55,
        "jump": -11.6,
        "perk_en": "Raccoon tail: hold Jump while falling to flutter down",
        "perk_zh": "浣熊尾巴：下落时按住跳跃缓缓飘落",
    },
    "SMW": {
        "sky": "#6898f8",
        "sky_bottom": "#c0e8f8",
        "hill": "#38b838",
        "ground_top": "#40c040",
        "ground_fill": "#c88848",
        "brick": "#e0a000",
        "brick_mortar": "#704000",
        "question": "#f8d800",
        "question_dot": "#202020",
        "hard": "#a07050",
        "pipe": "#18a020",
        "pipe_hi": "#88f888",
        "player_cap": "#e00000",
        "player_shirt": "#2040f8",
        "gravity": 0.50,
        "jump": -11.6,
        "perk_en": "Spin Jump: press X to spin - stomps any enemy, even Koopas",
        "perk_zh": "旋转跳：按 X 旋转跳跃，可踩扁任何敌人",
    },
}

LANG = {
    "en": {
        "mode_edit": "Mode: EDITOR (Tab to Play)",
        "mode_play": "Mode: PLAY (Tab to Edit)",
        "play_btn": "▶ Play",
        "edit_btn": "✎ Edit",
        "save_btn": "💾 Save .kengine",
        "load_btn": "📂 Load .kengine",
        "preset_btn": "★ Preset Stage",
        "clear_btn": "🗑 Clear",
        "lang_btn": "中文 / EN",
        "pack_lbl": "Pack:",
        "phys_lbl": "Physics:",
        "theme_lbl": "Theme:",
        "tools": [
            (GROUND, "1:Ground"),
            (BRICK, "2:Brick"),
            (QUESTION, "3:? Block"),
            (HARD, "4:Stone"),
            (PIPE_L, "5:Pipe"),
            (COIN, "6:Coin"),
            (SPRING, "7:Spring"),
            (SPIKE, "8:Spike"),
            (GOOMBA_TILE, "9:Goomba"),
            (KOOPA_TILE, "0:Koopa"),
            (SPAWN, "S:Spawn"),
            (FLAG, "F:Goal"),
            (EMPTY, "E:Erase"),
        ],
        "controls": "Editor: L-Click Place · R-Click Erase · ←/→ Scroll | Play: A/D or ←/→ Move · W/Space/Z Jump · Shift Dash · X Spin (SMW) · R Reset",
        "win": "COURSE CLEAR! Koopa Engine .kengine Stage Complete!",
        "dead": "OUCH! Press R or click Edit to tweak the stage.",
    },
    "zh": {
        "mode_edit": "模式：关卡编辑 (按 Tab 试玩)",
        "mode_play": "模式：正在游玩 (按 Tab 编辑)",
        "play_btn": "▶ 开始游玩",
        "edit_btn": "✎ 返回编辑",
        "save_btn": "💾 保存 .kengine",
        "load_btn": "📂 读取 .kengine",
        "preset_btn": "★ 示例关卡",
        "clear_btn": "🗑 清空",
        "lang_btn": "EN / 中文",
        "pack_lbl": "扩展包:",
        "phys_lbl": "物理:",
        "theme_lbl": "主题:",
        "tools": [
            (GROUND, "1:地面"),
            (BRICK, "2:砖块"),
            (QUESTION, "3:问号块"),
            (HARD, "4:坚硬块"),
            (PIPE_L, "5:水管"),
            (COIN, "6:金币"),
            (SPRING, "7:弹簧"),
            (SPIKE, "8:尖刺"),
            (GOOMBA_TILE, "9:板栗仔"),
            (KOOPA_TILE, "0:慢慢龟"),
            (SPAWN, "S:起点"),
            (FLAG, "F:终点旗"),
            (EMPTY, "E:橡皮擦"),
        ],
        "controls": "编辑: 左键放置 · 右键擦除 · ←/→ 卷动 | 游玩: A/D 或 ←/→ 移动 · W/空格/Z 跳跃 · Shift 加速 · X 旋转跳 (SMW) · R 重开",
        "win": "关卡通过！Koopa Engine (.kengine) 完美通关！",
        "dead": "失误了！按 R 重试或切换回编辑模式修改。",
    },
}

SOLID_TILES = {GROUND, BRICK, QUESTION, USED, HARD, PIPE_L, PIPE_R, CLOUD_BLOCK}


def blend_hex(a: str, b: str, t: float) -> str:
    """Mix two #RRGGBB colours (Tk has no alpha channel, so translucency is faked)."""
    ar, ag, ab = int(a[1:3], 16), int(a[3:5], 16), int(a[5:7], 16)
    br, bg, bb = int(b[1:3], 16), int(b[3:5], 16), int(b[5:7], 16)
    return "#%02x%02x%02x" % (
        round(ar + (br - ar) * t), round(ag + (bg - ag) * t), round(ab + (bb - ab) * t)
    )


def move_toward(value: float, target: float, step: float) -> float:
    """Godot's move_toward: approach target by at most step without overshooting."""
    if abs(target - value) <= step:
        return target
    return value + step if target > value else value - step


def make_preset_grid() -> list[list[int]]:
    grid = [[EMPTY for _ in range(COLS)] for _ in range(ROWS)]
    # Base floor with two pits
    for c in range(COLS):
        if c in (18, 19, 39, 40, 41):
            continue
        grid[ROWS - 1][c] = GROUND
        grid[ROWS - 2][c] = GROUND

    grid[ROWS - 3][3] = SPAWN

    # Classic opening block cluster
    for c in (10, 12, 14):
        grid[ROWS - 6][c] = BRICK
    grid[ROWS - 6][11] = QUESTION
    grid[ROWS - 6][13] = QUESTION
    grid[ROWS - 10][12] = QUESTION
    for c in (11, 12, 13):
        grid[ROWS - 7][c] = COIN

    # Pipe + Goomba patrol
    for r in (ROWS - 4, ROWS - 3):
        grid[r][22] = PIPE_L
        grid[r][23] = PIPE_R
    grid[ROWS - 3][15] = GOOMBA_TILE
    grid[ROWS - 3][26] = GOOMBA_TILE
    grid[ROWS - 3][31] = KOOPA_TILE

    # Spring + high coin arc
    grid[ROWS - 3][35] = SPRING
    for idx, c in enumerate(range(36, 43)):
        arc_r = ROWS - 8 - int(math.sin((idx / 6.0) * math.pi) * 3)
        grid[arc_r][c] = COIN

    # Staircase & 3D World wall-climb tower
    for step in range(4):
        for h in range(step + 1):
            grid[ROWS - 3 - h][46 + step] = HARD
    grid[ROWS - 3][52] = KOOPA_TILE
    grid[ROWS - 3][55] = SPIKE

    # Flagpole
    for r in range(ROWS - 9, ROWS - 2):
        grid[r][60] = FLAG
    grid[ROWS - 3][60] = HARD
    return grid


class Enemy:
    def __init__(self, kind: str, x: float, y: float):
        self.kind = kind  # "goomba", "koopa", "shell"
        self.x = x
        self.y = y
        self.w = 26
        self.h = 26
        self.vx = -1.25
        self.vy = 0.0
        self.alive = True
        self.shell_moving = False
        self.active = False  # Wakes up when it scrolls into view (Mario Forever style)
        self.kick_grace = 0  # Frames a freshly kicked shell can't hurt the kicker


class KoopaEngineApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.lang = "en"
        self.pack_name = "All-Stars"
        self.physics = "Thunder"  # Thunder Engine base; "Koopa Classic" keeps the original feel
        self.theme_mode = "Dark"  # "Dark", "Blue", or "System"
        self.mode = "edit"  # "edit" or "play"
        self.selected_tool = GROUND
        self.grid = make_preset_grid()
        self.camera_x = 0.0
        self.keys: set[str] = set()
        self.tick_count = 0

        # Player & runtime state
        self.px = 3 * TILE
        self.py = (ROWS - 3) * TILE
        self.pw = 24
        self.ph = 30
        self.vx = 0.0
        self.vy = 0.0
        self.on_ground = False
        self.jump_prev = False
        self.jumping = False
        self.coyote = 0.0
        self.on_wall = False
        self.spinning = False  # SMW spin jump in progress
        self.spin_prev = False
        self.facing = 1
        self.coins = 0
        self.score = 0
        self.banner_msg = ""
        self.banner_color = "#ffd54f"
        self.enemies: list[Enemy] = []
        self.particles: list[list] = []
        self.play_grid = [row[:] for row in self.grid]

        self._build_ui()
        self._bind_events()
        self._apply_theme()
        self._refresh_labels()
        self._loop()

    def _current_theme(self) -> dict:
        if self.theme_mode == "System":
            return THEMES["Dark" if detect_system_dark() else "Light"]
        return THEMES.get(self.theme_mode, THEMES["Dark"])

    def _build_ui(self):
        self.root.title(APP_TITLE)
        self.root.resizable(True, True)
        self.fullscreen = False
        self.view_scale = 1.0  # Logical 960x512 view -> real canvas pixels
        self.view_ox = 0.0
        self.view_oy = 0.0

        # Top control bar
        self.top_frame = tk.Frame(self.root, padx=8, pady=6)
        self.top_frame.pack(fill="x")

        self.mode_btn = tk.Button(
            self.top_frame, text="", command=self.toggle_mode,
            font=("Helvetica", 11, "bold"),
            relief="flat", padx=10, pady=4, cursor="hand2"
        )
        self.mode_btn.pack(side="left", padx=(0, 6))

        self.pack_lbl = tk.Label(self.top_frame, text="Pack:", font=("Helvetica", 10, "bold"))
        self.pack_lbl.pack(side="left", padx=(4, 2))

        self.pack_var = tk.StringVar(value=self.pack_name)
        self.pack_menu = tk.OptionMenu(self.top_frame, self.pack_var, *PACKS.keys(), command=self.change_pack)
        self.pack_menu.config(highlightthickness=0, relief="flat", font=("Helvetica", 10))
        self.pack_menu.pack(side="left", padx=(0, 8))

        self.phys_lbl = tk.Label(self.top_frame, text="Physics:", font=("Helvetica", 10, "bold"))
        self.phys_lbl.pack(side="left", padx=(4, 2))

        self.phys_var = tk.StringVar(value=self.physics)
        self.phys_menu = tk.OptionMenu(self.top_frame, self.phys_var, *PHYSICS_MODES, command=self.change_physics)
        self.phys_menu.config(highlightthickness=0, relief="flat", font=("Helvetica", 10))
        self.phys_menu.pack(side="left", padx=(0, 8))

        self.theme_lbl = tk.Label(self.top_frame, text="Theme:", font=("Helvetica", 10, "bold"))
        self.theme_lbl.pack(side="left", padx=(4, 2))

        self.theme_var = tk.StringVar(value=self.theme_mode)
        self.theme_menu = tk.OptionMenu(self.top_frame, self.theme_var, *THEME_MODES, command=self.change_theme)
        self.theme_menu.config(highlightthickness=0, relief="flat", font=("Helvetica", 10))
        self.theme_menu.pack(side="left", padx=(0, 8))

        self.save_btn = tk.Button(self.top_frame, text="", command=self.save_kengine, relief="flat", padx=8, pady=4)
        self.save_btn.pack(side="left", padx=2)

        self.load_btn = tk.Button(self.top_frame, text="", command=self.load_kengine, relief="flat", padx=8, pady=4)
        self.load_btn.pack(side="left", padx=2)

        self.preset_btn = tk.Button(self.top_frame, text="", command=self.load_preset, relief="flat", padx=8, pady=4)
        self.preset_btn.pack(side="left", padx=2)

        self.clear_btn = tk.Button(self.top_frame, text="", command=self.clear_stage, relief="flat", padx=8, pady=4)
        self.clear_btn.pack(side="left", padx=2)

        self.lang_btn = tk.Button(self.top_frame, text="", command=self.toggle_lang, font=("Helvetica", 10, "bold"), relief="flat", padx=8, pady=4)
        self.lang_btn.pack(side="right")

        # Palette toolbar
        self.palette_frame = tk.Frame(self.root, padx=6, pady=5)
        self.palette_frame.pack(fill="x")
        self.tool_buttons: dict[int, tk.Button] = {}
        for tid, _ in LANG["en"]["tools"]:
            btn = tk.Button(
                self.palette_frame,
                text="",
                command=lambda t=tid: self.select_tool(t),
                relief="flat",
                font=("Helvetica", 9, "bold"),
                padx=6,
                pady=3,
            )
            btn.pack(side="left", padx=2)
            self.tool_buttons[tid] = btn

        # Game / Editor Canvas
        self.canvas = tk.Canvas(
            self.root, width=VIEW_W, height=VIEW_H,
            bg=PACKS[self.pack_name]["sky"], highlightthickness=0
        )

        # Footer status bar (packed before the canvas so it survives any resize)
        self.bottom_frame = tk.Frame(self.root, padx=10, pady=6)
        self.bottom_frame.pack(side="bottom", fill="x")
        self.status_lbl = tk.Label(self.bottom_frame, text="", font=("Menlo", 10, "bold"))
        self.status_lbl.pack(side="left")
        self.perk_lbl = tk.Label(self.bottom_frame, text="", font=("Helvetica", 10))
        self.perk_lbl.pack(side="right")
        self.canvas.pack(fill="both", expand=True)
        self.canvas.focus_set()

        # Centre the window so its title bar never spawns under the OS menu bar
        self.root.update_idletasks()
        win_w = self.root.winfo_reqwidth()
        win_h = self.root.winfo_reqheight()
        pos_x = max(0, (self.root.winfo_screenwidth() - win_w) // 2)
        pos_y = max(40, (self.root.winfo_screenheight() - win_h) // 2)
        self.root.geometry(f"+{pos_x}+{pos_y}")

        # Then open maximised so the stage fills the screen (F11 = true fullscreen)
        try:
            self.root.state("zoomed")  # Windows / macOS
        except tk.TclError:
            try:
                self.root.attributes("-zoomed", True)  # X11 / Linux
            except tk.TclError:
                pass

    def _apply_theme(self):
        th = self._current_theme()
        self.root.configure(bg=th["root_bg"])
        self.top_frame.configure(bg=th["top_bg"])
        self.palette_frame.configure(bg=th["palette_bg"])
        self.bottom_frame.configure(bg=th["bottom_bg"])

        for lbl in (self.pack_lbl, self.phys_lbl, self.theme_lbl):
            lbl.configure(bg=th["top_bg"], fg=th["text"])
        self.status_lbl.configure(bg=th["bottom_bg"], fg=th["text"])
        self.perk_lbl.configure(bg=th["bottom_bg"], fg=th["text"])

        for btn in (self.mode_btn, self.save_btn, self.load_btn, self.preset_btn, self.clear_btn, self.lang_btn):
            btn.configure(
                bg=th["btn_bg"], fg=th["text"],
                activebackground=th["btn_active_bg"], activeforeground=th["text_active"]
            )

        for menu_widget in (self.pack_menu, self.phys_menu, self.theme_menu):
            menu_widget.configure(
                bg=th["btn_bg"], fg=th["text"],
                activebackground=th["btn_active_bg"], activeforeground=th["text_active"]
            )
            menu_widget["menu"].configure(
                bg=th["btn_bg"], fg=th["text"],
                activebackground=th["btn_active_bg"], activeforeground=th["text_active"]
            )

        for tid, btn in self.tool_buttons.items():
            active = tid == self.selected_tool
            btn.configure(
                bg=th["btn_active_bg"] if active else th["btn_bg"],
                fg=th["text_active"] if active else th["text"],
                activebackground=th["btn_active_bg"],
                activeforeground=th["text_active"],
            )

    def change_theme(self, name: str):
        self.theme_mode = name
        self._apply_theme()
        self._refresh_labels()
        self.canvas.focus_set()

    def toggle_fullscreen(self, on=None):
        self.fullscreen = (not self.fullscreen) if on is None else on
        self.root.attributes("-fullscreen", self.fullscreen)
        self.canvas.focus_set()

    def _to_view(self, x: float, y: float) -> tuple[float, float]:
        """Map real canvas pixels back into the logical 960x512 view."""
        return (x - self.view_ox) / self.view_scale, (y - self.view_oy) / self.view_scale

    def _bind_events(self):
        self.root.bind("<KeyPress>", self._on_key_down)
        self.root.bind("<KeyRelease>", self._on_key_up)
        self.canvas.bind("<Button-1>", self._on_canvas_left)
        self.canvas.bind("<B1-Motion>", self._on_canvas_left)
        self.canvas.bind("<Button-2>", self._on_canvas_right)
        self.canvas.bind("<B2-Motion>", self._on_canvas_right)
        self.canvas.bind("<Button-3>", self._on_canvas_right)
        self.canvas.bind("<B3-Motion>", self._on_canvas_right)

    def _refresh_labels(self):
        L = LANG[self.lang]
        th = self._current_theme()
        self.mode_btn.config(
            text=L["play_btn"] if self.mode == "edit" else L["edit_btn"],
        )
        self.pack_lbl.config(text=L["pack_lbl"])
        self.phys_lbl.config(text=L["phys_lbl"])
        self.theme_lbl.config(text=L["theme_lbl"])
        self.save_btn.config(text=L["save_btn"])
        self.load_btn.config(text=L["load_btn"])
        self.preset_btn.config(text=L["preset_btn"])
        self.clear_btn.config(text=L["clear_btn"])
        self.lang_btn.config(text=L["lang_btn"])

        for tid, label in L["tools"]:
            btn = self.tool_buttons[tid]
            active = tid == self.selected_tool
            btn.config(
                text=label,
                bg=th["btn_active_bg"] if active else th["btn_bg"],
                fg=th["text_active"] if active else th["text"],
                relief="sunken" if active else "flat",
                bd=2,
            )

        mode_str = L["mode_edit"] if self.mode == "edit" else L["mode_play"]
        self.status_lbl.config(text=f"{mode_str}  |  {L['controls']}")
        perk_key = "perk_en" if self.lang == "en" else "perk_zh"
        self.perk_lbl.config(text=f"[{self.pack_name}] {PACKS[self.pack_name][perk_key]}")

    def select_tool(self, tid: int):
        self.selected_tool = tid
        self._refresh_labels()

    def toggle_lang(self):
        self.lang = "zh" if self.lang == "en" else "en"
        self._refresh_labels()

    def change_pack(self, name: str):
        self.pack_name = name
        self._refresh_labels()

    def change_physics(self, name: str):
        self.physics = name
        if self.mode == "play":
            self.start_play()  # Restart so speeds from the other model never carry over
        self.canvas.focus_set()

    def toggle_mode(self):
        if self.mode == "edit":
            self.start_play()
        else:
            self.mode = "edit"
            self.banner_msg = ""
            self._refresh_labels()
        self.canvas.focus_set()  # Keep Space/Jump from re-firing a focused button

    def start_play(self):
        self.mode = "play"
        self.banner_msg = ""
        self.coins = 0
        self.score = 0
        self.enemies.clear()
        self.particles.clear()
        self.play_grid = [row[:] for row in self.grid]

        spawn_x, spawn_y = 3 * TILE, (ROWS - 3) * TILE
        for r in range(ROWS):
            for c in range(COLS):
                t = self.play_grid[r][c]
                if t == SPAWN:
                    spawn_x = c * TILE + 4
                    spawn_y = r * TILE + (TILE - self.ph)
                    self.play_grid[r][c] = EMPTY
                elif t == GOOMBA_TILE:
                    self.enemies.append(Enemy("goomba", c * TILE + 3, r * TILE + 6))
                    self.play_grid[r][c] = EMPTY
                elif t == KOOPA_TILE:
                    self.enemies.append(Enemy("koopa", c * TILE + 3, r * TILE + 4))
                    self.play_grid[r][c] = EMPTY

        if self.physics == "Thunder":
            for e in self.enemies:
                e.vx = -THUNDER["enemy_walk_speed"] * THUNDER_DT

        self.px, self.py = float(spawn_x), float(spawn_y)
        self.vx = 0.0
        self.vy = 0.0
        self.on_ground = False
        self.jump_prev = True  # Holding Jump through the reset must not auto-jump
        self.jumping = False
        self.coyote = 0.0
        self.on_wall = False
        self.spinning = False
        self.spin_prev = True  # Holding X through the reset must not auto-spin
        self.facing = 1
        self.camera_x = max(0.0, min(COLS * TILE - VIEW_W, self.px - VIEW_W * 0.35))
        self._refresh_labels()

    def load_preset(self):
        self.grid = make_preset_grid()
        if self.mode == "play":
            self.start_play()

    def clear_stage(self):
        self.grid = [[EMPTY for _ in range(COLS)] for _ in range(ROWS)]
        for c in range(COLS):
            self.grid[ROWS - 1][c] = GROUND
        self.grid[ROWS - 2][2] = SPAWN
        self.grid[ROWS - 2][COLS - 4] = FLAG
        if self.mode == "play":
            self.start_play()

    def save_kengine(self):
        path = filedialog.asksaveasfilename(
            title="Save Koopa Engine Level (.kengine)",
            defaultextension=".kengine",
            filetypes=[("Koopa Engine Level", "*.kengine"), ("JSON", "*.json")],
            initialfile="world1_1.kengine",
        )
        if not path:
            return
        payload = {
            "engine": "Koopa Engine",
            "version": "0.1",
            "pack": self.pack_name,
            "physics": self.physics,
            "theme": self.theme_mode,
            "cols": COLS,
            "rows": ROWS,
            "grid": self.grid,
        }
        pathlib.Path(path).write_text(json.dumps(payload, indent=2), encoding="utf-8")
        messagebox.showinfo("Koopa Engine", f"Saved .kengine level:\n{path}")

    def load_kengine(self):
        path = filedialog.askopenfilename(
            title="Open Koopa Engine Level (.kengine)",
            filetypes=[("Koopa Engine Level", "*.kengine"), ("JSON", "*.json"), ("All Files", "*.*")],
        )
        if not path:
            return
        try:
            data = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
            loaded = data["grid"]
            if len(loaded) != ROWS or any(len(row) != COLS for row in loaded):
                raise ValueError(f"Expected {ROWS}x{COLS} tile grid.")
            self.grid = [[int(v) for v in row] for row in loaded]
            if data.get("pack") in PACKS:
                self.pack_name = data["pack"]
                self.pack_var.set(self.pack_name)
            if data.get("physics") in PHYSICS_MODES:
                self.physics = data["physics"]
                self.phys_var.set(self.physics)
            if data.get("theme") in THEME_MODES:
                self.theme_mode = data["theme"]
                self.theme_var.set(self.theme_mode)
                self._apply_theme()
            if self.mode == "play":
                self.start_play()
            self._refresh_labels()
        except Exception as exc:
            messagebox.showerror("Koopa Engine", f"Failed to load .kengine file:\n{exc}")

    def _on_key_down(self, event):
        k = event.keysym.lower()
        if k == "tab":
            self.toggle_mode()
            return "break"
        if k == "f11":
            self.toggle_fullscreen()
            return "break"
        if k == "escape" and self.fullscreen:
            self.toggle_fullscreen(False)
            return "break"
        self.keys.add(k)

        if self.mode == "edit":
            num_map = {
                "1": GROUND, "2": BRICK, "3": QUESTION, "4": HARD,
                "5": PIPE_L, "6": COIN, "7": SPRING, "8": SPIKE,
                "9": GOOMBA_TILE, "0": KOOPA_TILE, "s": SPAWN,
                "f": FLAG, "e": EMPTY,
            }
            if k in num_map:
                self.select_tool(num_map[k])
        else:
            if k == "r":
                self.start_play()

    def _on_key_up(self, event):
        self.keys.discard(event.keysym.lower())

    def _place_at_pixel(self, x: int, y: int, tid: int):
        if self.mode != "edit":
            return
        c = int((x + self.camera_x) // TILE)
        r = int(y // TILE)
        if 0 <= r < ROWS and 0 <= c < COLS:
            if tid == SPAWN:
                for rr in range(ROWS):
                    for cc in range(COLS):
                        if self.grid[rr][cc] == SPAWN:
                            self.grid[rr][cc] = EMPTY
            # Never leave half a pipe behind when painting over one
            self._clear_pipe_partner(r, c)
            if tid == PIPE_L and c + 1 < COLS:
                self._clear_pipe_partner(r, c + 1)
                self.grid[r][c] = PIPE_L
                self.grid[r][c + 1] = PIPE_R
            else:
                self.grid[r][c] = tid

    def _clear_pipe_partner(self, r: int, c: int):
        t = self.grid[r][c]
        if t == PIPE_L and c + 1 < COLS and self.grid[r][c + 1] == PIPE_R:
            self.grid[r][c + 1] = EMPTY
        elif t == PIPE_R and c - 1 >= 0 and self.grid[r][c - 1] == PIPE_L:
            self.grid[r][c - 1] = EMPTY

    def _on_canvas_left(self, event):
        vx, vy = self._to_view(event.x, event.y)
        self._place_at_pixel(vx, vy, self.selected_tool)

    def _on_canvas_right(self, event):
        vx, vy = self._to_view(event.x, event.y)
        self._place_at_pixel(vx, vy, EMPTY)

    def _spawn_spark(self, x: float, y: float, color: str, text: str = ""):
        self.particles.append([x, y, 0.0, -2.2, 26, color, text])

    def _rects_overlap(self, ax, ay, aw, ah, bx, by, bw, bh) -> bool:
        return ax < bx + bw and ax + aw > bx and ay < by + bh and ay + ah > by

    def _tile_solid(self, grid, r: int, c: int) -> bool:
        if r < 0 or c < 0 or c >= COLS:
            return True
        if r >= ROWS:
            return False
        return grid[r][c] in SOLID_TILES

    def _bounce_speed(self, classic: float, lo_key: str, hi_key: str, jump_held: bool) -> float:
        """Stomp / spring launch: Thunder gives the high bounce while Jump is held."""
        if self.physics == "Thunder":
            return -(THUNDER[hi_key] if jump_held else THUNDER[lo_key]) * THUNDER_DT
        return classic

    def _shell_speed(self) -> float:
        return THUNDER["shell_speed"] * THUNDER_DT if self.physics == "Thunder" else 7.2

    def _thunder_motion(self, move_l: bool, move_r: bool, jump_held: bool, jump_pressed: bool, run: bool):
        """Thunder Engine player movement (player_physics_behavior.gd), stored back as px/frame."""
        T = THUNDER
        dt = THUNDER_DT
        sx = self.vx / dt
        sy = self.vy / dt
        lr = int(move_r) - int(move_l)

        # Walk: initial speed kick, acceleration to walk/run cap, harder deceleration when turning
        if lr == 0:
            sx = move_toward(sx, 0.0, T["walk_deceleration"] * dt)
        elif sx * lr < 0 and abs(sx) >= 1:
            sx = move_toward(sx, 0.0, T["walk_turning_acce"] * dt)
        else:
            self.facing = lr
            if abs(sx) < T["walk_initial_speed"]:
                sx = lr * T["walk_initial_speed"]
            top = T["walk_max_running_speed"] if run else T["walk_max_walking_speed"]
            sx = move_toward(sx, lr * top, T["walk_acceleration"] * dt)

        # Coyote time: a short grace window to jump after walking off a ledge
        if self.on_ground:
            self.coyote = T["jump_coyote_time_sec"]
        else:
            self.coyote = max(0.0, self.coyote - dt)

        # Jump: fixed launch, then holding Jump while rising pushes against gravity (the "buff")
        buff = T["jump_buff_dynamic"] if (abs(sx) > 50 and not self.on_wall) else T["jump_buff_static"]
        if jump_pressed and (self.on_ground or self.coyote > 0):
            sy = -(T["jump_speed"] + buff * dt * 0.5)
            self.coyote = 0.0
            self.on_ground = False
        elif jump_held and sy < 0:
            sy -= buff * dt

        grav = T["gravity"]
        if self.pack_name in ("3D Land", "SMB3") and jump_held and sy > 0:
            grav *= 0.38  # Tanooki slow glide / SMB3 raccoon tail
        sy = min(T["max_falling_speed"], sy + grav * dt)

        self.vx = sx * dt
        self.vy = sy * dt

    def _hit_block_from_below(self, grid, r: int, c: int):
        if not (0 <= r < ROWS and 0 <= c < COLS):
            return
        t = grid[r][c]
        if t == QUESTION:
            grid[r][c] = USED
            self.coins += 1
            self.score += 200
            self._spawn_spark(c * TILE + 8, r * TILE - 10, "#ffd54f", "+200")
        elif t == BRICK:
            grid[r][c] = EMPTY
            self.score += 50
            self._spawn_spark(c * TILE + 8, r * TILE, "#fb923c", "★")

    def _step_play(self):
        L = LANG[self.lang]
        if self.banner_msg:
            return

        pack = PACKS[self.pack_name]
        grid = self.play_grid

        move_l = "a" in self.keys or "left" in self.keys
        move_r = "d" in self.keys or "right" in self.keys
        jump_held = any(k in self.keys for k in ("w", "up", "space", "z"))
        dash = "shift_l" in self.keys or "shift_r" in self.keys

        # SMW spin jump: X launches a spin, and holding X counts as holding Jump
        spin_held = "x" in self.keys
        spin_pressed = spin_held and not self.spin_prev and self.pack_name == "SMW"
        self.spin_prev = spin_held
        if self.pack_name == "SMW":
            jump_held = jump_held or spin_held

        # Jump & Pack Perks (fires on the press, not every frame it's held)
        jump_pressed = (jump_held and not self.jump_prev) or spin_pressed
        self.jump_prev = jump_held
        vy_before = self.vy

        if self.physics == "Thunder":
            self._thunder_motion(move_l, move_r, jump_held, jump_pressed, dash)
        else:
            max_spd = 5.4 if dash else 3.7
            accel = 0.45 if self.on_ground else 0.30

            if move_l and not move_r:
                self.vx = max(-max_spd, self.vx - accel)
                self.facing = -1
            elif move_r and not move_l:
                self.vx = min(max_spd, self.vx + accel)
                self.facing = 1
            else:
                self.vx *= 0.80 if self.on_ground else 0.94
                if abs(self.vx) < 0.08:
                    self.vx = 0.0

            if jump_pressed and self.on_ground:
                self.vy = pack["jump"] - (0.7 if dash and abs(self.vx) > 4.2 else 0.0)
                self.on_ground = False
                self.jumping = True

            grav = pack["gravity"]
            if self.pack_name in ("3D Land", "SMB3") and jump_held and self.vy > 0:
                grav *= 0.38  # Tanooki slow glide / SMB3 raccoon tail
            if self.vy >= 0:
                self.jumping = False
            elif self.jumping and not jump_held:
                grav *= 2.4  # Let go early = short hop (Mario Forever variable jump)

            self.vy = min(13.0, self.vy + grav)

        if spin_pressed and self.vy < 0 <= vy_before:
            self.spinning = True
            self.vy *= 0.9  # A spin launches a little lower than a normal jump

        # Horizontal sweep (only the leading edge collides; level edges are walls)
        self.px += self.vx
        touching_wall = False
        r0 = int(self.py // TILE)
        r1 = int((self.py + self.ph - 1) // TILE)
        if self.vx != 0:
            lead_c = int((self.px + self.pw - 1) // TILE) if self.vx > 0 else int(self.px // TILE)
            for r in range(r0, r1 + 1):
                if self._tile_solid(grid, r, lead_c):
                    touching_wall = True
                    self.px = lead_c * TILE - self.pw if self.vx > 0 else (lead_c + 1) * TILE
                    self.vx = 0.0
                    break
        self.on_wall = touching_wall

        # 3D World Cat Bell wall-scramble perk
        if self.pack_name == "3D World" and touching_wall and jump_held and not self.on_ground:
            self.vy = max(-3.6, self.vy - 0.85)

        # Vertical sweep (feet row when falling, head row when rising)
        self.py += self.vy
        self.on_ground = False
        c0 = int(self.px // TILE)
        c1 = int((self.px + self.pw - 1) // TILE)
        if self.vy > 0:
            feet_r = int((self.py + self.ph - 1) // TILE)
            if any(self._tile_solid(grid, feet_r, c) for c in range(c0, c1 + 1)):
                self.py = feet_r * TILE - self.ph
                self.vy = 0.0
                self.on_ground = True
                self.spinning = False
        elif self.vy < 0:
            head_r = int(self.py // TILE)
            hits = [c for c in range(c0, c1 + 1) if self._tile_solid(grid, head_r, c)]
            if hits:
                self.py = (head_r + 1) * TILE
                self.vy = 1.0
                self.jumping = False
                # Bump only the block nearest Mario's centre, like the real games
                mid = self.px + self.pw / 2
                bump_c = min(hits, key=lambda c: abs((c + 0.5) * TILE - mid))
                self._hit_block_from_below(grid, head_r, bump_c)

        # Interactive non-solid tiles (Coins, Springs, Spikes, Goal Flag)
        c0 = max(0, int(self.px // TILE))
        c1 = min(COLS - 1, int((self.px + self.pw - 1) // TILE))
        r0 = max(0, int(self.py // TILE))
        r1 = min(ROWS - 1, int((self.py + self.ph - 1) // TILE))
        for r in range(r0, r1 + 1):
            for c in range(c0, c1 + 1):
                t = grid[r][c]
                if t == COIN:
                    grid[r][c] = EMPTY
                    self.coins += 1
                    self.score += 100
                    self._spawn_spark(c * TILE + 8, r * TILE, "#fde047", "+100")
                elif t == SPRING:
                    self.vy = self._bounce_speed(-16.2, "spring_jump_min", "spring_jump_max", jump_held)
                    self.on_ground = False
                    self.jumping = False  # Spring height isn't cut by releasing Jump
                    self._spawn_spark(c * TILE + 8, r * TILE, "#38bdf8", "BOING!")
                elif t == SPIKE:
                    self.banner_msg = L["dead"]
                    self.banner_color = "#f87171"
                    return
                elif t == FLAG:
                    self.score += 1000
                    self.banner_msg = L["win"]
                    self.banner_color = "#4ade80"
                    return

        if self.py > VIEW_H + 32:
            self.banner_msg = L["dead"]
            self.banner_color = "#f87171"
            return

        # Step enemies
        for e in self.enemies:
            if not e.alive:
                continue
            if not e.active:
                if e.x < self.camera_x + VIEW_W + TILE:
                    e.active = True
                else:
                    continue
            if e.kick_grace > 0:
                e.kick_grace -= 1
            if self.physics == "Thunder":
                e.vy = min(
                    THUNDER["enemy_max_falling_speed"] * THUNDER_DT,
                    e.vy + THUNDER["gravity"] * THUNDER["enemy_gravity_scale"] * THUNDER_DT * THUNDER_DT,
                )
            else:
                e.vy = min(12.0, e.vy + 0.5)
            e.x += e.vx
            er0 = int(e.y // TILE)
            er1 = int((e.y + e.h - 1) // TILE)
            if e.vx != 0:
                lead_c = int((e.x + e.w - 1) // TILE) if e.vx > 0 else int(e.x // TILE)
                for r in range(er0, er1 + 1):
                    if self._tile_solid(grid, r, lead_c):
                        e.x = lead_c * TILE - e.w if e.vx > 0 else (lead_c + 1) * TILE
                        e.vx = -e.vx
                        break

            e.y += e.vy
            if e.vy > 0:
                ec0 = int(e.x // TILE)
                ec1 = int((e.x + e.w - 1) // TILE)
                feet_r = int((e.y + e.h - 1) // TILE)
                if any(self._tile_solid(grid, feet_r, c) for c in range(ec0, ec1 + 1)):
                    e.y = feet_r * TILE - e.h
                    e.vy = 0.0

            if e.y > VIEW_H + 40:
                e.alive = False
                continue

            # A kicked shell plows through every other enemy it touches
            if e.kind == "shell" and e.shell_moving:
                for other in self.enemies:
                    if other is e or not other.alive or not other.active:
                        continue
                    if self._rects_overlap(e.x, e.y, e.w, e.h, other.x, other.y, other.w, other.h):
                        other.alive = False
                        self.score += 200
                        self._spawn_spark(other.x, other.y, "#fde68a", "+200")

            if self._rects_overlap(self.px, self.py, self.pw, self.ph, e.x, e.y, e.w, e.h):
                stomping = self.vy > 0 and (self.py + self.ph - self.vy) <= e.y + 12
                kick_dir = 1 if (self.px + self.pw / 2) < (e.x + e.w / 2) else -1
                if stomping:
                    self.py = e.y - self.ph  # Sit on top so the bounce can't re-overlap
                    self.vy = self._bounce_speed(-9.5, "stomp_jump_min", "stomp_jump_max", jump_held)
                    self.jumping = False
                    self.score += 200
                    if self.spinning:
                        e.alive = False  # A spin jump destroys anything it lands on
                        self._spawn_spark(e.x, e.y, "#e9d5ff", "SPIN!")
                    elif e.kind == "goomba":
                        e.alive = False
                        self._spawn_spark(e.x, e.y, "#fca5a5", "+200")
                    elif e.kind == "koopa":
                        e.kind = "shell"
                        e.h = 18
                        e.y += 8
                        e.vx = 0.0
                        e.shell_moving = False
                        self._spawn_spark(e.x, e.y, "#86efac", "SHELL!")
                    elif e.kind == "shell":
                        if not e.shell_moving:
                            e.shell_moving = True
                            e.vx = self._shell_speed() * kick_dir
                            e.kick_grace = 12
                        else:
                            e.shell_moving = False
                            e.vx = 0.0
                else:
                    if e.kind == "shell" and not e.shell_moving:
                        e.shell_moving = True
                        e.vx = self._shell_speed() * kick_dir
                        e.kick_grace = 12
                        self.px -= 8 * kick_dir
                    elif e.kind == "shell" and e.kick_grace > 0:
                        pass  # Your own fresh kick can't hit you
                    else:
                        self.banner_msg = L["dead"]
                        self.banner_color = "#f87171"
                        return

        # Smooth camera follow
        target_cam = self.px - VIEW_W * 0.38
        self.camera_x += (target_cam - self.camera_x) * 0.16
        self.camera_x = max(0.0, min(COLS * TILE - VIEW_W, self.camera_x))

    def _draw_tile(self, tid: int, sx: float, sy: float, pack: dict):
        c = self.canvas
        if tid == GROUND:
            c.create_rectangle(sx, sy, sx + TILE, sy + TILE, fill=pack["ground_fill"], outline="#3b1d08")
            c.create_rectangle(sx, sy, sx + TILE, sy + 8, fill=pack["ground_top"], outline="")
        elif tid == BRICK:
            c.create_rectangle(sx, sy, sx + TILE, sy + TILE, fill=pack["brick"], outline="#2b1105")
            c.create_line(sx, sy + 16, sx + TILE, sy + 16, fill=pack["brick_mortar"])
            c.create_line(sx + 16, sy, sx + 16, sy + 16, fill=pack["brick_mortar"])
            c.create_line(sx + 8, sy + 16, sx + 8, sy + TILE, fill=pack["brick_mortar"])
        elif tid == QUESTION:
            c.create_rectangle(sx, sy, sx + TILE, sy + TILE, fill=pack["question"], outline="#5c3c00", width=2)
            c.create_text(sx + 16, sy + 16, text="?", fill=pack["question_dot"], font=("Helvetica", 15, "bold"), tags="txt")
        elif tid == USED:
            c.create_rectangle(sx, sy, sx + TILE, sy + TILE, fill="#6b7280", outline="#374151")
        elif tid == HARD:
            c.create_rectangle(sx, sy, sx + TILE, sy + TILE, fill=pack["hard"], outline="#334155")
            c.create_rectangle(sx + 4, sy + 4, sx + TILE - 4, sy + TILE - 4, outline="#cbd5e1")
        elif tid in (PIPE_L, PIPE_R):
            c.create_rectangle(sx, sy, sx + TILE, sy + TILE, fill=pack["pipe"], outline="#052e16")
            if tid == PIPE_L:
                c.create_rectangle(sx + 4, sy, sx + 10, sy + TILE, fill=pack["pipe_hi"], outline="")
        elif tid == COIN:
            pulse = abs(math.sin(self.tick_count * 0.12)) * 4
            c.create_oval(sx + 8 + pulse, sy + 5, sx + 24 - pulse, sy + 27, fill="#facc15", outline="#854d0e", width=2)
        elif tid == SPRING:
            c.create_rectangle(sx + 4, sy + 22, sx + 28, sy + 32, fill="#dc2626", outline="#450a0a")
            c.create_line(sx + 8, sy + 22, sx + 24, sy + 14, sx + 8, sy + 10, fill="#e5e7eb", width=3)
            c.create_rectangle(sx + 4, sy + 6, sx + 28, sy + 11, fill="#facc15", outline="#450a0a")
        elif tid == SPIKE:
            c.create_polygon(sx + 2, sy + 32, sx + 16, sy + 6, sx + 30, sy + 32, fill="#e2e8f0", outline="#334155")
        elif tid == FLAG:
            c.create_rectangle(sx + 14, sy, sx + 18, sy + TILE, fill="#f8fafc", outline="#475569")
            c.create_polygon(sx + 18, sy + 4, sx + 32, sy + 11, sx + 18, sy + 18, fill="#ef4444", outline="")
        elif tid == SPAWN and self.mode == "edit":
            c.create_rectangle(sx + 4, sy + 4, sx + 28, sy + 28, outline="#22c55e", width=2, dash=(3, 2))
            c.create_text(sx + 16, sy + 16, text="S", fill="#22c55e", font=("Helvetica", 12, "bold"), tags="txt")
        elif tid == GOOMBA_TILE and self.mode == "edit":
            c.create_oval(sx + 4, sy + 6, sx + 28, sy + 28, fill="#92400e", outline="#451a03")
            c.create_text(sx + 16, sy + 17, text="G", fill="white", font=("Helvetica", 10, "bold"), tags="txt")
        elif tid == KOOPA_TILE and self.mode == "edit":
            c.create_oval(sx + 4, sy + 4, sx + 28, sy + 28, fill="#16a34a", outline="#052e16")
            c.create_text(sx + 16, sy + 16, text="K", fill="white", font=("Helvetica", 10, "bold"), tags="txt")

    def _render(self):
        c = self.canvas
        c.delete("all")
        pack = PACKS[self.pack_name]
        th = self._current_theme()
        c.configure(bg=pack["sky"])

        # Parallax background hills & clouds
        c.create_rectangle(0, VIEW_H * 0.62, VIEW_W, VIEW_H, fill=pack["sky_bottom"], outline="")
        for i in range(8):
            hx = (i * 260 - self.camera_x * 0.35) % (VIEW_W + 260) - 130
            c.create_oval(hx, VIEW_H - 150, hx + 220, VIEW_H + 80, fill=pack["hill"], outline="")
            cx = (i * 290 - self.camera_x * 0.2) % (VIEW_W + 240) - 120
            cy = 48 + (i % 3) * 34
            c.create_oval(cx, cy, cx + 92, cy + 32, fill="#ffffff", outline="")

        grid = self.grid if self.mode == "edit" else self.play_grid
        grid_line = blend_hex(pack["sky"], "#ffffff", 0.18)
        start_c = max(0, int(self.camera_x // TILE))
        end_c = min(COLS, int((self.camera_x + VIEW_W) // TILE) + 2)

        for r in range(ROWS):
            for col in range(start_c, end_c):
                sx = col * TILE - self.camera_x
                sy = r * TILE
                if self.mode == "edit":
                    c.create_rectangle(sx, sy, sx + TILE, sy + TILE, outline=grid_line)
                tid = grid[r][col]
                if tid != EMPTY:
                    self._draw_tile(tid, sx, sy, pack)

        # Draw active enemies & player in Play mode
        if self.mode == "play":
            for e in self.enemies:
                if not e.alive:
                    continue
                ex = e.x - self.camera_x
                if e.kind == "goomba":
                    c.create_oval(ex, e.y, ex + e.w, e.y + e.h - 4, fill="#92400e", outline="#451a03")
                    c.create_rectangle(ex + 4, e.y + e.h - 6, ex + 11, e.y + e.h, fill="#fde68a", outline="")
                    c.create_rectangle(ex + 15, e.y + e.h - 6, ex + 22, e.y + e.h, fill="#fde68a", outline="")
                elif e.kind == "koopa":
                    c.create_oval(ex + 2, e.y + 4, ex + e.w - 2, e.y + e.h, fill="#16a34a", outline="#052e16")
                    c.create_oval(ex + 6, e.y - 2, ex + 18, e.y + 10, fill="#facc15", outline="#713f12")
                else:
                    c.create_oval(ex + 1, e.y, ex + e.w - 1, e.y + e.h, fill="#15803d", outline="#fef08a", width=2)

            px_s = self.px - self.camera_x
            c.create_rectangle(px_s + 3, self.py + 8, px_s + self.pw - 3, self.py + self.ph, fill=pack["player_shirt"], outline="#111827")
            c.create_oval(px_s + 2, self.py, px_s + self.pw - 2, self.py + 14, fill="#fed7aa", outline="#7c2d12")
            c.create_rectangle(px_s + 1, self.py, px_s + self.pw - 1, self.py + 6, fill=pack["player_cap"], outline="")
            face = ((1 if (self.tick_count // 3) % 2 else -1) if self.spinning else self.facing)
            eye_x = px_s + (16 if face == 1 else 6)
            c.create_oval(eye_x, self.py + 6, eye_x + 3, self.py + 10, fill="#111827", outline="")

        # Particles
        alive_p = []
        for p in self.particles:
            p[0] += p[2]
            p[1] += p[3]
            p[4] -= 1
            if p[4] > 0:
                alive_p.append(p)
                if p[6]:
                    c.create_text(p[0] - self.camera_x, p[1], text=p[6], fill=p[5], font=("Helvetica", 11, "bold"), tags="txt")
        self.particles = alive_p

        # HUD Overlay (themed)
        c.create_rectangle(10, 10, 390, 38, fill=th["hud_bg"], outline=th["hud_outline"])
        c.create_text(
            200, 24,
            text=f"KOOPA ENGINE 0.1 · {self.pack_name.upper()} · COINS {self.coins:02d} · SCORE {self.score:05d}",
            fill=th["hud_text"], font=("Menlo", 10, "bold"), tags="txt"
        )

        if self.banner_msg:
            c.create_rectangle(180, 200, VIEW_W - 180, 290, fill=th["banner_bg"], outline=self.banner_color, width=3)
            c.create_text(VIEW_W // 2, 245, text=self.banner_msg, fill=self.banner_color, font=("Helvetica", 15, "bold"), tags="txt")

        # Scale the finished 960x512 frame to fill the canvas (letterboxed, aspect kept)
        cw = max(1, c.winfo_width())
        ch = max(1, c.winfo_height())
        s = min(cw / VIEW_W, ch / VIEW_H)
        self.view_scale = s
        self.view_ox = (cw - VIEW_W * s) / 2
        self.view_oy = (ch - VIEW_H * s) / 2
        if s != 1.0 or self.view_ox or self.view_oy:
            c.scale("all", 0, 0, s, s)
            c.move("all", self.view_ox, self.view_oy)
            if s != 1.0:
                # Canvas.scale leaves fonts alone, so grow text to match
                for item in c.find_withtag("txt"):
                    parts = c.tk.splitlist(c.itemcget(item, "font"))
                    if len(parts) >= 2:
                        size = max(1, round(abs(int(parts[1])) * s))
                        c.itemconfig(item, font=(parts[0], size) + tuple(parts[2:]))

    def _loop(self):
        self.tick_count += 1
        if self.mode == "edit":
            if "left" in self.keys or "a" in self.keys:
                self.camera_x = max(0.0, self.camera_x - 10.0)
            if "right" in self.keys or "d" in self.keys:
                self.camera_x = min(COLS * TILE - VIEW_W, self.camera_x + 10.0)
        else:
            self._step_play()

        self._render()
        self.root.after(FPS_MS, self._loop)


def main():
    root = tk.Tk()
    KoopaEngineApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
