from app.ui.dialogs.sales_process_editor_dialog import _text


def test_editor_text_helper_returns_plain_string_for_tk_text_widgets():
    assert _text(None) == ""
    assert _text("Descricao") == "Descricao"
    assert _text(("Parte 1", None, "Parte 2")) == "Parte 1 Parte 2"
