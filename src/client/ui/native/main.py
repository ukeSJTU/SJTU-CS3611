import random
from tkinter import messagebox

import ttkbootstrap as ttk

# Disable localization to fix error after nuitka building: _tkinter.TclError: invalid command name "::msgcat::mcmset"
import ttkbootstrap.localization

ttkbootstrap.localization.initialize_localities = bool


class ModernApp:
    def __init__(self):
        # Create the main window with a modern theme
        self.root = ttk.Window(
            themename="superhero"
        )  # You can try: superhero, darkly, solar, cyborg, vapor
        self.root.title("Modern Tkinter App with ttkbootstrap")
        # self.root.geometry("400x500")
        self.root.state("zoomed")

        self.setup_ui()

    def setup_ui(self):
        # Main container with padding
        main_frame = ttk.Frame(self.root, padding=20)
        main_frame.pack(fill="both", expand=True)

        # Title
        title_label = ttk.Label(
            main_frame,
            text="🚀 Modern GUI App",
            font=("Arial", 18, "bold"),
            style="info",
        )

        title_label.pack(pady=(0, 20))

        # Entry section
        entry_frame = ttk.LabelFrame(main_frame, text="User Input", padding=15)
        entry_frame.pack(fill="x", pady=(0, 15))

        ttk.Label(entry_frame, text="Enter your name:").pack(anchor="w")
        self.name_var = ttk.StringVar()
        self.name_entry = ttk.Entry(
            entry_frame, textvariable=self.name_var, font=("Arial", 11), width=30
        )
        self.name_entry.pack(fill="x", pady=(5, 0))

        # Buttons section
        button_frame = ttk.LabelFrame(main_frame, text="Actions", padding=15)
        button_frame.pack(fill="x", pady=(0, 15))

        # Button row 1
        btn_row1 = ttk.Frame(button_frame)
        btn_row1.pack(fill="x", pady=(0, 10))

        ttk.Button(
            btn_row1,
            text="Say Hello",
            command=self.say_hello,
            style="success",
            width=15,
        ).pack(side="left", padx=(0, 10))

        ttk.Button(
            btn_row1,
            text="Random Color",
            command=self.change_theme,
            style="warning",
            width=15,
        ).pack(side="left")

        # Button row 2
        btn_row2 = ttk.Frame(button_frame)
        btn_row2.pack(fill="x")

        ttk.Button(
            btn_row2,
            text="Clear",
            command=self.clear_text,
            style="secondary",
            width=15,
        ).pack(side="left", padx=(0, 10))

        ttk.Button(
            btn_row2, text="Exit", command=self.root.quit, style="danger", width=15
        ).pack(side="left")

        # Progress bar section
        progress_frame = ttk.LabelFrame(main_frame, text="Progress Demo", padding=15)
        progress_frame.pack(fill="x", pady=(0, 15))

        self.progress = ttk.Progressbar(
            progress_frame, mode="determinate", style="success", length=300
        )
        self.progress.pack(pady=(0, 10))

        ttk.Button(
            progress_frame,
            text="Start Progress",
            command=self.start_progress,
            style="info-outline",
        ).pack()

        # Status section
        status_frame = ttk.LabelFrame(main_frame, text="Status", padding=15)
        status_frame.pack(fill="x")

        self.status_var = ttk.StringVar(value="Ready")
        self.status_label = ttk.Label(
            status_frame,
            textvariable=self.status_var,
            font=("Arial", 10),
            style="secondary",
        )
        self.status_label.pack()

    def say_hello(self):
        name = self.name_var.get().strip()
        if name:
            messagebox.showinfo(
                "Greeting", f"Hello, {name}! 👋\nWelcome to the modern GUI!"
            )
            self.status_var.set(f"Greeted {name}")
        else:
            messagebox.showwarning("Warning", "Please enter your name first!")
            self.status_var.set("Name required")

    def clear_text(self):
        self.name_var.set("")
        self.progress["value"] = 0
        self.status_var.set("Cleared")

    def change_theme(self):
        themes = [
            "superhero",
            "darkly",
            "solar",
            "cyborg",
            "vapor",
            "cosmo",
            "flatly",
            "journal",
        ]
        current_theme = random.choice(themes)
        self.root.style.theme_use(current_theme)
        self.status_var.set(f"Theme changed to: {current_theme}")

    def start_progress(self):
        self.progress["value"] = 0
        self.update_progress()

    def update_progress(self):
        if self.progress["value"] < 100:
            self.progress["value"] += 10
            self.status_var.set(f"Progress: {int(self.progress['value'])}%")
            self.root.after(200, self.update_progress)
        else:
            self.status_var.set("Progress completed! ✅")


def main():
    app = ModernApp()
    app.root.mainloop()


if __name__ == "__main__":
    main()
