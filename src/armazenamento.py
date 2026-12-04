import json
import logging
import os
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock

from dominio import TRANSICOES, base_inicial, migrar_base_antiga

CAMPOS_CHAMADO = ("id", "nome", "descricao", "status", "criado_em")
logger = logging.getLogger(__name__)


class ErroArmazenamento(Exception):
    """Falha de persistência que pode ser comunicada ao usuário."""


def _tem_campos(registro, campos):
    return isinstance(registro, dict) and all(
        isinstance(registro.get(campo), str) and registro[campo].strip()
        for campo in campos
    )


def _verificar_codificacao(registros, campos):
    try:
        for registro in registros:
            for campo in campos:
                registro[campo].encode("utf-8")
    except UnicodeError as erro:
        raise ErroArmazenamento(
            "O arquivo de dados contém texto inválido. "
            "O conteúdo foi preservado."
        ) from erro


def _chamados_validos(chamados, campo_servico):
    return isinstance(chamados, list) and all(
        _tem_campos(chamado, (*CAMPOS_CHAMADO, campo_servico))
        and chamado["status"] in TRANSICOES
        for chamado in chamados
    )


def _validar(base):
    erro = ErroArmazenamento(
        "O arquivo de dados tem uma estrutura incompatível. "
        "A operação foi interrompida."
    )
    if (
        not isinstance(base, dict)
        or type(base.get("versao")) is not int
        or base["versao"] != 1
    ):
        raise erro
    servicos = base.get("servicos")
    chamados = base.get("chamados")
    if (
        not isinstance(servicos, list)
        or not all(_tem_campos(s, ("id", "nome")) for s in servicos)
        or not _chamados_validos(chamados, "servico_id")
    ):
        raise erro
    _verificar_codificacao(servicos, ("id", "nome"))
    _verificar_codificacao(chamados, (*CAMPOS_CHAMADO, "servico_id"))

    ids_servicos = {s["id"] for s in servicos}
    nomes_servicos = {s["nome"].strip().casefold() for s in servicos}
    if (
        len(ids_servicos) != len(servicos)
        or len(nomes_servicos) != len(servicos)
        or len({c["id"] for c in chamados}) != len(chamados)
        or any(c["servico_id"] not in ids_servicos for c in chamados)
    ):
        raise erro


class Armazenamento:
    def __init__(self, caminho):
        self.caminho = Path(caminho)
        self._lock = Lock()

    def ler(self):
        with self._lock:
            return self._ler()

    @contextmanager
    def atualizar(self):
        with self._lock:
            base = self._ler()
            yield base
            self._gravar(base)

    def _ler(self):
        try:
            with self.caminho.open(encoding="utf-8") as arquivo:
                base = json.load(arquivo)
        except FileNotFoundError:
            if self.caminho.is_symlink():
                raise ErroArmazenamento(
                    "O arquivo de dados aponta para um destino inexistente."
                ) from None
            return base_inicial()
        except UnicodeError as erro:
            raise ErroArmazenamento(
                "O arquivo de dados está corrompido ou não está em UTF-8. "
                "O conteúdo foi preservado."
            ) from erro
        except (ValueError, RecursionError) as erro:
            raise ErroArmazenamento(
                "O arquivo de dados está vazio ou contém JSON inválido. "
                "O conteúdo foi preservado."
            ) from erro
        except OSError as erro:
            raise ErroArmazenamento(
                "Não foi possível ler o arquivo de dados. "
                "Verifique o acesso."
            ) from erro

        if _chamados_validos(base, "tipo_problema"):
            _verificar_codificacao(base, (*CAMPOS_CHAMADO, "tipo_problema"))
            base = migrar_base_antiga(base)
        _validar(base)
        return base

    def _gravar(self, base):
        _validar(base)
        temporario = None
        try:
            self.caminho.parent.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self.caminho.parent,
                prefix=".chamados-",
                suffix=".tmp",
                delete=False,
            ) as arquivo:
                temporario = Path(arquivo.name)
                json.dump(base, arquivo, ensure_ascii=False, indent=2)
                arquivo.write("\n")
                arquivo.flush()
                os.fsync(arquivo.fileno())
            os.replace(temporario, self.caminho)
        except (OSError, UnicodeError) as erro:
            raise ErroArmazenamento(
                "Não foi possível salvar os dados. "
                "Nenhuma alteração foi gravada."
            ) from erro
        finally:
            if temporario is not None:
                try:
                    temporario.unlink(missing_ok=True)
                except OSError:
                    logger.exception("Falha ao remover o temporário de dados.")
