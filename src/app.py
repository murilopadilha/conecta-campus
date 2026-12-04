import os
from pathlib import Path
from secrets import token_hex

from flask import Flask, flash, redirect, render_template, request, url_for

from armazenamento import Armazenamento, ErroArmazenamento
from dominio import (
    ABERTO,
    CONCLUIDO,
    EM_ATENDIMENTO,
    TRANSICOES,
    ErroDominio,
    cadastrar_chamado,
    cadastrar_servico,
    consultar_chamados,
    mudar_status,
)

ARQUIVO_DADOS = (
    Path(__file__).resolve().parent.parent / "data" / "chamados.json"
)
ESTILOS = {
    ABERTO: "aberto",
    EM_ATENDIMENTO: "em-atendimento",
    CONCLUIDO: "concluido",
}


def criar_app(caminho_dados=ARQUIVO_DADOS):
    app = Flask(__name__)
    app.secret_key = os.environ.get("CONECTA_SECRET_KEY") or token_hex(32)
    armazenamento = Armazenamento(caminho_dados)

    @app.errorhandler(ErroArmazenamento)
    def erro_armazenamento(erro):
        app.logger.warning("Falha de armazenamento: %s", erro)
        return render_template("erro.html", mensagem=str(erro)), 503

    @app.get("/")
    def index():
        base = armazenamento.ler()
        busca_nome = request.args.get("busca_nome", "").strip()
        filtro_status = request.args.get("filtro_status", "").strip()
        chamados = base["chamados"]
        try:
            resultados = consultar_chamados(
                chamados, busca_nome, filtro_status
            )
        except ErroDominio as erro:
            flash(str(erro), "danger")
            resultados = []

        contagem = dict.fromkeys(TRANSICOES, 0)
        for chamado in chamados:
            contagem[chamado["status"]] += 1
        return render_template(
            "index.html",
            chamados=resultados,
            contagem=contagem,
            busca_nome=busca_nome,
            filtro_status=filtro_status,
            mostrar_catalogo=request.args.get("catalogo") == "1",
            mostrar_formulario=request.args.get("novo") == "1",
            transicoes=TRANSICOES,
            estilos=ESTILOS,
            servicos=base["servicos"],
            nomes_servicos={s["id"]: s["nome"] for s in base["servicos"]},
        )

    @app.post("/servicos/novo")
    def novo_servico():
        try:
            with armazenamento.atualizar() as base:
                cadastrar_servico(base, request.form.get("nome", ""))
        except ErroDominio as erro:
            flash(str(erro), "danger")
        else:
            flash("Serviço cadastrado com sucesso!", "success")
        return redirect(url_for("index", catalogo=1))

    @app.post("/chamados/novo")
    def novo_chamado():
        try:
            with armazenamento.atualizar() as base:
                chamado = cadastrar_chamado(
                    base,
                    request.form.get("nome", ""),
                    request.form.get("servico_id", ""),
                    request.form.get("descricao", ""),
                )
        except ErroDominio as erro:
            flash(str(erro), "danger")
            return redirect(url_for("index", novo=1))
        flash(f"Chamado #{chamado['id']} cadastrado com sucesso!", "success")
        return redirect(url_for("index"))

    @app.post("/chamados/<chamado_id>/status")
    def alterar_status(chamado_id):
        situacao = request.form.get("status", "")
        try:
            with armazenamento.atualizar() as base:
                destino = mudar_status(base, chamado_id, situacao)
        except ErroDominio as erro:
            flash(str(erro), "danger")
        else:
            flash(
                f"Chamado #{chamado_id} atualizado para {destino}.", "success"
            )

        filtros = {
            campo: request.form[campo]
            for campo in ("busca_nome", "filtro_status")
            if request.form.get(campo)
        }
        return redirect(url_for("index", **filtros))

    return app


app = criar_app()

if __name__ == "__main__":
    app.run()
