import os
from pathlib import Path
from secrets import token_hex

from flask import Flask, flash, redirect, render_template, request, url_for

from domain import (
    ALLOWED_TRANSITIONS,
    STATUS_LABELS,
    DomainError,
    create_service,
    create_ticket,
    search_tickets,
    update_ticket_status,
)
from storage import Storage, StorageError

DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "tickets.json"

# CSS modifier class for each status, used by the templates.
STATUS_STYLES = {
    "open": "open",
    "in_progress": "in-progress",
    "completed": "completed",
}


def create_app(data_path=DATA_FILE):
    app = Flask(__name__)
    app.secret_key = os.environ.get("CONECTA_SECRET_KEY") or token_hex(32)
    storage = Storage(data_path)

    @app.errorhandler(StorageError)
    def handle_storage_error(error):
        app.logger.warning("Falha de armazenamento: %s", error)
        return render_template("error.html", message=str(error)), 503

    @app.get("/")
    def index():
        data = storage.read()
        requester_query = request.args.get("requester", "").strip()
        status_filter = request.args.get("status", "").strip()
        tickets = data["tickets"]
        try:
            results = search_tickets(tickets, requester_query, status_filter)
        except DomainError as error:
            flash(str(error), "danger")
            results = []

        counts = dict.fromkeys(ALLOWED_TRANSITIONS, 0)
        for ticket in tickets:
            counts[ticket["status"]] += 1
        return render_template(
            "index.html",
            tickets=results,
            counts=counts,
            requester_query=requester_query,
            status_filter=status_filter,
            show_catalog=request.args.get("catalog") == "1",
            show_form=request.args.get("new") == "1",
            transitions=ALLOWED_TRANSITIONS,
            status_labels=STATUS_LABELS,
            status_styles=STATUS_STYLES,
            services=data["services"],
            service_names={s["id"]: s["name"] for s in data["services"]},
        )

    @app.post("/services/new")
    def new_service():
        try:
            with storage.update() as data:
                create_service(data, request.form.get("name", ""))
        except DomainError as error:
            flash(str(error), "danger")
        else:
            flash("Serviço cadastrado com sucesso!", "success")
        return redirect(url_for("index", catalog=1))

    @app.post("/tickets/new")
    def new_ticket():
        try:
            with storage.update() as data:
                ticket = create_ticket(
                    data,
                    request.form.get("requester", ""),
                    request.form.get("service_id", ""),
                    request.form.get("description", ""),
                )
        except DomainError as error:
            flash(str(error), "danger")
            return redirect(url_for("index", new=1))
        flash(f"Chamado #{ticket['id']} cadastrado com sucesso!", "success")
        return redirect(url_for("index"))

    @app.post("/tickets/<ticket_id>/status")
    def change_status(ticket_id):
        target = request.form.get("target_status", "")
        try:
            with storage.update() as data:
                update_ticket_status(data, ticket_id, target)
        except DomainError as error:
            flash(str(error), "danger")
        else:
            flash(
                f"Chamado #{ticket_id} atualizado para "
                f"{STATUS_LABELS[target]}.",
                "success",
            )

        filters = {
            field: request.form[field]
            for field in ("requester", "status")
            if request.form.get(field)
        }
        return redirect(url_for("index", **filters))

    return app


app = create_app()

if __name__ == "__main__":
    app.run()
