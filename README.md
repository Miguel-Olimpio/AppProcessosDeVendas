# AppProcessosDeVendas

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

## IDEALIZAÇÃO DO PROJETO

O **AppProcessosDeVendas** foi desenvolvido para apoiar a prospecção comercial de empresas a partir de uma base local tratada.

A ideia do app é transformar uma base grande de empresas em uma rotina simples de vendas: localizar empresas por filtros, abrir detalhes, executar roteiros de abordagem, cadastrar contatos, acompanhar retornos e organizar empresas cadastradas, convertidas ou com contato para refazer.

> **Versão demo:** esta versão pública demonstra a estrutura do app e seu fluxo principal. Bases grandes, planilhas de dados, backups, PDFs gerados e informações comerciais reais não são enviados ao GitHub.

## SOBRE O APP

O app é uma aplicação desktop/local em Python com Tkinter e ttkbootstrap.

Ele utiliza arquivos Excel e CSV locais como base de dados, sem depender de servidor, banco pago ou internet para operar depois que a base principal foi preparada.

O principal arquivo de consulta é:

```text
data/csvFinal.csv
```

Esse arquivo é gerado pelo projeto **TratamentoDeEmpresas**, que trata as bases públicas de CNPJ antes de serem usadas aqui.

## FUNCIONALIDADES

- Localizar empresas em base CSV tratada.
- Filtrar por CNPJ, CNAE, CEP, município, nome fantasia, razão social e textos parciais.
- Abrir modal de detalhes da empresa.
- Executar processo de venda com árvore de perguntas e respostas.
- Criar e editar processos de venda.
- Cadastrar contato a partir de uma empresa localizada.
- Atualizar status do contato.
- Registrar empresas cadastradas.
- Registrar empresas convertidas.
- Registrar empresas negativas.
- Registrar contatos para refazer.
- Dashboard com contatos pendentes.
- Pesquisa dinâmica em empresas cadastradas e convertidas.
- Cores visuais por status.
- Persistência local em Excel.
- Backups automáticos antes de alterações importantes.
- Estrutura preparada para PyInstaller.

## LAYOUT E MODO DE USAR

### 1. Prepare a base de empresas

Antes de usar o app, gere o arquivo `csvFinal.csv` usando o projeto **TratamentoDeEmpresas**.

Depois, coloque o arquivo em:

```text
data/csvFinal.csv
```

![imageProcessos1](https://github.com/Miguel-Olimpio/AppProcessosDeVendas/assets/107503116/imageProcessos1)

### 2. Localize empresas

Na aba **Localizar Empresas**, aplique filtros por CNAE, CEP, município, nome, CNPJ ou outros campos disponíveis.

O app lê a base em blocos para lidar melhor com arquivos grandes.

![imageProcessos2](https://github.com/Miguel-Olimpio/AppProcessosDeVendas/assets/107503116/imageProcessos2)

### 3. Abra os detalhes da empresa

Ao selecionar uma empresa, o usuário pode visualizar os dados disponíveis e iniciar um processo de venda.

![imageProcessos3](https://github.com/Miguel-Olimpio/AppProcessosDeVendas/assets/107503116/imageProcessos3)

### 4. Execute processos de venda

O app permite criar roteiros comerciais com perguntas, respostas e caminhos diferentes.

Durante a execução, é possível cadastrar ou atualizar o contato da empresa.

![imageProcessos4](https://github.com/Miguel-Olimpio/AppProcessosDeVendas/assets/107503116/imageProcessos4)

### 5. Acompanhe contatos e status

Empresas cadastradas, convertidas, negativas e contatos para refazer ficam organizados em telas próprias.

As listagens usam status visual para facilitar o acompanhamento.

![imageProcessos5](https://github.com/Miguel-Olimpio/AppProcessosDeVendas/assets/107503116/imageProcessos5)

## BANCO DE DADOS LOCAL

Na primeira execução, o app cria ou espera arquivos na pasta:

```text
data/
```

Arquivos principais:

```text
data/csvFinal.csv
data/CNAE20_Subclasses_EstruturaDetalhada.xls
data/empresas_cadastradas.xlsx
data/empresas_convertidas.xlsx
data/contatos_refazer.xlsx
data/processos_venda.xlsx
```

Esses arquivos não são versionados no GitHub.

## COMO EXECUTAR O PROJETO

Pré-requisitos:

- Python 3.10 ou superior.

```bash
# clonar repositório
git clone https://github.com/Miguel-Olimpio/AppProcessosDeVendas.git

# entrar na pasta
cd AppProcessosDeVendas

# criar ambiente virtual opcional
python -m venv .venv

# ativar ambiente virtual no Windows
.venv\Scripts\activate

# instalar dependências
pip install -r requirements.txt

# executar app
python main.py
```

## TESTES

Para rodar os testes:

```bash
pip install -r requirements-dev.txt
python -m pytest tests -q
```

## GERAR EXECUTÁVEL

O arquivo de empacotamento é:

```text
ConsultaEmpresas.spec
```

Comando:

```bash
pyinstaller --clean --noconfirm ConsultaEmpresas.spec
```

Ou:

```bat
gerar_executavel.bat
```

## OBSERVAÇÕES SOBRE ARQUIVOS GRANDES

O repositório não inclui:

- `data/`
- `csvFinal.csv`
- planilhas Excel de cadastro;
- backups;
- logs;
- builds do PyInstaller;
- PDFs gerados;
- bases CNAE;
- dados reais ou de teste.

Esses arquivos devem ser criados, baixados ou gerados localmente.

## ESTRUTURA DO PROJETO

```text
app/
  config/
  models/
  repositories/
  services/
  ui/
  utils/
tests/
icon/
main.py
requirements.txt
requirements-dev.txt
ConsultaEmpresas.spec
gerar_executavel.bat
```

## AUTOR

Miguel Olimpio de Paula Netto

## LICENÇA

Este projeto está sob licença MIT.
