"""Testes da API do módulo do cargo e dos tipos de UE."""

import secrets

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APIClient

from apps.gestao.__tests__.factories import criar_cargo_base, payload_modulo
from apps.gestao.models.cargo_base import CargoBase
from apps.gestao.models.modulo_cargo import ModuloFaixa, ModuloTipoUe
from apps.gestao.services.cargo_base_service import CargoBaseService
from apps.gestao.services.modulo_cargo_service import ModuloCargoService
from apps.unidades.constants.utils import TIPOS_UE_DESIGNACAO

User = get_user_model()

MODULO_VAZIO: dict[str, list] = {
    "turmas": [],
    "turnos_diurnos": [],
    "turnos_vespertinos": [],
    "turnos_noturnos": [],
    "dre": [],
    "tipos_unidade_educacional": [],
}


@pytest.fixture
def auth_client(db):
    """Cliente autenticado."""
    password = secrets.token_urlsafe(16)
    user = User.objects.create_user(username="test_modulo", password=password)
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def _payload_cadastro(**kwargs) -> dict:
    payload = {
        "codigo_cargo": "9352",
        "descricao_completa": "SUPERVISOR ESCOLAR",
        "descricao_eol": "SUPERVISOR ESCOLAR",
        "descricao_resumida": "Supervisor Escolar",
        "grupamento": CargoBase.Grupamento.GESTORES_EDUCACAO,
        "situacao_funcional": CargoBase.SituacaoFuncional.EFETIVO,
        "modulo": payload_modulo(),
    }
    payload.update(kwargs)
    return payload


def _cargo_com_modulo() -> CargoBase:
    return CargoBaseService.criar(
        {
            "codigo_cargo": "9360",
            "descricao_completa": "DIRETOR DE ESCOLA",
            "descricao_eol": "DIRETOR DE ESCOLA",
            "descricao_resumida": "Diretor",
            "grupamento": CargoBase.Grupamento.GESTORES_EDUCACAO,
            "situacao_funcional": CargoBase.SituacaoFuncional.EFETIVO,
        }
    )


# --- Cadastro -------------------------------------------------------------


@pytest.mark.django_db
def test_create_grava_cargo_e_modulo(auth_client):
    response = auth_client.post(
        reverse("gestao:cargos-base"), _payload_cadastro(), format="json"
    )

    assert response.status_code == 201
    cargo = CargoBase.objects.get(codigo_cargo="9352")
    assert response.data["id"] == cargo.pk
    assert response.data["modulo"] == {
        **MODULO_VAZIO,
        "turmas": [
            {"valor_inicial": 1, "valor_final": 10, "valor_modulo": 2},
            {"valor_inicial": 11, "valor_final": 20, "valor_modulo": 3},
        ],
        "tipos_unidade_educacional": [
            {"tipos_ue": ["EMEF", "EMEI"], "valor_modulo": 2}
        ],
    }
    assert ModuloFaixa.objects.filter(cargo_base=cargo).count() == 2
    assert ModuloTipoUe.objects.filter(cargo_base=cargo).count() == 1


@pytest.mark.django_db
def test_create_sem_modulo_retorna_400(auth_client):
    payload = _payload_cadastro()
    del payload["modulo"]

    response = auth_client.post(
        reverse("gestao:cargos-base"), payload, format="json"
    )

    assert response.status_code == 400
    assert response.data["codes"]["modulo"] == ["required"]
    assert not CargoBase.objects.filter(codigo_cargo="9352").exists()


@pytest.mark.django_db
def test_create_com_modulo_vazio_retorna_400(auth_client):
    response = auth_client.post(
        reverse("gestao:cargos-base"),
        _payload_cadastro(modulo=MODULO_VAZIO),
        format="json",
    )

    assert response.status_code == 400
    assert response.data["codes"]["modulo"] == {
        "non_field_errors": ["modulo_obrigatorio"]
    }
    assert not CargoBase.objects.filter(codigo_cargo="9352").exists()


