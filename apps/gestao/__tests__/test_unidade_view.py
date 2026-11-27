"""Testes da API de unidades."""

import secrets

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APIClient

from apps.gestao.__tests__.factories import criar_unidade
from apps.gestao.api.serializers.unidade_serializer import (
    MSG_CODIGO_UE_INVALIDO,
    MSG_CODIGO_UE_REPETIDO,
    MSG_EH_INVALIDO,
    MSG_EH_REPETIDO,
)
from apps.gestao.models.unidade import Unidade

User = get_user_model()

URL = reverse("gestao:unidades")

PAYLOAD = {
    "nome": "EMEI Nova Unidade",
    "codigo_hierarquico": "999900000010000",
    "dre": "Diretoria Regional de Educação Penha",
    "tipo_ue": "EMEI",
    "codigo_ue": "999001",
    "distrito": "PENHA",
    "artigo": "a",
    "observacoes": "Criada pelo decreto X",
    "codigo_hierarquico_ate_2018": "",
}


def _url_detalhe(pk: int) -> str:
    return reverse("gestao:unidades-detail", args=[pk])


@pytest.fixture
def auth_client(db):
    password = secrets.token_urlsafe(16)
    user = User.objects.create_user(username="test_unidade", password=password)
    client = APIClient()
    client.force_authenticate(user=user)
    return client


@pytest.mark.django_db
def test_exige_autenticacao():
    assert APIClient().get(URL).status_code == 401


@pytest.mark.django_db
class TestListagem:
    """GET /api/gestao/unidades/."""

    def test_lista_paginada_com_todos_os_campos(self, auth_client):
        response = auth_client.get(URL)

        assert response.status_code == 200
        assert response.data["count"] == Unidade.objects.count()
        assert len(response.data["results"]) == 10
        assert set(response.data["results"][0]) == {
            "id",
            *PAYLOAD,
            "criado_em",
            "atualizado_em",
        }

    def test_filtro_nome(self, auth_client):
        response = auth_client.get(URL, {"nome": "cidade de genebra"})

        assert [u["codigo_hierarquico"] for u in response.data["results"]] == [
            "162100000160000"
        ]

    def test_filtro_codigo_ue_ignora_zeros_e_x(self, auth_client):
        response = auth_client.get(URL, {"codigo_ue": "0400232"})

        assert sorted(u["codigo_ue"] for u in response.data["results"]) == [
            "400232",
            "400232X",
        ]

    def test_filtro_eh_por_prefixo(self, auth_client):
        criar_unidade(codigo_hierarquico="999900000010000")
        criar_unidade(codigo_hierarquico="999900000020000", codigo_ue="")

        response = auth_client.get(URL, {"codigo_hierarquico": "99990000"})

        assert response.data["count"] == 2

    def test_filtro_dre_e_tipo(self, auth_client):
        response = auth_client.get(
            URL, {"dre": "butantã", "tipo_ue": "cei diret"}
        )

        assert response.data["count"] > 0
        assert all(
            u["tipo_ue"] == "CEI DIRET" and "Butantã" in u["dre"]
            for u in response.data["results"]
        )


@pytest.mark.django_db
class TestDetalhe:
    """GET /api/gestao/unidades/<id>/."""

    def test_retorna_unidade(self, auth_client):
        unidade = criar_unidade()

        response = auth_client.get(_url_detalhe(unidade.pk))

        assert response.status_code == 200
        assert response.data["nome"] == unidade.nome

    def test_inexistente(self, auth_client):
        assert auth_client.get(_url_detalhe(0)).status_code == 404


