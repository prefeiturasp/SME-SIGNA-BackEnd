"""Testes da lauda com o nome oficial do cadastro de unidades.

Os textos com o nome do EOL (unidade fora do cadastro) estão em
``test_lauda_service.py``.
"""

import datetime

import pytest

from apps.designacao.__tests__.factories import (
    criar_ato_cessacao,
    criar_ato_insubsistencia,
)
from apps.designacao.__tests__.test_lauda_service import (
    _SEI,
    _TITULAR,
    _corpo,
    _designacao,
    _secao,
)
from apps.designacao.services.lauda_service import LaudaService
from apps.gestao.__tests__.factories import criar_unidade
from apps.gestao.models.unidade import Unidade

_EH = "999900000010000"
_UE = "999001"
_UE_LOTACAO = "999002"


@pytest.fixture
def proponente(db):
    # Artigo do cadastro diferente do deduzido pelo tipo ("no CEMEI").
    return criar_unidade(
        nome="CEMEI Oficial Proponente",
        codigo_hierarquico=_EH,
        codigo_ue=_UE,
        dre="Diretoria Regional de Educação Pirituba / Jaraguá",
        artigo=Unidade.Artigo.A,
    )


@pytest.fixture
def lotacao(db):
    # Artigo do cadastro diferente do deduzido pelo tipo ("na EMEI").
    return criar_unidade(
        nome="EMEI Oficial Lotação",
        codigo_hierarquico="999900000020000",
        codigo_ue=_UE_LOTACAO,
        artigo=Unidade.Artigo.O,
    )


def _designacao_cadastrada(**kwargs):
    dados = {
        "codigo_hierarquico": _EH,
        "ue": _UE,
        "indicado_codigo_ue_lotacao": _UE_LOTACAO,
        "indicado_codigo_ue_cargo_base": "",
        **kwargs,
    }
    return _designacao(**dados)


@pytest.mark.django_db
class TestDesignando:
    """Nome, artigo e DRE vêm do cadastro."""

    def test_proponente_e_lotacao_com_nome_e_artigo_oficiais(
        self, proponente, lotacao
    ):
        corpo = _corpo(_designacao_cadastrada())

        assert "lotado(a) no EMEI Oficial Lotação, para exercer" in corpo
        assert (
            "Diretor de Escola, na CEMEI Oficial Proponente, EH: "
            "999900000010000"
        ) in corpo

    def test_dre_do_cadastro(self, proponente):
        secao = _secao(_designacao_cadastrada())

        assert secao.dre == (
            "Diretoria Regional de Educação Pirituba / Jaraguá"
        )

    def test_proponente_sem_eh_cadastrado_usa_codigo_ue(self, proponente):
        ato = _designacao_cadastrada(codigo_hierarquico="999999999999999")

        assert "na CEMEI Oficial Proponente, EH: 999999999999999" in (
            _corpo(ato)
        )

    def test_lotacao_com_x_no_cadastro_e_zeros_no_eol(self, proponente):
        criar_unidade(
            nome="CEI Oficial Antigo",
            codigo_hierarquico="999900000030000",
            codigo_ue="999003X",
            artigo=Unidade.Artigo.O,
        )

        ato = _designacao_cadastrada(indicado_codigo_ue_lotacao="0999003")

        assert "lotado(a) no CEI Oficial Antigo, para exercer" in (_corpo(ato))

    def test_lotacao_fora_do_cadastro_usa_nome_do_eol(self, proponente):
        ato = _designacao_cadastrada(indicado_codigo_ue_lotacao="999999")

        assert "lotado(a) na EMEF Professor Jorge Americano, para" in (
            _corpo(ato)
        )
        assert "na CEMEI Oficial Proponente" in _corpo(ato)

    def test_mesma_unidade_continua_referida(self, proponente):
        ato = _designacao_cadastrada(indicado_codigo_ue_cargo_base=_UE)

        assert "Diretor de Escola, na referida Unidade, EH:" in _corpo(ato)


