import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import threading
import queue
import json
import os
from linkedin_bot import LinkedInBot
from logger import logger_instance as logger

class LinkedInAutomationGUI:
    """
    Modern Tkinter-based GUI for LinkedIn Automation.
    Uses themed widgets and thread-safe logging.
    """
    def __init__(self, root):
        self.root = root
        self.root.title("LinkedIn Professional Automation Tool")
        self.root.geometry("800x700")
        self.root.configure(bg="#f0f2f5")
        
        # Threading support
        self.log_queue = queue.Queue()
        self.automation_thread = None
        self.bot = None
        
        # Setup Styles
        self._setup_styles()
        
        # Variables
        self.email_var = tk.StringVar()
        self.password_var = tk.StringVar()
        self.keyword_var = tk.StringVar()
        self.max_requests_var = tk.StringVar(value="25")
        self.use_note_var = tk.BooleanVar(value=True)
        self.status_var = tk.StringVar(value="Status: Idle")
        
        self._create_widgets()
        self._load_config()
        
        # Start queue poller
        self.root.after(100, self._poll_log_queue)

    def _setup_styles(self):
        style = ttk.Style()
        style.theme_use('clam')
        
        # Primary colors
        primary_color = "#0077b5" # LinkedIn Blue
        bg_color = "#f0f2f5"
        
        style.configure("TFrame", background=bg_color)
        style.configure("TLabel", background=bg_color, font=("Segoe UI", 10))
        style.configure("Header.TLabel", background=bg_color, font=("Segoe UI", 16, "bold"), foreground=primary_color)
        style.configure("Status.TLabel", background=bg_color, font=("Segoe UI", 9, "italic"))
        
        style.configure("Action.TButton", 
                        font=("Segoe UI", 10, "bold"), 
                        padding=10, 
                        background=primary_color, 
                        foreground="white")
        style.map("Action.TButton", background=[("active", "#005e93")])
        
        style.configure("Stop.TButton", 
                        font=("Segoe UI", 10, "bold"), 
                        padding=10, 
                        background="#dc3545", 
                        foreground="white")
        style.map("Stop.TButton", background=[("active", "#bb2d3b")])

    def _create_widgets(self):
        main_frame = ttk.Frame(self.root, padding="30")
        main_frame.pack(fill="both", expand=True)

        # Header
        ttk.Label(main_frame, text="LinkedIn Automation Engine", style="Header.TLabel").pack(pady=(0, 20))

        # Config Grid
        grid_frame = ttk.Frame(main_frame)
        grid_frame.pack(fill="x", pady=10)

        # Left Column (Credentials)
        self._add_labeled_entry(grid_frame, "LinkedIn Email:", self.email_var, 0, 0)
        self._add_labeled_entry(grid_frame, "Password:", self.password_var, 1, 0, show="*")

        # Right Column (Parameters)
        self._add_labeled_entry(grid_frame, "Search Keyword:", self.keyword_var, 0, 1)
        self._add_labeled_entry(grid_frame, "Max Requests/Day:", self.max_requests_var, 1, 1)

        # Note Section
        note_frame = ttk.Frame(main_frame)
        note_frame.pack(fill="x", pady=15)
        ttk.Checkbutton(note_frame, text="Include Personalized Note", variable=self.use_note_var).pack(anchor="w")
        
        self.note_text = scrolledtext.ScrolledText(note_frame, height=4, font=("Segoe UI", 9))
        self.note_text.pack(fill="x", pady=5)
        self.note_text.insert("1.0", "Hi {name}, I noticed your profile in the {keyword} space and would love to connect!")

        # Control Buttons
        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(fill="x", pady=20)
        
        self.start_btn = ttk.Button(btn_frame, text="▶ START AUTOMATION", style="Action.TButton", command=self.start_automation)
        self.start_btn.pack(side="left", padx=5, expand=True, fill="x")
        
        self.stop_btn = ttk.Button(btn_frame, text="⏹ STOP", style="Stop.TButton", command=self.stop_automation, state="disabled")
        self.stop_btn.pack(side="left", padx=5, expand=True, fill="x")

        # Log Window
        ttk.Label(main_frame, text="Real-time Execution Logs:", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        self.log_display = scrolledtext.ScrolledText(main_frame, height=12, bg="black", fg="#00ff00", font=("Consolas", 9))
        self.log_display.pack(fill="both", expand=True, pady=5)

        # Status Bar
        self.status_label = ttk.Label(main_frame, textvariable=self.status_var, style="Status.TLabel")
        self.status_label.pack(anchor="w", pady=5)

    def _add_labeled_entry(self, parent, label_text, variable, row, col, show=None):
        frame = ttk.Frame(parent, padding=5)
        frame.grid(row=row, column=col, sticky="ew")
        parent.columnconfigure(col, weight=1)
        
        ttk.Label(frame, text=label_text).pack(anchor="w")
        ttk.Entry(frame, textvariable=variable, show=show).pack(fill="x", pady=2)

    def _load_config(self):
        if os.path.exists("config.json"):
            try:
                with open("config.json", "r") as f:
                    config = json.load(f)
                    self.email_var.set(config.get("email", ""))
                    self.password_var.set(config.get("password", ""))
                    self.max_requests_var.set(str(config.get("max_requests_per_day", 25)))
                    
                    keywords = config.get("keywords", [])
                    if keywords:
                        self.keyword_var.set(keywords[0])
                    
                    self.use_note_var.set(config.get("include_note", True))
                    
                    if "default_note" in config:
                        self.note_text.delete("1.0", tk.END)
                        self.note_text.insert("1.0", config["default_note"])
            except Exception as e:
                logger.error(f"Error loading GUI config: {e}")

    def _save_config(self):
        config = {
            "email": self.email_var.get(),
            "password": self.password_var.get(),
            "max_requests_per_day": int(self.max_requests_var.get() or 25),
            "keywords": [self.keyword_var.get()],
            "include_note": self.use_note_var.get(),
            "default_note": self.note_text.get("1.0", tk.END).strip()
        }
        with open("config.json", "w") as f:
            json.dump(config, f, indent=4)

    def update_status(self, message):
        """Thread-safe status and log update."""
        self.log_queue.put(message)

    def _poll_log_queue(self):
        try:
            while True:
                msg = self.log_queue.get_nowait()
                timestamp = threading.current_thread().name # Or just use datetime
                self.log_display.insert(tk.END, f"[{threading.current_thread().name}] {msg}\n")
                self.log_display.see(tk.END)
                self.status_var.set(f"Status: {msg[:50]}...")
        except queue.Empty:
            pass
        finally:
            self.root.after(100, self._poll_log_queue)

    def start_automation(self):
        if not self.email_var.get() or not self.password_var.get():
            messagebox.showwarning("Incomplete Data", "Please provide LinkedIn credentials.")
            return

        self._save_config()
        self.start_btn.config(state="disabled")
        self.stop_btn.config(state="normal")
        
        # Launch automation thread
        self.automation_thread = threading.Thread(
            target=self._run_automation_task, 
            name="BotThread", 
            daemon=True
        )
        self.automation_thread.start()

    def _run_automation_task(self):
        try:
            self.update_status("Starting Engine...")
            self.bot = LinkedInBot(status_callback=self.update_status)
            
            if not self.bot.init_driver():
                return
                
            if not self.bot.login_flow(self.email_var.get(), self.password_var.get()):
                return
                
            keyword = self.keyword_var.get()
            max_reqs = int(self.max_requests_var.get() or 25)
            note = self.note_text.get("1.0", tk.END).strip() if self.use_note_var.get() else None
            
            self.bot.run_automation(keyword, max_reqs, note)
            
        except Exception as e:
            self.update_status(f"FATAL ERROR: {e}")
            logger.exception(e)
        finally:
            if self.bot:
                self.bot.close()
            self.root.after(0, self._reset_ui)

    def _reset_ui(self):
        self.start_btn.config(state="normal")
        self.stop_btn.config(state="disabled")
        self.status_var.set("Status: Idle")

    def stop_automation(self):
        if self.bot:
            self.bot.stop()
            self.update_status("Stopping... please wait for cleanup.")

    def on_closing(self):
        if self.bot:
            self.bot.stop()
            self.bot.close()
        self.root.destroy()