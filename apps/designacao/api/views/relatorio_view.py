"""Views dos relatórios de designação e de cessação de cargo.

Devolvem todas as linhas que atendem aos filtros, sem paginação: a tela
exibe o resultado inteiro numa tabela com rolagem e o exporta para Excel.
"""

from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import (
    OpenApiParameter,
    OpenApiResponse,
    extend_schema,
    inline_serializer,
)
from rest_framework import serializers
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.designacao.api.serializers.relatorio_serializer import (
    RelatorioCessacaoSerializer,
    RelatorioDesignacaoSerializer,
    RelatorioExportarSerializer,
    filtros_do_corpo,
)
from apps.designacao.services.relatorio_excel_service import (
    RelatorioExcelService,
)
from apps.designacao.services.relatorio_service import RelatorioService


def _lista(nome: str, descricao: str) -> OpenApiParameter:
    return OpenApiParameter(
        name=nome,
        type=OpenApiTypes.STR,
        location=OpenApiParameter.QUERY,
        required=False,
        description=f"{descricao} Vários valores separados por vírgula.",
    )


def _texto(nome: str, descricao: str, tipo: OpenApiTypes) -> OpenApiParameter:
    return OpenApiParameter(
        name=nome,
        type=tipo,
        location=OpenApiParameter.QUERY,
        required=False,
        description=descricao,
    )


_PARAMETROS_COMUNS = [
    _lista("dre", "Códigos EOL das DREs."),
    _texto("numero_sei", "Trecho do número SEI.", OpenApiTypes.STR),
    _lista("tipo_unidade", "Tipos de unidade (ex.: CEI DIRET, EMEF)."),
    _lista("ue", "Códigos EOL das unidades educacionais."),
    _texto(
        "nome_substituto", "Trecho do nome do substituto.", OpenApiTypes.STR
    ),
    _texto("rf_substituto", "RF do substituto.", OpenApiTypes.STR),
    _texto("nome_titular", "Trecho do nome do titular.", OpenApiTypes.STR),
    _texto("rf_titular", "RF do titular.", OpenApiTypes.STR),
    _lista("cargo", "Códigos dos cargos da vaga."),
    _lista(
        "situacao_doc",
        "Situação do DOC: `PUBLICADO` e/ou `NAO_PUBLICADO` "
        "(aguardando publicação).",
    ),
    _texto("numero_portaria", "Número da portaria.", OpenApiTypes.INT),
    _lista("ano_portaria", "Anos da portaria."),
    _lista("tipo_impedimento", "Ids dos tipos de impedimento."),
    _texto(
        "periodo_inicio",
        "Início do período da designação. Sozinho, traz as designações "
        "até ulterior deliberação (sem data de término) iniciadas a partir "
        "dessa data. Vale só para os atos publicados.",
        OpenApiTypes.DATE,
    ),
    _texto(
        "periodo_fim",
        "Fim do período da designação. Com o início, traz as designações "
        "de período fechado contidas no intervalo; não pode ser anterior ao "
        "início. Vale só para os atos publicados.",
        OpenApiTypes.DATE,
    ),
]


_DESCRICAO_POST = (
    "Mesma consulta do GET, com os filtros num corpo JSON (listas "
    "separadas por vírgula ou como lista JSON). Use quando a lista de "
    "filtros for grande demais para a URL (por exemplo, muitas unidades)."
)


