from pathlib import Path

from app.config import paths


def test_frozen_data_dir_uses_executable_folder_not_internal(monkeypatch, tmp_path):
    exe_path = tmp_path / "ConsultaEmpresas" / "ConsultaEmpresas.exe"
    internal_path = tmp_path / "ConsultaEmpresas" / "_internal"
    exe_path.parent.mkdir(parents=True)
    internal_path.mkdir()

    monkeypatch.setattr(paths.sys, "frozen", True, raising=False)
    monkeypatch.setattr(paths.sys, "executable", str(exe_path))

    data_dir = paths.get_data_dir()

    assert data_dir == exe_path.parent / "data"
    assert "_internal" not in str(data_dir)
    assert paths.get_sales_process_db_path() == exe_path.parent / "data" / "processos_venda.xlsx"
