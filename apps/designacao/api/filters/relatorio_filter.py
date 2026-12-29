"""Filtros dos relatórios de designação e de cessação de cargo.

Os filtros de lista aceitam vários valores separados por vírgula
(``?dre=108100,108200``): dentro de um filtro vale qualquer um dos valores
(``OU``) e, entre filtros diferentes, todos precisam ser atendidos (``E``).

Na cessação, os dados de unidade, substituto, titular, cargo e período vêm
da designação cessada (``ato_pai``); por isso cada filtro monta o caminho a
partir de ``CAMINHO_DESIGNACAO``.
"""

import datetime
from typing import Any

import django_filters
from django import forms
from django.db import models

from apps.designacao.models.ato_administrativo import AtoAdministrativo
from apps.gestao.api.filters.unidade_filter import CharInFilter

_TAMANHO_CODIGO_UE = 6


class NumberInFilter(django_filters.BaseInFilter, django_filters.NumberFilter):
    """Filtro numérico com vários valores separados por vírgula."""


class ChoiceInFilter(django_filters.BaseInFilter, django_filters.ChoiceFilter):
    """Filtro de opções com vários valores separados por vírgula."""


def variantes_codigo_ue(codigo_ue: str) -> set[str]:
    """Formas aceitas de um código de UE (com e sem zeros à esquerda).

    Args:
        codigo_ue: Código da UE informado no filtro.

    Returns:
        set[str]: Variantes não vazias do código.

    """
    codigo = codigo_ue.strip()
    sem_zeros = codigo.lstrip("0")
    variantes = {codigo, sem_zeros}
    if sem_zeros.isdecimal():
        variantes.add(sem_zeros.zfill(_TAMANHO_CODIGO_UE))
    return variantes - {""}


class RelatorioFiltroForm(forms.Form):
    """Formulário dos filtros, com a validação do período."""

    def clean(self) -> dict[str, Any]:
        """Recusa data final anterior à data inicial do período.

        Returns:
            dict[str, Any]: Dados limpos do formulário.

        """
        dados = super().clean() or {}
        inicio = dados.get("periodo_inicio")
        fim = dados.get("periodo_fim")
        if inicio and fim and fim < inicio:
            self.add_error(
                "periodo_fim",
                "A data final não pode ser anterior à data inicial.",
            )
        return dados


