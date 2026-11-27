"""Filtros para consulta de unidades.

Permite localizar unidades por nome, código hierárquico (EH), código da
UE no EOL, DRE e tipo da UE.
"""

import django_filters
from django.db.models import QuerySet

from apps.gestao.models.unidade import Unidade, normalizar_codigo_ue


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
    dre = django_filters.CharFilter(
        field_name="dre", lookup_expr="icontains", label="DRE"
    )
    tipo_ue = django_filters.CharFilter(
        field_name="tipo_ue", lookup_expr="iexact", label="Tipo UE"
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