@pytest.mark.django_db
def test_create_com_faixa_invalida_aponta_o_campo(auth_client):
    modulo = payload_modulo(
        turmas=[
            {"valor_inicial": 1, "valor_final": 10, "valor_modulo": 2},
            {"valor_inicial": 20, "valor_final": 15, "valor_modulo": 3},
        ]
    )

    response = auth_client.post(
        reverse("gestao:cargos-base"),
        _payload_cadastro(modulo=modulo),
        format="json",
    )

    assert response.status_code == 400
    assert response.data["modulo"]["turmas"][1]["valor_final"] == [
        'O valor "Até" deve ser maior ou igual ao valor "De".'
    ]
    assert response.data["codes"]["modulo"]["turmas"][1] == {
        "valor_final": ["faixa_invalida"]
    }
    assert "modulo.turmas.valor_final" in response.data["detail"]
    assert not CargoBase.objects.filter(codigo_cargo="9352").exists()


@pytest.mark.django_db
def test_create_com_faixas_sobrepostas_retorna_400(auth_client):
    modulo = payload_modulo(
        turnos_diurnos=[
            {"valor_inicial": 1, "valor_final": 10, "valor_modulo": 2},
            {"valor_inicial": 10, "valor_final": 20, "valor_modulo": 3},
        ]
    )

    response = auth_client.post(
        reverse("gestao:cargos-base"),
        _payload_cadastro(modulo=modulo),
        format="json",
    )

    assert response.status_code == 400
    assert response.data["codes"]["modulo"]["turnos_diurnos"][1] == {
        "valor_inicial": ["faixa_sobreposta"]
    }


@pytest.mark.django_db
def test_create_com_tipo_ue_inexistente_retorna_400(auth_client):
    modulo = payload_modulo(
        tipos_unidade_educacional=[{"tipos_ue": ["XPTO"], "valor_modulo": 2}]
    )

    response = auth_client.post(
        reverse("gestao:cargos-base"),
        _payload_cadastro(modulo=modulo),
        format="json",
    )

    assert response.status_code == 400
    assert response.data["modulo"]["tipos_unidade_educacional"][0][
        "tipos_ue"
    ] == {0: ['O tipo de UE "XPTO" não existe.']}


@pytest.mark.django_db
def test_create_com_tipo_ue_repetido_retorna_400(auth_client):
    modulo = payload_modulo(
        tipos_unidade_educacional=[
            {"tipos_ue": ["EMEF"], "valor_modulo": 2},
            {"tipos_ue": ["EMEF"], "valor_modulo": 3},
        ]
    )

    response = auth_client.post(
        reverse("gestao:cargos-base"),
        _payload_cadastro(modulo=modulo),
        format="json",
    )

    assert response.status_code == 400
    assert response.data["codes"]["modulo"]["tipos_unidade_educacional"][
        1
    ] == {"tipos_ue": ["tipo_ue_repetido"]}


@pytest.mark.django_db
def test_create_erro_ao_gravar_modulo_retorna_500_sem_gravar(
    auth_client, monkeypatch
):
    def falhar(*_args, **_kwargs):
        raise RuntimeError("falha ao gravar o módulo")

    monkeypatch.setattr(ModuloCargoService, "salvar", falhar)

    response = auth_client.post(
        reverse("gestao:cargos-base"), _payload_cadastro(), format="json"
    )

    assert response.status_code == 500
    assert response.data == {"detail": "Erro interno do servidor."}
    assert not CargoBase.objects.filter(codigo_cargo="9352").exists()


# --- Consulta -------------------------------------------------------------


@pytest.mark.django_db
def test_consulta_do_modulo_agrupa_por_criterio(auth_client):
    cargo = _cargo_com_modulo()
    ModuloCargoService.salvar(
        cargo,
        {
            "turmas": [
                {"valor_inicial": 11, "valor_final": 20, "valor_modulo": 3},
                {"valor_inicial": 1, "valor_final": 10, "valor_modulo": 2},
            ],
            "dre": [{"valor_inicial": 1, "valor_final": 3, "valor_modulo": 1}],
        },
    )

    response = auth_client.get(
        reverse("gestao:cargos-base-modulo", kwargs={"pk": cargo.pk})
    )

    assert response.status_code == 200
    assert response.data == {
        **MODULO_VAZIO,
        "turmas": [
            {"valor_inicial": 1, "valor_final": 10, "valor_modulo": 2},
            {"valor_inicial": 11, "valor_final": 20, "valor_modulo": 3},
        ],
        "dre": [{"valor_inicial": 1, "valor_final": 3, "valor_modulo": 1}],
    }


