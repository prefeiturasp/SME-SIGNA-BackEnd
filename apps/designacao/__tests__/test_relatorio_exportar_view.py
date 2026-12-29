"""Testes da exportação dos relatórios de designação e de cessação."""

import datetime
import io
import secrets

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from openpyxl import load_workbook
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken

from apps.designacao.__tests__.factories import (
    criar_ato_cessacao,
    criar_ato_designacao,
)
from apps.designacao.models.ato_administrativo import AtoAdministrativo
from apps.designacao.services.relatorio_excel_service import (
    CONTENT_TYPE_XLSX,
)

User = get_user_model()

URL_EXPORTAR = reverse("designacao:relatorio-exportar")


@pytest.fixture
def auth_client(db):
    """Cliente autenticado para as requisições dos testes."""
    password = secrets.token_urlsafe(16)
    user = User.objects.create_user(username="test", password=password)
    client = APIClient()
    client.credentials(
        HTTP_AUTHORIZATION=f"Bearer {AccessToken.for_user(user)}"
    )
    return client


def _exportar(client, **corpo):
    """Envia a exportação em JSON, como o front."""
    return client.post(URL_EXPORTAR, corpo, format="json")


def _planilha(resposta):
    """Aba da planilha devolvida e suas linhas como listas de valores."""
    aba = load_workbook(io.BytesIO(resposta.content)).active
    return aba, [list(linha) for linha in aba.iter_rows(values_only=True)]


def _publicada(**kwargs):
    """Designação já publicada no DOC."""
    ato = criar_ato_designacao(**kwargs)
    AtoAdministrativo.objects.filter(pk=ato.pk).update(
        status_publicacao=AtoAdministrativo.StatusPublicacao.PUBLICADO
    )
    return ato


# ── Acesso e validação ───────────────────────────────────────────────────────


@pytest.mark.django_db
def test_exige_autenticacao():
    """Sem token, a planilha não é gerada."""
    resposta = _exportar(
        APIClient(), tipo="DESIGNACAO", colunas=["dre"], dre="1"
    )

    assert resposta.status_code == 401


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("corpo", "campo"),
    [
        ({"colunas": ["dre"], "dre": "1"}, "tipo"),
        ({"tipo": "OUTRO", "colunas": ["dre"], "dre": "1"}, "tipo"),
        ({"tipo": "DESIGNACAO", "dre": "1"}, "colunas"),
        ({"tipo": "DESIGNACAO", "colunas": [], "dre": "1"}, "colunas"),
        ({"tipo": "DESIGNACAO", "colunas": ["nada"], "dre": "1"}, "colunas"),
        (
            {"tipo": "DESIGNACAO", "colunas": ["remocao"], "dre": "1"},
            "colunas",
        ),
    ],
)
def test_corpo_invalido_responde_400(auth_client, corpo, campo):
    """Tipo e colunas são obrigatórios e precisam existir no relatório."""
    resposta = _exportar(auth_client, **corpo)

    assert resposta.status_code == 400
    assert campo in resposta.data


@pytest.mark.django_db
def test_exige_ao_menos_um_filtro(auth_client):
    """Tipo e colunas não contam como filtro."""
    resposta = _exportar(auth_client, tipo="DESIGNACAO", colunas=["dre"])

    assert resposta.status_code == 400
    assert "detail" in resposta.data


@pytest.mark.django_db
def test_filtro_invalido_responde_400(auth_client):
    """Os filtros são validados como na consulta do relatório."""
    resposta = _exportar(
        auth_client, tipo="DESIGNACAO", colunas=["dre"], situacao_doc="X"
    )

    assert resposta.status_code == 400


# ── Planilha ────────────────────────────────────────────────────────────────


