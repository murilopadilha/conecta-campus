# Conecta Campus — Sistema de Suporte de TI

## Objetivo

Aplicação web acadêmica para registro e acompanhamento de chamados de suporte de TI, desenvolvida para a disciplina de Programação Web. Alunos, professores e funcionários podem registrar problemas técnicos e acompanhar a situação de cada chamado.

## Tecnologias utilizadas

- **Python 3** — linguagem principal
- **Flask** — framework web para o backend
- **HTML + Jinja2** — templates das páginas
- **Bootstrap 5** — estilização e responsividade
- **CSS** — customizações visuais
- **JSON** — persistência dos dados (sem banco de dados)

## Funcionalidades

- Cadastro de chamados com nome do solicitante, tipo de problema e descrição
- Identificador único gerado automaticamente para cada chamado
- Status inicial sempre definido como **Aberto**
- Listagem de todos os chamados com informações completas
- Visualização da descrição completa via modal
- Pesquisa por nome do solicitante (parcial e sem distinção de maiúsculas/minúsculas)
- Filtro por status (individualmente ou combinado com a pesquisa)
- Alteração de status: Aberto → Em atendimento → Concluído
- Cards de resumo com contagem por status
- Mensagens de sucesso e erro em todas as operações
- Validação no backend: campos obrigatórios e campos com apenas espaços

## Estrutura dos arquivos

```
conecta-campus/
├── app.py               # Backend Flask (rotas, lógica, persistência)
├── data/
│   └── chamados.json    # Arquivo de dados (criado automaticamente)
├── templates/
│   └── index.html       # Interface principal (Jinja2 + Bootstrap)
├── static/
│   └── css/
│       └── style.css    # Estilos customizados
├── tests/
│   └── test_app.py      # Testes automatizados (unittest)
├── requirements.txt     # Dependências Python
├── .gitignore
└── README.md
```

## Instalação

```bash
# 1. Entre no diretório do projeto
cd conecta-campus

# 2. Crie um ambiente virtual
python3 -m venv venv

# 3. Ative o ambiente virtual
source venv/bin/activate        # Linux / macOS
# venv\Scripts\activate         # Windows

# 4. Instale as dependências
pip install -r requirements.txt
```

## Executando a aplicação

```bash
# Com o ambiente virtual ativo:
python app.py
```

Ou, alternativamente, usando o comando do Flask:

```bash
python -m flask --app app run
```

Acesse no navegador: [http://localhost:5000](http://localhost:5000)

## Executando os testes

```bash
# Com o ambiente virtual ativo:
python -m pytest tests/ -v
# ou
python -m unittest tests/test_app.py -v
```

## Persistência dos dados

Os chamados são armazenados no arquivo `data/chamados.json`. O arquivo é criado automaticamente na primeira execução, caso não exista. Todos os dados permanecem salvos mesmo após reiniciar a aplicação, pois o JSON é lido do disco a cada operação e gravado imediatamente após qualquer alteração.
