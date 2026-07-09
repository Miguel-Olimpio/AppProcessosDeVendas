from datetime import date
from openpyxl import load_workbook

from app.repositories.follow_up_contact_repository import FollowUpContactRepository
from app.repositories.sales_process_repository import SALES_PROCESS_SHEETS, SalesProcessRepository
from app.services.sales_process_service import (
    ACTION_FINISH,
    ACTION_FUTURE_CONTACT,
    ACTION_LABELS,
    ACTION_MARK_CONVERTED,
    ACTION_NEXT_STEP,
    ACTION_REGISTER_COMPANY,
    FOLLOW_UP_DONE,
    FOLLOW_UP_PENDING,
    SalesProcessExecutor,
    SalesProcessService,
    normalize_id,
)


def _service(tmp_path):
    repository = SalesProcessRepository(tmp_path / "processos_venda.xlsx")
    return SalesProcessService(repository), repository


def _service_with_follow_up_file(tmp_path):
    repository = SalesProcessRepository(tmp_path / "processos_venda.xlsx")
    follow_repository = FollowUpContactRepository(tmp_path / "contatos_refazer.xlsx")
    return SalesProcessService(repository, follow_repository), repository, follow_repository


def test_create_sales_process_workbook_with_expected_sheets(tmp_path):
    service, repository = _service(tmp_path)

    assert service.list_processes() == []

    workbook = load_workbook(repository.file_path, read_only=True)
    try:
        assert set(SALES_PROCESS_SHEETS).issubset(set(workbook.sheetnames))
        for sheet_name, headers in SALES_PROCESS_SHEETS.items():
            sheet_headers = [cell.value for cell in next(workbook[sheet_name].iter_rows(max_row=1))]
            assert sheet_headers == headers
    finally:
        workbook.close()


def test_create_process_stage_and_response(tmp_path):
    service, _repository = _service(tmp_path)

    process = service.create_process("Venda de Seguro", "Roteiro simples")
    stage = service.create_stage(process["processo_id"], "Voce tem interesse?", is_initial=True)
    response = service.create_response(
        stage["etapa_id"],
        "Sim",
        ACTION_FINISH,
    )

    assert service.list_processes()[0]["nome"] == "Venda de Seguro"
    assert service.get_initial_stage(process["processo_id"])["texto"] == "Voce tem interesse?"
    assert service.list_responses(stage["etapa_id"])[0]["texto_resposta"] == "Sim"
    assert response["tipo_acao"] == ACTION_FINISH


def test_executor_goes_to_next_stage_and_can_go_back(tmp_path):
    service, _repository = _service(tmp_path)
    process = service.create_process("Venda de Seguro")
    first_stage = service.create_stage(process["processo_id"], "Pergunta inicial", is_initial=True)
    second_stage = service.create_stage(process["processo_id"], "Pergunta seguinte")
    response = service.create_response(
        first_stage["etapa_id"],
        "Sim",
        ACTION_NEXT_STEP,
        second_stage["etapa_id"],
    )

    executor = SalesProcessExecutor(service, process["processo_id"])

    assert executor.current_stage["etapa_id"] == first_stage["etapa_id"]
    result = executor.choose_response(response["resposta_id"])
    assert result["action"] == ACTION_NEXT_STEP
    assert executor.current_stage["etapa_id"] == second_stage["etapa_id"]

    executor.back()
    assert executor.current_stage["etapa_id"] == first_stage["etapa_id"]


def test_response_can_create_and_link_next_question(tmp_path):
    service, _repository = _service(tmp_path)
    process = service.create_process("Venda do produto Y")
    first_stage = service.create_stage(
        process["processo_id"],
        "Ola, estou vendendo Y. Gostaria de saber mais?",
        is_initial=True,
    )

    response, next_stage = service.create_response_with_new_stage(
        first_stage["etapa_id"],
        "Sim",
        "Que bom. Quer comprar?",
    )

    saved_response = service.get_response(response["resposta_id"])
    executor = SalesProcessExecutor(service, process["processo_id"])
    executor.choose_response(response["resposta_id"])

    assert saved_response["tipo_acao"] == ACTION_NEXT_STEP
    assert saved_response["proxima_etapa_id"] == next_stage["etapa_id"]
    assert executor.current_stage["texto"] == "Que bom. Quer comprar?"


