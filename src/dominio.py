from datetime import datetime
from uuid import NAMESPACE_URL, uuid4, uuid5

ABERTO = "Aberto"
EM_ATENDIMENTO = "Em atendimento"
CONCLUIDO = "Concluído"
TRANSICOES = {
    ABERTO: EM_ATENDIMENTO,
    EM_ATENDIMENTO: CONCLUIDO,
    CONCLUIDO: None,
}

SERVICOS_INICIAIS = (
    ("computador", "Computador não liga"),
    ("internet", "Sem acesso à internet"),
    ("impressora", "Impressora com defeito"),
    ("desempenho", "Sistema lento"),
    ("email", "Problema com e-mail"),
    ("acesso", "Acesso ao sistema bloqueado"),
    ("projetor", "Projetor não funciona"),
    ("outro", "Outro"),
)


class ErroDominio(ValueError):
    """Entrada ou operação incompatível com as regras do sistema."""


def base_inicial():
    return {
        "versao": 1,
        "servicos": [
            {"id": identificador, "nome": nome}
            for identificador, nome in SERVICOS_INICIAIS
        ],
        "chamados": [],
    }


def novo_id(registros):
    usados = {registro["id"] for registro in registros}
    identificador = str(uuid4())
    while identificador in usados:
        identificador = str(uuid4())
    return identificador


def cadastrar_servico(base, nome):
    nome = nome.strip()
    if not nome:
        raise ErroDominio("O nome do serviço é obrigatório.")
    servicos = base["servicos"]
    nome_normalizado = nome.casefold()
    if any(s["nome"].strip().casefold() == nome_normalizado for s in servicos):
        raise ErroDominio("Já existe um serviço com esse nome.")
    servico = {"id": novo_id(servicos), "nome": nome}
    servicos.append(servico)
    return servico


def cadastrar_chamado(base, nome, servico_id, descricao):
    nome = nome.strip()
    servico_id = servico_id.strip()
    descricao = descricao.strip()
    campos = {
        "O nome do solicitante é obrigatório.": nome,
        "O serviço é obrigatório.": servico_id,
        "A descrição do problema é obrigatória.": descricao,
    }
    erros = [mensagem for mensagem, valor in campos.items() if not valor]
    if erros:
        raise ErroDominio(" ".join(erros))
    if not any(servico["id"] == servico_id for servico in base["servicos"]):
        raise ErroDominio(
            "Serviço não encontrado. Selecione um serviço do catálogo."
        )

    chamados = base["chamados"]
    chamado = {
        "id": novo_id(chamados),
        "nome": nome,
        "servico_id": servico_id,
        "descricao": descricao,
        "status": ABERTO,
        "criado_em": datetime.now().strftime("%d/%m/%Y %H:%M"),
    }
    chamados.append(chamado)
    return chamado


def mudar_status(base, identificador, destino):
    destino = destino.strip()
    if destino not in TRANSICOES:
        raise ErroDominio("Situação inválida.")
    chamado = next(
        (c for c in base["chamados"] if c["id"] == identificador), None
    )
    if chamado is None:
        raise ErroDominio("Chamado não encontrado.")
    atual = chamado["status"]
    if TRANSICOES[atual] != destino:
        raise ErroDominio(
            f"Transição de {atual} para {destino} não permitida."
        )
    chamado["status"] = destino
    return destino


def consultar_chamados(chamados, busca_nome, filtro_status):
    if filtro_status and filtro_status not in TRANSICOES:
        raise ErroDominio("Situação de filtro inválida.")
    busca_nome = busca_nome.casefold()
    return [
        chamado
        for chamado in chamados
        if busca_nome in chamado["nome"].casefold()
        and (not filtro_status or chamado["status"] == filtro_status)
    ]


def migrar_base_antiga(chamados):
    base = base_inicial()
    catalogo = {s["nome"].casefold(): s["id"] for s in base["servicos"]}
    ids_originais = {chamado["id"] for chamado in chamados}
    usados = set()

    for indice, antigo in enumerate(chamados):
        chamado = antigo.copy()
        tipo = chamado.pop("tipo_problema").strip()
        nome_normalizado = tipo.casefold()
        if nome_normalizado not in catalogo:
            chave = f"conecta-campus/servico/{tipo}"
            identificador = str(uuid5(NAMESPACE_URL, chave))
            catalogo[nome_normalizado] = identificador
            base["servicos"].append({"id": identificador, "nome": tipo})
        chamado["servico_id"] = catalogo[nome_normalizado]

        # O primeiro chamado mantém o ID quando um prefixo antigo se repete.
        identificador = chamado["id"]
        if identificador in usados:
            chave = f"conecta-campus/chamado/{identificador}/{indice}"
            identificador = str(uuid5(NAMESPACE_URL, chave))
            while identificador in ids_originais or identificador in usados:
                chave += "/"
                identificador = str(uuid5(NAMESPACE_URL, chave))
            chamado["id"] = identificador
        usados.add(identificador)
        base["chamados"].append(chamado)

    return base
