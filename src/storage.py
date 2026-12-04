import json
import logging
import os
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock

from domain import ALLOWED_TRANSITIONS, initial_data

TICKET_FIELDS = ("id", "requester", "description", "status", "created_at")
logger = logging.getLogger(__name__)


class StorageError(Exception):
    """Persistence failure that can be reported to the user."""


def _has_fields(record, fields):
    return isinstance(record, dict) and all(
        isinstance(record.get(field), str) and record[field].strip()
        for field in fields
    )


def _check_encoding(records, fields):
    try:
        for record in records:
            for field in fields:
                record[field].encode("utf-8")
    except UnicodeError as error:
        raise StorageError(
            "O arquivo de dados contém texto inválido. "
            "O conteúdo foi preservado."
        ) from error


def _tickets_valid(tickets):
    return isinstance(tickets, list) and all(
        _has_fields(ticket, (*TICKET_FIELDS, "service_id"))
        and ticket["status"] in ALLOWED_TRANSITIONS
        for ticket in tickets
    )


def _validate(data):
    error = StorageError(
        "O arquivo de dados tem uma estrutura incompatível. "
        "A operação foi interrompida."
    )
    if (
        not isinstance(data, dict)
        or type(data.get("version")) is not int
        or data["version"] != 1
    ):
        raise error
    services = data.get("services")
    tickets = data.get("tickets")
    if (
        not isinstance(services, list)
        or not all(_has_fields(s, ("id", "name")) for s in services)
        or not _tickets_valid(tickets)
    ):
        raise error
    _check_encoding(services, ("id", "name"))
    _check_encoding(tickets, (*TICKET_FIELDS, "service_id"))

    service_ids = {s["id"] for s in services}
    service_names = {s["name"].strip().casefold() for s in services}
    if (
        len(service_ids) != len(services)
        or len(service_names) != len(services)
        or len({t["id"] for t in tickets}) != len(tickets)
        or any(t["service_id"] not in service_ids for t in tickets)
    ):
        raise error


class Storage:
    """Read and write the JSON data file safely for a single process."""

    def __init__(self, path):
        self.path = Path(path)
        self._lock = Lock()

    def read(self):
        """Return the validated data set from the file."""
        with self._lock:
            return self._read()

    @contextmanager
    def update(self):
        """Yield the data set and persist it atomically on exit."""
        with self._lock:
            data = self._read()
            yield data
            self._write(data)

    def _read(self):
        try:
            with self.path.open(encoding="utf-8") as file:
                data = json.load(file)
        except FileNotFoundError:
            if self.path.is_symlink():
                raise StorageError(
                    "O arquivo de dados aponta para um destino inexistente."
                ) from None
            return initial_data()
        except UnicodeError as error:
            raise StorageError(
                "O arquivo de dados está corrompido ou não está em UTF-8. "
                "O conteúdo foi preservado."
            ) from error
        except (ValueError, RecursionError) as error:
            raise StorageError(
                "O arquivo de dados está vazio ou contém JSON inválido. "
                "O conteúdo foi preservado."
            ) from error
        except OSError as error:
            raise StorageError(
                "Não foi possível ler o arquivo de dados. "
                "Verifique o acesso."
            ) from error

        _validate(data)
        return data

    def _write(self, data):
        _validate(data)
        temporary = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self.path.parent,
                prefix=".tickets-",
                suffix=".tmp",
                delete=False,
            ) as file:
                temporary = Path(file.name)
                json.dump(data, file, ensure_ascii=False, indent=2)
                file.write("\n")
                file.flush()
                os.fsync(file.fileno())
            os.replace(temporary, self.path)
        except (OSError, UnicodeError) as error:
            raise StorageError(
                "Não foi possível salvar os dados. "
                "Nenhuma alteração foi gravada."
            ) from error
        finally:
            if temporary is not None:
                try:
                    temporary.unlink(missing_ok=True)
                except OSError:
                    logger.exception("Falha ao remover o arquivo temporário.")
