"""Testes da edição de remetentes e da regra do período de vigência."""

import secrets
from datetime import date, timedelta

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.gestao.models.remetente import Remetente, RemetenteVersao
from apps.gestao.services.remetente_service import RemetenteService

User = get_user_model()

HOJE = timezone.localdate()

DADOS_COMPLETOS = {
    "nome_assinante": "Beatriz Souza",
    "cargo": "Chefe de Gabinete",
    "orgao": "Secretaria Municipal de Educação",
    "descricao_introducao": "A Chefe de Gabinete",
    "setor_responsavel": "SME-Núcleo Administrativo",
    "cabecalho_laudas": "PORTARIAS EXPEDIDAS PELA CHEFE DE GABINETE",
    "cabecalho_laudas_2": "DESPACHOS EXPEDIDOS PELA CHEFE DE GABINETE",
    "cabecalho_folhas_info": "GABINETE DO SECRETÁRIO",
    "cabecalho_oficios": "GABINETE DO SECRETÁRIO",
    "rodape_oficios": "Rua Exemplo, 100 – Centro\nTelefone: (00) 0000-0000",
}


def _url(pk: int) -> str:
    return reverse("gestao:remetentes-detail", args=[pk])


def _chefe() -> Remetente:
    return Remetente.objects.get(tipo=Remetente.Tipo.CHEFE_GABINETE)


@pytest.fixture
def usuario(db):
    return User.objects.create_user(
        username="test_edicao_remetente",
        password=secrets.token_urlsafe(16),
    )


@pytest.fixture
def auth_client(usuario):
    client = APIClient()
    client.force_authenticate(user=usuario)
    return client


def _versao(remetente, inicio, fim=None, **dados):
    valores = remetente.dados()
    valores.update(dados)
    return RemetenteVersao.objects.create(
        remetente=remetente, data_inicio=inicio, data_fim=fim, **valores
    )


@pytest.mark.django_db
class TestDadosVigentes:
    """Regra do período de vigência (RemetenteService)."""

    def test_sem_versao_valem_os_dados_do_remetente(self):
        remetente = _chefe()

        dados = RemetenteService.dados_vigentes(remetente)

        assert dados == remetente.dados()
        assert dados["nome_assinante"] == "Ana Paula de Oliveira"

    def test_versao_sem_fim_vale_por_tempo_indeterminado(self):
        remetente = _chefe()
        _versao(remetente, date(2026, 1, 1), nome_assinante="Nova")

        for dia in (date(2026, 1, 1), date(2030, 12, 31)):
            assert (
                RemetenteService.dados_vigentes(remetente, dia)[
                    "nome_assinante"
                ]
                == "Nova"
            )
        assert (
            RemetenteService.dados_vigentes(remetente, date(2025, 12, 31))[
                "nome_assinante"
            ]
            == "Ana Paula de Oliveira"
        )

    def test_periodo_temporario_volta_aos_dados_anteriores(self):
        remetente = _chefe()
        _versao(remetente, date(2026, 1, 1), nome_assinante="Titular")
        _versao(
            remetente,
            date(2026, 3, 1),
            date(2026, 3, 17),
            nome_assinante="Substituta",
        )

        def nome(dia):
            return RemetenteService.dados_vigentes(remetente, dia)[
                "nome_assinante"
            ]

        assert nome(date(2026, 2, 28)) == "Titular"
        assert nome(date(2026, 3, 1)) == "Substituta"
        assert nome(date(2026, 3, 17)) == "Substituta"
        assert nome(date(2026, 3, 18)) == "Titular"

    def test_alteracao_indeterminada_posterior_prevalece_sobre_periodo(self):
        remetente = _chefe()
        _versao(
            remetente,
            date(2026, 3, 1),
            date(2026, 3, 17),
            nome_assinante="Substituta",
        )
        _versao(remetente, date(2026, 3, 10), nome_assinante="Nova titular")

        def nome(dia):
            return RemetenteService.dados_vigentes(remetente, dia)[
                "nome_assinante"
            ]

        assert nome(date(2026, 3, 5)) == "Substituta"
        assert nome(date(2026, 3, 10)) == "Nova titular"
        assert nome(date(2026, 3, 20)) == "Nova titular"

    def test_str_da_versao(self):
        remetente = _chefe()
        temporaria = _versao(remetente, date(2026, 3, 1), date(2026, 3, 17))
        indeterminada = _versao(remetente, date(2026, 4, 1))

        assert str(temporaria) == (
            "Chefe de Gabinete - Ana Paula de Oliveira "
            "(2026-03-01 a 2026-03-17)"
        )
        assert str(indeterminada).endswith("(2026-04-01 a indeterminado)")


