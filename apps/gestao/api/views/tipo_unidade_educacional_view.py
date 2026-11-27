"""View da API de tipos de unidade educacional."""

from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.gestao.services.modulo_cargo_service import ModuloCargoService


class TipoUnidadeEducacionalListView(APIView):
    """Lista os tipos de UE aceitos no módulo do cargo.

    Usada nas opções do campo "Tipos de UE". Os tipos vêm de
    ``TIPOS_UE_DESIGNACAO``, em ordem alfabética.
    """

    def get(self, request: Request) -> Response:
        """Retorna os tipos de UE com código e descrição.

        Args:
            request: Requisição HTTP GET.

        Returns:
            Response: Lista de tipos de UE.

        """
        return Response(ModuloCargoService.listar_tipos_ue())
