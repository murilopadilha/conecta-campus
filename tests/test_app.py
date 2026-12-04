import json
import os
import sys
import tempfile
import unittest

# Garante que o diretório raiz esteja no path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app as flask_app


class TestConectaCampus(unittest.TestCase):

    def setUp(self):
        self.arquivo_temp = tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        )
        json.dump([], self.arquivo_temp)
        self.arquivo_temp.close()

        flask_app.DATA_FILE = self.arquivo_temp.name
        flask_app.app.config["TESTING"] = True
        flask_app.app.config["WTF_CSRF_ENABLED"] = False
        self.client = flask_app.app.test_client()

    def tearDown(self):
        os.unlink(self.arquivo_temp.name)

    # ------------------------------------------------------------------ #
    # Helpers
    # ------------------------------------------------------------------ #
    def _cadastrar(self, nome="João Silva", tipo="Computador não liga", descricao="Não liga ao pressionar o botão"):
        return self.client.post(
            "/chamados/novo",
            data={"nome": nome, "tipo_problema": tipo, "descricao": descricao},
            follow_redirects=True,
        )

    def _id_do_primeiro_chamado(self):
        chamados = flask_app.carregar_chamados()
        return chamados[0]["id"]

    # ------------------------------------------------------------------ #
    # RF01 — Cadastro válido
    # ------------------------------------------------------------------ #
    def test_cadastro_valido(self):
        resp = self._cadastrar()
        self.assertEqual(resp.status_code, 200)
        chamados = flask_app.carregar_chamados()
        self.assertEqual(len(chamados), 1)
        self.assertEqual(chamados[0]["nome"], "João Silva")

    # ------------------------------------------------------------------ #
    # RF01 — Status inicial "Aberto"
    # ------------------------------------------------------------------ #
    def test_status_inicial_aberto(self):
        self._cadastrar()
        chamados = flask_app.carregar_chamados()
        self.assertEqual(chamados[0]["status"], "Aberto")

    # ------------------------------------------------------------------ #
    # RF06 — Campos vazios
    # ------------------------------------------------------------------ #
    def test_cadastro_campos_vazios(self):
        resp = self.client.post(
            "/chamados/novo",
            data={"nome": "", "tipo_problema": "", "descricao": ""},
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        chamados = flask_app.carregar_chamados()
        self.assertEqual(len(chamados), 0)

    def test_cadastro_nome_vazio(self):
        resp = self.client.post(
            "/chamados/novo",
            data={"nome": "", "tipo_problema": "Impressora", "descricao": "Não imprime"},
            follow_redirects=True,
        )
        chamados = flask_app.carregar_chamados()
        self.assertEqual(len(chamados), 0)

    # ------------------------------------------------------------------ #
    # RF06 — Campos apenas com espaços
    # ------------------------------------------------------------------ #
    def test_cadastro_apenas_espacos(self):
        resp = self.client.post(
            "/chamados/novo",
            data={"nome": "   ", "tipo_problema": "   ", "descricao": "   "},
            follow_redirects=True,
        )
        chamados = flask_app.carregar_chamados()
        self.assertEqual(len(chamados), 0)

    def test_cadastro_descricao_apenas_espacos(self):
        resp = self.client.post(
            "/chamados/novo",
            data={"nome": "Ana", "tipo_problema": "Impressora", "descricao": "   "},
            follow_redirects=True,
        )
        chamados = flask_app.carregar_chamados()
        self.assertEqual(len(chamados), 0)

    # ------------------------------------------------------------------ #
    # RF02 — Listagem
    # ------------------------------------------------------------------ #
    def test_listagem_chamados(self):
        self._cadastrar(nome="Alice")
        self._cadastrar(nome="Bob")
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Alice", resp.data)
        self.assertIn(b"Bob", resp.data)

    def test_listagem_vazia(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Nenhum chamado cadastrado".encode("utf-8"), resp.data)

    # ------------------------------------------------------------------ #
    # RF03 — Pesquisa por solicitante (parcial, case-insensitive)
    # ------------------------------------------------------------------ #
    def test_pesquisa_por_nome_parcial(self):
        self._cadastrar(nome="Carlos Menezes")
        self._cadastrar(nome="Diana Souza")
        resp = self.client.get("/?busca_nome=carlos")
        self.assertIn(b"Carlos", resp.data)
        self.assertNotIn(b"Diana", resp.data)

    def test_pesquisa_case_insensitive(self):
        self._cadastrar(nome="Eduardo Lima")
        resp = self.client.get("/?busca_nome=EDUARDO")
        self.assertIn(b"Eduardo", resp.data)

    def test_pesquisa_sem_resultado(self):
        self._cadastrar(nome="Fernanda")
        resp = self.client.get("/?busca_nome=xyz")
        self.assertIn("Nenhum chamado encontrado".encode("utf-8"), resp.data)

    # ------------------------------------------------------------------ #
    # RF03 — Filtro por status
    # ------------------------------------------------------------------ #
    def test_filtro_por_status(self):
        self._cadastrar(nome="Gustavo")
        self._cadastrar(nome="Helena")
        id1 = flask_app.carregar_chamados()[0]["id"]
        self.client.post(
            f"/chamados/{id1}/status",
            data={"status": "Em atendimento"},
            follow_redirects=True,
        )
        resp = self.client.get("/?filtro_status=Em+atendimento")
        self.assertIn(b"Gustavo", resp.data)
        self.assertNotIn(b"Helena", resp.data)

    # ------------------------------------------------------------------ #
    # RF03 — Filtros combinados
    # ------------------------------------------------------------------ #
    def test_filtros_combinados(self):
        self._cadastrar(nome="Iris")
        self._cadastrar(nome="João")
        id_iris = flask_app.carregar_chamados()[0]["id"]
        self.client.post(
            f"/chamados/{id_iris}/status",
            data={"status": "Concluído"},
            follow_redirects=True,
        )
        resp = self.client.get("/?busca_nome=iris&filtro_status=Conclu%C3%ADdo")
        self.assertIn("Iris".encode("utf-8"), resp.data)
        self.assertNotIn(b"Jo", resp.data)

    # ------------------------------------------------------------------ #
    # RF04 — Alteração de status
    # ------------------------------------------------------------------ #
    def test_alterar_status(self):
        self._cadastrar()
        chamado_id = self._id_do_primeiro_chamado()
        resp = self.client.post(
            f"/chamados/{chamado_id}/status",
            data={"status": "Em atendimento"},
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        chamados = flask_app.carregar_chamados()
        self.assertEqual(chamados[0]["status"], "Em atendimento")

    def test_alterar_status_para_concluido(self):
        self._cadastrar()
        chamado_id = self._id_do_primeiro_chamado()
        self.client.post(
            f"/chamados/{chamado_id}/status",
            data={"status": "Concluído"},
            follow_redirects=True,
        )
        chamados = flask_app.carregar_chamados()
        self.assertEqual(chamados[0]["status"], "Concluído")

    # ------------------------------------------------------------------ #
    # RF06 — Status inválido
    # ------------------------------------------------------------------ #
    def test_rejeitar_status_invalido(self):
        self._cadastrar()
        chamado_id = self._id_do_primeiro_chamado()
        resp = self.client.post(
            f"/chamados/{chamado_id}/status",
            data={"status": "Inexistente"},
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        chamados = flask_app.carregar_chamados()
        self.assertEqual(chamados[0]["status"], "Aberto")

    # ------------------------------------------------------------------ #
    # RF06 — Chamado inexistente
    # ------------------------------------------------------------------ #
    def test_chamado_inexistente(self):
        resp = self.client.post(
            "/chamados/NAO-EXISTE/status",
            data={"status": "Concluído"},
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("não encontrado".encode("utf-8"), resp.data)

    # ------------------------------------------------------------------ #
    # Persistência — dados permanecem após recriar cliente
    # ------------------------------------------------------------------ #
    def test_persistencia_dados(self):
        self._cadastrar(nome="Kleber", tipo="Sem internet", descricao="Sem conexão")
        # Recria o cliente simulando reinício da aplicação
        novo_client = flask_app.app.test_client()
        resp = novo_client.get("/")
        self.assertIn(b"Kleber", resp.data)

    # ------------------------------------------------------------------ #
    # RF01 — ID único gerado automaticamente
    # ------------------------------------------------------------------ #
    def test_id_unico_gerado(self):
        self._cadastrar(nome="Luis")
        self._cadastrar(nome="Marta")
        chamados = flask_app.carregar_chamados()
        ids = [c["id"] for c in chamados]
        self.assertEqual(len(ids), len(set(ids)))


if __name__ == "__main__":
    unittest.main()
