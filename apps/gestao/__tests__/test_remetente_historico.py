"""Testes do histórico de alterações e do motivo do período do remetente."""

import secrets
from datetime import date, datetime, timedelta

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.designacao.models.designacao import ImpedimentoSubstituicao
from apps.gestao.models.remetente import Remetente, RemetenteVersao
from apps.gestao.services.remetente_service import RemetenteService

User = get_user_model()

HOJE = timezone.localdate()


def _url_historico(pk: int) -> str:
    return reverse("gestao:remetentes-historico", args=[pk])


def _url_detalhe(pk: int) -> str:
    return reverse("gestao:remetentes-detail", args=[pk])


def _chefe() -> Remetente:
    return Remetente.objects.get(tipo=Remetente.Tipo.CHEFE_GABINETE)


def _momento(dia: date, hora: int = 10) -> datetime:
    return timezone.make_aware(datetime(dia.year, dia.month, dia.day, hora))


def _versao(remetente, criado_em, inicio=None, fim=None, **dados):
    """Cria uma versão como a edição faria, com a data de gravação dada."""
    valores = RemetenteService.dados_vigentes(
        remetente, timezone.localdate(criado_em)
    )
    valores.update(dados)
    versao = RemetenteVersao.objects.create(
        remetente=remetente,
        data_inicio=inicio or timezone.localdate(criado_em),
        data_fim=fim,
        **valores,
    )
    RemetenteVersao.objects.filter(pk=versao.pk).update(criado_em=criado_em)
    versao.refresh_from_db()
    return versao


@pytest.fixture
def usuario(db):
    return User.objects.create_user(
        username="maria.herrera",
        email="maria.herrera@example.com",
        name="Maria Antônia Herrera",
        password=secrets.token_urlsafe(16),
    )


@pytest.fixture
def auth_client(usuario):
    client = APIClient()
    client.force_authenticate(user=usuario)
    return client


@pytest.fixture
def ferias(db):
    return ImpedimentoSubstituicao.objects.get(codigo="FERIAS")


# ── Endpoint ────────────────────────────────────────────────────────────────


@pytest.mark.django_db
def test_historico_exige_autenticacao():
    resposta = APIClient().get(_url_historico(_chefe().pk))

    assert resposta.status_code == 401


@pytest.mark.django_db
def test_remetente_inexistente_responde_404(auth_client):
    assert auth_client.get(_url_historico(999999)).status_code == 404


@pytest.mark.django_db
def test_remetente_sem_alteracoes_tem_historico_vazio(auth_client):
    resposta = auth_client.get(_url_historico(_chefe().pk))

    assert resposta.status_code == 200
    assert resposta.data == []


@pytest.mark.django_db
def test_edicao_pela_api_aparece_no_historico(auth_client, ferias):
    remetente = _chefe()
    inicio, fim = HOJE + timedelta(days=1), HOJE + timedelta(days=10)

    edicao = auth_client.patch(
        _url_detalhe(remetente.pk),
        {
            "nome_assinante": "Beatriz Souza",
            "data_inicio": inicio.isoformat(),
            "data_fim": fim.isoformat(),
            "motivo": ferias.pk,
        },
        format="json",
    )
    assert edicao.status_code == 200

    resposta = auth_client.get(_url_historico(remetente.pk))

    assert resposta.status_code == 200
    periodo = f"{inicio:%d/%m/%Y} a {fim:%d/%m/%Y}"
    assert [
        (linha["alteracao"], linha["detalhe"], linha["responsavel"])
        for linha in resposta.data
    ] == [
        (
            "Alteração de nome",
            "Beatriz Souza",
            "Maria Antônia Herrera",
        ),
        (
            "Período de substituição por férias",
            periodo,
            "Maria Antônia Herrera",
        ),
    ]
    data = datetime.fromisoformat(resposta.data[0]["data_alteracao"])
    assert timezone.localdate(data) == HOJE


# ── Montagem do histórico ───────────────────────────────────────────────────