@pytest.mark.django_db
def test_consulta_do_modulo_de_cargo_sem_modulo(auth_client):
    cargo = criar_cargo_base()

    response = auth_client.get(
        reverse("gestao:cargos-base-modulo", kwargs={"pk": cargo.pk})
    )

    assert response.status_code == 200
    assert response.data == MODULO_VAZIO


@pytest.mark.django_db
def test_consulta_do_modulo_de_cargo_inexistente_retorna_404(auth_client):
    response = auth_client.get(
        reverse("gestao:cargos-base-modulo", kwargs={"pk": 999999})
    )

    assert response.status_code == 404


@pytest.mark.django_db
def test_consulta_do_modulo_exige_autenticacao():
    cargo = criar_cargo_base()

    response = APIClient().get(
        reverse("gestao:cargos-base-modulo", kwargs={"pk": cargo.pk})
    )

    assert response.status_code == 401


@pytest.mark.django_db
def test_retrieve_inclui_o_modulo(auth_client):
    response = auth_client.post(
        reverse("gestao:cargos-base"), _payload_cadastro(), format="json"
    )

    detalhe = auth_client.get(
        reverse(
            "gestao:cargos-base-detail", kwargs={"pk": response.data["id"]}
        )
    )

    assert detalhe.status_code == 200
    assert detalhe.data["modulo"] == response.data["modulo"]


@pytest.mark.django_db
def test_listagem_nao_inclui_o_modulo(auth_client):
    criar_cargo_base()

    response = auth_client.get(reverse("gestao:cargos-base"))

    assert "modulo" not in response.data["results"][0]


# --- Edição ---------------------------------------------------------------


@pytest.mark.django_db
def test_patch_com_modulo_substitui_o_modulo(auth_client):
    cargo = _cargo_com_modulo()
    ModuloCargoService.salvar(
        cargo,
        {
            "turmas": [
                {"valor_inicial": 1, "valor_final": 10, "valor_modulo": 2}
            ]
        },
    )
    novo_modulo = {
        "turnos_noturnos": [
            {"valor_inicial": 1, "valor_final": 5, "valor_modulo": 1}
        ],
        "tipos_unidade_educacional": [
            {"tipos_ue": ["CEI DIRET"], "valor_modulo": 1}
        ],
    }

    response = auth_client.patch(
        reverse("gestao:cargos-base-detail", kwargs={"pk": cargo.pk}),
        {"modulo": novo_modulo},
        format="json",
    )

    assert response.status_code == 200
    assert response.data["modulo"] == {**MODULO_VAZIO, **novo_modulo}
    assert not ModuloFaixa.objects.filter(
        cargo_base=cargo, criterio=ModuloFaixa.Criterio.TURMAS
    ).exists()


@pytest.mark.django_db
def test_patch_sem_modulo_mantem_o_modulo(auth_client):
    cargo = _cargo_com_modulo()
    ModuloCargoService.salvar(
        cargo,
        {
            "turmas": [
                {"valor_inicial": 1, "valor_final": 10, "valor_modulo": 2}
            ]
        },
    )

    response = auth_client.patch(
        reverse("gestao:cargos-base-detail", kwargs={"pk": cargo.pk}),
        {"descricao_resumida": "Diretor de Escola"},
        format="json",
    )

    assert response.status_code == 200
    assert len(response.data["modulo"]["turmas"]) == 1