def test_response_without_next_question_is_dialog_endpoint(tmp_path):
    service, _repository = _service(tmp_path)
    process = service.create_process("Venda do produto Y")
    stage = service.create_stage(process["processo_id"], "Deseja saber mais?", is_initial=True)
    response = service.create_response(stage["etapa_id"], "Nao", ACTION_FINISH, "")

    result = SalesProcessExecutor(service, process["processo_id"]).choose_response(
        response["resposta_id"]
    )

    assert result["action"] == ACTION_FINISH
    assert result["stage"]["etapa_id"] == stage["etapa_id"]


def test_response_next_question_can_be_created_and_edited(tmp_path):
    service, _repository = _service(tmp_path)
    process = service.create_process("Venda do produto Y")
    stage = service.create_stage(process["processo_id"], "Deseja saber mais?", is_initial=True)
    response = service.create_response(stage["etapa_id"], "Sim", ACTION_FINISH, "")

    next_stage = service.set_response_next_stage(
        response["resposta_id"],
        "Sim",
        "Primeira versao da proxima fala",
    )
    service.set_response_next_stage(
        response["resposta_id"],
        "Sim",
        "Versao editada da proxima fala",
    )

    saved_response = service.get_response(response["resposta_id"])
    stages = service.list_stages(process["processo_id"])

    assert saved_response["tipo_acao"] == ACTION_NEXT_STEP
    assert saved_response["proxima_etapa_id"] == next_stage["etapa_id"]
    assert service.get_stage(next_stage["etapa_id"])["texto"] == "Versao editada da proxima fala"
    assert len(stages) == 2


def test_process_flow_loads_stages_responses_and_next_stage_links(tmp_path):
    service, _repository = _service(tmp_path)
    process = service.create_process("Venda guiada")
    initial = service.create_stage(process["processo_id"], "Pergunta inicial", is_initial=True)
    yes_response, yes_stage = service.create_response_with_new_stage(
        initial["etapa_id"],
        "Sim",
        "Proxima pergunta do sim",
    )
    no_response, no_stage = service.create_response_with_new_stage(
        initial["etapa_id"],
        "Nao",
        "Proxima pergunta do nao",
    )

    flow = service.get_process_flow(process["processo_id"])
    initial_id = initial["etapa_id"]

    assert flow["process"]["processo_id"] == process["processo_id"]
    assert flow["initial_stage"]["etapa_id"] == initial_id
    assert flow["stages_by_id"][yes_stage["etapa_id"]]["texto"] == "Proxima pergunta do sim"
    assert flow["stages_by_id"][no_stage["etapa_id"]]["texto"] == "Proxima pergunta do nao"
    responses = flow["responses_by_stage"][initial_id]
    assert {response["resposta_id"] for response in responses} == {
        yes_response["resposta_id"],
        no_response["resposta_id"],
    }
    assert {
        response["proxima_etapa_id"]
        for response in responses
    } == {yes_stage["etapa_id"], no_stage["etapa_id"]}


def test_process_flow_normalizes_numeric_ids(tmp_path):
    service, repository = _service(tmp_path)
    repository.append_row(
        "Processos",
        {
            "processo_id": 1,
            "nome": "Processo numerico",
            "descricao": "",
            "active": True,
        },
    )
    repository.append_row(
        "Etapas",
        {
            "etapa_id": 10,
            "processo_id": 1.0,
            "ordem": 1,
            "texto": "Pergunta inicial",
            "is_inicial": True,
            "active": True,
        },
    )
    repository.append_row(
        "Respostas",
        {
            "resposta_id": 20,
            "etapa_id": 10.0,
            "texto_resposta": "Sim",
            "tipo_acao": ACTION_FINISH,
            "proxima_etapa_id": "",
            "active": True,
        },
    )

    flow = service.get_full_process("1")

    assert normalize_id(1.0) == "1"
    assert flow["process"]["nome"] == "Processo numerico"
    assert flow["initial_stage"]["texto"] == "Pergunta inicial"
    assert len(flow["responses_by_stage"]["10"]) == 1

    service.update_stage("10", "Pergunta editada", is_initial=True, order=1)
    service.update_response("20", "Resposta editada", ACTION_FINISH, "")

    assert service.get_stage(10.0)["texto"] == "Pergunta editada"
    assert service.get_response(20.0)["texto_resposta"] == "Resposta editada"


