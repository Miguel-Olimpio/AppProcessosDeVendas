import inspect

from app.ui.dialogs.company_details_dialog import CompanyDetailsDialog
from app.ui.dialogs.company_registration_dialog import CompanyRegistrationDialog
from app.ui.dialogs.sales_process_editor_dialog import SalesProcessEditorDialog
from app.ui.dialogs.sales_process_executor_dialog import SalesProcessExecutorDialog
from app.ui.pages.dashboard_page import DashboardPage, _timing_tag
from app.ui.pages.registration_page import _row_matches_query, _status_tag as registration_status_tag
from app.ui.pages.registration_page import RegistrationPage
from app.ui.pages.search_page import SearchPage
from app.ui.pages.search_page import _status_label, _status_tag


def test_company_details_dialog_does_not_offer_register_company_button():
    source = inspect.getsource(CompanyDetailsDialog)

    assert "Cadastrar empresa" not in source


def test_sales_process_executor_uses_contact_registration_actions():
    source = inspect.getsource(SalesProcessExecutorDialog)

    assert "Cadastrar contato" in source
    assert "Atualizar contato" in source
    assert "Informações do contato" in source
    assert "FutureContactDialog" not in source
    assert "Negou serviço" not in source
    assert "Já possui serviço" not in source


def test_sales_process_editor_reload_existing_process_and_stage():
    source = inspect.getsource(SalesProcessEditorDialog)

    assert "self.process = self._resolve_process(self.process)" in source
    assert "flow = self.service.get_full_process(self._current_process_id())" in source
    assert "normalize_id(response.get(\"proxima_etapa_id\"))" in source
    assert "self.flow_tree.column(\"#0\"" in source
    assert "editor_refresh_tree_done" in source
    assert "self._render_stage_form(initial_stage.get(\"etapa_id\"))" in source


def test_sales_process_editor_saves_process_before_first_stage_without_destroying_text():
    source = inspect.getsource(SalesProcessEditorDialog._save_stage_form)

    assert "text = text_box.get" in source
    assert "self._ensure_process_saved()" in source
    assert source.index("text = text_box.get") < source.index("self._ensure_process_saved()")
    assert "self._save_process()" not in source


def test_sales_process_editor_does_not_show_success_popups_for_small_saves():
    source = inspect.getsource(SalesProcessEditorDialog)

    assert '"Fala salva."' in source
    assert '"Resposta salva."' in source
    assert "show_info(\"Sucesso\", \"Fala salva.\")" not in source
    assert "show_info(\"Sucesso\", \"Resposta salva.\")" not in source
    assert "show_info(\"Sucesso\", \"Caminho da resposta salvo.\")" not in source


def test_sales_process_executor_dialog_can_be_maximized():
    source = inspect.getsource(SalesProcessExecutorDialog)

    assert "self.geometry(self._initial_geometry())" in source
    assert "self.minsize(960, 640)" in source
    assert "self.resizable(True, True)" in source
    assert ".transient(" not in source
    assert "self.content.rowconfigure(2, weight=1)" in source
    assert "responses_area.rowconfigure(0, weight=1)" in source


def test_registered_companies_page_has_sales_process_button():
    source = inspect.getsource(RegistrationPage)

    assert "Executar processo de venda" in source
    assert "Apagar" in source
    assert "delete_by_cnpj" in source
    assert "_apply_contact_status" in source
    assert "refazer_contato" in source


def test_converted_companies_page_uses_search_bar_instead_of_cnpj_registration():
    source = inspect.getsource(RegistrationPage)

    assert "self._is_converted_page" in source
    assert "Pesquisa:" in source
    assert "Digite qualquer informação da empresa" in source
    assert "números do documento" in source
    assert "Limpar pesquisa" in source


def test_company_row_search_matches_partial_text_and_cnpj_digits():
    row = {
        "nome_responsavel": "Joao",
        "nome_fantasia": "Fabrica",
        "cnpj": "12.345.678/0001-00",
    }

    assert _row_matches_query(row, "joa") is True
    assert _row_matches_query(row, "Fabric") is True
    assert _row_matches_query(row, "12345678") is True
    assert _row_matches_query(row, "mercado") is False


def test_dashboard_follow_up_area_has_delete_button():
    source = inspect.getsource(DashboardPage)

    assert "Apagar" in source
    assert "delete_follow_up_contact" in source


def test_status_labels_and_tags_for_search_results():
    assert _status_label("cadastrada") == "Cadastrada"
    assert _status_label("convertida") == "Convertida"
    assert _status_label("refazer_contato") == "Refazer contato"
    assert _status_label("negativa") == "Negativa"
    assert _status_label("negou_servico") == "Negativa"
    assert _status_label("ja_possui_servico") == "Negativa"

    assert _status_tag("cadastrada") == "registered"
    assert _status_tag("convertida") == "converted"
    assert _status_tag("refazer_contato") == "registered"
    assert _status_tag("negativa") == "negative"
    assert _status_tag("negou_servico") == "negative"
    assert _status_tag("ja_possui_servico") == "negative"


def test_registration_page_uses_same_status_color_tags():
    assert registration_status_tag("cadastrada") == "registered"
    assert registration_status_tag("convertida") == "converted"
    assert registration_status_tag("refazer_contato") == "registered"
    assert registration_status_tag("negativa") == "negative"
    assert registration_status_tag("negou_servico") == "negative"
    assert registration_status_tag("ja_possui_servico") == "negative"


def test_follow_up_timing_tags_for_dashboard():
    assert _timing_tag("overdue") == "negative"
    assert _timing_tag("today") == "due"
    assert _timing_tag("future") == ""


def test_search_page_has_instructional_placeholders_and_no_results_guidance():
    source = inspect.getsource(SearchPage)

    assert "Ex.: 36140-000 ou 36140000" in source
    assert "Ex.: restaurante ou 5611-2/01" in source
    assert "Dica: CNAE pode ser pesquisado por texto ou número" in source
    assert "Nenhum resultado encontrado. Confira os filtros" in source
    assert "CNAE pode ser texto ou número" in source
    assert "PLACEHOLDER_ENTRY_STYLE" in source


def test_search_page_ignores_placeholder_text_when_building_filters():
    source = inspect.getsource(SearchPage._build_filters)

    assert "self._entry_value(self.cnpj_entry)" in source
    assert "self._entry_value(self.address_entry)" in source
    assert "self._entry_value(self.cep_entry)" in source
    assert "self._entry_value(self.cnae_entry)" in source


def test_company_registration_dialog_is_large_resizable_and_scrollable():
    source = inspect.getsource(CompanyRegistrationDialog)

    assert "self.geometry(self._initial_geometry())" in source
    assert "self.minsize(760, 560)" in source
    assert "self.resizable(True, True)" in source
    assert "ScrollableFrame" in source
    assert "self.scroll.bind_mousewheel_to_children()" in source
