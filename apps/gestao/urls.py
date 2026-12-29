from django.urls import path

from apps.gestao.api.views.cargo_base_view import (
    CargoBaseViewSet,
    CargoEolView,
)
from apps.gestao.api.views.modelo_portaria_view import (
    ModeloPortariaVariaveisView,
    ModeloPortariaViewSet,
)
from apps.gestao.api.views.remetente_view import RemetenteViewSet
from apps.gestao.api.views.tipo_unidade_educacional_view import (
    TipoUnidadeEducacionalListView,
)
from apps.gestao.api.views.unidade_view import UnidadeViewSet

app_name = "gestao"

urlpatterns = [
    path(
        "cargos-base/",
        CargoBaseViewSet.as_view({"get": "list", "post": "create"}),
        name="cargos-base",
    ),
    path(
        "cargos-base/<int:pk>/",
        CargoBaseViewSet.as_view(
            {"get": "retrieve", "patch": "partial_update"}
        ),
        name="cargos-base-detail",
    ),
    path(
        "cargos-base/<int:pk>/modulo/",
        CargoBaseViewSet.as_view({"get": "modulo"}),
        name="cargos-base-modulo",
    ),
    path(
        "cargos-eol/",
        CargoEolView.as_view(),
        name="cargos-eol",
    ),
    path(
        "tipos-unidade-educacional/",
        TipoUnidadeEducacionalListView.as_view(),
        name="tipos-unidade-educacional",
    ),
    path(
        "modelos-portaria/",
        ModeloPortariaViewSet.as_view({"get": "list", "post": "create"}),
        name="modelos-portaria",
    ),
    path(
        "modelos-portaria/variaveis/",
        ModeloPortariaVariaveisView.as_view(),
        name="modelos-portaria-variaveis",
    ),
    path(
        "modelos-portaria/<int:pk>/",
        ModeloPortariaViewSet.as_view({"get": "retrieve"}),
        name="modelos-portaria-detail",
    ),
    path(
        "unidades/",
        UnidadeViewSet.as_view({"get": "list", "post": "create"}),
        name="unidades",
    ),
    path(
        "unidades/opcoes-filtro/",
        UnidadeViewSet.as_view({"get": "opcoes_filtro"}),
        name="unidades-opcoes-filtro",
    ),
    path(
        "unidades/<int:pk>/",
        UnidadeViewSet.as_view({"get": "retrieve", "patch": "partial_update"}),
        name="unidades-detail",
    ),
    path(
        "remetentes/",
        RemetenteViewSet.as_view({"get": "list"}),
        name="remetentes",
    ),
    path(
        "remetentes/<int:pk>/",
        RemetenteViewSet.as_view(
            {"get": "retrieve", "patch": "partial_update"}
        ),
        name="remetentes-detail",
    ),
    path(
        "remetentes/<int:pk>/historico/",
        RemetenteViewSet.as_view({"get": "historico"}),
        name="remetentes-historico",
    ),
]
