"""Testes do serviço de unidades e da busca de nomes oficiais."""

import pytest

from apps.gestao.__tests__.factories import criar_unidade
from apps.gestao.models.unidade import Unidade
from apps.gestao.services.unidade_service import (
    UnidadeService,
    UnidadesOficiais,
    codigo_ue_cargo_base_indicado,
    na_unidade,
)


@pytest.mark.django_db
class TestUnidadeService:
    """Cadastro de unidades."""

    def test_criar(self):
        unidade = UnidadeService.criar(
            {
                "nome": "EMEI Nova",
                "codigo_hierarquico": "999900000010000",
                "dre": "Diretoria Regional de Educação Penha",
                "tipo_ue": "EMEI",
                "codigo_ue": "999001x",
                "artigo": "a",
            }
        )

        assert unidade.pk is not None
        assert unidade.codigo_ue_normalizado == "999001"

    def test_atualizar_recalcula_normalizado(self):
        unidade = criar_unidade(codigo_ue="999001")

        UnidadeService.atualizar(unidade, {"codigo_ue": "0999003"})

        unidade.refresh_from_db()
        assert unidade.codigo_ue_normalizado == "999003"

    def test_listar(self):
        assert UnidadeService.listar().count() == Unidade.objects.count()

    def test_listar_opcoes_filtro(self):
        Unidade.objects.all().delete()
        criar_unidade(dre="DRE PENHA", tipo_ue="EMEF")
        criar_unidade(
            codigo_hierarquico="999900000020000",
            codigo_ue="999002",
            dre="DRE BUTANTA",
            tipo_ue="CEI",
        )
        criar_unidade(
            codigo_hierarquico="999900000030000",
            codigo_ue="999003",
            dre="DRE PENHA",
            tipo_ue="EMEF",
        )
        criar_unidade(
            codigo_hierarquico="999900000040000",
            codigo_ue="999004",
            dre="",
            tipo_ue="",
        )

        assert UnidadeService.listar_opcoes_filtro() == {
            "dres": ["DRE BUTANTA", "DRE PENHA"],
            "tipos_ue": ["CEI", "EMEF"],
        }


@pytest.mark.django_db
class TestUnidadesOficiais:
    """Busca das unidades pelos códigos vindos do EOL."""

    def test_sem_codigos_nao_consulta(self, django_assert_num_queries):
        with django_assert_num_queries(0):
            unidades = UnidadesOficiais.carregar(
                ehs=["", " "], codigos_ue=[""]
            )

        assert unidades.pelo_eh_ou_codigo_ue("", "") is None

    def test_carrega_em_uma_consulta(self, django_assert_num_queries):
        criar_unidade()

        with django_assert_num_queries(1):
            unidades = UnidadesOficiais.carregar(
                ehs=["999900000010000"], codigos_ue=["999001"]
            )

        assert unidades.pelo_eh_ou_codigo_ue("999900000010000").nome == (
            "EMEF Professora Unidade de Teste"
        )

    def test_pelo_codigo_ue_ignora_zeros_e_x(self):
        criar_unidade(codigo_ue="99001X")

        unidades = UnidadesOficiais.carregar(codigos_ue=["099001"])

        assert unidades.pelo_codigo_ue("0099001").codigo_ue == "99001X"

    def test_prefere_unidade_sem_x_quando_codigo_repete(self):
        """Dados reais: o X marca a unidade antiga do mesmo código."""
        unidades = UnidadesOficiais.carregar(codigos_ue=["400232"])

        assert unidades.pelo_codigo_ue("400232").nome == (
            "CEMEI Suzana Campos Tauil"
        )

    def test_prefere_sem_x_independente_da_ordem(self):
        antiga = criar_unidade(
            codigo_hierarquico="999900000010000", codigo_ue="999001x"
        )
        atual = criar_unidade(
            codigo_hierarquico="999900000020000", codigo_ue="999001"
        )

        for ordem in ([antiga, atual], [atual, antiga]):
            unidades = UnidadesOficiais()
            for unidade in ordem:
                unidades.adicionar(unidade)
            assert unidades.pelo_codigo_ue("999001") == atual

    def test_unidade_sem_codigo_ue_so_e_achada_pelo_eh(self):
        unidade = criar_unidade(codigo_ue="")

        unidades = UnidadesOficiais()
        unidades.adicionar(unidade)

        assert unidades.por_codigo_ue == {}
        assert unidades.pelo_eh_ou_codigo_ue(unidade.codigo_hierarquico) == (
            unidade
        )

    def test_proponente_pelo_eh(self):
        pelo_eh = criar_unidade(
            codigo_hierarquico="999900000010000", codigo_ue="999001"
        )
        criar_unidade(codigo_hierarquico="999900000020000", codigo_ue="999002")

        unidades = UnidadesOficiais.carregar(
            ehs=["999900000010000"], codigos_ue=["999002"]
        )

        assert unidades.pelo_eh_ou_codigo_ue("999900000010000", "999002") == (
            pelo_eh
        )

    def test_proponente_sem_eh_cadastrado_usa_codigo_ue(self):
        unidade = criar_unidade(codigo_ue="999001")

        unidades = UnidadesOficiais.carregar(
            ehs=["999999999999999"], codigos_ue=["999001"]
        )

        assert (
            unidades.pelo_eh_ou_codigo_ue("999999999999999", "999001")
            == unidade
        )

    def test_nao_encontrado(self):
        unidades = UnidadesOficiais.carregar(
            ehs=["999999999999999"], codigos_ue=["999999"]
        )

        assert unidades.pelo_eh_ou_codigo_ue("999999999999999", "999999") is (
            None
        )
        assert unidades.pelo_codigo_ue("") is None


@pytest.mark.parametrize(
    ("cargo_base", "lotacao", "sobreposto", "esperado"),
    [
        ("0400105", "019728", True, "400105"),
        ("400105", "019728", False, "400105"),
        ("", "091111", False, "91111"),
        ("", "019728", True, ""),
        ("  ", "019728", True, ""),
        ("", "", False, ""),
    ],
)
def test_codigo_ue_cargo_base_indicado(
    cargo_base, lotacao, sobreposto, esperado
):
    assert codigo_ue_cargo_base_indicado(cargo_base, lotacao, sobreposto) == (
        esperado
    )


@pytest.mark.parametrize(
    ("nome", "esperado"),
    [
        ("EMEF  Professor X", "na EMEF Professor X"),
        ("Emei Y", "na Emei Y"),
        ("CEI DIRET    - Z", "no CEI DIRET - Z"),
        ("CEU EMEI W", "no CEU EMEI W"),
        ("", ""),
        ("   ", ""),
    ],
)
def test_na_unidade_sem_cadastro_deduz_artigo_pelo_tipo(nome, esperado):
    assert na_unidade(nome) == esperado


@pytest.mark.django_db
def test_na_unidade_com_cadastro_usa_nome_e_artigo_da_tabela():
    oficial = criar_unidade(nome="CEMEI Oficial", artigo=Unidade.Artigo.A)

    assert na_unidade("CEMEI NOME EOL", oficial) == "na CEMEI Oficial"
