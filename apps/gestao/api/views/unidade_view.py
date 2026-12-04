"""Views para a API de unidades.

Fornece endpoints para listagem, consulta, criação e edição do cadastro
de unidades com o nome oficial usado nos textos publicados.
"""

from typing import Any

from django.db.models import QuerySet
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.pagination import PageNumberPagination
from rest_framework.request import Request
from rest_framework.response import Response

from apps.gestao.api.filters.unidade_filter import UnidadeFilter
from apps.gestao.api.serializers.unidade_serializer import (
    UnidadeOpcoesFiltroSerializer,
    UnidadeReadSerializer,
    UnidadeWriteSerializer,
)
from apps.gestao.models.unidade import Unidade
from apps.gestao.services.unidade_service import UnidadeService


class UnidadePagination(PageNumberPagination):
    """Paginação da API de unidades: 10 por página, até 100."""

    page_size = 10
    page_size_query_param = "page_size"
    max_page_size = 100


class UnidadeViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    """ViewSet de unidades.

    Expõe listagem (com filtros e paginação), consulta individual,
    criação e edição parcial de unidades, além das opções de DRE e tipo
    da UE usadas no filtro da listagem.
    """

    serializer_class = UnidadeReadSerializer
    pagination_class = UnidadePagination
    filter_backends = [DjangoFilterBackend]
    filterset_class = UnidadeFilter

    def get_queryset(self) -> QuerySet[Unidade]:
        """Retorna o queryset de unidades para a view.

        Returns:
            QuerySet: Unidades cadastradas.

        """
        return UnidadeService.listar()

    def create(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        """Cadastra uma nova unidade.

        Args:
            request: Requisição HTTP contendo os dados da unidade.
            *args: Argumentos posicionais adicionais.
            **kwargs: Argumentos nomeados adicionais.

        Returns:
            Response: Dados da unidade criada.

        """
        serializer = UnidadeWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        unidade = UnidadeService.criar(serializer.validated_data)

        return Response(
            UnidadeReadSerializer(unidade).data,
            status=status.HTTP_201_CREATED,
        )

    def partial_update(
        self, request: Request, *args: Any, **kwargs: Any
    ) -> Response:
        """Atualiza parcialmente uma unidade existente.

        Args:
            request: Requisição HTTP contendo os campos a atualizar.
            *args: Argumentos posicionais adicionais.
            **kwargs: Argumentos nomeados adicionais.

        Returns:
            Response: Dados atualizados da unidade.

        """
        unidade = self.get_object()
        serializer = UnidadeWriteSerializer(
            unidade, data=request.data, partial=True
        )
        serializer.is_valid(raise_exception=True)

        unidade = UnidadeService.atualizar(unidade, serializer.validated_data)

        return Response(UnidadeReadSerializer(unidade).data)

    @extend_schema(
        filters=False,
        responses={200: UnidadeOpcoesFiltroSerializer},
    )
    def opcoes_filtro(
        self, request: Request, *args: Any, **kwargs: Any
    ) -> Response:
        """Retorna as opções de DRE e tipo da UE para o filtro.

        Valores distintos e não vazios da tabela de unidades, em ordem
        alfabética e sem paginação.

        Args:
            request: Requisição HTTP GET.
            *args: Argumentos posicionais adicionais.
            **kwargs: Argumentos nomeados adicionais.

        Returns:
            Response: ``dres`` e ``tipos_ue``.

        """
        return Response(
            UnidadeOpcoesFiltroSerializer(
                UnidadeService.listar_opcoes_filtro()
            ).data
        )