@pytest.mark.django_db
class TestHistorico:
    """Regras de RemetenteService.historico."""

    def test_uma_linha_por_campo_alterado(self):
        remetente = _chefe()
        _versao(
            remetente,
            _momento(date(2026, 10, 28)),
            nome_assinante="Beatriz Souza",
            cargo="Chefe de Gabinete Substituta",
            cabecalho_laudas="NOVO CABEÇALHO",
        )

        historico = RemetenteService.historico(remetente)

        assert [(h.alteracao, h.detalhe) for h in historico] == [
            ("Alteração de nome", "Beatriz Souza"),
            ("Alteração de cargo", "Chefe de Gabinete Substituta"),
            ("Alteração do cabeçalho para laudas", None),
        ]

    def test_campos_iguais_nao_geram_linha(self):
        remetente = _chefe()
        _versao(remetente, _momento(date(2026, 10, 28)))

        assert RemetenteService.historico(remetente) == []

    def test_ordena_da_mais_recente_para_a_mais_antiga(self):
        remetente = _chefe()
        _versao(remetente, _momento(date(2026, 6, 2)), cargo="Cargo 1")
        _versao(remetente, _momento(date(2026, 10, 28)), cargo="Cargo 3")
        _versao(remetente, _momento(date(2026, 9, 20)), cargo="Cargo 2")

        historico = RemetenteService.historico(remetente)

        assert [h.detalhe for h in historico] == [
            "Cargo 3",
            "Cargo 2",
            "Cargo 1",
        ]
        assert [timezone.localdate(h.data_alteracao) for h in historico] == [
            date(2026, 10, 28),
            date(2026, 9, 20),
            date(2026, 6, 2),
        ]

    def test_compara_com_a_versao_vigente_quando_foi_gravada(self):
        """A versão temporária encerrada não conta como base da seguinte."""
        remetente = _chefe()
        original = remetente.nome_assinante
        _versao(
            remetente,
            _momento(date(2026, 3, 1)),
            inicio=date(2026, 3, 1),
            fim=date(2026, 3, 17),
            nome_assinante="Substituta nas férias",
        )
        # Depois das férias, a edição parte dos dados originais.
        _versao(remetente, _momento(date(2026, 8, 6)), cargo="Novo cargo")

        historico = RemetenteService.historico(remetente)

        assert [(h.alteracao, h.detalhe) for h in historico] == [
            ("Alteração de cargo", "Novo cargo"),
            ("Alteração de nome", "Substituta nas férias"),
            ("Inserção de data de vigência", "01/03/2026 a 17/03/2026"),
        ]
        assert (
            RemetenteService.dados_vigentes(remetente, date(2026, 8, 6))[
                "nome_assinante"
            ]
            == original
        )

    def test_mesmo_dia_compara_com_a_ultima_versao_gravada(self):
        remetente = _chefe()
        dia = date(2026, 10, 28)
        _versao(remetente, _momento(dia, 9), nome_assinante="Primeiro")
        _versao(remetente, _momento(dia, 11), cargo="Outro cargo")

        historico = RemetenteService.historico(remetente)

        assert [h.alteracao for h in historico] == [
            "Alteração de cargo",
            "Alteração de nome",
        ]

    def test_periodo_sem_motivo_e_insercao_de_data_de_vigencia(self):
        remetente = _chefe()
        _versao(
            remetente,
            _momento(date(2026, 8, 6)),
            inicio=date(2026, 8, 15),
            fim=date(2026, 8, 29),
        )

        historico = RemetenteService.historico(remetente)

        assert [(h.alteracao, h.detalhe) for h in historico] == [
            ("Inserção de data de vigência", "15/08/2026 a 29/08/2026"),
        ]

    def test_periodo_com_motivo_mostra_o_motivo(self, ferias):
        remetente = _chefe()
        versao = _versao(
            remetente,
            _momento(date(2026, 2, 20)),
            inicio=date(2026, 3, 1),
            fim=date(2026, 3, 17),
        )
        versao.motivo = ferias
        versao.save()

        historico = RemetenteService.historico(remetente)

        assert [(h.alteracao, h.detalhe) for h in historico] == [
            ("Período de substituição por férias", "01/03/2026 a 17/03/2026"),
        ]

    def test_responsavel_usa_nome_ou_usuario(self, usuario):
        sem_nome = User.objects.create_user(
            username="sheila",
            email="sheila@example.com",
            password=secrets.token_urlsafe(16),
        )
        remetente = _chefe()
        com_nome_v = _versao(remetente, _momento(date(2026, 1, 1)), cargo="A")
        sem_nome_v = _versao(remetente, _momento(date(2026, 1, 2)), cargo="B")
        sem_resp_v = _versao(remetente, _momento(date(2026, 1, 3)), cargo="C")
        RemetenteVersao.objects.filter(pk=com_nome_v.pk).update(
            responsavel=usuario
        )
        RemetenteVersao.objects.filter(pk=sem_nome_v.pk).update(
            responsavel=sem_nome
        )
        assert sem_resp_v.responsavel is None

        historico = RemetenteService.historico(remetente)

        assert [h.responsavel for h in historico] == [
            None,
            "sheila",
            "Maria Antônia Herrera",
        ]

    def test_historico_e_de_cada_remetente(self):
        chefe = _chefe()
        secretario = Remetente.objects.get(
            tipo=Remetente.Tipo.SECRETARIO_MUNICIPAL
        )
        _versao(secretario, _momento(date(2026, 1, 1)), cargo="Outro")

        assert RemetenteService.historico(chefe) == []
        assert len(RemetenteService.historico(secretario)) == 1


# ── Motivo na edição ────────────────────────────────────────────────────────


@pytest.mark.django_db
class TestMotivoNaEdicao:
    """Campo `motivo` do PATCH de remetente."""

    def test_grava_o_motivo_na_versao(self, auth_client, ferias):
        remetente = _chefe()

        resposta = auth_client.patch(
            _url_detalhe(remetente.pk),
            {
                "data_inicio": HOJE.isoformat(),
                "data_fim": (HOJE + timedelta(days=5)).isoformat(),
                "motivo": ferias.pk,
            },
            format="json",
        )

        assert resposta.status_code == 200
        assert remetente.versoes.get().motivo == ferias

    def test_motivo_e_opcional(self, auth_client):
        remetente = _chefe()

        resposta = auth_client.patch(
            _url_detalhe(remetente.pk),
            {"cargo": "Novo cargo", "motivo": None},
            format="json",
        )

        assert resposta.status_code == 200
        assert remetente.versoes.get().motivo is None

    def test_motivo_sem_periodo_e_recusado(self, auth_client, ferias):
        remetente = _chefe()

        resposta = auth_client.patch(
            _url_detalhe(remetente.pk),
            {"cargo": "Novo cargo", "motivo": ferias.pk},
            format="json",
        )

        assert resposta.status_code == 400
        assert resposta.data["motivo"] == [
            "Informe o período de vigência do motivo."
        ]
        assert not remetente.versoes.exists()

    def test_motivo_inexistente_e_recusado(self, auth_client):
        remetente = _chefe()

        resposta = auth_client.patch(
            _url_detalhe(remetente.pk),
            {
                "data_inicio": HOJE.isoformat(),
                "data_fim": (HOJE + timedelta(days=5)).isoformat(),
                "motivo": 999999,
            },
            format="json",
        )

        assert resposta.status_code == 400
        assert "motivo" in resposta.data
