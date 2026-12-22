"""Views dos relatórios de designação e de cessação de cargo.

Devolvem todas as linhas que atendem aos filtros, sem paginação: a tela
exibe o resultado inteiro numa tabela com rolagem e o exporta para Excel.
"""

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.designacao.api.serializers.relatorio_serializer import (
    RelatorioCessacaoSerializer,
    RelatorioDesignacaoSerializer,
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
        "em curso a partir dessa data. Vale só para os atos publicados.",
        OpenApiTypes.DATE,
    ),
    _texto(
        "periodo_fim",
        "Fim do período da designação. Vale só para os atos publicados.",
        OpenApiTypes.DATE,
    ),
]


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
