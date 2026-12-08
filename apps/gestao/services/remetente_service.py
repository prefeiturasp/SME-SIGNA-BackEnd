"""Serviço de remetentes.

Contém a consulta dos remetentes (quem assina as portarias) exibidos na
tela "Gestão de remetentes".
"""

from django.db.models import QuerySet

from apps.gestao.models.remetente import Remetente


class RemetenteService:
    """Serviço de negócio para manipular remetentes."""

    @staticmethod
    def listar() -> QuerySet[Remetente]:
        """Retorna o queryset de remetentes cadastrados.

        Returns:
            QuerySet: Remetentes na ordem padrão do modelo.

        """
        return Remetente.objects.all()
