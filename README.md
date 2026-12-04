# Conecta Campus — Suporte de TI

## 1. Objetivo

Produto mínimo executável do trabalho G2 da disciplina **Projeto de
Programação**, para o recorte **Solicitação de Suporte de Tecnologia da
Informação**. A aplicação permite cadastrar os serviços de suporte oferecidos
e registrar, consultar e acompanhar os chamados abertos por alunos,
professores e funcionários.

## 2. Funcionalidades

- Cadastrar e listar os serviços de suporte disponíveis.
- Abrir um chamado informando solicitante, serviço, descrição e situação
  inicial (**Aberto**).
- Consultar chamados por solicitante e por situação, de forma combinada.
- Avançar a situação do chamado em **Aberto → Em atendimento → Concluído**.
- Impedir operações inválidas (campos vazios, serviço inexistente, serviço
  duplicado e mudança de situação não permitida).
- Exibir mensagens claras de sucesso e de erro.

## 3. Tecnologias

- **Python 3.13.3** e **Flask 3.0.3** (ambiente de validação).
- **Jinja2 3.1.6**, instalado como dependência do Flask.
- **Bootstrap 5.3.2** e **Bootstrap Icons 1.11.3** para a interface, servidos
  localmente a partir de `src/static/vendor/` (licença MIT incluída em cada
  pasta). A aplicação funciona sem acesso à internet.
- **JSON em UTF-8** para o armazenamento local dos dados.
- **unittest** (biblioteca padrão) para os testes automatizados.

## 4. Estrutura do projeto

```text
README.md
src/
  app.py               Configuração do Flask, rotas e integração com a interface
  domain.py            Catálogo, chamados, consultas e regras de transição
  storage.py           Validação e persistência dos dados em arquivo
  requirements.txt     Dependências da aplicação
  templates/           Páginas Jinja2
  static/              CSS próprio e recursos locais do Bootstrap
  tests/               Testes automatizados (unittest)
docs/
  modelagem.pdf        Modelagem da solução
  contribuicoes.pdf    Contribuições dos integrantes
data/                  Criada automaticamente na primeira gravação
```

## 5. Pré-requisitos

- Python 3.13 (ou versão 3 compatível) instalado.
- Acesso ao PyPI apenas na instalação inicial das dependências.

Verifique a instalação do Python:

**macOS / Linux**

```bash
python3 --version
```

**Windows (Prompt de Comando)**

```bat
py -3 --version
```

## 6. Instalação e execução

Todos os comandos são executados **na pasta que contém este README** (a raiz
do projeto), salvo indicação em contrário.

### macOS / Linux

```bash
# 1. Criar e ativar o ambiente virtual
python3 -m venv .venv
source .venv/bin/activate

# 2. Instalar as dependências
python -m pip install -r src/requirements.txt

# 3. Iniciar a aplicação
python src/app.py
```

### Windows (Prompt de Comando)

```bat
rem 1. Criar e ativar o ambiente virtual
py -3 -m venv .venv
.venv\Scripts\activate.bat

rem 2. Instalar as dependências
python -m pip install -r src\requirements.txt

rem 3. Iniciar a aplicação
python src\app.py
```

Com a aplicação em execução, abra <http://127.0.0.1:5000> no navegador.
Para encerrar, pressione `Ctrl+C` no terminal.

## 7. Dados de exemplo e utilização

Com a aplicação aberta no navegador:

1. **Cadastrar um serviço** — em *Serviços de suporte*, abra o catálogo,
   informe `Acesso ao Wi-Fi do laboratório` e cadastre. O serviço passa a
   aparecer na lista.
2. **Cadastrar um chamado** — em *Novo Chamado*, informe o solicitante
   `Maria Silva`, selecione o serviço cadastrado e descreva
   `O computador da sala 12 não conecta ao Wi-Fi`. O chamado é criado como
   **Aberto**.
3. **Consultar por solicitante** — no campo de pesquisa, digite `maria`. A
   busca aceita partes do nome e ignora maiúsculas e minúsculas.
4. **Consultar por situação** — no filtro de situação, selecione `Aberto`.
   Os dois critérios podem ser combinados.
5. **Alterar a situação** — altere o chamado para **Em atendimento** e, em
   seguida, para **Concluído**.
6. **Operação inválida** — tente cadastrar o mesmo serviço com outra
   capitalização, ou abrir um chamado sem descrição. A aplicação recusa a
   operação e exibe a mensagem de erro correspondente.

## 8. Persistência dos dados

Os serviços e chamados são gravados juntos em **`data/tickets.json`**
(JSON em UTF-8), na raiz do projeto. O arquivo é criado na primeira gravação
bem-sucedida; enquanto ele não existe, a aplicação usa um catálogo inicial de
serviços e uma lista de chamados vazia.

O arquivo é validado a cada leitura. Se estiver ausente, a aplicação começa do
catálogo inicial; se estiver corrompido ou com estrutura incompatível, a
operação é interrompida com uma mensagem e o conteúdo é preservado. A gravação
é feita em um arquivo temporário no mesmo diretório e depois substitui o
original, evitando perda de dados em caso de falha durante a escrita.

## 9. Execução dos testes

Os testes usam dados temporários e não alteram o arquivo `data/tickets.json`.
Com o ambiente virtual ativo, execute a partir da pasta `src`:

**macOS / Linux**

```bash
cd src
python -m unittest discover -s tests -v
```

**Windows (Prompt de Comando)**

```bat
cd src
python -m unittest discover -s tests -v
```

## 10. Limitações conhecidas

- A aplicação foi projetada para execução local em **um único processo**.
  O acesso concorrente é coordenado dentro desse processo; executar vários
  processos sobre o mesmo arquivo pode causar perda de atualizações.
- É necessária permissão de escrita na pasta do arquivo de dados. Em caso de
  corrupção do arquivo, a recuperação depende de restaurar uma cópia válida.
- O solicitante é identificado apenas pelo nome informado no chamado; não há
  cadastro de usuários nem autenticação.
- A data e a hora de abertura usam o relógio local da máquina.
