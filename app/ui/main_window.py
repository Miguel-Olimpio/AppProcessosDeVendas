import ttkbootstrap as ttk

from app.config.paths import (
    CONVERTED_COMPANIES_FILE_PATH,
    CSV_FILE_PATH,
    FOLLOW_UP_CONTACTS_FILE_PATH,
    REGISTERED_COMPANIES_FILE_PATH,
    SALES_PROCESSES_FILE_PATH,
)
from app.repositories.company_csv_repository import CompanyCsvRepository
from app.repositories.excel_list_repository import (
    CONVERTED_COMPANY_HEADERS,
    REGISTERED_COMPANY_HEADERS,
    ExcelListRepository,
)
from app.repositories.follow_up_contact_repository import FollowUpContactRepository
from app.repositories.sales_process_repository import SalesProcessRepository
from app.services.company_registration_service import CompanyRegistrationService
from app.services.company_search_service import CompanySearchService
from app.services.sales_process_service import SalesProcessService
from app.ui.components.header import Header
from app.ui.components.sidebar import Sidebar
from app.ui.pages.dashboard_page import DashboardPage
from app.ui.pages.registration_page import RegistrationPage
from app.ui.pages.sales_process_page import SalesProcessPage
from app.ui.pages.search_page import SearchPage
from app.ui.window_icon import apply_window_icon, set_app_user_model_id


