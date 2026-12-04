"""Filtros para consulta de unidades.

Permite localizar unidades por nome, código hierárquico (EH), código da
UE no EOL, DRE e tipo da UE. DRE e tipo da UE aceitam vários valores
separados por vírgula (``?dre=DRE A,DRE B``), comparados pelo valor exato.
"""

import django_filters
from django.db.models import QuerySet

from apps.gestao.models.unidade import Unidade, normalizar_codigo_ue


class CharInFilter(django_filters.BaseInFilter, django_filters.CharFilter):
    """Filtro de texto com vários valores separados por vírgula."""


class UnidadeFilter(django_filters.FilterSet):
    """Filtro de unidades baseado no modelo Unidade."""

    nome = django_filters.CharFilter(
        field_name="nome", lookup_expr="icontains", label="Nome"
    )
    codigo_hierarquico = django_filters.CharFilter(
        field_name="codigo_hierarquico",
        lookup_expr="startswith",
        label="Código hierárquico (EH)",
    )
    codigo_ue = django_filters.CharFilter(
        method="filtrar_codigo_ue", label="Código da UE no EOL"
    )
    dre = CharInFilter(field_name="dre", lookup_expr="in", label="DRE")
    tipo_ue = CharInFilter(
        field_name="tipo_ue", lookup_expr="in", label="Tipo UE"
    )

    class Meta:
        model = Unidade
        fields = ["nome", "codigo_hierarquico", "codigo_ue", "dre", "tipo_ue"]

    def filtrar_codigo_ue(
        self, queryset: QuerySet[Unidade], name: str, value: str
    ) -> QuerySet[Unidade]:
        """Código da UE ignorando zeros à esquerda e ``X`` final."""
        return queryset.filter(
            codigo_ue_normalizado=normalizar_codigo_ue(value)
        )
