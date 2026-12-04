import json
import os
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from unittest.mock import patch
from uuid import UUID

from app import create_app
from domain import COMPLETED, IN_PROGRESS, OPEN
from storage import Storage


class TestConectaCampus(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.file = Path(folder) / "data" / "tickets.json"
        self.app = create_app(self.file)
        self.app.config.update(TESTING=True)
        self.client = self.app.test_client()
        self.storage = Storage(self.file)

    def _data(self):
        return self.storage.read()

    def _write(self, raw):
        self.file.parent.mkdir(exist_ok=True)
        self.file.write_bytes(raw)

    def _service(self, name="Suporte audiovisual", client=None):
        return (client or self.client).post(
            "/services/new", data={"name": name}, follow_redirects=True
        )

    def _create(self, **fields):
        form = {
            "requester": "João Silva",
            "service_id": "computador",
            "description": "Não liga ao pressionar o botão",
        }
        form.update(fields)
        return self.client.post(
            "/tickets/new", data=form, follow_redirects=True
        )

    def _status(self, target, ticket_id=None, **filters):
        if ticket_id is None:
            ticket_id = self._data()["tickets"][0]["id"]
        return self.client.post(
            f"/tickets/{ticket_id}/status",
            data={"target_status": target, **filters},
            follow_redirects=True,
        )

    def _message(self, response, text, code=200):
        self.assertEqual(response.status_code, code)
        self.assertIn(text, response.get_data(as_text=True))

    def _stored_status(self):
        return self._data()["tickets"][0]["status"]

    def test_create_valid(self):
        self._message(self._create(), "cadastrado com sucesso")
        ticket, = self._data()["tickets"]
        self.assertEqual(ticket["requester"], "João Silva")
        self.assertEqual(ticket["service_id"], "computador")
        self.assertEqual(ticket["description"], "Não liga ao pressionar o botão")
        self.assertRegex(ticket["created_at"], r"\d{2}/\d{2}/\d{4} \d{2}:\d{2}")

    def test_initial_status_open(self):
        self._create(target_status=COMPLETED)
        self.assertEqual(self._stored_status(), OPEN)

    def test_create_empty_fields(self):
        response = self._create(requester="", service_id="", description="")
        for field in ("nome do solicitante", "serviço", "descrição do problema"):
            self._message(response, field)
        self.assertFalse(self.file.exists())

    def test_create_empty_requester(self):
        self._message(self._create(requester=""), "nome do solicitante é obrigatório")
        self.assertEqual(self._data()["tickets"], [])

    def test_create_only_spaces(self):
        response = self._create(requester=" \t", service_id="  ", description=" \n")
        self._message(response, "O nome do solicitante é obrigatório.")
        self._message(response, "O serviço é obrigatório.")
        self._message(response, "A descrição do problema é obrigatória.")
        self.assertEqual(self._data()["tickets"], [])

    def test_create_description_only_spaces(self):
        self._message(self._create(description="   "), "descrição do problema")
        self.assertFalse(self.file.exists())

    def test_create_with_new_service(self):
        self._service()
        service = self._data()["services"][-1]
        self._message(
            self._create(service_id=service["id"]), "Suporte audiovisual"
        )
        self.assertEqual(self._data()["tickets"][0]["service_id"], service["id"])

    def test_service_not_found(self):
        self._create()
        before = self.file.read_bytes()
        self._message(
            self._create(service_id="nao-existe"), "Serviço não encontrado."
        )
        self.assertEqual(self.file.read_bytes(), before)

    def test_list_tickets(self):
        self._create(requester="Alice")
        self._create(requester="Bob")
        response = self.client.get("/")
        self._message(response, "Alice")
        self._message(response, "Bob")

    def test_empty_list(self):
        self._message(self.client.get("/"), "Nenhum chamado cadastrado ainda.")
        self.assertFalse(self.file.exists())

    def test_search_by_partial_name(self):
        self._create(requester="Carlos Menezes")
        self._create(requester="Diana Souza")
        response = self.client.get("/", query_string={"requester": "mene"})
        self._message(response, "Carlos Menezes")
        self.assertNotIn(b"Diana Souza", response.data)

    def test_search_case_insensitive(self):
        self._create(requester="Eduardo Lima")
        response = self.client.get("/", query_string={"requester": " EDUARDO "})
        self._message(response, "Eduardo Lima")

    def test_search_no_result(self):
        self._create()
        response = self.client.get("/", query_string={"requester": "xyz"})
        self._message(response, "Nenhum chamado encontrado com os filtros aplicados.")

    def test_filter_by_status(self):
        self._create(requester="Gustavo")
        self._create(requester="Helena")
        self._status(IN_PROGRESS)
        response = self.client.get("/", query_string={"status": OPEN})
        self._message(response, "Helena")
        self.assertNotIn(b"Gustavo", response.data)

    def test_unknown_filter(self):
        self._create()
        response = self.client.get("/", query_string={"status": "cancelado"})
        self._message(response, "Situação de filtro inválida.")
        self.assertEqual(self._stored_status(), OPEN)

    def test_combined_filters(self):
        self._create(requester="Iris Andrade")
        self._create(requester="Iris Souza")
        self._create(requester="Marcos Lima")
        self._status(IN_PROGRESS)
        self._status(IN_PROGRESS, self._data()["tickets"][2]["id"])
        response = self.client.get(
            "/", query_string={"requester": "iris", "status": IN_PROGRESS}
        )
        self._message(response, "Iris Andrade")
        self.assertNotIn(b"Iris Souza", response.data)
        self.assertNotIn(b"Marcos Lima", response.data)

    def test_change_status(self):
        self._create()
        response = self._status(IN_PROGRESS, requester="João", status=OPEN)
        self._message(response, "atualizado para Em atendimento")
        self.assertEqual(self._stored_status(), IN_PROGRESS)
        self.assertIn("requester=", response.request.url)
        self.assertIn("status=open", response.request.url)

    def test_change_status_to_completed(self):
        self._create()
        self._status(IN_PROGRESS)
        response = self._status(COMPLETED)
        self._message(response, "atualizado para Concluído")
        self.assertEqual(self._stored_status(), COMPLETED)
        self.assertNotIn(b'data-target=', response.data)

    def test_reject_status_jump(self):
        self._create()
        before = self.file.read_bytes()
        self._message(self._status(COMPLETED), "Transição de Aberto")
        self.assertEqual(self.file.read_bytes(), before)

    def test_reject_backward_and_repeated(self):
        self._create()
        for current, targets in (
            (OPEN, [OPEN]),
            (IN_PROGRESS, [OPEN, IN_PROGRESS]),
            (COMPLETED, [OPEN, IN_PROGRESS, COMPLETED]),
        ):
            if self._stored_status() != current:
                self._status(current)
            before = self.file.read_bytes()
            for target in targets:
                with self.subTest(current=current, target=target):
                    response = self._status(target)
                    self._message(response, "não permitida.")
                    self.assertEqual(self.file.read_bytes(), before)

    def test_reject_invalid_status(self):
        self._create()
        before = self.file.read_bytes()
        self._message(self._status("inexistente"), "Situação inválida.")
        self.assertEqual(self.file.read_bytes(), before)

    def test_ticket_not_found(self):
        response = self._status(IN_PROGRESS, ticket_id="nao-existe")
        self._message(response, "Chamado não encontrado.")
        self.assertFalse(self.file.exists())

    def test_unique_id_generated(self):
        repeated = UUID("aabbccdd-0000-4000-8000-000000000000")
        other = UUID("aabbccdd-0000-4000-8000-000000000001")
        with patch("domain.uuid4", side_effect=[repeated, repeated, other]):
            self._create(requester="Luis")
            self._create(requester="Marta")
        ids = [t["id"] for t in self._data()["tickets"]]
        self.assertEqual(ids, [str(repeated), str(other)])

    def test_service_create_list_and_selector(self):
        response = self._service("  Suporte audiovisual  ")
        self._message(response, "Serviço cadastrado com sucesso!")
        service = self._data()["services"][-1]
        self.assertEqual(service["name"], "Suporte audiovisual")
        self._message(response, ">Suporte audiovisual</li>")
        self._message(response, f'value="{service["id"]}">Suporte audiovisual')

    def test_service_blank(self):
        self._message(self._service("  "), "nome do serviço é obrigatório")
        self.assertFalse(self.file.exists())

    def test_service_duplicated(self):
        self._service("Impressão colorida")
        before = self.file.read_bytes()
        response = self._service("   IMPRESSÃO COLORIDA ")
        self._message(response, "Já existe um serviço com esse nome.")
        self.assertEqual(self.file.read_bytes(), before)

    def test_service_ids_unique(self):
        self._service("Rede A")
        self._service("Rede B")
        ids = [s["id"] for s in self._data()["services"]]
        self.assertEqual(len(ids), 10)
        self.assertEqual(len(set(ids)), 10)
        self.assertEqual(str(UUID(ids[-1])), ids[-1])

    def test_persistence_in_new_process(self):
        code = """
import sys
from app import create_app
client = create_app(sys.argv[1]).test_client()
if sys.argv[2] == 'write':
    r = client.post('/services/new', data={'name': 'Rede de pesquisa'})
    assert r.status_code == 302
    from storage import Storage
    service = Storage(sys.argv[1]).read()['services'][-1]
    r = client.post('/tickets/new', data={
        'requester': 'Kleber', 'service_id': service['id'], 'description': 'Sem conexão'
    }, follow_redirects=True)
    assert 'cadastrado com sucesso' in r.get_data(as_text=True)
else:
    r = client.get('/')
assert r.status_code == 200
print(r.get_data(as_text=True))
"""
        for mode in ("write", "read"):
            process = subprocess.run(
                [sys.executable, "-B", "-c", code, str(self.file), mode],
                cwd=Path(__file__).resolve().parents[1],
                capture_output=True,
                text=True,
                check=True,
                timeout=15,
            )
            self.assertIn("Kleber", process.stdout)
            self.assertIn("Rede de pesquisa", process.stdout)
        data = self._data()
        self.assertEqual(data["tickets"][0]["service_id"], data["services"][-1]["id"])

    def test_missing_file(self):
        data = self._data()
        self.assertEqual(len(data["services"]), 8)
        self.assertEqual(data["tickets"], [])
        self.assertFalse(self.file.exists())

    def test_invalid_files_preserved(self):
        for raw, message in (
            (b"", "vazio ou contém JSON inválido"),
            (b'[{"name":"Ana"},', "vazio ou contém JSON inválido"),
            (b"\xff\xfe", "não está em UTF-8"),
            (b"null", "estrutura incompatível"),
            (b"[{}]", "estrutura incompatível"),
            (b'{"version":true,"services":[],"tickets":[]}', "estrutura incompatível"),
        ):
            with self.subTest(raw=raw):
                self._write(raw)
                self._message(self.client.get("/"), message, 503)
                self._message(self._create(), message, 503)
                self.assertEqual(self.file.read_bytes(), raw)

    def test_structure_with_invalid_reference(self):
        self._create()
        data = self._data()
        data["tickets"][0]["service_id"] = "fora-do-catalogo"
        raw = json.dumps(data).encode()
        self._write(raw)
        self._message(self.client.get("/"), "estrutura incompatível", 503)
        self.assertEqual(self.file.read_bytes(), raw)

    def test_json_text_with_invalid_surrogate(self):
        self._service("Rede institucional")
        data = self._data()
        data["services"][-1]["name"] = "\ud800"
        raw = json.dumps(data).encode()
        self._write(raw)
        self._message(self.client.get("/"), "texto inválido", 503)
        self.assertEqual(self.file.read_bytes(), raw)

    def test_read_failure(self):
        self.file.mkdir(parents=True)
        self._message(self.client.get("/"), "Não foi possível ler", 503)
        self._message(self._create(), "Não foi possível ler", 503)
        self.assertTrue(self.file.is_dir())

    def test_write_failure_preserves_original_and_cleans_temp(self):
        self._create()
        before = self.file.read_bytes()
        with patch("storage.os.replace", side_effect=PermissionError):
            response = self._service()
        self._message(response, "Não foi possível salvar os dados.", 503)
        self.assertNotIn(b"cadastrado com sucesso", response.data)
        self.assertEqual(self.file.read_bytes(), before)
        self.assertEqual(list(self.file.parent.iterdir()), [self.file])

    def test_partial_write_failure_preserves_original(self):
        self._create()
        before = self.file.read_bytes()

        def fail(_data, file, **_options):
            file.write('{"version":')
            raise OSError("falha simulada")

        with patch("storage.json.dump", side_effect=fail):
            response = self._status(IN_PROGRESS)
        self._message(response, "Nenhuma alteração foi gravada.", 503)
        self.assertEqual(self.file.read_bytes(), before)
        self.assertEqual(list(self.file.parent.iterdir()), [self.file])

    def test_concurrent_writes(self):
        amount = 12
        barrier = Barrier(amount)

        def write(index):
            client = self.app.test_client()
            barrier.wait(timeout=10)
            if index % 2:
                return self._service(f"Serviço {index}", client)
            return client.post(
                "/tickets/new",
                data={"requester": f"Ana {index}", "service_id": "outro", "description": "TI"},
                follow_redirects=True,
            )

        with ThreadPoolExecutor(max_workers=amount) as executor:
            for response in executor.map(write, range(amount)):
                self._message(response, "cadastrado com sucesso!")
        data = self._data()
        self.assertEqual(
            {t["requester"] for t in data["tickets"]},
            {f"Ana {i}" for i in range(0, amount, 2)},
        )
        self.assertEqual(
            {s["name"] for s in data["services"][-6:]},
            {f"Serviço {i}" for i in range(1, amount, 2)},
        )

    def test_input_escaping(self):
        response = self._service("<b>Serviço</b>")
        self._message(response, "&lt;b&gt;Serviço&lt;/b&gt;")
        response = self._create(requester="<b>Nome</b>", description='"<p>Texto</p>"')
        self._message(response, "&lt;b&gt;Nome&lt;/b&gt;")
        self._message(response, "&lt;p&gt;Texto&lt;/p&gt;")
        self.assertNotIn(b"<b>Nome</b>", response.data)

    def test_unexpected_input(self):
        response = self.client.post(
            "/tickets/new", json={"requester": ["Ana"]}, follow_redirects=True
        )
        self._message(response, "nome do solicitante é obrigatório")
        self.assertFalse(self.file.exists())

    def test_debug_off_and_variable_session_key(self):
        with patch.dict(os.environ, {"CONECTA_SECRET_KEY": ""}):
            first = create_app(self.file)
            second = create_app(self.file)
        self.assertFalse(first.debug)
        self.assertTrue(first.secret_key)
        self.assertNotEqual(first.secret_key, second.secret_key)
