"""Testes da API de remetentes."""

import secrets

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APIClient

from apps.gestao.models.remetente import Remetente
from apps.gestao.services.remetente_service import RemetenteService

User = get_user_model()

URL = reverse("gestao:remetentes")

CAMPOS = {
    "id",
    "tipo",
    "tipo_display",
    "cargo",
    "orgao",
    "nome_assinante",
    "descricao_introducao",
    "setor_responsavel",
    "cabecalho_laudas",
    "cabecalho_laudas_2",
    "cabecalho_folhas_info",
    "cabecalho_oficios",
    "rodape_oficios",
    "criado_em",
    "atualizado_em",
}


def _url_detalhe(pk: int) -> str:
    return reverse("gestao:remetentes-detail", args=[pk])


@pytest.fixture
def auth_client(db):
    password = secrets.token_urlsafe(16)
    user = User.objects.create_user(
        username="test_remetente", password=password
    )
    client = APIClient()
    client.force_authenticate(user=user)
    return client


@pytest.mark.django_db
def test_exige_autenticacao():
    assert APIClient().get(URL).status_code == 401


@pytest.mark.django_db
def test_service_lista_todos_os_remetentes():
    assert list(RemetenteService.listar()) == list(Remetente.objects.all())


@pytest.mark.django_db
class TestListagem:
    """GET /api/gestao/remetentes/."""

    def test_lista_sem_paginacao_na_ordem_da_tela(self, auth_client):
        response = auth_client.get(URL)

        assert response.status_code == 200
        assert isinstance(response.data, list)
        assert [r["tipo_display"] for r in response.data] == [
            "Chefe de Gabinete",
            "Coordenador COGEP",
            "Secretário(a) Municipal",
        ]

    def test_devolve_todos_os_campos(self, auth_client):
        response = auth_client.get(URL)

        assert set(response.data[0]) == CAMPOS
        assert response.data[0]["cargo"] == "Chefe de Gabinete"
        assert response.data[0]["orgao"] == (
            "Secretaria Municipal de Educação"
        )
        assert response.data[0]["nome_assinante"] == "Ana Paula de Oliveira"

    def test_remetente_sem_orgao_vem_vazio(self, auth_client):
        response = auth_client.get(URL)

        secretario = response.data[2]
        assert secretario["tipo"] == Remetente.Tipo.SECRETARIO_MUNICIPAL
        assert secretario["orgao"] == ""


@pytest.mark.django_db
class TestDetalhe:
    """GET /api/gestao/remetentes/<id>/."""

    def test_retorna_o_remetente(self, auth_client):
        remetente = Remetente.objects.get(
            tipo=Remetente.Tipo.COORDENADOR_COGEP
        )

        response = auth_client.get(_url_detalhe(remetente.pk))

        assert response.status_code == 200
        assert set(response.data) == CAMPOS
        assert response.data["id"] == remetente.pk
        assert response.data["tipo_display"] == "Coordenador COGEP"
        assert response.data["cargo"] == "Diretor de divisão"
        assert response.data["orgao"] == "Núcleo de Movimentação de Pessoal"
        assert response.data["nome_assinante"] == "Carlos Eduardo Martins"

    def test_inexistente_retorna_404(self, auth_client):
        response = auth_client.get(_url_detalhe(999999))

        assert response.status_code == 404

    @pytest.mark.parametrize("metodo", ["post", "put", "delete"])
    def test_escrita_nao_permitida(self, auth_client, metodo):
        remetente = Remetente.objects.first()
        url = URL if metodo == "post" else _url_detalhe(remetente.pk)

        response = getattr(auth_client, metodo)(url, {}, format="json")

        assert response.status_code == 405
