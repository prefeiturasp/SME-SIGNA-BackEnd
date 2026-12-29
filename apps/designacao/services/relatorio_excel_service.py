"""Exportação dos relatórios de designação e de cessação para Excel.

A planilha reproduz a tabela da tela: só as colunas marcadas em
"Configurar exibição", na mesma ordem e com o mesmo conteúdo (situação do
DOC por extenso, remoção como Sim/Não, datas em dd/mm/aaaa e ``-`` nas
células vazias).
"""

import datetime
import io
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any, cast

from django.http import QueryDict
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from apps.designacao.api.serializers.relatorio_serializer import (
    RelatorioCessacaoSerializer,
    RelatorioDesignacaoSerializer,
)
from apps.designacao.constants.relatorio import (
    ColunaRelatorio,
    TipoRelatorio,
    colunas_do_tipo,
)
from apps.designacao.services.relatorio_service import RelatorioService

CONTENT_TYPE_XLSX = (
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
)

VAZIO = "-"
FORMATO_DATA = "DD/MM/YYYY"


@dataclass(frozen=True)
class ArquivoRelatorio:
    """Planilha gerada, pronta para ser devolvida como anexo."""

    conteudo: bytes
    nome: str
    content_type: str


def _valor_da_celula(coluna: ColunaRelatorio, linha: Mapping[str, Any]) -> Any:
    """Conteúdo da célula, formatado como na tabela da tela.

    Datas viram ``date`` (exibidas em dd/mm/aaaa pelo formato da célula),
    para que o Excel consiga ordenar e filtrar por elas.

    Args:
        coluna: Coluna da célula.
        linha: Linha serializada do relatório.

    Returns:
        Any: Valor a gravar na célula.

    """
    valor = linha.get(coluna.chave)
    if valor is None or valor == "":
        return VAZIO
    if coluna.chave == "situacao_doc":
        return linha.get("situacao_doc_display") or valor
    if coluna.chave == "remocao":
        return "Sim" if valor else "Não"
    if coluna.data:
        return datetime.date.fromisoformat(str(valor)[:10])
    return valor


class RelatorioExcelService:
    """Gera a planilha dos relatórios de designação e de cessação."""

    @staticmethod
    def _linhas(tipo: str, filtros: QueryDict) -> Iterable[Mapping[str, Any]]:
        """Linhas do relatório, serializadas como na API da tela.

        Args:
            tipo: Um dos valores de ``TipoRelatorio``.
            filtros: Filtros do relatório.

        Returns:
            Iterable[Mapping[str, Any]]: Linhas do relatório.

        Raises:
            ValidationError: Sem filtro ou com filtro inválido.

        """
        if tipo == TipoRelatorio.CESSACAO:
            return RelatorioCessacaoSerializer(
                RelatorioService.cessacoes(filtros), many=True
            ).data
        return RelatorioDesignacaoSerializer(
            RelatorioService.designacoes(filtros), many=True
        ).data

    @staticmethod
    def nome_arquivo(tipo: str) -> str:
        """Nome no padrão ``relatorio-<tipo>-AAAA-MM-DD_HH-mm-ss.xlsx``.

        Args:
            tipo: Um dos valores de ``TipoRelatorio``.

        Returns:
            str: Nome do arquivo com carimbo de data/hora local.

        """
        sufixo = (
            "cessacoes" if tipo == TipoRelatorio.CESSACAO else "designacoes"
        )
        agora = timezone.localtime()
        return f"relatorio-{sufixo}-{agora:%Y-%m-%d_%H-%M-%S}.xlsx"

    @staticmethod
    def renderizar(
        tipo: str,
        colunas: list[ColunaRelatorio],
        linhas: Iterable[Mapping[str, Any]],
    ) -> bytes:
        """Monta o arquivo ``.xlsx``.

        Cabeçalho em negrito, fixo ao rolar e com filtro do Excel.

        Args:
            tipo: Um dos valores de ``TipoRelatorio``.
            colunas: Colunas exibidas, na ordem da tabela.
            linhas: Linhas serializadas do relatório.

        Returns:
            bytes: Conteúdo do arquivo.

        """
        planilha = Workbook()
        aba = cast(Worksheet, planilha.active)
        aba.title = (
            "Cessações" if tipo == TipoRelatorio.CESSACAO else "Designações"
        )

        aba.append([coluna.titulo for coluna in colunas])
        preenchimento = PatternFill("solid", fgColor="E8E8E8")
        for indice, coluna in enumerate(colunas, start=1):
            celula = aba.cell(row=1, column=indice)
            celula.font = Font(bold=True)
            celula.fill = preenchimento
            celula.alignment = Alignment(vertical="center")
            aba.column_dimensions[get_column_letter(indice)].width = (
                coluna.largura
            )

        for linha in linhas:
            aba.append([_valor_da_celula(coluna, linha) for coluna in colunas])

        for indice, coluna in enumerate(colunas, start=1):
            if not coluna.data:
                continue
            for (celula,) in aba.iter_rows(
                min_row=2, min_col=indice, max_col=indice
            ):
                celula.number_format = FORMATO_DATA

        aba.freeze_panes = "A2"
        aba.auto_filter.ref = aba.dimensions

        saida = io.BytesIO()
        planilha.save(saida)
        return saida.getvalue()

    @classmethod
    def gerar(
        cls, tipo: str, colunas: list[str], filtros: QueryDict
    ) -> ArquivoRelatorio:
        """Gera a planilha do relatório com as colunas exibidas na tela.

        Args:
            tipo: Um dos valores de ``TipoRelatorio``.
            colunas: Chaves das colunas exibidas. A ordem segue a da
                tabela, não a da lista.
            filtros: Os mesmos filtros da consulta do relatório.

        Returns:
            ArquivoRelatorio: Bytes, nome e content-type da planilha.

        Raises:
            ValidationError: Sem filtro ou com filtro inválido.

        """
        selecionadas = set(colunas)
        exibidas = [
            coluna
            for coluna in colunas_do_tipo(tipo)
            if coluna.chave in selecionadas
        ]
        return ArquivoRelatorio(
            conteudo=cls.renderizar(
                tipo, exibidas, cls._linhas(tipo, filtros)
            ),
            nome=cls.nome_arquivo(tipo),
            content_type=CONTENT_TYPE_XLSX,
        )
