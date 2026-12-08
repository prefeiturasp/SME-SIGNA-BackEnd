"""Serviço de cargo base.

Contém as regras de negócio para listagem e cadastro de cargos base.
"""

from django.db import transaction
from django.db.models import QuerySet

from apps.gestao.models.cargo_base import CargoBase
from apps.gestao.services.modulo_cargo_service import ModuloCargoService


class CargoBaseService:
    """Serviço de negócio para manipular cargos base."""

    @staticmethod
    def listar() -> QuerySet[CargoBase]:
        """Retorna o queryset de cargos base cadastrados."""
        return CargoBase.objects.all()

    @staticmethod
    @transaction.atomic
    def criar(data: dict) -> CargoBase:
        """Cria um cargo base e, se informado, o módulo do cargo.

        Cargo e módulo são gravados na mesma transação: se a gravação do
        módulo falhar, o cargo base também não é criado.

        Args:
            data: Dicionário com os dados validados do cargo base,
                opcionalmente com ``modulo``.

        Returns:
            CargoBase: Cargo base criado.

        """
        dados = dict(data)
        modulo = dados.pop("modulo", None)

        cargo = CargoBase.objects.create(**dados)

        if modulo is not None:
            ModuloCargoService.salvar(cargo, modulo)

        return cargo

    @staticmethod
    @transaction.atomic
    def atualizar(cargo: CargoBase, data: dict) -> CargoBase:
        """Atualiza os dados de um cargo base existente.

        Quando ``modulo`` é informado, substitui todo o módulo do cargo na
        mesma transação; quando omitido, o módulo atual é mantido.

        Args:
            cargo: Cargo base a ser atualizado.
            data: Dicionário com os dados validados para atualização.

        Returns:
            CargoBase: Cargo base atualizado.

        """
        dados = dict(data)
        modulo = dados.pop("modulo", None)

        for campo, valor in dados.items():
            setattr(cargo, campo, valor)
        cargo.save()

        if modulo is not None:
            ModuloCargoService.salvar(cargo, modulo)

        return cargo
