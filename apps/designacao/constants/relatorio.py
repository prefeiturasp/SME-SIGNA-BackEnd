"""Colunas e tipos dos relatórios de designação e de cessação de cargo."""

from dataclasses import dataclass

from django.db import models


class TipoRelatorio(models.TextChoices):
    """Relatórios que podem ser exportados."""

    DESIGNACAO = "DESIGNACAO", "Designação"
    CESSACAO = "CESSACAO", "Cessação"


@dataclass(frozen=True)
class ColunaRelatorio:
    """Coluna da tabela do relatório, como a tela a exibe."""

    chave: str
    titulo: str
    largura: int
    apenas_cessacao: bool = False
    data: bool = False


# Mesma ordem, títulos e larguras (em caracteres) da tabela do front.
COLUNAS_RELATORIO: tuple[ColunaRelatorio, ...] = (
    ColunaRelatorio("dre", "DRE", 30),
    ColunaRelatorio("tipo_unidade", "Tipo de unidade", 18),
    ColunaRelatorio("unidade_educacional", "Unidade Educacional", 36),
    ColunaRelatorio("nome_substituto", "Nome do substituto", 34),
    ColunaRelatorio("rf_substituto", "RF do substituto", 18),
    ColunaRelatorio("nome_titular", "Nome do titular", 34),
    ColunaRelatorio("rf_titular", "RF do titular", 18),
    ColunaRelatorio("cargo", "Cargo", 34),
    ColunaRelatorio("numero_sei", "Número SEI", 26),
    ColunaRelatorio("numero_portaria", "Número da portaria", 20),
    ColunaRelatorio("ano_portaria", "Ano da portaria", 18),
    ColunaRelatorio("situacao_doc", "Situação do DOC", 24),
    ColunaRelatorio("doc", "Data do DOC", 16, data=True),
    ColunaRelatorio("data_inicio", "Data de início", 16, data=True),
    ColunaRelatorio("data_fim", "Data de término", 16, data=True),
    ColunaRelatorio(
        "data_cessacao",
        "Data da cessação",
        18,
        apenas_cessacao=True,
        data=True,
    ),
    ColunaRelatorio(
        "remocao", "Cessação por remoção", 22, apenas_cessacao=True
    ),
    ColunaRelatorio("tipo_impedimento", "Tipo de impedimento", 28),
    ColunaRelatorio("provimento_cargo", "Título para provimento do cargo", 34),
)


def colunas_do_tipo(tipo: str) -> list[ColunaRelatorio]:
    """Colunas disponíveis no relatório do tipo informado.

    Args:
        tipo: Um dos valores de ``TipoRelatorio``.

    Returns:
        list[ColunaRelatorio]: Colunas na ordem da tabela.

    """
    return [
        coluna
        for coluna in COLUNAS_RELATORIO
        if tipo == TipoRelatorio.CESSACAO or not coluna.apenas_cessacao
    ]
