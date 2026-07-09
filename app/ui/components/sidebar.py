import ttkbootstrap as ttk


class Sidebar(ttk.Frame):
    def __init__(self, master, on_navigate):
        super().__init__(master, padding=(14, 18), style="Sidebar.TFrame")
        self.on_navigate = on_navigate
        self.buttons = {}

        self.configure(width=220)
        self.grid_propagate(False)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(6, weight=1)

        title = ttk.Label(
            self,
            text="Consulta\nEmpresas",
            font=("Segoe UI", 14, "bold"),
            style="SidebarTitle.TLabel",
            anchor="center",
            justify="center",
        )
        title.grid(row=0, column=0, sticky="ew", pady=(0, 20))

        self._add_nav_button("dashboard", "Início", 1)
        self._add_nav_button("search", "Localizar Empresas", 2)
        self._add_nav_button("sales_processes", "Processos de Venda", 3)
        self._add_nav_button("registered", "Cadastradas", 4)
        self._add_nav_button("converted", "Convertidas", 5)

        footer = ttk.Frame(self, style="Sidebar.TFrame")
        footer.grid(row=7, column=0, sticky="sew", pady=(20, 0))
        footer.columnconfigure(0, weight=1)

        ttk.Label(
            footer,
            text="Desenvolvido por",
            style="SidebarFooter.TLabel",
            anchor="center",
            justify="center",
        ).grid(row=0, column=0, sticky="ew")
        ttk.Label(
            footer,
            text="Miguel Olimpio",
            style="SidebarFooterName.TLabel",
            anchor="center",
            justify="center",
        ).grid(row=1, column=0, sticky="ew", pady=(2, 0))
        ttk.Label(
            footer,
            text="Agente Local de Inovação",
            style="SidebarFooter.TLabel",
            anchor="center",
            justify="center",
            wraplength=170,
        ).grid(row=2, column=0, sticky="ew", pady=(2, 0))

    def _add_nav_button(self, page_key, text, row):
        button = ttk.Button(
            self,
            text=text,
            style="Sidebar.TButton",
            command=lambda: self.on_navigate(page_key),
        )
        button.grid(row=row, column=0, sticky="ew", pady=4)
        self.buttons[page_key] = button

    def set_active(self, page_key):
        for key, button in self.buttons.items():
            button.configure(style="SidebarActive.TButton" if key == page_key else "Sidebar.TButton")