def test_each_client_response_follows_its_own_dialog_line(tmp_path):
    service, _repository = _service(tmp_path)
    process = service.create_process("Venda do produto Y")
    initial = service.create_stage(
        process["processo_id"],
        "Ola, meu nome e X. Estou oferecendo Y. Gostaria de saber mais?",
        is_initial=True,
    )
    service.create_stage(process["processo_id"], "Fala solta com ordem menor", order=0)

    yes_response, yes_stage = service.create_response_with_new_stage(
        initial["etapa_id"],
        "Sim",
        "Otimo. Nosso produto Y resolve este problema. Quer contratar agora?",
    )
    no_response, no_stage = service.create_response_with_new_stage(
        initial["etapa_id"],
        "Nao",
        "Entendo. Voce nao ve necessidade ou ja possui outra solucao?",
    )
    has_product_response, has_product_stage = service.create_response_with_new_stage(
        initial["etapa_id"],
        "Ja tenho esse produto",
        "Perfeito. Posso retornar quando estiver proximo da renovacao?",
    )

    yes_executor = SalesProcessExecutor(service, process["processo_id"])
    no_executor = SalesProcessExecutor(service, process["processo_id"])
    has_product_executor = SalesProcessExecutor(service, process["processo_id"])

    yes_executor.choose_response(yes_response["resposta_id"])
    no_executor.choose_response(no_response["resposta_id"])
    has_product_executor.choose_response(has_product_response["resposta_id"])

    assert yes_executor.current_stage["etapa_id"] == yes_stage["etapa_id"]
    assert no_executor.current_stage["etapa_id"] == no_stage["etapa_id"]
    assert has_product_executor.current_stage["etapa_id"] == has_product_stage["etapa_id"]


def test_save_future_contact(tmp_path):
    service, _repository = _service(tmp_path)
    process = service.create_process("Consultoria")
    company = {"Razão Social": "Empresa A", "CNPJ completo": "12.345.678/0001-99"}

    row = service.save_future_contact(
        company,
        process,
        "10/05/2026",
        "Retornar depois",
        "Ligar pela manha",
    )

    assert row["nome_empresa"] == "Empresa A"
    assert row["cnpj"] == "12.345.678/0001-99"
    assert row["processo"] == "Consultoria"
    assert row["data_retorno"] == "10/05/2026"
    assert service.repository.read_sheet("FuturosContatos")[0]["motivo_retorno"] == "Retornar depois"


def test_save_converted_and_registered_companies(tmp_path):
    service, _repository = _service(tmp_path)
    process = service.create_process("Credito empresarial")
    company = {"Razão Social": "Empresa A", "CNPJ completo": "12.345.678/0001-99"}

    converted = service.save_converted_company(company, process, "Fechou contrato")
    registered = service.save_registered_company(company, process, "Contato inicial")

    assert converted["observacoes"] == "Fechou contrato"
    assert registered["observacoes"] == "Contato inicial"
    assert service.repository.read_sheet("EmpresasConvertidas")[0]["nome_empresa"] == "Empresa A"
    assert service.repository.read_sheet("EmpresasCadastradas")[0]["cnpj"] == "12.345.678/0001-99"


def test_response_actions_can_register_expected_outcomes(tmp_path):
    service, _repository = _service(tmp_path)
    process = service.create_process("Venda")
    stage = service.create_stage(process["processo_id"], "Qual resposta?", is_initial=True)

    future = service.create_response(stage["etapa_id"], "Agora nao", ACTION_FUTURE_CONTACT)
    converted = service.create_response(stage["etapa_id"], "Fechou", ACTION_MARK_CONVERTED)
    registered = service.create_response(stage["etapa_id"], "Cadastrar", ACTION_REGISTER_COMPANY)

    actions = {
        future["tipo_acao"],
        converted["tipo_acao"],
        registered["tipo_acao"],
    }

    assert actions == {ACTION_FUTURE_CONTACT, ACTION_MARK_CONVERTED, ACTION_REGISTER_COMPANY}


