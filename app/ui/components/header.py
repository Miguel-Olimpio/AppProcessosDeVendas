import ttkbootstrap as ttk


class Header(ttk.Frame):
    def __init__(self, master, title):
        super().__init__(master, padding=(24, 18, 24, 12), style="Header.TFrame")

        self.columnconfigure(0, weight=1)

        self.title_label = ttk.Label(
            self,
            text=title,
            font=("Segoe UI", 18, "bold"),
            style="HeaderTitle.TLabel",
            anchor="w",
            justify="left",
            wraplength=760,
        )
        self.title_label.grid(row=0, column=0, sticky="w")

    def set_title(self, title):
        self.title_label.configure(text=title)
