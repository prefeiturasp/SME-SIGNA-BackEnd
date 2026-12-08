"""Views para a API de remetentes.

Fornece endpoints para a listagem e a consulta dos remetentes (quem
assina as portarias).
"""

from django.db.models import QuerySet
from rest_framework import mixins, viewsets

from apps.gestao.api.serializers.remetente_serializer import (
    RemetenteReadSerializer,
)
from apps.gestao.models.remetente import Remetente
from apps.gestao.services.remetente_service import RemetenteService


class RemetenteViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """ViewSet de remetentes.

    Expõe a listagem, sem paginação por ser um conjunto pequeno e fixo,
    e a consulta individual de remetentes.
    """

    serializer_class = RemetenteReadSerializer
    pagination_class = None

    def get_queryset(self) -> QuerySet[Remetente]:
        """Retorna o queryset de remetentes para a view.

        Returns:
            QuerySet: Remetentes cadastrados.

        """
        return RemetenteService.listar()
