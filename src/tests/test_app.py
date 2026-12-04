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

from app import criar_app
from armazenamento import Armazenamento
from dominio import ABERTO, CONCLUIDO, EM_ATENDIMENTO


class TestConectaCampus(unittest.TestCase):
    def setUp(self):
        pasta = self.enterContext(tempfile.TemporaryDirectory())
        self.arquivo = Path(pasta) / "data" / "chamados.json"
        self.app = criar_app(self.arquivo)
        self.app.config.update(TESTING=True)
        self.client = self.app.test_client()
        self.armazenamento = Armazenamento(self.arquivo)

    def _base(self):
        return self.armazenamento.ler()

    def _escrever(self, dados):
        self.arquivo.parent.mkdir(exist_ok=True)
        self.arquivo.write_bytes(dados)

    def _servico(self, nome="Suporte audiovisual", client=None):
        return (client or self.client).post(
            "/servicos/novo", data={"nome": nome}, follow_redirects=True
        )

    def _cadastrar(self, **campos):
        formulario = {
            "nome": "João Silva",
            "servico_id": "computador",
            "descricao": "Não liga ao pressionar o botão",
        }
        formulario.update(campos)
        return self.client.post(
            "/chamados/novo", data=formulario, follow_redirects=True
        )

    def _status(self, destino, chamado_id=None, **filtros):
        if chamado_id is None:
            chamado_id = self._base()["chamados"][0]["id"]
        return self.client.post(
            f"/chamados/{chamado_id}/status",
            data={"status": destino, **filtros},
            follow_redirects=True,
        )

    def _mensagem(self, resposta, texto, codigo=200):
        self.assertEqual(resposta.status_code, codigo)
        self.assertIn(texto, resposta.get_data(as_text=True))

    def _status_gravado(self):
        return self._base()["chamados"][0]["status"]

    def test_cadastro_valido(self):
        self._mensagem(self._cadastrar(), "cadastrado com sucesso")
        chamado, = self._base()["chamados"]
        self.assertEqual(chamado["nome"], "João Silva")
        self.assertEqual(chamado["servico_id"], "computador")
        self.assertEqual(chamado["descricao"], "Não liga ao pressionar o botão")
        self.assertRegex(chamado["criado_em"], r"\d{2}/\d{2}/\d{4} \d{2}:\d{2}")

    def test_status_inicial_aberto(self):
        self._cadastrar(status=CONCLUIDO)
        self.assertEqual(self._status_gravado(), ABERTO)

    def test_cadastro_campos_vazios(self):
        resposta = self._cadastrar(nome="", servico_id="", descricao="")
        for campo in ("nome do solicitante", "serviço", "descrição do problema"):
            self._mensagem(resposta, campo)
        self.assertFalse(self.arquivo.exists())

    def test_cadastro_nome_vazio(self):
        self._mensagem(self._cadastrar(nome=""), "nome do solicitante é obrigatório")
        self.assertEqual(self._base()["chamados"], [])

    def test_cadastro_apenas_espacos(self):
        resposta = self._cadastrar(nome=" \t", servico_id="  ", descricao=" \n")
        self._mensagem(resposta, "O nome do solicitante é obrigatório.")
        self._mensagem(resposta, "O serviço é obrigatório.")
        self._mensagem(resposta, "A descrição do problema é obrigatória.")
        self.assertEqual(self._base()["chamados"], [])

    def test_cadastro_descricao_apenas_espacos(self):
        self._mensagem(self._cadastrar(descricao="   "), "descrição do problema")
        self.assertFalse(self.arquivo.exists())

    def test_cadastro_com_servico_novo(self):
        self._servico()
        servico = self._base()["servicos"][-1]
        self._mensagem(
            self._cadastrar(servico_id=servico["id"]), "Suporte audiovisual"
        )
        self.assertEqual(self._base()["chamados"][0]["servico_id"], servico["id"])

    def test_servico_inexistente(self):
        self._cadastrar()
        antes = self.arquivo.read_bytes()
        self._mensagem(
            self._cadastrar(servico_id="nao-existe"), "Serviço não encontrado."
        )
        self.assertEqual(self.arquivo.read_bytes(), antes)

    def test_listagem_chamados(self):
        self._cadastrar(nome="Alice")
        self._cadastrar(nome="Bob")
        resposta = self.client.get("/")
        self._mensagem(resposta, "Alice")
        self._mensagem(resposta, "Bob")

    def test_listagem_vazia(self):
        self._mensagem(self.client.get("/"), "Nenhum chamado cadastrado ainda.")
        self.assertFalse(self.arquivo.exists())

    def test_pesquisa_por_nome_parcial(self):
        self._cadastrar(nome="Carlos Menezes")
        self._cadastrar(nome="Diana Souza")
        resposta = self.client.get("/", query_string={"busca_nome": "mene"})
        self._mensagem(resposta, "Carlos Menezes")
        self.assertNotIn(b"Diana Souza", resposta.data)

    def test_pesquisa_case_insensitive(self):
        self._cadastrar(nome="Eduardo Lima")
        resposta = self.client.get("/", query_string={"busca_nome": " EDUARDO "})
        self._mensagem(resposta, "Eduardo Lima")

    def test_pesquisa_sem_resultado(self):
        self._cadastrar()
        resposta = self.client.get("/", query_string={"busca_nome": "xyz"})
        self._mensagem(resposta, "Nenhum chamado encontrado com os filtros aplicados.")

    def test_filtro_por_status(self):
        self._cadastrar(nome="Gustavo")
        self._cadastrar(nome="Helena")
        self._status(EM_ATENDIMENTO)
        resposta = self.client.get("/", query_string={"filtro_status": ABERTO})
        self._mensagem(resposta, "Helena")
        self.assertNotIn(b"Gustavo", resposta.data)

    def test_filtro_desconhecido(self):
        self._cadastrar()
        resposta = self.client.get("/", query_string={"filtro_status": "Cancelado"})
        self._mensagem(resposta, "Situação de filtro inválida.")
        self.assertEqual(self._status_gravado(), ABERTO)

    def test_filtros_combinados(self):
        self._cadastrar(nome="Iris Andrade")
        self._cadastrar(nome="Iris Souza")
        self._cadastrar(nome="Marcos Lima")
        self._status(EM_ATENDIMENTO)
        self._status(EM_ATENDIMENTO, self._base()["chamados"][2]["id"])
        resposta = self.client.get(
            "/", query_string={"busca_nome": "iris", "filtro_status": EM_ATENDIMENTO}
        )
        self._mensagem(resposta, "Iris Andrade")
        self.assertNotIn(b"Iris Souza", resposta.data)
        self.assertNotIn(b"Marcos Lima", resposta.data)

    def test_alterar_status(self):
        self._cadastrar()
        resposta = self._status(EM_ATENDIMENTO, busca_nome="João", filtro_status=ABERTO)
        self._mensagem(resposta, "atualizado para Em atendimento")
        self.assertEqual(self._status_gravado(), EM_ATENDIMENTO)
        self.assertIn("busca_nome=", resposta.request.url)
        self.assertIn("filtro_status=Aberto", resposta.request.url)

    def test_alterar_status_para_concluido(self):
        self._cadastrar()
        self._status(EM_ATENDIMENTO)
        resposta = self._status(CONCLUIDO)
        self._mensagem(resposta, "atualizado para Concluído")
        self.assertEqual(self._status_gravado(), CONCLUIDO)
        self.assertNotIn(b'data-destino=', resposta.data)

    def test_rejeitar_salto_de_status(self):
        self._cadastrar()
        antes = self.arquivo.read_bytes()
        self._mensagem(self._status(CONCLUIDO), "Transição de Aberto")
        self.assertEqual(self.arquivo.read_bytes(), antes)

    def test_rejeitar_retrocessos_e_repeticoes(self):
        self._cadastrar()
        for atual, destinos in (
            (ABERTO, [ABERTO]),
            (EM_ATENDIMENTO, [ABERTO, EM_ATENDIMENTO]),
            (CONCLUIDO, [ABERTO, EM_ATENDIMENTO, CONCLUIDO]),
        ):
            if self._status_gravado() != atual:
                self._status(atual)
            antes = self.arquivo.read_bytes()
            for destino in destinos:
                with self.subTest(atual=atual, destino=destino):
                    resposta = self._status(destino)
                    self._mensagem(resposta, "não permitida.")
                    self.assertEqual(self.arquivo.read_bytes(), antes)

    def test_rejeitar_status_invalido(self):
        self._cadastrar()
        antes = self.arquivo.read_bytes()
        self._mensagem(self._status("Inexistente"), "Situação inválida.")
        self.assertEqual(self.arquivo.read_bytes(), antes)

    def test_chamado_inexistente(self):
        resposta = self._status(EM_ATENDIMENTO, chamado_id="nao-existe")
        self._mensagem(resposta, "Chamado não encontrado.")
        self.assertFalse(self.arquivo.exists())

    def test_id_unico_gerado(self):
        repetido = UUID("aabbccdd-0000-4000-8000-000000000000")
        outro = UUID("aabbccdd-0000-4000-8000-000000000001")
        with patch("dominio.uuid4", side_effect=[repetido, repetido, outro]):
            self._cadastrar(nome="Luis")
            self._cadastrar(nome="Marta")
        ids = [c["id"] for c in self._base()["chamados"]]
        self.assertEqual(ids, [str(repetido), str(outro)])

    def test_servico_cadastro_listagem_e_seletor(self):
        resposta = self._servico("  Suporte audiovisual  ")
        self._mensagem(resposta, "Serviço cadastrado com sucesso!")
        servico = self._base()["servicos"][-1]
        self.assertEqual(servico["nome"], "Suporte audiovisual")
        self._mensagem(resposta, ">Suporte audiovisual</li>")
        self._mensagem(resposta, f'value="{servico["id"]}">Suporte audiovisual')

    def test_servico_em_branco(self):
        self._mensagem(self._servico("  "), "nome do serviço é obrigatório")
        self.assertFalse(self.arquivo.exists())

    def test_servico_duplicado(self):
        self._servico("Impressão colorida")
        antes = self.arquivo.read_bytes()
        resposta = self._servico("   IMPRESSÃO COLORIDA ")
        self._mensagem(resposta, "Já existe um serviço com esse nome.")
        self.assertEqual(self.arquivo.read_bytes(), antes)

    def test_servicos_ids_unicos(self):
        self._servico("Rede A")
        self._servico("Rede B")
        ids = [s["id"] for s in self._base()["servicos"]]
        self.assertEqual(len(ids), 10)
        self.assertEqual(len(set(ids)), 10)
        self.assertEqual(str(UUID(ids[-1])), ids[-1])

    def test_persistencia_dados_em_novo_processo(self):
        codigo = """
import sys
from app import criar_app
cliente = criar_app(sys.argv[1]).test_client()
if sys.argv[2] == 'gravar':
    r = cliente.post('/servicos/novo', data={'nome': 'Rede de pesquisa'})
    assert r.status_code == 302
    from armazenamento import Armazenamento
    servico = Armazenamento(sys.argv[1]).ler()['servicos'][-1]
    r = cliente.post('/chamados/novo', data={
        'nome': 'Kleber', 'servico_id': servico['id'], 'descricao': 'Sem conexão'
    }, follow_redirects=True)
    assert 'cadastrado com sucesso' in r.get_data(as_text=True)
else:
    r = cliente.get('/')
assert r.status_code == 200
print(r.get_data(as_text=True))
"""
        for modo in ("gravar", "ler"):
            processo = subprocess.run(
                [sys.executable, "-B", "-c", codigo, str(self.arquivo), modo],
                cwd=Path(__file__).resolve().parents[1],
                capture_output=True,
                text=True,
                check=True,
                timeout=15,
            )
            self.assertIn("Kleber", processo.stdout)
            self.assertIn("Rede de pesquisa", processo.stdout)
        base = self._base()
        self.assertEqual(base["chamados"][0]["servico_id"], base["servicos"][-1]["id"])

    def test_arquivo_inexistente(self):
        base = self._base()
        self.assertEqual(len(base["servicos"]), 8)
        self.assertEqual(base["chamados"], [])
        self.assertFalse(self.arquivo.exists())

    def test_arquivos_invalidos_preservados(self):
        for entrada, mensagem in (
            (b"", "vazio ou contém JSON inválido"),
            (b'[{"nome":"Ana"},', "vazio ou contém JSON inválido"),
            (b"\xff\xfe", "não está em UTF-8"),
            (b"null", "estrutura incompatível"),
            (b"[{}]", "estrutura incompatível"),
            (b'{"versao":true,"servicos":[],"chamados":[]}', "estrutura incompatível"),
        ):
            with self.subTest(entrada=entrada):
                self._escrever(entrada)
                self._mensagem(self.client.get("/"), mensagem, 503)
                self._mensagem(self._cadastrar(), mensagem, 503)
                self.assertEqual(self.arquivo.read_bytes(), entrada)

    def test_estrutura_com_referencia_invalida(self):
        self._cadastrar()
        base = self._base()
        base["chamados"][0]["servico_id"] = "fora-do-catalogo"
        entrada = json.dumps(base).encode()
        self._escrever(entrada)
        self._mensagem(self.client.get("/"), "estrutura incompatível", 503)
        self.assertEqual(self.arquivo.read_bytes(), entrada)

    def test_texto_json_com_surrogate_invalido(self):
        self._servico("Rede institucional")
        base = self._base()
        base["servicos"][-1]["nome"] = "\ud800"
        entrada = json.dumps(base).encode()
        self._escrever(entrada)
        self._mensagem(self.client.get("/"), "texto inválido", 503)
        self.assertEqual(self.arquivo.read_bytes(), entrada)

    def test_falha_de_leitura(self):
        self.arquivo.mkdir(parents=True)
        self._mensagem(self.client.get("/"), "Não foi possível ler", 503)
        self._mensagem(self._cadastrar(), "Não foi possível ler", 503)
        self.assertTrue(self.arquivo.is_dir())

    def test_falha_de_gravacao_preserva_original_e_limpa_temporario(self):
        self._cadastrar()
        antes = self.arquivo.read_bytes()
        with patch("armazenamento.os.replace", side_effect=PermissionError):
            resposta = self._servico()
        self._mensagem(resposta, "Não foi possível salvar os dados.", 503)
        self.assertNotIn(b"cadastrado com sucesso", resposta.data)
        self.assertEqual(self.arquivo.read_bytes(), antes)
        self.assertEqual(list(self.arquivo.parent.iterdir()), [self.arquivo])

    def test_falha_de_escrita_parcial_preserva_original(self):
        self._cadastrar()
        antes = self.arquivo.read_bytes()

        def falhar(_base, arquivo, **_opcoes):
            arquivo.write('{"versao":')
            raise OSError("falha simulada")

        with patch("armazenamento.json.dump", side_effect=falhar):
            resposta = self._status(EM_ATENDIMENTO)
        self._mensagem(resposta, "Nenhuma alteração foi gravada.", 503)
        self.assertEqual(self.arquivo.read_bytes(), antes)
        self.assertEqual(list(self.arquivo.parent.iterdir()), [self.arquivo])

    def test_gravacoes_concorrentes(self):
        quantidade = 12
        barreira = Barrier(quantidade)

        def gravar(indice):
            client = self.app.test_client()
            barreira.wait(timeout=10)
            if indice % 2:
                return self._servico(f"Serviço {indice}", client)
            return client.post(
                "/chamados/novo",
                data={"nome": f"Ana {indice}", "servico_id": "outro", "descricao": "TI"},
                follow_redirects=True,
            )

        with ThreadPoolExecutor(max_workers=quantidade) as executor:
            for resposta in executor.map(gravar, range(quantidade)):
                self._mensagem(resposta, "cadastrado com sucesso!")
        base = self._base()
        self.assertEqual(
            {c["nome"] for c in base["chamados"]},
            {f"Ana {i}" for i in range(0, quantidade, 2)},
        )
        self.assertEqual(
            {s["nome"] for s in base["servicos"][-6:]},
            {f"Serviço {i}" for i in range(1, quantidade, 2)},
        )

    def test_compatibilidade_com_json_legado(self):
        dados = [{
            "id": "ABCD1234", "nome": "Lia", "tipo_problema": "Rede de laboratório",
            "descricao": "Sem conexão", "status": ABERTO,
            "criado_em": "04/12/2026 12:00",
        }]
        entrada = json.dumps(dados).encode()
        self._escrever(entrada)
        self._mensagem(self.client.get("/"), "Rede de laboratório")
        self.assertEqual(self.arquivo.read_bytes(), entrada)
        esperado = self._base()["chamados"][0]["servico_id"]
        self._mensagem(self._status(EM_ATENDIMENTO, "ABCD1234"), "atualizado")
        gravado = json.loads(self.arquivo.read_bytes())
        self.assertEqual(gravado["versao"], 1)
        self.assertEqual(gravado["chamados"][0]["id"], "ABCD1234")
        self.assertEqual(gravado["chamados"][0]["servico_id"], esperado)
        self.assertEqual(gravado["chamados"][0]["status"], EM_ATENDIMENTO)

    def test_compatibilidade_com_ids_legados_duplicados(self):
        antigo = {
            "id": "ABCD1234", "nome": "Lia", "tipo_problema": "Outro",
            "descricao": "Sem conexão", "status": ABERTO,
            "criado_em": "04/12/2026 12:00",
        }
        self._escrever(json.dumps([antigo, dict(antigo, nome="Bia")]).encode())
        antes = self._base()["chamados"]
        self.assertEqual(antes[0]["id"], "ABCD1234")
        self.assertNotEqual(antes[1]["id"], antes[0]["id"])
        self._status(EM_ATENDIMENTO, antes[1]["id"])
        depois = self._base()["chamados"]
        self.assertEqual([c["id"] for c in antes], [c["id"] for c in depois])
        self.assertEqual([c["status"] for c in depois], [ABERTO, EM_ATENDIMENTO])

    def test_escape_de_entradas(self):
        resposta = self._servico("<b>Serviço</b>")
        self._mensagem(resposta, "&lt;b&gt;Serviço&lt;/b&gt;")
        resposta = self._cadastrar(nome="<b>Nome</b>", descricao='"<p>Texto</p>"')
        self._mensagem(resposta, "&lt;b&gt;Nome&lt;/b&gt;")
        self._mensagem(resposta, "&lt;p&gt;Texto&lt;/p&gt;")
        self.assertNotIn(b"<b>Nome</b>", resposta.data)

    def test_entrada_inesperada(self):
        resposta = self.client.post(
            "/chamados/novo", json={"nome": ["Ana"]}, follow_redirects=True
        )
        self._mensagem(resposta, "nome do solicitante é obrigatório")
        self.assertFalse(self.arquivo.exists())

    def test_debug_desativado_e_chave_de_sessao_variavel(self):
        with patch.dict(os.environ, {"CONECTA_SECRET_KEY": ""}):
            primeiro = criar_app(self.arquivo)
            segundo = criar_app(self.arquivo)
        self.assertFalse(primeiro.debug)
        self.assertTrue(primeiro.secret_key)
        self.assertNotEqual(primeiro.secret_key, segundo.secret_key)