@pytest.mark.django_db
def test_planilha_traz_so_as_colunas_exibidas_na_ordem_da_tabela(
    auth_client,
):
    """Colunas fora da seleção ficam de fora; a ordem é a da tabela."""
    _publicada(
        dre="108100",
        dre_nome="DRE Butantã",
        indicado_nome_civil="Tatiane",
        numero_portaria=12,
        doc=datetime.date(2026, 2, 5),
        data_inicio=datetime.date(2026, 2, 1),
    )

    resposta = _exportar(
        auth_client,
        tipo="DESIGNACAO",
        colunas=["doc", "numero_portaria", "dre", "nome_substituto"],
        dre="108100",
    )

    assert resposta.status_code == 200
    assert resposta["Content-Type"] == CONTENT_TYPE_XLSX
    assert resposta["Content-Disposition"].startswith(
        'attachment; filename="relatorio-designacoes-'
    )
    assert resposta["Content-Disposition"].endswith('.xlsx"')
    aba, linhas = _planilha(resposta)
    assert aba.title == "Designações"
    assert linhas == [
        ["DRE", "Nome do substituto", "Número da portaria", "Data do DOC"],
        [
            "DRE Butantã",
            "Tatiane",
            12,
            datetime.datetime(2026, 2, 5),
        ],
    ]
    assert aba["D2"].number_format == "DD/MM/YYYY"
    assert aba.freeze_panes == "A2"


@pytest.mark.django_db
def test_celulas_formatadas_como_na_tela(auth_client):
    """Situação como a API exibe e ``-`` nas células vazias."""
    criar_ato_designacao(dre="1", data_fim=None)

    resposta = _exportar(
        auth_client,
        tipo="DESIGNACAO",
        colunas=["situacao_doc", "data_fim", "provimento_cargo"],
        dre="1",
    )

    _, linhas = _planilha(resposta)
    assert linhas[1] == ["Não Publicado", "-", "-"]


@pytest.mark.django_db
def test_aplica_os_filtros_da_consulta(auth_client):
    """Só as linhas que atendem aos filtros vão para a planilha."""
    criar_ato_designacao(dre="1", indicado_nome_civil="Ana")
    criar_ato_designacao(dre="2", indicado_nome_civil="Bruno")
    criar_ato_designacao(dre="3", indicado_nome_civil="Carla")

    resposta = _exportar(
        auth_client,
        tipo="DESIGNACAO",
        colunas=["nome_substituto"],
        dre="1,2",
    )

    _, linhas = _planilha(resposta)
    assert sorted(linha[0] for linha in linhas[1:]) == ["Ana", "Bruno"]


@pytest.mark.django_db
def test_filtro_em_lista_json(auth_client):
    """Listas também podem vir como lista JSON."""
    criar_ato_designacao(dre="1", indicado_nome_civil="Ana")
    criar_ato_designacao(dre="2", indicado_nome_civil="Bruno")

    resposta = _exportar(
        auth_client,
        tipo="DESIGNACAO",
        colunas=["nome_substituto"],
        dre=["2"],
    )

    _, linhas = _planilha(resposta)
    assert linhas[1:] == [["Bruno"]]


@pytest.mark.django_db
def test_sem_resultado_gera_so_o_cabecalho(auth_client):
    """Sem linhas, a planilha traz apenas o cabeçalho."""
    resposta = _exportar(
        auth_client, tipo="DESIGNACAO", colunas=["dre"], dre="999"
    )

    assert resposta.status_code == 200
    _, linhas = _planilha(resposta)
    assert linhas == [["DRE"]]


@pytest.mark.django_db
def test_planilha_de_cessacoes(auth_client):
    """Colunas da cessação e dados da designação cessada."""
    designacao = criar_ato_designacao(dre="1", indicado_nome_civil="Tatiane")
    criar_ato_cessacao(
        designacao,
        sei_numero="SEI-CESS",
        remocao=True,
        data_cessacao=datetime.date(2026, 4, 1),
    )

    resposta = _exportar(
        auth_client,
        tipo="CESSACAO",
        colunas=["remocao", "data_cessacao", "nome_substituto", "numero_sei"],
        dre="1",
        cessacao_por_remocao="MARCADOS",
    )

    assert resposta.status_code == 200
    assert 'filename="relatorio-cessacoes-' in resposta["Content-Disposition"]
    aba, linhas = _planilha(resposta)
    assert aba.title == "Cessações"
    assert linhas == [
        [
            "Nome do substituto",
            "Número SEI",
            "Data da cessação",
            "Cessação por remoção",
        ],
        ["Tatiane", "SEI-CESS", datetime.datetime(2026, 4, 1), "Sim"],
    ]
