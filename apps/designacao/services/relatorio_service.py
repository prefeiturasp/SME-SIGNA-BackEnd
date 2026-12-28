"""Serviço dos relatórios de designação e de cessação de cargo.

Monta o queryset de cada relatório com os dados que não estão no próprio
ato: o tipo da unidade (cadastro de unidades da Gestão) e a descrição do
cargo da vaga (cadastro de cargos base). Na cessação, unidade, substituto,
titular, cargo e período vêm da designação cessada (``ato_pai``).
"""

from django.db.models import (
    CharField,
    F,
    Func,
    OuterRef,
    QuerySet,
    Subquery,
    Value,
)
from django.db.models.functions import Coalesce, Lower, Trim
from django.http import QueryDict
from rest_framework.exceptions import ValidationError

from apps.designacao.api.filters.relatorio_filter import (
    RelatorioCessacaoFilter,
    RelatorioDesignacaoFilter,
)
from apps.designacao.models.ato_administrativo import AtoAdministrativo
from apps.designacao.services.historico_designacao_service import (
    _descricao_do_cargo,
)
from apps.gestao.models.cargo_base import CargoBase
from apps.gestao.models.unidade import Unidade

MENSAGEM_SEM_FILTRO = "Informe ao menos um filtro para gerar o relatório."


class _TrimCaracteres(Func):
    """``LTRIM``/``RTRIM`` com o caractere a remover (PostgreSQL e SQLite)."""

    arity = 2
    output_field = CharField()


class _LTrim(_TrimCaracteres):
    function = "LTRIM"


class _RTrim(_TrimCaracteres):
    function = "RTRIM"


def _codigo_ue_normalizado(codigo_ue: OuterRef) -> Func:
    """Expressão SQL equivalente a ``normalizar_codigo_ue``.

    Remove espaços, deixa em minúsculas, tira o ``x`` final e os zeros à
    esquerda, para comparar com ``Unidade.codigo_ue_normalizado``.

    Args:
        codigo_ue: Referência a ``designacao_detalhe.ue`` da consulta
            externa.

    Returns:
        Func: Código da UE normalizado.

    """
    return _LTrim(_RTrim(Lower(Trim(codigo_ue)), Value("x")), Value("0"))


def _tipo_da_unidade(caminho_detalhe: str) -> Coalesce:
    """Tipo da unidade no cadastro da Gestão.

    Procura a unidade pelo código hierárquico (EH) e, sem ele, pelo código
    da UE no EOL. Quando o código da UE se repete com ``X`` (unidade
    antiga), fica a unidade sem ``X``.

    Args:
        caminho_detalhe: Caminho até ``designacao_detalhe`` a partir do ato.

    Returns:
        Coalesce: Tipo da UE, ou vazio quando a unidade não está
        cadastrada.

    """
    pelo_eh = Unidade.objects.filter(
        codigo_hierarquico=OuterRef(f"{caminho_detalhe}__codigo_hierarquico")
    ).values("tipo_ue")[:1]
    pelo_codigo_ue = (
        Unidade.objects.exclude(codigo_ue_normalizado="")
        .filter(
            codigo_ue_normalizado=_codigo_ue_normalizado(
                OuterRef(f"{caminho_detalhe}__ue")
            )
        )
        .order_by("codigo_ue")
        .values("tipo_ue")[:1]
    )
    return Coalesce(
        Subquery(pelo_eh, output_field=CharField()),
        Subquery(pelo_codigo_ue, output_field=CharField()),
        Value(""),
        output_field=CharField(),
    )


class RelatorioService:
    """Consultas dos relatórios de designação e de cessação de cargo."""

    @staticmethod
    def cargos() -> list[dict]:
        """Cargos base usados em designações, para o filtro "Cargo".

        Traz os ativos e os inativos: os inativos aparecem na tela
        desabilitados, sem permitir marcação. Cargos extintos ficam fora.

        Returns:
            list[dict]: ``codigoCargo``, ``nomeCargo`` e ``ativo`` de cada
            cargo, ordenados pela descrição resumida.

        """
        cargos = CargoBase.objects.filter(
            utilizado_para_designacoes=True,
            status__in=[CargoBase.Status.ATIVO, CargoBase.Status.INATIVO],
        ).order_by("descricao_resumida")
        return [
            {
                "codigoCargo": int(cargo.codigo_cargo),
                "nomeCargo": cargo.descricao_completa,
                "ativo": cargo.status == CargoBase.Status.ATIVO,
            }
            for cargo in cargos
        ]

    @staticmethod
    def _base(tipo: str, caminho_designacao: str) -> QuerySet:
        """Atos válidos do tipo, com as anotações do relatório.

        Atos insubsistentes ficam fora do relatório.

        Args:
            tipo: Tipo do ato (``DESIGNACAO`` ou ``CESSACAO``).
            caminho_designacao: Caminho até a designação a partir do ato
                (vazio na designação, ``ato_pai__`` na cessação).

        Returns:
            QuerySet: Atos anotados com ``tipo_unidade`` e
            ``cargo_descricao``.

        """
        detalhe = f"{caminho_designacao}designacao_detalhe"
        return (
            AtoAdministrativo.objects.filter(tipo=tipo, ativo=True)
            .defer("texto_sei")
            .annotate(
                tipo_unidade=_tipo_da_unidade(detalhe),
                cargo_descricao=_descricao_do_cargo(f"{detalhe}__cargo_vaga"),
            )
            .order_by(
                F(f"{detalhe}__dre_nome").asc(),
                F(f"{detalhe}__unidade_proponente").asc(),
                F(f"{detalhe}__indicado_nome_servidor").asc(),
                "pk",
            )
        )

    @staticmethod
    def _filtrar(
        queryset: QuerySet,
        filtro_cls: type[RelatorioDesignacaoFilter],
        parametros: QueryDict,
    ) -> QuerySet:
        """Aplica os filtros do relatório.

        Args:
            queryset: Atos do relatório.
            filtro_cls: Classe de filtros do relatório.
            parametros: Parâmetros da query string.

        Returns:
            QuerySet: Atos filtrados.

        Raises:
            ValidationError: Sem nenhum filtro preenchido ou com valor
                inválido.

        """
        filtro = filtro_cls(data=parametros, queryset=queryset)
        if not filtro.possui_filtro():
            raise ValidationError({"detail": MENSAGEM_SEM_FILTRO})
        if not filtro.is_valid():
            raise ValidationError(filtro.errors)
        return filtro.qs

    @classmethod
    def designacoes(cls, parametros: QueryDict) -> QuerySet:
        """Designações que atendem aos filtros do relatório.

        Args:
            parametros: Parâmetros da query string.

        Returns:
            QuerySet: Designações com o detalhe e o impedimento carregados.

        """
        queryset = cls._base(
            AtoAdministrativo.Tipo.DESIGNACAO, ""
        ).select_related("designacao_detalhe__impedimento_substituicao")
        return cls._filtrar(queryset, RelatorioDesignacaoFilter, parametros)

    @classmethod
    def cessacoes(cls, parametros: QueryDict) -> QuerySet:
        """Cessações que atendem aos filtros do relatório.

        Args:
            parametros: Parâmetros da query string.

        Returns:
            QuerySet: Cessações com o detalhe e a designação cessada
            carregados.

        """
        queryset = (
            cls._base(AtoAdministrativo.Tipo.CESSACAO, "ato_pai__")
            .select_related(
                "cessacao_detalhe",
                "ato_pai__designacao_detalhe__impedimento_substituicao",
            )
            .defer("ato_pai__texto_sei")
        )
        return cls._filtrar(queryset, RelatorioCessacaoFilter, parametros)
