"""Serviço do módulo do cargo base.

Grava e consulta as faixas e as configurações por tipo de UE de um cargo
base. As validações de regra de negócio ficam no serializer
(``ModuloCargoSerializer``); aqui os dados já chegam validados.
"""

from typing import Any

from apps.gestao.models.cargo_base import CargoBase
from apps.gestao.models.modulo_cargo import ModuloFaixa, ModuloTipoUe
from apps.unidades.constants.utils import TIPOS_UE_DESIGNACAO

# Tipos de UE aceitos no módulo, em ordem alfabética.
TIPOS_UE: list[str] = sorted(TIPOS_UE_DESIGNACAO)

# Nome do grupo de faixas na API para cada critério, na ordem da tela.
CAMPOS_FAIXA_POR_CRITERIO: dict[str, str] = {
    "turmas": ModuloFaixa.Criterio.TURMAS,
    "turnos_diurnos": ModuloFaixa.Criterio.TURNOS_DIURNOS,
    "turnos_vespertinos": ModuloFaixa.Criterio.TURNOS_VESPERTINOS,
    "turnos_noturnos": ModuloFaixa.Criterio.TURNOS_NOTURNOS,
    "dre": ModuloFaixa.Criterio.DRE,
}
CAMPO_TIPOS_UE = "tipos_unidade_educacional"


class ModuloCargoService:
    """Serviço de negócio para o módulo do cargo base."""

    @staticmethod
    def salvar(cargo: CargoBase, modulo: dict[str, Any]) -> None:
        """Substitui todo o módulo do cargo pelos dados informados.

        Deve ser chamado dentro de uma transação, junto com a gravação do
        cargo base, para que cargo e módulo sejam gravados juntos.

        Args:
            cargo: Cargo base dono do módulo.
            modulo: Dados validados por ``ModuloCargoSerializer``.

        """
        ModuloFaixa.objects.filter(cargo_base=cargo).delete()
        ModuloTipoUe.objects.filter(cargo_base=cargo).delete()

        ModuloFaixa.objects.bulk_create(
            ModuloFaixa(
                cargo_base=cargo,
                criterio=criterio,
                valor_inicial=faixa["valor_inicial"],
                valor_final=faixa["valor_final"],
                valor_modulo=faixa["valor_modulo"],
            )
            for campo, criterio in CAMPOS_FAIXA_POR_CRITERIO.items()
            for faixa in modulo.get(campo, [])
        )

        ModuloTipoUe.objects.bulk_create(
            ModuloTipoUe(
                cargo_base=cargo,
                tipos_ue=configuracao["tipos_ue"],
                valor_modulo=configuracao["valor_modulo"],
            )
            for configuracao in modulo.get(CAMPO_TIPOS_UE, [])
        )

    @staticmethod
    def listar_tipos_ue() -> list[dict[str, str]]:
        """Retorna os tipos de UE aceitos no módulo.

        Returns:
            list[dict[str, str]]: Código e descrição (a própria sigla) de
            cada tipo, em ordem alfabética.

        """
        return [{"codigo": sigla, "descricao": sigla} for sigla in TIPOS_UE]

    @staticmethod
    def obter(cargo: CargoBase) -> dict[str, list]:
        """Retorna o módulo do cargo no formato da API.

        Args:
            cargo: Cargo base consultado.

        Returns:
            dict[str, list]: Faixas agrupadas por critério (todos os
            critérios presentes, vazios quando não há faixa), ordenadas
            pelo valor inicial, e as configurações por tipo de UE.

        """
        campo_por_criterio = {
            criterio: campo
            for campo, criterio in CAMPOS_FAIXA_POR_CRITERIO.items()
        }
        modulo: dict[str, list] = {
            campo: [] for campo in CAMPOS_FAIXA_POR_CRITERIO
        }

        for faixa in ModuloFaixa.objects.filter(cargo_base=cargo).order_by(
            "valor_inicial"
        ):
            modulo[campo_por_criterio[faixa.criterio]].append(faixa)

        modulo[CAMPO_TIPOS_UE] = list(
            ModuloTipoUe.objects.filter(cargo_base=cargo).order_by("id")
        )
        return modulo