@pytest.mark.django_db
class TestCriacao:
    """POST /api/gestao/unidades/."""

    def test_cria_unidade(self, auth_client):
        response = auth_client.post(URL, PAYLOAD, format="json")

        assert response.status_code == 201
        unidade = Unidade.objects.get(pk=response.data["id"])
        assert unidade.nome == "EMEI Nova Unidade"
        assert unidade.codigo_ue_normalizado == "999001"

    def test_campos_opcionais(self, auth_client):
        payload = {
            k: v
            for k, v in PAYLOAD.items()
            if k
            not in {
                "codigo_ue",
                "distrito",
                "observacoes",
                "codigo_hierarquico_ate_2018",
            }
        }

        response = auth_client.post(URL, payload, format="json")

        assert response.status_code == 201
        assert response.data["codigo_ue"] == ""

    @pytest.mark.parametrize("codigo_ue", ["", "   "])
    def test_codigo_ue_vazio_e_aceito(self, auth_client, codigo_ue):
        """Há unidades sem código no EOL; vazio não conta como repetido."""
        criar_unidade(codigo_hierarquico="999900000020000", codigo_ue="")

        response = auth_client.post(
            URL, {**PAYLOAD, "codigo_ue": codigo_ue}, format="json"
        )

        assert response.status_code == 201
        assert response.data["codigo_ue"] == ""

    def test_codigo_ue_com_x_e_aceito(self, auth_client):
        response = auth_client.post(
            URL, {**PAYLOAD, "codigo_ue": "999001X"}, format="json"
        )

        assert response.status_code == 201
        assert response.data["codigo_ue"] == "999001X"

    def test_normaliza_espacos_do_nome(self, auth_client):
        response = auth_client.post(
            URL, {**PAYLOAD, "nome": "  EMEI   Nova  "}, format="json"
        )

        assert response.data["nome"] == "EMEI Nova"

    @pytest.mark.parametrize(
        ("campo", "valor", "mensagem"),
        [
            ("codigo_hierarquico", "12345", MSG_EH_INVALIDO),
            ("codigo_hierarquico", "16210000016000A", MSG_EH_INVALIDO),
            ("codigo_ue", "12X4", MSG_CODIGO_UE_INVALIDO),
            ("codigo_ue", "400274", MSG_CODIGO_UE_REPETIDO),
            ("codigo_hierarquico", "162100000160000", MSG_EH_REPETIDO),
        ],
    )
    def test_validacoes(self, auth_client, campo, valor, mensagem):
        response = auth_client.post(
            URL, {**PAYLOAD, campo: valor}, format="json"
        )

        assert response.status_code == 400
        assert mensagem in [str(m) for m in response.data[campo]]

    def test_nome_so_com_espacos(self, auth_client):
        response = auth_client.post(
            URL, {**PAYLOAD, "nome": "   "}, format="json"
        )

        assert response.status_code == 400
        assert "nome" in response.data

    def test_artigo_invalido(self, auth_client):
        response = auth_client.post(
            URL, {**PAYLOAD, "artigo": "x"}, format="json"
        )

        assert response.status_code == 400
        assert "artigo" in response.data


@pytest.mark.django_db
class TestEdicao:
    """PATCH /api/gestao/unidades/<id>/."""

    def test_edita_nome(self, auth_client):
        unidade = criar_unidade()

        response = auth_client.patch(
            _url_detalhe(unidade.pk), {"nome": "EMEF Nome Corrigido"}
        )

        assert response.status_code == 200
        unidade.refresh_from_db()
        assert unidade.nome == "EMEF Nome Corrigido"

    def test_mantem_proprio_codigo_ue(self, auth_client):
        unidade = criar_unidade(codigo_ue="999001")

        response = auth_client.patch(
            _url_detalhe(unidade.pk), {"codigo_ue": "999001"}
        )

        assert response.status_code == 200

    def test_codigo_ue_de_outra_unidade(self, auth_client):
        unidade = criar_unidade(codigo_ue="999001")

        response = auth_client.patch(
            _url_detalhe(unidade.pk), {"codigo_ue": "400274"}
        )

        assert response.status_code == 400
        assert response.data["codigo_ue"] == [MSG_CODIGO_UE_REPETIDO]

    def test_altera_codigo_ue_recalcula_normalizado(self, auth_client):
        unidade = criar_unidade(codigo_ue="999001")

        auth_client.patch(_url_detalhe(unidade.pk), {"codigo_ue": "0999002x"})

        unidade.refresh_from_db()
        assert unidade.codigo_ue == "0999002x"
        assert unidade.codigo_ue_normalizado == "999002"

    def test_delete_nao_permitido(self, auth_client):
        unidade = criar_unidade()

        response = auth_client.delete(_url_detalhe(unidade.pk))

        assert response.status_code == 405
