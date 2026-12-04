# Conecta Campus — Suporte de TI

Trabalho G2 da disciplina **Projeto de Programação**. O produto mínimo executável
permite cadastrar serviços de suporte de TI e registrar, consultar e acompanhar
chamados de alunos, professores e funcionários.

## Tecnologias

- Python **3.13.3** e Flask **3.0.3** no ambiente validado.
- Jinja2 **3.1.6** na instalação validada, como dependência do Flask.
- HTML, CSS, JavaScript, Bootstrap **5.3.2** e Bootstrap Icons **1.11.3**.
  Os recursos usados e suas licenças MIT estão em `src/static/vendor/`.
- JSON em UTF-8 para armazenamento. Os testes usam `unittest`, da biblioteca
  padrão do Python.

## Instalação

Na pasta que contém este README, crie e ative um ambiente virtual.

**macOS ou Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

**Windows (Prompt de Comando)**

```bat
py -3 -m venv .venv
.venv\Scripts\activate.bat
```

Instale as dependências com o ambiente ativo.

```bash
python -m pip install -r src/requirements.txt
```

O acesso ao PyPI é necessário na instalação inicial. Depois dela, a aplicação
e seus recursos de interface funcionam offline.

## Executar e testar

A partir da pasta que contém o README, execute os comandos com o ambiente virtual ativo.

```bash
cd src
python app.py
```

Abra [http://127.0.0.1:5000](http://127.0.0.1:5000) no navegador.
Para encerrar, pressione `Ctrl+C`. Rode os testes ainda na pasta `src/`.

```bash
python -m unittest discover -s tests -v
```

O modo debug fica desativado por padrão. Durante o desenvolvimento local,
é possível ativá-lo explicitamente com `python -m flask --app app run --debug`.
A aplicação gera uma chave de sessão aleatória por execução. A variável
`CONECTA_SECRET_KEY` permite configurar uma chave estável, se necessário.

## Dados de exemplo e demonstração

1. Em **Serviços de suporte**, abra o catálogo. Cadastre **Acesso ao Wi-Fi do
   laboratório** e confira se o serviço aparece na lista.
2. Em **Novo Chamado**, informe **Maria Silva**, selecione o serviço cadastrado
   e digite **O computador da sala 12 não conecta ao Wi-Fi.** O chamado
   aparecerá como **Aberto**.
3. Pesquise por **maria**, filtre por **Aberto** e depois combine os dois
   critérios. A busca por nome aceita partes do nome e ignora maiúsculas e
   minúsculas.
4. Altere para **Em atendimento** e depois para **Concluído**. Se o filtro de
   situação deixar de incluir o chamado, selecione a nova situação ou limpe o
   filtro. Use **ver mais** para conferir a descrição completa.
5. Tente cadastrar o mesmo serviço com outra capitalização ou deixar a
   descrição de um chamado em branco. A mensagem deve indicar o erro.

## Regras e armazenamento

- O catálogo inicial reúne os oito tipos da versão original. O nome do serviço
  é obrigatório e deve ser único após retirar espaços nas extremidades e
  ignorar maiúsculas e minúsculas. Cada serviço tem um ID estável.
- O chamado exige nome do solicitante, serviço existente e descrição. A data
  usa o horário local da máquina. Novos chamados recebem UUID completo e
  começam em **Aberto**.
- As únicas mudanças permitidas são **Aberto → Em atendimento** e
  **Em atendimento → Concluído**. O servidor rejeita saltos, retrocessos,
  repetições, situações desconhecidas e mudanças de chamados inexistentes.
- Serviços e chamados são gravados juntos em `data/chamados.json`, na pasta
  que contém o README. Sem arquivo, a aplicação usa o catálogo inicial e uma
  lista de chamados vazia. O arquivo é criado na primeira gravação bem-sucedida.
- A versão anterior gravava uma lista de chamados com o tipo em texto nesse
  mesmo caminho. A aplicação adapta esses registros em memória, reaproveita
  serviços equivalentes e incorpora tipos antigos que ainda não estão no
  catálogo. A conversão chega ao disco na primeira operação bem-sucedida. IDs
  antigos são mantidos. Se dois chamados antigos tiverem o mesmo ID, o primeiro
  o conserva e os seguintes recebem identificadores estáveis distintos. A
  leitura isolada não regrava o arquivo.
- O arquivo é validado ao carregar. Um erro de leitura ou formato interrompe a
  operação com uma mensagem e preserva o arquivo. A gravação usa um temporário
  no mesmo diretório e substitui o arquivo original após concluir a escrita.

## Limitações conhecidas

A aplicação foi projetada para execução local com **um processo Flask**.
A trava coordena as requisições desse processo. Execuções simultâneas em
processos diferentes usando o mesmo JSON podem perder atualizações. A operação
precisa de permissão de escrita na pasta do arquivo. Em caso de corrupção,
a recuperação depende de restaurar uma cópia válida. O solicitante é
identificado pelo nome informado no chamado.

## Estrutura

```text
README.md
src/
  app.py               Configuração, rotas e integração com a interface
  dominio.py           Catálogo, chamados, consultas e transições
  armazenamento.py     Validação, migração na leitura e persistência
  requirements.txt
  templates/
  static/
  tests/
docs/
  modelagem.pdf
  contribuicoes.pdf    Pendente de preenchimento pelo grupo
data/                  Criada na primeira gravação bem-sucedida
```