class MainWindow:
    def __init__(self):
        set_app_user_model_id()
        self.root = ttk.Window(themename="flatly")
        self.root.title("ConsultaEmpresas")
        apply_window_icon(self.root)
        self.root.geometry("1180x720")
        self.root.minsize(980, 620)
        self.root.configure(background="#f4f8fc")
        self._configure_styles()

        self.company_repository = CompanyCsvRepository(CSV_FILE_PATH)
        self.search_service = CompanySearchService()
        self.registration_service = CompanyRegistrationService(self.company_repository)
        self.registered_repository = ExcelListRepository(
            REGISTERED_COMPANIES_FILE_PATH,
            default_headers=REGISTERED_COMPANY_HEADERS,
            sheet_title="EmpresasCadastradas",
        )
        self.converted_repository = ExcelListRepository(
            CONVERTED_COMPANIES_FILE_PATH,
            default_headers=CONVERTED_COMPANY_HEADERS,
            sheet_title="EmpresasConvertidas",
        )
        self.sales_process_repository = SalesProcessRepository(SALES_PROCESSES_FILE_PATH)
        self.follow_up_repository = FollowUpContactRepository(FOLLOW_UP_CONTACTS_FILE_PATH)
        self.sales_process_service = SalesProcessService(
            self.sales_process_repository,
            follow_up_repository=self.follow_up_repository,
        )

        self.root.columnconfigure(1, weight=1)
        self.root.rowconfigure(0, weight=1)

        self.sidebar = Sidebar(self.root, self.show_page)
        self.sidebar.grid(row=0, column=0, sticky="ns")

        self.main_area = ttk.Frame(self.root, style="App.TFrame")
        self.main_area.grid(row=0, column=1, sticky="nsew")
        self.main_area.columnconfigure(0, weight=1)
        self.main_area.rowconfigure(1, weight=1)

        self.header = Header(self.main_area, "Início")
        self.header.grid(row=0, column=0, sticky="ew")

        self.content = ttk.Frame(self.main_area, style="App.TFrame")
        self.content.grid(row=1, column=0, sticky="nsew")
        self.content.columnconfigure(0, weight=1)
        self.content.rowconfigure(0, weight=1)

        self.pages = {}
        self._create_pages()
        self.show_page("dashboard")

    def _create_pages(self):
        self.pages = {
            "dashboard": (
                "Início",
                DashboardPage(
                    self.content,
                    self.sales_process_service,
                    self.registration_service,
                    self.registered_repository,
                    self.converted_repository,
                    on_company_registered=self._refresh_registered_page,
                ),
            ),
            "search": (
                "Localizar Empresas",
                SearchPage(
                    self.content,
                    self.company_repository,
                    self.search_service,
                    self.registration_service,
                    self.registered_repository,
                    self.converted_repository,
                    self.sales_process_service,
                    on_company_registered=self._refresh_registered_page,
                ),
            ),
            "sales_processes": (
                "Processos de Venda",
                SalesProcessPage(self.content, self.sales_process_service),
            ),
            "registered": (
                "Empresas Cadastradas",
                RegistrationPage(
                    self.content,
                    "Empresas Cadastradas",
                    self.registration_service,
                    self.registered_repository,
                    self.sales_process_service,
                    self.converted_repository,
                    on_company_registered=self._refresh_registered_page,
                ),
            ),
            "converted": (
                "Empresas Convertidas",
                RegistrationPage(
                    self.content,
                    "Empresas Convertidas",
                    self.registration_service,
                    self.converted_repository,
                ),
            ),
        }

        for _, page in self.pages.values():
            page.grid(row=0, column=0, sticky="nsew")

    def show_page(self, page_key):
        title, page = self.pages[page_key]
        self.header.set_title(title)
        self.sidebar.set_active(page_key)
        if hasattr(page, "refresh"):
            page.refresh()
        page.tkraise()

    def _refresh_registered_page(self):
        page_data = self.pages.get("registered")
        if page_data and hasattr(page_data[1], "refresh"):
            page_data[1].refresh()
        dashboard_data = self.pages.get("dashboard")
        if dashboard_data and hasattr(dashboard_data[1], "refresh"):
            dashboard_data[1].refresh()

    def run(self):
        self.root.mainloop()

    def _configure_styles(self):
        style = ttk.Style()
        primary = "#005ca9"
        primary_dark = "#003f7d"
        active_blue = "#d9ecff"
        background = "#f4f8fc"
        white = "#ffffff"
        muted = "#5f6f7f"

        style.configure("App.TFrame", background=background)
        style.configure("Header.TFrame", background=white)
        style.configure("Card.TFrame", background=white, relief="flat")

        style.configure("Sidebar.TFrame", background=primary)
        style.configure("SidebarTitle.TLabel", background=primary, foreground=white)
        style.configure("SidebarFooter.TLabel", background=primary, foreground="#d8ebff", font=("Segoe UI", 8))
        style.configure("SidebarFooterName.TLabel", background=primary, foreground=white, font=("Segoe UI", 9, "bold"))
        style.configure(
            "Sidebar.TButton",
            font=("Segoe UI", 10),
            background=primary,
            foreground=white,
            bordercolor=primary,
            focusthickness=0,
            padding=(10, 8),
        )
        style.map(
            "Sidebar.TButton",
            background=[("active", primary_dark), ("pressed", primary_dark)],
            foreground=[("active", white), ("pressed", white)],
        )
        style.configure(
            "SidebarActive.TButton",
            font=("Segoe UI", 10, "bold"),
            background=active_blue,
            foreground=primary_dark,
            bordercolor=active_blue,
            focusthickness=0,
            padding=(10, 8),
        )
        style.map(
            "SidebarActive.TButton",
            background=[("active", active_blue), ("pressed", active_blue)],
            foreground=[("active", primary_dark), ("pressed", primary_dark)],
        )

        style.configure("TLabel", background=background)
        style.configure("Muted.TLabel", background=background, foreground=muted)
        style.configure("Card.TLabel", background=white, foreground="#1f2d3d")
        style.configure("Primary.TLabel", background=background, foreground=primary)
        style.configure("HeaderTitle.TLabel", background=white, foreground=primary)
        style.configure("TButton", padding=(12, 7))
        style.configure("TEntry", padding=(8, 5))
        style.configure("Placeholder.TEntry", padding=(8, 5), foreground="#8a98a8")

        style.configure("TLabelframe", background=background, bordercolor="#d6e4f2")
        style.configure("TLabelframe.Label", font=("Segoe UI", 10, "bold"), foreground=primary)
        style.configure("Treeview", rowheight=30, font=("Segoe UI", 10), background=white, fieldbackground=white)
        style.configure(
            "Treeview.Heading",
            font=("Segoe UI", 10, "bold"),
            anchor="center",
            background=primary,
            foreground=white,
        )
