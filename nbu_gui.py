import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import tkinter.scrolledtext as scrolledtext
import threading
import logging
import queue
import os
import sys

# Import the parser function from our script
try:
    from nbu_parser import run_parser
except ImportError:
    messagebox.showerror("Error", "Could not find nbu_parser.py!")
    sys.exit(1)

class QueueHandler(logging.Handler):
    """Custom logging handler to send logs to the GUI thread."""
    def __init__(self, log_queue):
        super().__init__()
        self.log_queue = log_queue

    def emit(self, record):
        msg = self.format(record)
        self.log_queue.put(msg)

class NBUParserGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("NBU Params Parser")
        self.root.geometry("700x500")
        self.root.minsize(500, 400)

        self.output_dir = tk.StringVar(value=os.getcwd())
        self.log_queue = queue.Queue()
        self.is_running = False

        self.setup_ui()
        self.setup_logging()

        # Start polling the log queue
        self.root.after(100, self.poll_log_queue)

    def setup_ui(self):
        # Main Frame
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)

        # Output Directory Selection
        dir_frame = ttk.Frame(main_frame)
        dir_frame.pack(fill=tk.X, pady=(0, 10))

        ttk.Label(dir_frame, text="Output Directory:").pack(side=tk.LEFT, padx=(0, 5))
        ttk.Entry(dir_frame, textvariable=self.output_dir, state="readonly").pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
        ttk.Button(dir_frame, text="Browse...", command=self.browse_dir).pack(side=tk.LEFT)

        # Run Button
        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(fill=tk.X, pady=(0, 10))
        
        self.run_btn = ttk.Button(btn_frame, text="Start Download", command=self.start_download)
        self.run_btn.pack(side=tk.LEFT)
        
        self.dry_run_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(btn_frame, text="Dry Run (Test only)", variable=self.dry_run_var).pack(side=tk.LEFT, padx=(10, 0))

        # Log Console
        ttk.Label(main_frame, text="Log Output:").pack(anchor=tk.W)
        self.log_area = scrolledtext.ScrolledText(main_frame, wrap=tk.WORD, state="disabled", font=("Consolas", 9))
        self.log_area.pack(fill=tk.BOTH, expand=True, pady=(5, 0))

    def setup_logging(self):
        # Configure the logger used in nbu_parser
        parser_logger = logging.getLogger("nbu_parser")
        
        # Remove existing handlers to avoid duplicate prints in console
        if parser_logger.hasHandlers():
            parser_logger.handlers.clear()
            
        parser_logger.setLevel(logging.INFO)
        
        handler = QueueHandler(self.log_queue)
        formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S")
        handler.setFormatter(formatter)
        parser_logger.addHandler(handler)

    def browse_dir(self):
        selected_dir = filedialog.askdirectory(initialdir=self.output_dir.get())
        if selected_dir:
            self.output_dir.set(selected_dir)

    def poll_log_queue(self):
        while not self.log_queue.empty():
            try:
                msg = self.log_queue.get_nowait()
                self.log_area.config(state="normal")
                self.log_area.insert(tk.END, msg + "\n")
                self.log_area.see(tk.END)
                self.log_area.config(state="disabled")
            except queue.Empty:
                break
        
        self.root.after(100, self.poll_log_queue)

    def start_download(self):
        if self.is_running:
            return

        self.is_running = True
        self.run_btn.config(state="disabled")
        
        # Clear log area
        self.log_area.config(state="normal")
        self.log_area.delete(1.0, tk.END)
        self.log_area.config(state="disabled")

        # Run in a separate thread so GUI doesn't freeze
        thread = threading.Thread(target=self.run_parser_thread)
        thread.daemon = True
        thread.start()

    def run_parser_thread(self):
        try:
            run_parser(output_dir=self.output_dir.get(), dry_run=self.dry_run_var.get())
        except Exception as e:
            logging.getLogger("nbu_parser").error(f"Error during execution: {e}")
        finally:
            self.root.after(0, self.download_finished)

    def download_finished(self):
        self.is_running = False
        self.run_btn.config(state="normal")
        messagebox.showinfo("Done", "Process finished! Check logs for details.")

if __name__ == "__main__":
    root = tk.Tk()
    app = NBUParserGUI(root)
    root.mainloop()