def test_register_company_response_action_uses_contact_label():
    assert ACTION_LABELS[ACTION_REGISTER_COMPANY] == "Cadastrar contato"


def test_create_follow_up_contact(tmp_path):
    service, _repository = _service(tmp_path)

    contact = service.create_follow_up_contact(
        nome_empresa="Empresa Retorno",
        cnpj="12.345.678/0001-99",
        telefone="32999999999",
        contato_responsavel="Maria",
        melhor_horario="14h",
        data_primeiro_contato="01/05/2026",
        data_retorno="04/05/2026",
        observacoes="Pediu retorno em 3 dias",
    )

    saved = service.repository.read_sheet("EmpresasRefazerContato")[0]

    assert contact["status"] == FOLLOW_UP_PENDING
    assert saved["nome_empresa"] == "Empresa Retorno"
    assert saved["telefone"] == "32999999999"
    assert saved["data_retorno"] == "04/05/2026"


def test_list_pending_follow_up_contacts_only_pending(tmp_path):
    service, _repository = _service(tmp_path)
    pending = service.create_follow_up_contact("Empresa A", "1111", "04/05/2026")
    done = service.create_follow_up_contact("Empresa B", "2222", "05/05/2026")
    service.mark_follow_up_contact(done["contato_id"], FOLLOW_UP_DONE)

    contacts = service.list_pending_follow_up_contacts()

    assert [contact["contato_id"] for contact in contacts] == [pending["contato_id"]]


def test_follow_up_contacts_are_sorted_by_return_date(tmp_path):
    service, _repository = _service(tmp_path)
    later = service.create_follow_up_contact("Empresa B", "2222", "10/05/2026")
    earlier = service.create_follow_up_contact("Empresa A", "1111", "02/05/2026")

    contacts = service.list_pending_follow_up_contacts()

    assert [contact["contato_id"] for contact in contacts] == [
        earlier["contato_id"],
        later["contato_id"],
    ]


def test_follow_up_contacts_sort_by_date_then_best_time(tmp_path):
    service, _repository = _service(tmp_path)
    afternoon = service.create_follow_up_contact("Empresa B", "2222", "02/05/2026", melhor_horario="15h")
    morning = service.create_follow_up_contact("Empresa A", "1111", "02/05/2026", melhor_horario="09h")

    contacts = service.list_pending_follow_up_contacts()

    assert [contact["contato_id"] for contact in contacts] == [
        morning["contato_id"],
        afternoon["contato_id"],
    ]


def test_follow_up_due_uses_return_date(tmp_path):
    service, _repository = _service(tmp_path)
    due = service.create_follow_up_contact("Empresa A", "1111", "01/05/2026")
    future = service.create_follow_up_contact("Empresa B", "2222", "03/05/2026")

    assert service.is_follow_up_due(due, date(2026, 5, 1)) is True
    assert service.is_follow_up_due(future, date(2026, 5, 1)) is False


def test_follow_up_timing_status_for_overdue_today_and_future(tmp_path):
    service, _repository = _service(tmp_path)
    overdue = service.create_follow_up_contact("Empresa A", "1111", "01/05/2026")
    today = service.create_follow_up_contact("Empresa B", "2222", "02/05/2026")
    future = service.create_follow_up_contact("Empresa C", "3333", "03/05/2026")

    assert service.follow_up_timing_status(overdue, date(2026, 5, 2)) == "overdue"
    assert service.follow_up_timing_status(today, date(2026, 5, 2)) == "today"
    assert service.follow_up_timing_status(future, date(2026, 5, 2)) == "future"


def test_mark_follow_up_contact_as_done(tmp_path):
    service, _repository = _service(tmp_path)
    contact = service.create_follow_up_contact("Empresa A", "1111", "01/05/2026")

    service.mark_follow_up_contact(contact["contato_id"], FOLLOW_UP_DONE)

    saved = service.repository.read_sheet("EmpresasRefazerContato")[0]
    assert saved["status"] == FOLLOW_UP_DONE
    assert service.list_pending_follow_up_contacts() == []