@pytest.mark.django_db
def test_patch_com_modulo_invalido_nao_altera_nada(auth_client):
    cargo = _cargo_com_modulo()
    ModuloCargoService.salvar(
        cargo,
        {
            "turmas": [
                {"valor_inicial": 1, "valor_final": 10, "valor_modulo": 2}
            ]
        },
    )

    response = auth_client.patch(
        reverse("gestao:cargos-base-detail", kwargs={"pk": cargo.pk}),
        {
            "descricao_resumida": "Alterada",
            "modulo": {
                "turmas": [
                    {"valor_inicial": 1, "valor_final": 10, "valor_modulo": -1}
                ]
            },
        },
        format="json",
    )

    assert response.status_code == 400
    assert response.data["modulo"]["turmas"][0]["valor_modulo"] == [
        "O valor não pode ser negativo."
    ]
    cargo.refresh_from_db()
    assert cargo.descricao_resumida == "Diretor"
    assert ModuloFaixa.objects.get(cargo_base=cargo).valor_modulo == 2


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("modulo", "grupo", "campo"),
    [
        (
            {"turmas": [{"valor_final": 10, "valor_modulo": 2}]},
            "turmas",
            "valor_inicial",
        ),
        (
            {"turmas": [{"valor_inicial": 1, "valor_modulo": 2}]},
            "turmas",
            "valor_final",
        ),
        (
            {"turmas": [{"valor_inicial": 1, "valor_final": 10}]},
            "turmas",
            "valor_modulo",
        ),
        (
            {"tipos_unidade_educacional": [{"valor_modulo": 2}]},
            "tipos_unidade_educacional",
            "tipos_ue",
        ),
        (
            {"tipos_unidade_educacional": [{"tipos_ue": ["EMEF"]}]},
            "tipos_unidade_educacional",
            "valor_modulo",
        ),
    ],
)
def test_patch_com_linha_incompleta_retorna_400(
    auth_client, modulo, grupo, campo
):
    # O partial=True do PATCH não pode chegar às linhas do módulo: o módulo
    # enviado substitui o anterior, então cada linha precisa vir completa.
    cargo = _cargo_com_modulo()
    ModuloCargoService.salvar(
        cargo,
        {
            "turmas": [
                {"valor_inicial": 1, "valor_final": 10, "valor_modulo": 2}
            ]
        },
    )

    response = auth_client.patch(
        reverse("gestao:cargos-base-detail", kwargs={"pk": cargo.pk}),
        {"modulo": modulo},
        format="json",
    )

    assert response.status_code == 400
    assert response.data["codes"]["modulo"][grupo][0][campo] == ["required"]
    assert ModuloFaixa.objects.get(cargo_base=cargo).valor_modulo == 2


@pytest.mark.django_db
def test_patch_com_modulo_vazio_retorna_400(auth_client):
    cargo = _cargo_com_modulo()

    response = auth_client.patch(
        reverse("gestao:cargos-base-detail", kwargs={"pk": cargo.pk}),
        {"modulo": MODULO_VAZIO},
        format="json",
    )

    assert response.status_code == 400
    assert response.data["codes"]["modulo"] == {
        "non_field_errors": ["modulo_obrigatorio"]
    }


@pytest.mark.django_db
def test_patch_erro_ao_gravar_modulo_retorna_500_sem_alterar(
    auth_client, monkeypatch
):
    cargo = _cargo_com_modulo()

    def falhar(*_args, **_kwargs):
        raise RuntimeError("falha ao gravar o módulo")

    monkeypatch.setattr(ModuloCargoService, "salvar", falhar)

    response = auth_client.patch(
        reverse("gestao:cargos-base-detail", kwargs={"pk": cargo.pk}),
        {"descricao_resumida": "Alterada", "modulo": payload_modulo()},
        format="json",
    )

    assert response.status_code == 500
    cargo.refresh_from_db()
    assert cargo.descricao_resumida == "Diretor"


# --- Tipos de UE ----------------------------------------------------------


@pytest.mark.django_db
def test_tipos_de_ue_em_ordem_alfabetica(auth_client):
    response = auth_client.get(reverse("gestao:tipos-unidade-educacional"))

    assert response.status_code == 200
    assert len(response.data) == len(TIPOS_UE_DESIGNACAO)
    descricoes = [tipo["descricao"] for tipo in response.data]
    assert descricoes == sorted(descricoes)
    assert {"codigo": "EMEF", "descricao": "EMEF"} in response.data
    assert {"codigo": "EMEFEI", "descricao": "EMEFEI"} in response.data


@pytest.mark.django_db
def test_tipos_de_ue_exige_autenticacao():
    response = APIClient().get(reverse("gestao:tipos-unidade-educacional"))

    assert response.status_code == 401
