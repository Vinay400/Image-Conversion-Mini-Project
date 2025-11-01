import os
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import tkinter.font as tkfont
from PIL import Image, ImageTk
import threading
import json
import time
import requests
import cloudinary
import cloudinary.uploader
import webbrowser

try:
    import pyrebase
except Exception:
    pyrebase = None

# Map user-friendly extensions/aliases to Pillow format IDs
FORMAT_ALIASES = {
    "jpg": "JPEG",
    "jpeg": "JPEG",
    "png": "PNG",
    "webp": "WEBP",
    "gif": "GIF",
    "tiff": "TIFF",
    "tif": "TIFF",
    "bmp": "BMP",
    "ppm": "PPM",
    "pgm": "PPM",
    "pbm": "PPM",
    "pam": "PPM",
    "ico": "ICO",
    "icns": "ICNS",
    "pdf": "PDF",
    "heif": "HEIF",
    "heic": "HEIF",
    "jp2": "JPEG2000",
    "j2k": "JPEG2000",
    "jpx": "JPEG2000",
    "tga": "TGA",
    "dds": "DDS",
    "xbm": "XBM",
}

# Optional defaults per format for better results
DEFAULT_SAVE_PARAMS = {
    "JPEG": {"quality": 90, "optimize": True, "progressive": True},
    "PNG": {"optimize": True, "compress_level": 6},
    "WEBP": {"quality": 90},
    "TIFF": {"compression": "tjpeg"},
    "GIF": {"optimize": True, "save_all": False},
    "JPEG2000": {"quality_mode": "rates", "quality_layers": [20]},
    "PDF": {},
}


class ImageConverterGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Image Converter & Resizer")
        self.root.geometry("600x700")
        self.root.resizable(True, True)

        default_font = tkfont.Font(family='Segoe UI', size=10)
        title_font = tkfont.Font(family='Segoe UI Semibold', size=16)
        self.default_font = default_font
        self.title_font = title_font
        self.theme_var = tk.StringVar(value="Dark")

        # Initial base theme (will be overridden by apply_theme)
        try:
            ttk.Style().theme_use('clam')
        except Exception:
            pass

        # Variables
        self.input_path = tk.StringVar()
        self.output_format = tk.StringVar(value="png")
        self.width_var = tk.StringVar()
        self.height_var = tk.StringVar()
        self.quality_var = tk.StringVar(value="90")
        self.optimize_var = tk.BooleanVar(value=True)
        self.progressive_var = tk.BooleanVar(value=True)
        self.lossless_var = tk.BooleanVar(value=False)
        self.compression_var = tk.StringVar(value="tjpeg")
        self.save_all_frames_var = tk.BooleanVar(value=False)

        # Firebase
        self.firebase = None
        self.firebase_auth = None
        self.firebase_storage = None
        self.firebase_user = None
        self.firebase_project_id = None
        self.firebase_api_key = None
        self.upload_to_firebase_var = tk.BooleanVar(value=False)
        self.upload_to_cloudinary_var = tk.BooleanVar(value=False)

        self.setup_ui()
        self.load_supported_formats()
        self._init_firebase_if_available()

    # Lightweight tooltip helper
    class _Tooltip:
        def __init__(self, widget, text, bg="#111", fg="#fff"):
            self.widget = widget
            self.text = text
            self.bg = bg
            self.fg = fg
            self.tip = None
            widget.bind('<Enter>', self.show)
            widget.bind('<Leave>', self.hide)

        def show(self, event=None):
            if self.tip is not None:
                return
            x = self.widget.winfo_rootx() + 10
            y = self.widget.winfo_rooty() + self.widget.winfo_height() + 6
            self.tip = tk.Toplevel(self.widget)
            self.tip.overrideredirect(True)
            self.tip.wm_geometry(f"+{x}+{y}")
            label = tk.Label(self.tip, text=self.text, background=self.bg, foreground=self.fg,
                             relief='solid', borderwidth=1, padx=6, pady=3, font=('Segoe UI', 9))
            label.pack()

        def hide(self, event=None):
            if self.tip is not None:
                self.tip.destroy()
                self.tip = None

    def setup_ui(self):
        # Scrollable container
        container = ttk.Frame(self.root)
        container.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        container.columnconfigure(0, weight=1)
        # rows: 0 header, 1 scroll, 2 footer
        container.rowconfigure(0, weight=0)
        container.rowconfigure(1, weight=1)
        container.rowconfigure(2, weight=0)

        # Header bar
        header = ttk.Frame(container, padding=(16, 12))
        header.grid(row=0, column=0, columnspan=2, sticky=(tk.W, tk.E))
        header.columnconfigure(1, weight=1)
        # Icon (optional)
        self.header_icon_img = None
        try:
            icon_path = os.path.join(os.path.dirname(__file__), 'app.ico')
            if os.path.exists(icon_path):
                self.header_icon_img = tk.PhotoImage(file=icon_path)
        except Exception:
            self.header_icon_img = None
        self.header_icon = ttk.Label(header, image=self.header_icon_img) if self.header_icon_img else ttk.Label(header, text="")
        self.header_icon.grid(row=0, column=0, sticky=tk.W, padx=(0, 8))
        self.header_title = ttk.Label(header, text="Image Converter & Resizer", style='Title.TLabel')
        self.header_title.grid(row=0, column=1, sticky=tk.W)
        # Theme selector
        self.theme_combo = ttk.Combobox(header, textvariable=self.theme_var, width=10, state='readonly')
        self.theme_combo['values'] = ("Dark", "Light")
        self.theme_combo.grid(row=0, column=2, sticky=tk.E, padx=(8, 0))
        self.theme_combo.bind('<<ComboboxSelected>>', self.on_theme_change)
        # Reset button
        self.reset_button = tk.Button(header, text="Reset", command=self.reset_defaults)
        self.reset_button.grid(row=0, column=3, sticky=tk.E, padx=(8, 0))
        # Login/Logout button
        self.auth_button = tk.Button(header, text="Login", command=self.show_login_dialog)
        self.auth_button.grid(row=0, column=4, sticky=tk.E, padx=(8, 0))
        # Divider
        ttk.Separator(header, orient='horizontal').grid(row=1, column=0, columnspan=4, sticky=(tk.E, tk.W), pady=(12, 0))

        self.scroll_canvas = tk.Canvas(container, highlightthickness=0, borderwidth=0)
        vscroll = ttk.Scrollbar(container, orient=tk.VERTICAL, command=self.scroll_canvas.yview)
        self.scroll_canvas.configure(yscrollcommand=vscroll.set)
        self.scroll_canvas.grid(row=1, column=0, sticky=(tk.N, tk.S, tk.E, tk.W))
        vscroll.grid(row=1, column=1, sticky=(tk.N, tk.S))

        main_frame = ttk.Frame(self.scroll_canvas, padding="20")
        self.scroll_window = self.scroll_canvas.create_window((0, 0), window=main_frame, anchor='nw')

        def _on_frame_configure(event):
            self.scroll_canvas.configure(scrollregion=self.scroll_canvas.bbox('all'))
            # Keep inner frame width matched to canvas width
            canvas_width = event.width
            self.scroll_canvas.itemconfig(self.scroll_window, width=canvas_width)

        def _on_canvas_configure(event):
            self.scroll_canvas.itemconfig(self.scroll_window, width=event.width)

        main_frame.bind('<Configure>', _on_frame_configure)
        self.scroll_canvas.bind('<Configure>', _on_canvas_configure)

        # Mouse wheel support
        def _on_mousewheel(event):
            delta = -1 if event.delta > 0 else 1
            self.scroll_canvas.yview_scroll(delta, 'units')

        self.scroll_canvas.bind_all('<MouseWheel>', _on_mousewheel)

        # top spacing inside content area under header
        ttk.Label(main_frame, text="").grid(row=0, column=0, columnspan=3, pady=(0, 6))

        ttk.Label(main_frame, text="Input Image:").grid(row=1, column=0, sticky=tk.W, pady=5)
        ttk.Entry(main_frame, textvariable=self.input_path, width=50).grid(row=1, column=1, sticky=(tk.W, tk.E), padx=(5, 5), pady=5)
        # Keep as tk.Button to avoid visibility issues on some systems
        self.browse_button = tk.Button(main_frame, text="Browse", command=self.browse_file)
        self.browse_button.grid(row=1, column=2, pady=5)

        ttk.Label(main_frame, text="Output Format:").grid(row=2, column=0, sticky=tk.W, pady=5)
        self.format_combo = ttk.Combobox(main_frame, textvariable=self.output_format, width=20)
        self.format_combo.grid(row=2, column=1, sticky=tk.W, padx=(5, 0), pady=5)
        self.format_combo.bind('<<ComboboxSelected>>', self.on_format_change)

        # Preview panel
        self.preview_frame = ttk.LabelFrame(main_frame, text="Preview", padding="10", style='Card.TLabelframe')
        self.preview_frame.grid(row=3, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=10)
        self.preview_canvas = tk.Canvas(self.preview_frame, width=480, height=320, highlightthickness=1)
        self.preview_canvas.grid(row=0, column=0, sticky=(tk.W, tk.E))
        self.preview_image_tk = None
        # Image info row
        self.image_info_var = tk.StringVar(value="No image loaded")
        self.image_info_label = ttk.Label(self.preview_frame, textvariable=self.image_info_var, style='Status.TLabel')
        self.image_info_label.grid(row=1, column=0, sticky=tk.W, pady=(6, 0))

        resize_frame = ttk.LabelFrame(main_frame, text="Resize Options", padding="10", style='Card.TLabelframe')
        resize_frame.grid(row=4, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=10)
        resize_frame.columnconfigure(1, weight=1)
        resize_frame.columnconfigure(3, weight=1)

        ttk.Label(resize_frame, text="Width:").grid(row=0, column=0, sticky=tk.W, pady=2)
        self.width_entry = ttk.Entry(resize_frame, textvariable=self.width_var, width=10)
        self.width_entry.grid(row=0, column=1, sticky=tk.W, padx=(5, 10), pady=2)
        ttk.Label(resize_frame, text="Height:").grid(row=0, column=2, sticky=tk.W, pady=2)
        self.height_entry = ttk.Entry(resize_frame, textvariable=self.height_var, width=10)
        self.height_entry.grid(row=0, column=3, sticky=tk.W, padx=(5, 0), pady=2)

        self.quality_frame = ttk.LabelFrame(main_frame, text="Quality Options", padding="10", style='Card.TLabelframe')
        self.quality_frame.grid(row=5, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=10)
        self.quality_frame.columnconfigure(1, weight=1)

        ttk.Label(self.quality_frame, text="Quality:").grid(row=0, column=0, sticky=tk.W, pady=2)
        self.quality_scale = ttk.Scale(self.quality_frame, from_=1, to=100, orient=tk.HORIZONTAL, variable=self.quality_var, command=self.update_quality_label)
        self.quality_scale.grid(row=0, column=1, sticky=(tk.W, tk.E), padx=(5, 5), pady=2)
        self.quality_label = ttk.Label(self.quality_frame, text="90")
        self.quality_label.grid(row=0, column=2, pady=2)

        self.optimize_cb = ttk.Checkbutton(self.quality_frame, text="Optimize", variable=self.optimize_var)
        self.optimize_cb.grid(row=1, column=0, sticky=tk.W, pady=2)
        self.progressive_cb = ttk.Checkbutton(self.quality_frame, text="Progressive (JPEG)", variable=self.progressive_var)
        self.progressive_cb.grid(row=1, column=1, sticky=tk.W, pady=2)
        self.lossless_cb = ttk.Checkbutton(self.quality_frame, text="Lossless (WebP)", variable=self.lossless_var)
        self.lossless_cb.grid(row=1, column=2, sticky=tk.W, pady=2)

        self.compression_frame = ttk.LabelFrame(main_frame, text="Compression Options", padding="10", style='Card.TLabelframe')
        self.compression_frame.grid(row=6, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=10)
        ttk.Label(self.compression_frame, text="Compression:").grid(row=0, column=0, sticky=tk.W, pady=2)
        self.compression_combo = ttk.Combobox(self.compression_frame, textvariable=self.compression_var, width=15)
        self.compression_combo.grid(row=0, column=1, sticky=tk.W, padx=(5, 0), pady=2)

        self.animation_frame = ttk.LabelFrame(main_frame, text="Animation Options", padding="10", style='Card.TLabelframe')
        self.animation_frame.grid(row=7, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=10)
        self.save_all_cb = ttk.Checkbutton(self.animation_frame, text="Save all frames (animated GIF)", variable=self.save_all_frames_var)
        self.save_all_cb.grid(row=0, column=0, sticky=tk.W, pady=2)

        # Cloud upload options
        self.firebase_frame = ttk.LabelFrame(main_frame, text="Cloud", padding="10", style='Card.TLabelframe')
        self.firebase_frame.grid(row=8, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=10)
        self.upload_cloudinary_cb = ttk.Checkbutton(self.firebase_frame, text="Upload to Cloudinary", variable=self.upload_to_cloudinary_var)
        self.upload_cloudinary_cb.grid(row=0, column=0, sticky=tk.W)

        # Footer (persistent) with progress + Convert button
        footer = ttk.Frame(container, padding=(16, 8))
        footer.grid(row=2, column=0, columnspan=2, sticky=(tk.W, tk.E))
        footer.columnconfigure(0, weight=1)
        footer.columnconfigure(1, weight=0)

        self.progress_var = tk.StringVar(value="Ready")
        self.progress_label = ttk.Label(footer, textvariable=self.progress_var, style='Status.TLabel')
        self.progress_label.grid(row=0, column=0, sticky=tk.W, padx=(0, 8))
        self.progress_bar = ttk.Progressbar(footer, mode='indeterminate')
        self.progress_bar.grid(row=1, column=0, sticky=(tk.W, tk.E), pady=(4, 0))

        # Keep as tk.Button to avoid visibility issues on some systems
        self.convert_button = tk.Button(footer, text="Convert Image", command=self.convert_image)
        self.convert_button.grid(row=0, column=1, rowspan=2, sticky=(tk.N, tk.S, tk.E), padx=(12, 0))

        self.on_format_change()
        self.apply_theme(self.theme_var.get())
        # Attach tooltips after theming so colors match
        try:
            self._attach_tooltips()
        except Exception:
            pass

    def _attach_tooltips(self):
        palette_bg = getattr(self, '_tooltip_bg', '#111')
        palette_fg = getattr(self, '_tooltip_fg', '#fff')
        # Basic controls
        if hasattr(self, 'theme_combo'):
            ImageConverterGUI._Tooltip(self.theme_combo, "Switch between Dark and Light themes", bg=palette_bg, fg=palette_fg)
        if hasattr(self, 'reset_button'):
            ImageConverterGUI._Tooltip(self.reset_button, "Reset all settings to defaults", bg=palette_bg, fg=palette_fg)
        ImageConverterGUI._Tooltip(self.browse_button, "Select an input image file", bg=palette_bg, fg=palette_fg)
        ImageConverterGUI._Tooltip(self.format_combo, "Choose the output format", bg=palette_bg, fg=palette_fg)
        ImageConverterGUI._Tooltip(self.width_entry, "Target width in pixels (leave empty to keep)", bg=palette_bg, fg=palette_fg)
        ImageConverterGUI._Tooltip(self.height_entry, "Target height in pixels (leave empty to keep)", bg=palette_bg, fg=palette_fg)
        ImageConverterGUI._Tooltip(self.quality_scale, "Quality 1-100 (affects JPEG/WEBP/PNG level)", bg=palette_bg, fg=palette_fg)
        ImageConverterGUI._Tooltip(self.optimize_cb, "Attempt to optimize file size", bg=palette_bg, fg=palette_fg)
        ImageConverterGUI._Tooltip(self.progressive_cb, "Enable progressive scan for JPEG", bg=palette_bg, fg=palette_fg)
        ImageConverterGUI._Tooltip(self.lossless_cb, "Lossless compression for WebP", bg=palette_bg, fg=palette_fg)
        ImageConverterGUI._Tooltip(self.compression_combo, "Compression method when available", bg=palette_bg, fg=palette_fg)
        ImageConverterGUI._Tooltip(self.save_all_cb, "Export all frames for animated GIFs", bg=palette_bg, fg=palette_fg)
        ImageConverterGUI._Tooltip(self.upload_cloudinary_cb, "Upload to Cloudinary using cloudinary_config.json", bg=palette_bg, fg=palette_fg)
        ImageConverterGUI._Tooltip(self.convert_button, "Convert using current settings", bg=palette_bg, fg=palette_fg)

    def reset_defaults(self):
        # Basic fields
        self.output_format.set('png')
        self.width_var.set('')
        self.height_var.set('')
        self.quality_var.set('90')
        self.quality_scale.set(90)
        self.optimize_var.set(True)
        self.progressive_var.set(True)
        self.lossless_var.set(False)
        self.compression_var.set('tjpeg')
        self.save_all_frames_var.set(False)
        # Apply any format-specific updates
        self.on_format_change()
        self.progress_var.set('Ready')

    def _init_firebase_if_available(self) -> bool:
        if pyrebase is None:
            return False
        # Look for firebase_config.json next to this file
        try:
            cfg_path = os.path.join(os.path.dirname(__file__), 'firebase_config.json')
            if not os.path.exists(cfg_path):
                return False
            with open(cfg_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
            # Guard common misconfig (bucket domain)
            bucket = config.get('storageBucket') or ''
            if bucket and bucket.endswith('.firebasestorage.app'):
                # Pyrebase expects appspot.com style bucket
                bucket = bucket.replace('.firebasestorage.app', '.appspot.com')
                config['storageBucket'] = bucket
            # Ensure databaseURL exists (required by pyrebase even if unused)
            if not config.get('databaseURL'):
                project_id = config.get('projectId')
                if project_id:
                    config['databaseURL'] = f"https://{project_id}.firebaseio.com"
            fb = pyrebase.initialize_app(config)
            self.firebase = fb
            self.firebase_auth = fb.auth()
            self.firebase_storage = fb.storage()
            self.firebase_project_id = config.get('projectId')
            self.firebase_api_key = config.get('apiKey')
            return True
        except Exception as e:
            # Stash the last error for UI display
            self._firebase_last_error = str(e)
            self.firebase = None
            self.firebase_auth = None
            self.firebase_storage = None
            return False

    def show_login_dialog(self):
        if self.firebase_auth is None:
            # Try to (re)initialize now to surface any errors with details
            ok = self._init_firebase_if_available()
            if not ok or self.firebase_auth is None:
                details = getattr(self, '_firebase_last_error', None)
                diag = self._diagnose_firebase()
                msg = "Firebase is not configured. Add firebase_config.json."
                if details:
                    msg += f"\n\nDetails: {details}"
                if diag:
                    msg += f"\n\nDiagnostics:\n{diag}"
                messagebox.showerror("Firebase", msg)
                return
        dlg = tk.Toplevel(self.root)
        dlg.title("Login to Firebase")
        dlg.transient(self.root)
        dlg.grab_set()
        ttk.Label(dlg, text="Email:").grid(row=0, column=0, sticky=tk.W, padx=10, pady=6)
        email_var = tk.StringVar()
        ttk.Entry(dlg, textvariable=email_var, width=32).grid(row=0, column=1, padx=10, pady=6)
        ttk.Label(dlg, text="Password:").grid(row=1, column=0, sticky=tk.W, padx=10, pady=6)
        pwd_var = tk.StringVar()
        ttk.Entry(dlg, textvariable=pwd_var, show='*', width=32).grid(row=1, column=1, padx=10, pady=6)

        def do_login():
            try:
                user = self.firebase_auth.sign_in_with_email_and_password(email_var.get(), pwd_var.get())
                self.firebase_user = user
                self.auth_button.configure(text='Logout', command=self.logout)
                messagebox.showinfo("Firebase", "Logged in successfully")
                dlg.destroy()
            except Exception as e:
                messagebox.showerror("Login failed", str(e))

        ttk.Button(dlg, text="Login", command=do_login).grid(row=2, column=0, columnspan=2, pady=10)
        dlg.wait_window(dlg)

    def logout(self):
        self.firebase_user = None
        self.auth_button.configure(text='Login', command=self.show_login_dialog)
        messagebox.showinfo("Firebase", "Logged out")

    # Minimal Firestore write via REST API; can include Cloudinary URL
    def _write_firestore_metadata(self, uid: str, cloud_path: str, local_path: str, cloudinary_url: str | None = None):
        try:
            if not self.firebase_project_id or not self.firebase_user:
                return
            # Post to top-level collection 'uploads' and include uid in fields
            headers = {'Content-Type': 'application/json'}
            # Exchange idToken for OAuth2 bearer if required (use idToken directly works for REST with header Authorization: Bearer <idToken>)
            headers['Authorization'] = f"Bearer {self.firebase_user['idToken']}"
            now_ms = int(time.time() * 1000)
            body = {
                "fields": {
                    "uid": {"stringValue": uid},
                    "path": {"stringValue": cloud_path},
                    "filename": {"stringValue": os.path.basename(local_path)},
                    "createdAt": {"integerValue": str(now_ms)}
                }
            }
            if cloudinary_url:
                body["fields"]["cloudinaryUrl"] = {"stringValue": cloudinary_url}
            post_url = f"https://firestore.googleapis.com/v1/projects/{self.firebase_project_id}/databases/(default)/documents/uploads"
            resp = requests.post(post_url, headers=headers, json=body, timeout=10)
            if resp.status_code >= 400:
                self._firebase_last_error = f"firestore_error: {resp.status_code} {resp.text[:200]}"
        except Exception as e:
            self._firebase_last_error = f"firestore_exception: {e}"

    def _diagnose_firebase(self) -> str:
        try:
            lines = []
            cfg_path = os.path.join(os.path.dirname(__file__), 'firebase_config.json')
            lines.append(f"config_path_exists={os.path.exists(cfg_path)} -> {cfg_path}")
            lines.append(f"pyrebase_imported={pyrebase is not None}")
            if os.path.exists(cfg_path):
                try:
                    with open(cfg_path, 'r', encoding='utf-8') as f:
                        config = json.load(f)
                    required = ['apiKey', 'authDomain', 'projectId', 'storageBucket', 'appId']
                    for k in required:
                        lines.append(f"has_{k}={k in config and bool(config.get(k))}")
                    bucket = (config.get('storageBucket') or '')
                    lines.append(f"storageBucket={bucket}")
                except Exception as e:
                    lines.append(f"config_read_error={e}")
            if hasattr(self, '_firebase_last_error'):
                lines.append(f"last_error={self._firebase_last_error}")
            return "\n".join(lines)
        except Exception:
            return ""

    def on_theme_change(self, event=None):
        self.apply_theme(self.theme_var.get())

    def apply_theme(self, theme_name: str):
        if theme_name == 'Light':
            palette_bg = '#f8fafc'
            palette_surface = '#ffffff'
            palette_fg = '#0f172a'
            palette_muted = '#475569'
            palette_accent = '#2563eb'
            palette_accent_hover = '#1d4ed8'
            palette_accent_press = '#1e40af'
            palette_input_bg = '#f1f5f9'
            palette_trough = '#e5e7eb'
        else:
            palette_bg = '#0f172a'
            palette_surface = '#1e293b'
            palette_fg = '#e2e8f0'
            palette_muted = '#94a3b8'
            palette_accent = '#3b82f6'
            palette_accent_hover = '#2563eb'
            palette_accent_press = '#1d4ed8'
            palette_input_bg = '#1e293b'
            palette_trough = '#0f172a'

        style = ttk.Style()
        # Use 'clam' for both themes so custom button colors apply reliably
        try:
            style.theme_use('clam')
        except Exception:
            pass

        self.root.configure(background=palette_bg)
        try:
            icon_path = os.path.join(os.path.dirname(__file__), 'app.ico')
            if os.path.exists(icon_path):
                self.root.iconbitmap(icon_path)
        except Exception:
            pass

        style.configure('TFrame', background=palette_bg)
        style.configure('TLabelframe', background=palette_bg, bordercolor=palette_surface)
        style.configure('TLabelframe.Label', background=palette_bg, foreground=palette_muted, font=self.default_font)
        # Card-like labeled frame for sections
        style.configure('Card.TLabelframe', background=palette_bg, bordercolor=palette_surface)
        style.configure('Card.TLabelframe.Label', background=palette_bg, foreground=palette_muted, font=self.default_font)
        style.configure('TLabel', background=palette_bg, foreground=palette_fg, font=self.default_font)
        style.configure('Status.TLabel', background=palette_bg, foreground=palette_muted, font=self.default_font)
        style.configure('TCheckbutton', background=palette_bg, foreground=palette_fg, font=self.default_font)
        style.map('TCheckbutton', indicatorcolor=[('selected', palette_accent), ('!selected', palette_surface)])
        style.configure('TScale', background=palette_bg)

        style.configure('TEntry',
                        fieldbackground=palette_input_bg,
                        foreground=palette_fg,
                        insertcolor=palette_fg,
                        selectbackground=palette_accent,
                        selectforeground='white',
                        bordercolor=palette_surface)
        style.map('TEntry',
                  fieldbackground=[('disabled', palette_surface), ('!disabled', palette_input_bg)],
                  foreground=[('disabled', palette_muted), ('readonly', palette_fg), ('!disabled', palette_fg)])

        style.configure('TCombobox',
                        fieldbackground=palette_input_bg,
                        foreground=palette_fg,
                        bordercolor=palette_surface,
                        arrowcolor=palette_muted,
                        selectbackground=palette_accent,
                        selectforeground='white')
        style.map('TCombobox',
                  fieldbackground=[('readonly', palette_input_bg), ('disabled', palette_surface)],
                  foreground=[('disabled', palette_muted), ('readonly', palette_fg), ('!disabled', palette_fg)],
                  selectbackground=[('readonly', palette_input_bg)],
                  selectforeground=[('readonly', palette_fg)])

        self.root.option_add('*TCombobox*Listbox.background', palette_input_bg)
        self.root.option_add('*TCombobox*Listbox.foreground', palette_fg)
        self.root.option_add('*TCombobox*Listbox.selectBackground', palette_accent)
        self.root.option_add('*TCombobox*Listbox.selectForeground', 'white')

        style.configure('Horizontal.TProgressbar', background=palette_accent, troughcolor=palette_surface)

        style.configure('TButton', font=self.default_font, foreground=palette_fg)
        style.map('TButton', background=[('active', palette_surface)], relief=[('pressed', 'sunken'), ('!pressed', 'raised')])

        style.configure('Accent.TButton', background=palette_accent, foreground='white', font=self.default_font, borderwidth=1, focusthickness=3, focuscolor=palette_accent_hover)
        style.map('Accent.TButton',
                  background=[('pressed', palette_accent_press), ('active', palette_accent_hover), ('!active', palette_accent)],
                  foreground=[('disabled', palette_muted), ('!disabled', 'white')],
                  relief=[('pressed', 'sunken'), ('!pressed', 'raised')])

        if theme_name == 'Light':
            secondary_bg = '#e5e7eb'
            secondary_hover = '#d1d5db'
            secondary_press = '#9ca3af'
            secondary_fg = '#111827'
        else:
            secondary_bg = '#334155'
            secondary_hover = '#475569'
            secondary_press = '#1f2937'
            secondary_fg = '#e2e8f0'

        style.configure('Secondary.TButton', background=secondary_bg, foreground=secondary_fg)
        style.map('Secondary.TButton',
                  background=[('pressed', secondary_press), ('active', secondary_hover), ('!active', secondary_bg)],
                  foreground=[('disabled', palette_muted), ('!disabled', secondary_fg)])

        style.configure('Title.TLabel', background=palette_bg, foreground=palette_fg, font=self.title_font)

        # Preview canvas border/background
        if hasattr(self, 'preview_canvas'):
            self.preview_canvas.configure(bg=palette_surface, highlightbackground=palette_muted)

        # Native tk Buttons minimal theming for visibility
        if hasattr(self, 'browse_button'):
            self.browse_button.configure(bg=palette_accent, fg='white', activebackground=palette_accent_hover, activeforeground='white')
        if hasattr(self, 'convert_button'):
            self.convert_button.configure(bg=palette_accent, fg='white', activebackground=palette_accent_hover, activeforeground='white')
        if hasattr(self, 'reset_button'):
            self.reset_button.configure(bg=palette_surface, fg=palette_fg, activebackground=palette_accent_hover, activeforeground='white')

        # Scrollable canvas background
        if hasattr(self, 'scroll_canvas'):
            self.scroll_canvas.configure(background=palette_bg)

        # Tooltip theme colors
        self._tooltip_bg = '#111111' if theme_name != 'Light' else '#111827'
        self._tooltip_fg = '#ffffff' if theme_name != 'Light' else '#f8fafc'

    def load_supported_formats(self):
        try:
            Image.init()
            pillow_formats = set(Image.SAVE.keys())
            available_formats = []
            added_formats = set()
            for alias, format_id in FORMAT_ALIASES.items():
                if format_id in pillow_formats and format_id not in added_formats:
                    available_formats.append(alias.upper())
                    added_formats.add(format_id)
            available_formats.sort()
            self.format_combo['values'] = available_formats
            if available_formats:
                self.output_format.set(available_formats[0].lower())
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load supported formats: {e}")

    def browse_file(self):
        filetypes = [
            ("Image files", "*.jpg *.jpeg *.png *.gif *.bmp *.tiff *.tif *.webp *.ico *.ppm *.pgm *.pbm"),
            ("All files", "*.*")
        ]
        filename = filedialog.askopenfilename(title="Select Image File", filetypes=filetypes)
        if filename:
            self.input_path.set(filename)
            try:
                self.update_preview(filename)
            except Exception:
                pass

    def update_preview(self, image_path: str):
        if not hasattr(self, 'preview_canvas'):
            return
        try:
            img = Image.open(image_path)
            max_w, max_h = 480, 320
            img.thumbnail((max_w, max_h), Image.Resampling.LANCZOS)
            self.preview_image_tk = ImageTk.PhotoImage(img)
            self.preview_canvas.delete("all")
            canvas_w = int(self.preview_canvas["width"]) if str(self.preview_canvas["width"]).isdigit() else max_w
            canvas_h = int(self.preview_canvas["height"]) if str(self.preview_canvas["height"]).isdigit() else max_h
            x = canvas_w // 2
            y = canvas_h // 2
            self.preview_canvas.create_image(x, y, image=self.preview_image_tk, anchor='center')
            # Update info
            try:
                orig = Image.open(image_path)
                self.image_info_var.set(f"{orig.width}×{orig.height}  |  Mode: {orig.mode}  |  Format: {orig.format or 'N/A'}")
                orig.close()
            except Exception:
                self.image_info_var.set("Image loaded")
        except Exception as e:
            # Clear on failure
            self.preview_canvas.delete("all")
            if hasattr(self, 'image_info_var'):
                self.image_info_var.set("Failed to load preview")

    def on_format_change(self, event=None):
        format_id = FORMAT_ALIASES.get(self.output_format.get().lower())
        if format_id == "TIFF":
            compression_options = ["none", "lzw", "packbits", "deflate", "jpeg"]
            self.compression_combo['values'] = compression_options
            self.compression_var.set("jpeg")
        elif format_id == "JPEG":
            compression_options = ["none", "jpeg"]
            self.compression_combo['values'] = compression_options
            self.compression_var.set("jpeg")
        elif format_id == "PNG":
            compression_options = ["none", "deflate"]
            self.compression_combo['values'] = compression_options
            self.compression_var.set("deflate")
        elif format_id == "WEBP":
            compression_options = ["none"]
            self.compression_combo['values'] = compression_options
            self.compression_var.set("none")
        else:
            compression_options = ["none"]
            self.compression_combo['values'] = compression_options
            self.compression_var.set("none")

        if format_id == "JPEG":
            self.progressive_var.set(True)
        elif format_id == "WEBP":
            self.lossless_var.set(False)
        elif format_id == "GIF":
            self.save_all_frames_var.set(False)

    def update_quality_label(self, value):
        self.quality_label.config(text=str(int(float(value))))

    def get_save_params(self, format_id):
        params = {}
        try:
            if format_id == "JPEG":
                params["quality"] = int(self.quality_var.get())
                params["optimize"] = self.optimize_var.get()
                params["progressive"] = self.progressive_var.get()
                if self.compression_var.get() == "jpeg":
                    params["quality"] = int(self.quality_var.get())
            elif format_id == "PNG":
                params["optimize"] = self.optimize_var.get()
                params["compress_level"] = max(0, min(9, int(self.quality_var.get()) // 10))
                if self.compression_var.get() == "deflate":
                    params["compress_level"] = max(0, min(9, int(self.quality_var.get()) // 10))
            elif format_id == "WEBP":
                params["quality"] = int(self.quality_var.get())
                if self.lossless_var.get():
                    params["lossless"] = True
            elif format_id == "TIFF":
                comp_map = {
                    "none": None,
                    "lzw": "tiff_lzw",
                    "packbits": "packbits",
                    "deflate": "tiff_deflate",
                    "jpeg": "tjpeg"
                }
                params["compression"] = comp_map.get(self.compression_var.get(), "tjpeg")
            elif format_id == "GIF":
                params["optimize"] = self.optimize_var.get()
                params["save_all"] = self.save_all_frames_var.get()
        except ValueError:
            pass
        return params

    def convert_image(self):
        if not self.input_path.get():
            messagebox.showerror("Error", "Please select an input image file.")
            return
        if not os.path.exists(self.input_path.get()):
            messagebox.showerror("Error", "Input file does not exist.")
            return
        self.convert_button.config(state='disabled')
        self.progress_bar.start()
        self.progress_var.set("Converting...")
        thread = threading.Thread(target=self._convert_image_thread)
        thread.daemon = True
        thread.start()

    def _convert_image_thread(self):
        try:
            self.progress_var.set("Loading image...")
            img = Image.open(self.input_path.get())
            format_id = FORMAT_ALIASES.get(self.output_format.get().lower())
            if not format_id:
                raise ValueError(f"Unsupported format: {self.output_format.get()}")
            Image.init()
            if format_id not in Image.SAVE:
                raise ValueError(f"Format '{format_id}' not available in this Pillow build")
            if self.width_var.get() or self.height_var.get():
                self.progress_var.set("Resizing image...")
                try:
                    width = int(self.width_var.get()) if self.width_var.get() else img.width
                    height = int(self.height_var.get()) if self.height_var.get() else img.height
                    img = img.resize((width, height), resample=Image.Resampling.LANCZOS)
                except ValueError:
                    raise ValueError("Invalid dimensions. Please enter valid numbers.")
            if format_id in ("JPEG", "JPEG2000") and img.mode in ("RGBA", "LA", "P"):
                img = img.convert("RGB")
            elif format_id == "GIF" and img.mode not in ("P", "L"):
                img = img.convert("P", palette=Image.ADAPTIVE)
            elif format_id == "PDF" and img.mode == "P":
                img = img.convert("RGB")
            save_params = self.get_save_params(format_id)
            base = os.path.splitext(os.path.basename(self.input_path.get()))[0]
            preferred_ext = None
            for k, v in FORMAT_ALIASES.items():
                if v == format_id and len(k) <= 4:
                    preferred_ext = k
                    break
            ext = preferred_ext or format_id.lower()
            output_path = f"{base}_converted.{ext}"
            self.progress_var.set("Saving image...")
            img.save(output_path, format=format_id, **save_params)
            upload_info = None
            # Upload to Firebase if enabled and logged in
            if self.upload_to_firebase_var.get() and self.firebase_storage is not None and self.firebase_user is not None:
                try:
                    self.progress_var.set("Uploading to Firebase...")
                    # Store under users/<uid>/converted/<filename>
                    uid = self.firebase_user.get('localId') or 'unknown'
                    cloud_path = f"users/{uid}/converted/{os.path.basename(output_path)}"
                    token = self.firebase_user.get('idToken')
                    self.firebase_storage.child(cloud_path).put(output_path, token)
                    # Try to get a download URL
                    try:
                        url = self.firebase_storage.child(cloud_path).get_url(token)
                    except Exception:
                        url = None
                    upload_info = {"cloud_path": cloud_path, "download_url": url}
                    # Also write Firestore metadata doc
                    self._write_firestore_metadata(uid, cloud_path, output_path, None)
                except Exception as upload_err:
                    # Surface upload errors in diagnostics
                    self._firebase_last_error = f"upload_error: {upload_err}"
            # Upload to Cloudinary if enabled
            if self.upload_to_cloudinary_var.get():
                try:
                    c_cfg_path = os.path.join(os.path.dirname(__file__), 'cloudinary_config.json')
                    if os.path.exists(c_cfg_path):
                        with open(c_cfg_path, 'r', encoding='utf-8') as cf:
                            c_cfg = json.load(cf)
                        cloudinary.config(
                            cloud_name=c_cfg.get('cloud_name'),
                            api_key=c_cfg.get('api_key'),
                            api_secret=c_cfg.get('api_secret'),
                            secure=True
                        )
                        res = cloudinary.uploader.upload(output_path, folder='image-converter')
                        upload_info = upload_info or {}
                        upload_info['cloudinary_url'] = res.get('secure_url')
                        # If Firebase auth is present, also persist this URL in Firestore
                        if self.firebase_user is not None:
                            uid = self.firebase_user.get('localId') or 'unknown'
                            self._write_firestore_metadata(uid, res.get('public_id') or '', output_path, upload_info['cloudinary_url'])
                    else:
                        self._firebase_last_error = 'cloudinary_config_missing'
                except Exception as ce:
                    self._firebase_last_error = f"cloudinary_error: {ce}"
            self.root.after(0, lambda: self._conversion_success(output_path, upload_info))
        except Exception as e:
            self.root.after(0, lambda: self._conversion_error(str(e)))

    def _conversion_success(self, output_path, upload_info=None):
        self.progress_bar.stop()
        self.progress_var.set("Conversion completed successfully!")
        self.convert_button.config(state='normal')
        extra = ""
        open_cloud = False
        if upload_info and upload_info.get('cloudinary_url'):
            url = upload_info.get('cloudinary_url')
            try:
                self.root.clipboard_clear()
                self.root.clipboard_append(url)
                extra = f"\n\nCloudinary URL (copied):\n{url}"
                open_cloud = messagebox.askyesno("Success", f"Image converted successfully!\nSaved to: {output_path}{extra}\n\nOpen Cloudinary URL?")
            except Exception:
                extra = f"\n\nCloudinary URL:\n{url}"
                open_cloud = messagebox.askyesno("Success", f"Image converted successfully!\nSaved to: {output_path}{extra}\n\nOpen Cloudinary URL?")
            if open_cloud and url:
                try:
                    webbrowser.open(url)
                except Exception:
                    pass
        else:
            result = messagebox.askyesno("Success", f"Image converted successfully!\nSaved to: {output_path}\n\nOpen file location?")
            if result:
                os.startfile(os.path.dirname(os.path.abspath(output_path)))

    def _conversion_error(self, error_msg):
        self.progress_bar.stop()
        self.progress_var.set("Conversion failed!")
        self.convert_button.config(state='normal')
        if "HEIF" in error_msg or "HEIC" in error_msg:
            error_msg += "\n\nHint: Install 'pillow-heif' for HEIF/HEIC support:\npip install pillow-heif"
        elif "JPEG2000" in error_msg:
            error_msg += "\n\nHint: JPEG 2000 support requires Pillow built with OpenJPEG."
        messagebox.showerror("Conversion Error", error_msg)


def main():
    root = tk.Tk()
    app = ImageConverterGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()