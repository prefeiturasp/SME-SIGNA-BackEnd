"""Views para a API de remetentes.

Fornece endpoints para a listagem, a consulta, a edição e o histórico de
alterações dos remetentes (quem assina as portarias).
"""

from typing import Any

from django.db.models import QuerySet
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, viewsets
from rest_framework.request import Request
from rest_framework.response import Response

from apps.gestao.api.serializers.remetente_serializer import (
    AlteracaoRemetenteSerializer,
    RemetenteReadSerializer,
    RemetenteWriteSerializer,
)
from apps.gestao.models.remetente import Remetente
from apps.gestao.services.remetente_service import RemetenteService
from apps.usuarios.models import User


class RemetenteViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """ViewSet de remetentes.

    Expõe a listagem, sem paginação por ser um conjunto pequeno e fixo,
    a consulta individual e a edição de remetentes.
    """

    serializer_class = RemetenteReadSerializer
    pagination_class = None

    def get_queryset(self) -> QuerySet[Remetente]:
        """Retorna o queryset de remetentes para a view.

        Returns:
            QuerySet: Remetentes cadastrados.

        """
        return RemetenteService.listar()

    @extend_schema(
        request=RemetenteWriteSerializer,
        responses={200: RemetenteReadSerializer},
    )
    def partial_update(
        self, request: Request, *args: Any, **kwargs: Any
    ) -> Response:
        """Edita os dados do remetente, gravando uma nova versão.

        Args:
            request: Requisição HTTP com os campos alterados e o período
                de vigência opcional.
            *args: Argumentos posicionais adicionais.
            **kwargs: Argumentos nomeados adicionais.

        Returns:
            Response: Dados do remetente vigentes após a edição.

        """
        remetente = self.get_object()
        serializer = RemetenteWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        responsavel = request.user if isinstance(request.user, User) else None
        remetente = RemetenteService.atualizar(
            remetente, serializer.validated_data, responsavel=responsavel
        )

        return Response(RemetenteReadSerializer(remetente).data)

    @extend_schema(responses={200: AlteracaoRemetenteSerializer(many=True)})
    def historico(
        self, request: Request, *args: Any, **kwargs: Any
    ) -> Response:
        """Lista as alterações feitas nos dados do remetente.

        Uma linha por campo alterado e outra para o período de vigência,
        quando informado, da mais recente para a mais antiga.

        Args:
            request: Requisição HTTP.
            *args: Argumentos posicionais adicionais.
            **kwargs: Argumentos nomeados adicionais.

        Returns:
            Response: Linhas do histórico.

        """
        alteracoes = RemetenteService.historico(self.get_object())
        return Response(
            AlteracaoRemetenteSerializer(alteracoes, many=True).data
        )