def test_create_follow_up_from_company_uses_company_data(tmp_path):
    service, _repository = _service(tmp_path)
    company = {
        "Razão Social": "Empresa Integrada",
        "CNPJ completo": "12.345.678/0001-99",
        "Telefone 1": "32988887777",
    }

    contact = service.create_follow_up_from_company(
        company,
        data_retorno="08/05/2026",
        melhor_horario="Manha",
        observacoes="Retorno criado pelo processo de venda",
    )

    assert contact["nome_empresa"] == "Empresa Integrada"
    assert contact["cnpj"] == "12.345.678/0001-99"
    assert contact["telefone"] == "32988887777"
    assert contact["melhor_horario"] == "Manha"


def test_follow_up_contact_uses_separate_workbook_and_new_headers(tmp_path):
    service, _repository, follow_repository = _service_with_follow_up_file(tmp_path)

    contact = service.create_follow_up_contact(
        nome_empresa="Empresa Separada",
        cnpj="12.345.678/0001-99",
        telefone="32999999999",
        responsavel="Maria",
        data_refazer_contato="04/05/2026",
        motivo="Retornar proposta",
    )

    assert follow_repository.file_path.exists()
    saved = follow_repository.read_rows()[0]
    assert saved["nome_empresa"] == "Empresa Separada"
    assert saved["data_refazer_contato"] == "04/05/2026"
    assert saved["nome_responsavel"] == "Maria"
    assert saved["telefone_responsavel"] == "32999999999"
    assert saved["motivo"] == "Retornar proposta"
    assert contact["data_retorno"] == "04/05/2026"


def test_follow_up_contact_does_not_duplicate_same_company_and_date(tmp_path):
    service, _repository, follow_repository = _service_with_follow_up_file(tmp_path)

    first = service.create_follow_up_contact(
        nome_empresa="Empresa Repetida",
        cnpj="12.345.678/0001-99",
        telefone="3211111111",
        data_refazer_contato="04/05/2026",
    )
    second = service.create_follow_up_contact(
        nome_empresa="Empresa Repetida",
        cnpj="12345678000199",
        telefone="3299999999",
        data_refazer_contato="04/05/2026",
        motivo="Atualizado",
    )

    rows = follow_repository.read_rows()
    assert len(rows) == 1
    assert rows[0]["contato_id"] == first["contato_id"]
    assert second["contato_id"] == first["contato_id"]
    assert rows[0]["telefone_responsavel"] == "3299999999"
    assert rows[0]["motivo"] == "Atualizado"


def test_delete_follow_up_contact_removes_row_from_separate_workbook(tmp_path):
    service, _repository, follow_repository = _service_with_follow_up_file(tmp_path)
    contact = service.create_follow_up_contact(
        nome_empresa="Empresa Retorno",
        cnpj="12.345.678/0001-99",
        data_refazer_contato="04/05/2026",
    )

    deleted = service.delete_follow_up_contact(contact["contato_id"])

    assert deleted is True
    assert follow_repository.read_rows() == []
    assert service.list_pending_follow_up_contacts() == []


def test_follow_up_contact_blocks_invalid_return_date(tmp_path):
    service, _repository = _service(tmp_path)

    try:
        service.create_follow_up_contact("Empresa A", "1111", "31/02/2026")
    except ValueError as exc:
        assert "dd/mm/aaaa" in str(exc)
    else:
        raise AssertionError("Data invalida deveria bloquear o cadastro.")


def test_follow_up_contact_blocks_incomplete_return_date(tmp_path):
    service, _repository = _service(tmp_path)

    try:
        service.create_follow_up_contact("Empresa A", "1111", "01/05/20")
    except ValueError as exc:
        assert "dd/mm/aaaa" in str(exc)
    else:
        raise AssertionError("Data incompleta deveria bloquear o cadastro.")


def test_follow_up_contact_normalizes_pasted_return_date(tmp_path):
    service, _repository = _service(tmp_path)

    contact = service.create_follow_up_contact("Empresa A", "1111", "01052026")

    assert contact["data_retorno"] == "01/05/2026"