class RelatorioCargosView(APIView):
    """Opções do filtro "Cargo" dos relatórios."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        responses=inline_serializer(
            "RelatorioCargoResponse",
            fields={
                "codigoCargo": serializers.IntegerField(),
                "nomeCargo": serializers.CharField(),
                "ativo": serializers.BooleanField(),
            },
            many=True,
        ),
    )
    def get(self, request: Request) -> Response:
        """Lista os cargos base usados em designações, ativos e inativos.

        Args:
            request: Requisição HTTP GET.

        Returns:
            Response: Cargos com o indicador ``ativo``.

        """
        return Response(RelatorioService.cargos())


class RelatorioDesignacaoView(APIView):
    """Relatório de designações de cargo."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        parameters=_PARAMETROS_COMUNS,
        responses=RelatorioDesignacaoSerializer(many=True),
    )
    def get(self, request: Request) -> Response:
        """Lista as designações que atendem aos filtros.

        Exige ao menos um filtro. Dentro de um filtro vale qualquer valor
        informado; entre filtros, todos precisam ser atendidos.

        Args:
            request: Requisição com os filtros na query string.

        Returns:
            Response: Linhas do relatório.

        """
        designacoes = RelatorioService.designacoes(request.query_params)
        return Response(
            RelatorioDesignacaoSerializer(designacoes, many=True).data
        )

    @extend_schema(
        request=OpenApiTypes.OBJECT,
        responses=RelatorioDesignacaoSerializer(many=True),
        description=_DESCRICAO_POST,
    )
    def post(self, request: Request) -> Response:
        """Mesma consulta do GET, com os filtros no corpo JSON.

        Args:
            request: Requisição com os filtros no corpo.

        Returns:
            Response: Linhas do relatório.

        """
        designacoes = RelatorioService.designacoes(
            filtros_do_corpo(request.data)
        )
        return Response(
            RelatorioDesignacaoSerializer(designacoes, many=True).data
        )


class RelatorioCessacaoView(APIView):
    """Relatório de cessações de cargo."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        parameters=[
            *_PARAMETROS_COMUNS,
            _lista(
                "cessacao_por_remocao",
                "`MARCADOS`: só cessações por remoção; "
                "`NAO_MARCADOS`: só por outros motivos.",
            ),
        ],
        responses=RelatorioCessacaoSerializer(many=True),
    )
    def get(self, request: Request) -> Response:
        """Lista as cessações que atendem aos filtros.

        Unidade, servidores, cargo e período são lidos da designação
        cessada. Exige ao menos um filtro.

        Args:
            request: Requisição com os filtros na query string.

        Returns:
            Response: Linhas do relatório.

        """
        cessacoes = RelatorioService.cessacoes(request.query_params)
        return Response(RelatorioCessacaoSerializer(cessacoes, many=True).data)

    @extend_schema(
        request=OpenApiTypes.OBJECT,
        responses=RelatorioCessacaoSerializer(many=True),
        description=_DESCRICAO_POST,
    )
    def post(self, request: Request) -> Response:
        """Mesma consulta do GET, com os filtros no corpo JSON.

        Args:
            request: Requisição com os filtros no corpo.

        Returns:
            Response: Linhas do relatório.

        """
        cessacoes = RelatorioService.cessacoes(filtros_do_corpo(request.data))
        return Response(RelatorioCessacaoSerializer(cessacoes, many=True).data)


class RelatorioExportarView(APIView):
    """Exportação do relatório de designações ou de cessações para Excel."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        request=RelatorioExportarSerializer,
        responses={
            200: OpenApiResponse(
                response=OpenApiTypes.BINARY,
                description="Planilha .xlsx como anexo "
                "(Content-Disposition: attachment).",
            ),
            400: OpenApiResponse(
                description="Tipo ou colunas inválidos, nenhum filtro "
                "preenchido ou filtro inválido."
            ),
        },
        description="Corpo JSON com `tipo` (`DESIGNACAO` ou `CESSACAO`), "
        "`colunas` (as exibidas na tela) e os mesmos filtros da consulta "
        "do relatório (listas separadas por vírgula).",
    )
    def post(self, request: Request) -> HttpResponse:
        """Gera a planilha com as colunas e os filtros da tela.

        Args:
            request: Requisição com ``tipo``, ``colunas`` e os filtros.

        Returns:
            HttpResponse: Planilha como anexo.

        Raises:
            ValidationError: Corpo inválido, sem filtro ou com filtro
                inválido.

        """
        serializer = RelatorioExportarSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        dados = serializer.validated_data

        arquivo = RelatorioExcelService.gerar(
            dados["tipo"], dados["colunas"], serializer.filtros()
        )

        response = HttpResponse(
            arquivo.conteudo, content_type=arquivo.content_type
        )
        response["Content-Disposition"] = (
            f'attachment; filename="{arquivo.nome}"'
        )
        return response