@pytest.mark.django_db
class TestEdicao:
    """PATCH /api/gestao/remetentes/<id>/."""

    def test_exige_autenticacao(self):
        response = APIClient().patch(
            _url(_chefe().pk), {"nome_assinante": "X"}, format="json"
        )

        assert response.status_code == 401

    def test_salva_sem_periodo_por_tempo_indeterminado(
        self, auth_client, usuario
    ):
        remetente = _chefe()

        response = auth_client.patch(
            _url(remetente.pk), DADOS_COMPLETOS, format="json"
        )

        assert response.status_code == 200
        for campo, valor in DADOS_COMPLETOS.items():
            assert response.data[campo] == valor

        versao = remetente.versoes.get()
        assert versao.data_inicio == HOJE
        assert versao.data_fim is None
        assert versao.responsavel == usuario

        # O remetente guarda só os dados de base.
        remetente.refresh_from_db()
        assert remetente.nome_assinante == "Ana Paula de Oliveira"

    def test_listagem_reflete_os_dados_vigentes(self, auth_client):
        remetente = _chefe()
        auth_client.patch(
            _url(remetente.pk), {"nome_assinante": "Beatriz"}, format="json"
        )

        response = auth_client.get(reverse("gestao:remetentes"))

        chefe = next(r for r in response.data if r["id"] == remetente.pk)
        assert chefe["nome_assinante"] == "Beatriz"
        assert chefe["cargo"] == "Chefe de Gabinete"

    def test_campos_ausentes_mantem_os_valores_vigentes(self, auth_client):
        remetente = _chefe()
        _versao(remetente, HOJE, setor_responsavel="Setor vigente")

        response = auth_client.patch(
            _url(remetente.pk), {"nome_assinante": "Beatriz"}, format="json"
        )

        assert response.data["nome_assinante"] == "Beatriz"
        assert response.data["setor_responsavel"] == "Setor vigente"
        assert response.data["orgao"] == "Secretaria Municipal de Educação"

    def test_salva_com_periodo_de_vigencia(self, auth_client):
        remetente = _chefe()
        fim = HOJE + timedelta(days=10)

        response = auth_client.patch(
            _url(remetente.pk),
            {
                "nome_assinante": "Substituta",
                "data_inicio": HOJE.isoformat(),
                "data_fim": fim.isoformat(),
            },
            format="json",
        )

        assert response.status_code == 200
        assert response.data["nome_assinante"] == "Substituta"
        versao = remetente.versoes.get()
        assert (versao.data_inicio, versao.data_fim) == (HOJE, fim)
        assert (
            RemetenteService.dados_vigentes(
                remetente, fim + timedelta(days=1)
            )["nome_assinante"]
            == "Ana Paula de Oliveira"
        )

    def test_periodo_futuro_nao_altera_os_dados_de_hoje(self, auth_client):
        remetente = _chefe()

        response = auth_client.patch(
            _url(remetente.pk),
            {
                "nome_assinante": "Futura",
                "data_inicio": (HOJE + timedelta(days=5)).isoformat(),
                "data_fim": (HOJE + timedelta(days=10)).isoformat(),
            },
            format="json",
        )

        assert response.status_code == 200
        assert response.data["nome_assinante"] == "Ana Paula de Oliveira"

    def test_periodo_nulo_equivale_a_sem_periodo(self, auth_client):
        remetente = _chefe()

        response = auth_client.patch(
            _url(remetente.pk),
            {"cargo": "Novo cargo", "data_inicio": None, "data_fim": None},
            format="json",
        )

        assert response.status_code == 200
        assert remetente.versoes.get().data_fim is None

    @pytest.mark.parametrize(
        ("periodo", "campo"),
        [
            ({"data_inicio": HOJE.isoformat()}, "data_fim"),
            ({"data_fim": HOJE.isoformat()}, "data_inicio"),
            (
                {
                    "data_inicio": HOJE.isoformat(),
                    "data_fim": (HOJE - timedelta(days=1)).isoformat(),
                },
                "data_fim",
            ),
            (
                {
                    "data_inicio": (HOJE - timedelta(days=5)).isoformat(),
                    "data_fim": (HOJE - timedelta(days=1)).isoformat(),
                },
                "data_fim",
            ),
        ],
        ids=["sem-fim", "sem-inicio", "fim-antes-do-inicio", "fim-passado"],
    )
    def test_periodo_invalido(self, auth_client, periodo, campo):
        remetente = _chefe()

        response = auth_client.patch(
            _url(remetente.pk),
            {"nome_assinante": "X", **periodo},
            format="json",
        )

        assert response.status_code == 400
        assert campo in response.data
        assert not remetente.versoes.exists()

    @pytest.mark.parametrize("campo", ["nome_assinante", "cargo"])
    def test_campos_obrigatorios_nao_podem_ficar_vazios(
        self, auth_client, campo
    ):
        response = auth_client.patch(
            _url(_chefe().pk), {campo: ""}, format="json"
        )

        assert response.status_code == 400
        assert campo in response.data

    def test_campos_opcionais_podem_ficar_vazios(self, auth_client):
        response = auth_client.patch(
            _url(_chefe().pk),
            {"orgao": "", "rodape_oficios": ""},
            format="json",
        )

        assert response.status_code == 200
        assert response.data["orgao"] == ""

    def test_inexistente_retorna_404(self, auth_client):
        response = auth_client.patch(
            _url(999999), {"nome_assinante": "X"}, format="json"
        )

        assert response.status_code == 404