@pytest.mark.django_db
def test_dados_reais_da_tabela_de_unidades():
    """EH e códigos dos fixtures existem na tabela populada (0014)."""
    ato = _designacao()

    secao = _secao(ato)
    corpo = _corpo(ato)

    assert "lotado(a) na EMEI Epitácio Pessoa, para exercer" in corpo
    assert "Diretor de Escola, no CEI Jardim Primavera I, EH:" in corpo
    assert secao.dre == (
        "Diretoria Regional de Educação Freguesia / Brasilândia"
    )


@pytest.mark.django_db
class TestOutrosAtos:
    """Cessação e insubsistência usam o nome oficial da proponente."""

    def test_cessacao(self, proponente):
        cessacao = criar_ato_cessacao(
            _designacao_cadastrada(),
            sei_numero=_SEI,
            data_cessacao=datetime.date(2026, 10, 21),
        )

        assert (
            "exercer o cargo de Diretor de Escola, na CEMEI Oficial "
            "Proponente, a partir de 21/10/2026."
        ) in _corpo(cessacao)

    def test_cessacao_substituicao(self, proponente):
        cessacao = criar_ato_cessacao(
            _designacao_cadastrada(**_TITULAR),
            data_cessacao=datetime.date(2026, 10, 21),
        )

        assert ", na CEMEI Oficial Proponente, a partir de" in (
            _corpo(cessacao)
        )

    def test_insubsistencia(self, proponente):
        insubsistencia = criar_ato_insubsistencia(_designacao_cadastrada())

        assert "Diretor de Escola, na CEMEI Oficial Proponente, " in (
            _corpo(insubsistencia)
        )


@pytest.mark.django_db
def test_unidades_carregadas_em_uma_consulta(
    proponente, lotacao, django_assert_num_queries
):
    atos = LaudaService.buscar_atos(
        [_designacao_cadastrada(numero_portaria=n).pk for n in (1, 2, 3)]
    )

    # Uma consulta para os cargos e uma para as unidades, para o lote.
    with django_assert_num_queries(2):
        LaudaService.montar_documento(atos)


@pytest.mark.django_db
class TestLotacaoComCargoSobreposto:
    """O nome em "lotado(a) no ..." é o da UE do cargo base.

    Com sobreposto, ``indicado_codigo_ue_lotacao`` é a UE do sobreposto
    (caso real: base no CEI Maria Aparecida dos Santos, sobreposto na
    EMEF Jose Borges Andrade).
    """

    def test_usa_ue_do_cargo_base(self, proponente, lotacao):
        criar_unidade(
            nome="EMEF Oficial Sobreposto",
            codigo_hierarquico="999900000030000",
            codigo_ue="999003",
        )

        ato = _designacao_cadastrada(
            indicado_possui_cargo_sobreposto=True,
            indicado_codigo_ue_lotacao="999003",
            indicado_codigo_ue_cargo_base=_UE_LOTACAO,
        )

        corpo = _corpo(ato)
        assert "lotado(a) no EMEI Oficial Lotação, para exercer" in corpo
        assert "Sobreposto" not in corpo

    def test_sem_ue_do_cargo_base_usa_nome_do_eol(self, proponente, lotacao):
        """Designação antiga: só tem a UE do sobreposto gravada."""
        ato = _designacao_cadastrada(
            indicado_possui_cargo_sobreposto=True,
            indicado_codigo_ue_lotacao=_UE_LOTACAO,
            indicado_codigo_ue_cargo_base="",
        )

        assert "lotado(a) na EMEF Professor Jorge Americano, para" in (
            _corpo(ato)
        )

    def test_designacao_antiga_sem_nenhum_codigo_usa_nome_do_eol(
        self, proponente, lotacao
    ):
        ato = _designacao_cadastrada(
            indicado_codigo_ue_lotacao="", indicado_codigo_ue_cargo_base=""
        )

        assert "lotado(a) na EMEF Professor Jorge Americano, para" in (
            _corpo(ato)
        )