class RelatorioDesignacaoFilter(django_filters.FilterSet):
    """Filtros do relatório de designações de cargo.

    O queryset recebido precisa trazer a anotação ``tipo_unidade``
    (ver ``RelatorioDesignacaoService``).
    """

    CAMINHO_DESIGNACAO = ""

    dre = CharInFilter(method="filtrar_lista", label="Códigos das DREs")
    numero_sei = django_filters.CharFilter(
        method="filtrar_numero_sei", label="Número SEI"
    )
    tipo_unidade = CharInFilter(
        field_name="tipo_unidade",
        lookup_expr="in",
        label="Tipos de unidade",
    )
    ue = CharInFilter(
        method="filtrar_ue", label="Códigos das unidades educacionais"
    )
    nome_substituto = django_filters.CharFilter(
        method="filtrar_nome", label="Nome do substituto"
    )
    rf_substituto = django_filters.CharFilter(
        method="filtrar_texto_exato", label="RF do substituto"
    )
    nome_titular = django_filters.CharFilter(
        method="filtrar_nome", label="Nome do titular"
    )
    rf_titular = django_filters.CharFilter(
        method="filtrar_texto_exato", label="RF do titular"
    )
    cargo = NumberInFilter(
        method="filtrar_lista", label="Códigos dos cargos da vaga"
    )
    situacao_doc = ChoiceInFilter(
        field_name="status_publicacao",
        lookup_expr="in",
        choices=AtoAdministrativo.StatusPublicacao.choices,
        label="Situação do DOC",
    )
    numero_portaria = django_filters.NumberFilter(
        field_name="numero_portaria", label="Número da portaria"
    )
    ano_portaria = CharInFilter(
        field_name="ano_vigente", lookup_expr="in", label="Anos da portaria"
    )
    tipo_impedimento = NumberInFilter(
        method="filtrar_lista", label="Ids dos tipos de impedimento"
    )
    # Aplicados juntos em `filter_queryset` (sobreposição de períodos).
    periodo_inicio = django_filters.DateFilter(
        method="ignorar", label="Início do período da designação"
    )
    periodo_fim = django_filters.DateFilter(
        method="ignorar", label="Fim do período da designação"
    )

    # Campo do detalhe da designação usado por cada filtro.
    _CAMPOS_DETALHE = {
        "dre": "dre",
        "cargo": "cargo_vaga",
        "tipo_impedimento": "impedimento_substituicao_id",
        "rf_substituto": "indicado_rf",
        "rf_titular": "titular_rf",
    }
    # Nome de servidor e nome civil de cada filtro de nome.
    _CAMPOS_NOME = {
        "nome_substituto": ("indicado_nome_servidor", "indicado_nome_civil"),
        "nome_titular": ("titular_nome_servidor", "titular_nome_civil"),
    }

    class Meta:
        model = AtoAdministrativo
        form = RelatorioFiltroForm
        fields: list[str] = []

    def _detalhe(self, campo: str) -> str:
        """Caminho até um campo do detalhe da designação.

        Args:
            campo: Nome do campo em ``DesignacaoDetalhe``.

        Returns:
            str: Caminho a partir do ato filtrado.

        """
        return f"{self.CAMINHO_DESIGNACAO}designacao_detalhe__{campo}"

    def ignorar(
        self, queryset: models.QuerySet, name: str, value: object
    ) -> models.QuerySet:
        """Não filtra: o período é aplicado em ``filter_queryset``."""
        return queryset

    def filtrar_lista(
        self, queryset: models.QuerySet, name: str, value: list
    ) -> models.QuerySet:
        """Mantém os atos com qualquer um dos valores informados."""
        campo = self._CAMPOS_DETALHE[name]
        return queryset.filter(**{f"{self._detalhe(campo)}__in": value})

    def filtrar_texto_exato(
        self, queryset: models.QuerySet, name: str, value: str
    ) -> models.QuerySet:
        """Compara o valor exato, sem espaços nas pontas."""
        campo = self._CAMPOS_DETALHE[name]
        return queryset.filter(**{self._detalhe(campo): value.strip()})

    def filtrar_nome(
        self, queryset: models.QuerySet, name: str, value: str
    ) -> models.QuerySet:
        """Busca o trecho no nome de servidor ou no nome civil."""
        nome_servidor, nome_civil = self._CAMPOS_NOME[name]
        trecho = value.strip()
        return queryset.filter(
            models.Q(**{f"{self._detalhe(nome_servidor)}__icontains": trecho})
            | models.Q(**{f"{self._detalhe(nome_civil)}__icontains": trecho})
        )

    def filtrar_numero_sei(
        self, queryset: models.QuerySet, name: str, value: str
    ) -> models.QuerySet:
        """Busca o trecho no número SEI do ato."""
        return queryset.filter(sei_numero__icontains=value.strip())

    def filtrar_ue(
        self, queryset: models.QuerySet, name: str, value: list[str]
    ) -> models.QuerySet:
        """Mantém os atos das UEs informadas, com ou sem zeros à esquerda."""
        codigos = set().union(*(variantes_codigo_ue(c) for c in value))
        return queryset.filter(**{f"{self._detalhe('ue')}__in": codigos})

    def filter_queryset(self, queryset: models.QuerySet) -> models.QuerySet:
        """Aplica os filtros e, por último, o período da designação.

        Args:
            queryset: Atos do relatório.

        Returns:
            QuerySet: Atos que atendem a todos os filtros.

        """
        queryset = super().filter_queryset(queryset)
        return self.filtrar_periodo(
            queryset,
            self.form.cleaned_data.get("periodo_inicio"),
            self.form.cleaned_data.get("periodo_fim"),
        )

    def filtrar_periodo(
        self,
        queryset: models.QuerySet,
        inicio: datetime.date | None,
        fim: datetime.date | None,
    ) -> models.QuerySet:
        """Filtra as designações publicadas pelo período informado.

        Só a data inicial traz as designações até ulterior deliberação
        (sem data de término) iniciadas a partir dela. Com as datas inicial
        e final, traz as designações de período fechado (com data de
        término) contidas no intervalo. O período vale apenas para os atos
        publicados; os que aguardam publicação continuam no resultado.

        Args:
            queryset: Atos já filtrados.
            inicio: Início do período, se informado.
            fim: Fim do período, se informado.

        Returns:
            QuerySet: Atos filtrados pelo período.

        """
        if inicio is None and fim is None:
            return queryset

        data_inicio = self._detalhe("data_inicio")
        data_fim = self._detalhe("data_fim")

        no_periodo = models.Q(**{f"{data_fim}__isnull": fim is None})
        if inicio is not None:
            no_periodo &= models.Q(**{f"{data_inicio}__gte": inicio})
        if fim is not None:
            no_periodo &= models.Q(**{f"{data_fim}__lte": fim})

        publicado = AtoAdministrativo.StatusPublicacao.PUBLICADO
        return queryset.filter(
            ~models.Q(status_publicacao=publicado)
            | (models.Q(status_publicacao=publicado) & no_periodo)
        )

    def possui_filtro(self) -> bool:
        """Indica se ao menos um filtro do relatório foi preenchido.

        Returns:
            bool: True quando algum parâmetro conhecido tem valor.

        """
        dados = self.data or {}
        for nome in self.filters:
            if hasattr(dados, "getlist"):
                valores = dados.getlist(nome)
            else:
                valores = [dados.get(nome)]
            if any(
                isinstance(valor, str) and valor.strip(", ")
                for valor in valores
            ):
                return True
        return False


class RelatorioCessacaoFilter(RelatorioDesignacaoFilter):
    """Filtros do relatório de cessações de cargo.

    Reaproveita os filtros da designação, lidos da designação cessada, e
    acrescenta ``cessacao_por_remocao``.
    """

    CAMINHO_DESIGNACAO = "ato_pai__"

    MARCADOS = "MARCADOS"
    NAO_MARCADOS = "NAO_MARCADOS"

    cessacao_por_remocao = ChoiceInFilter(
        choices=[
            (MARCADOS, "Somente cessações por remoção"),
            (NAO_MARCADOS, "Somente cessações por outros motivos"),
        ],
        method="filtrar_remocao",
        label="Cessação por remoção",
    )

    def filtrar_remocao(
        self, queryset: models.QuerySet, name: str, value: list[str]
    ) -> models.QuerySet:
        """Filtra pela marcação de remoção da cessação.

        Com as duas opções marcadas, nenhuma restrição é aplicada.

        Args:
            queryset: Cessações a filtrar.
            name: Nome do filtro.
            value: Opções marcadas (``MARCADOS`` e/ou ``NAO_MARCADOS``).

        Returns:
            QuerySet: Cessações filtradas.

        """
        valores = {v == self.MARCADOS for v in value}
        return queryset.filter(cessacao_detalhe__remocao__in=valores)
