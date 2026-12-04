import json
import os
import uuid
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, flash

app = Flask(__name__)
app.secret_key = "conecta-campus-secret-key"

DATA_FILE = os.path.join(os.path.dirname(__file__), "data", "chamados.json")

STATUS_VALIDOS = ["Aberto", "Em atendimento", "Concluído"]


def carregar_chamados():
    if not os.path.exists(DATA_FILE):
        return []
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            return []


def salvar_chamados(chamados):
    os.makedirs(os.path.dirname(DATA_FILE), exist_ok=True)
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(chamados, f, ensure_ascii=False, indent=2)


@app.route("/", methods=["GET"])
def index():
    chamados = carregar_chamados()

    busca_nome = request.args.get("busca_nome", "").strip()
    filtro_status = request.args.get("filtro_status", "").strip()

    chamados_filtrados = chamados

    if busca_nome:
        chamados_filtrados = [
            c for c in chamados_filtrados
            if busca_nome.lower() in c["nome"].lower()
        ]

    if filtro_status:
        chamados_filtrados = [
            c for c in chamados_filtrados
            if c["status"] == filtro_status
        ]

    contagem = {
        "Aberto": sum(1 for c in chamados if c["status"] == "Aberto"),
        "Em atendimento": sum(1 for c in chamados if c["status"] == "Em atendimento"),
        "Concluído": sum(1 for c in chamados if c["status"] == "Concluído"),
    }

    return render_template(
        "index.html",
        chamados=chamados_filtrados,
        contagem=contagem,
        busca_nome=busca_nome,
        filtro_status=filtro_status,
        status_validos=STATUS_VALIDOS,
    )


@app.route("/chamados/novo", methods=["POST"])
def novo_chamado():
    nome = request.form.get("nome", "").strip()
    tipo_problema = request.form.get("tipo_problema", "").strip()
    descricao = request.form.get("descricao", "").strip()

    erros = []
    if not nome:
        erros.append("O nome do solicitante é obrigatório.")
    if not tipo_problema:
        erros.append("O tipo de problema é obrigatório.")
    if not descricao:
        erros.append("A descrição do problema é obrigatória.")

    if erros:
        for erro in erros:
            flash(erro, "danger")
        return redirect(url_for("index"))

    chamado = {
        "id": str(uuid.uuid4())[:8].upper(),
        "nome": nome,
        "tipo_problema": tipo_problema,
        "descricao": descricao,
        "status": "Aberto",
        "criado_em": datetime.now().strftime("%d/%m/%Y %H:%M"),
    }

    chamados = carregar_chamados()
    chamados.append(chamado)
    salvar_chamados(chamados)

    flash(f"Chamado #{chamado['id']} cadastrado com sucesso!", "success")
    return redirect(url_for("index"))


@app.route("/chamados/<chamado_id>/status", methods=["POST"])
def alterar_status(chamado_id):
    novo_status = request.form.get("status", "").strip()

    if novo_status not in STATUS_VALIDOS:
        flash("Status inválido.", "danger")
        return redirect(url_for("index"))

    chamados = carregar_chamados()
    chamado = next((c for c in chamados if c["id"] == chamado_id), None)

    if not chamado:
        flash(f"Chamado #{chamado_id} não encontrado.", "danger")
        return redirect(url_for("index"))

    chamado["status"] = novo_status
    salvar_chamados(chamados)

    flash(f"Status do chamado #{chamado_id} alterado para '{novo_status}'.", "success")
    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run(debug=True)
