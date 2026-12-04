from datetime import datetime
from uuid import uuid4

OPEN = "open"
IN_PROGRESS = "in_progress"
COMPLETED = "completed"

# Each status maps to the only status it may advance to (None if final).
ALLOWED_TRANSITIONS = {
    OPEN: IN_PROGRESS,
    IN_PROGRESS: COMPLETED,
    COMPLETED: None,
}

# Labels shown to the user; the interface stays in Portuguese.
STATUS_LABELS = {
    OPEN: "Aberto",
    IN_PROGRESS: "Em atendimento",
    COMPLETED: "Concluído",
}

INITIAL_SERVICES = (
    ("computador", "Computador não liga"),
    ("internet", "Sem acesso à internet"),
    ("impressora", "Impressora com defeito"),
    ("desempenho", "Sistema lento"),
    ("email", "Problema com e-mail"),
    ("acesso", "Acesso ao sistema bloqueado"),
    ("projetor", "Projetor não funciona"),
    ("outro", "Outro"),
)


class DomainError(ValueError):
    """Input or operation that breaks a business rule."""


def initial_data():
    """Return a fresh data set with the default service catalog."""
    return {
        "version": 1,
        "services": [
            {"id": service_id, "name": name}
            for service_id, name in INITIAL_SERVICES
        ],
        "tickets": [],
    }


def new_id(records):
    """Return a UUID4 string not already used by the given records."""
    used = {record["id"] for record in records}
    identifier = str(uuid4())
    while identifier in used:
        identifier = str(uuid4())
    return identifier


def create_service(data, name):
    """Add a support service to the catalog and return it."""
    name = name.strip()
    if not name:
        raise DomainError("O nome do serviço é obrigatório.")
    services = data["services"]
    normalized = name.casefold()
    if any(s["name"].strip().casefold() == normalized for s in services):
        raise DomainError("Já existe um serviço com esse nome.")
    service = {"id": new_id(services), "name": name}
    services.append(service)
    return service


def create_ticket(data, requester, service_id, description):
    """Create a support ticket in status OPEN and return it."""
    requester = requester.strip()
    service_id = service_id.strip()
    description = description.strip()
    required = {
        "O nome do solicitante é obrigatório.": requester,
        "O serviço é obrigatório.": service_id,
        "A descrição do problema é obrigatória.": description,
    }
    errors = [message for message, value in required.items() if not value]
    if errors:
        raise DomainError(" ".join(errors))
    if not any(s["id"] == service_id for s in data["services"]):
        raise DomainError(
            "Serviço não encontrado. Selecione um serviço do catálogo."
        )

    tickets = data["tickets"]
    ticket = {
        "id": new_id(tickets),
        "requester": requester,
        "service_id": service_id,
        "description": description,
        "status": OPEN,
        "created_at": datetime.now().strftime("%d/%m/%Y %H:%M"),
    }
    tickets.append(ticket)
    return ticket


def update_ticket_status(data, ticket_id, target):
    """Advance a ticket to the next allowed status and return it."""
    if target not in ALLOWED_TRANSITIONS:
        raise DomainError("Situação inválida.")
    ticket = next(
        (t for t in data["tickets"] if t["id"] == ticket_id), None
    )
    if ticket is None:
        raise DomainError("Chamado não encontrado.")
    current = ticket["status"]
    if ALLOWED_TRANSITIONS[current] != target:
        raise DomainError(
            f"Transição de {STATUS_LABELS[current]} para "
            f"{STATUS_LABELS[target]} não permitida."
        )
    ticket["status"] = target
    return target


def search_tickets(tickets, requester_query, status_filter):
    """Return tickets matching the requester name and status filter."""
    if status_filter and status_filter not in ALLOWED_TRANSITIONS:
        raise DomainError("Situação de filtro inválida.")
    requester_query = requester_query.casefold()
    return [
        ticket
        for ticket in tickets
        if requester_query in ticket["requester"].casefold()
        and (not status_filter or ticket["status"] == status_filter)
    ]
