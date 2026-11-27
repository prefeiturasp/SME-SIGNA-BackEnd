"""Testes do modelo de unidade e da normalização do código da UE."""

import pytest
from django.db import IntegrityError

from apps.gestao.__tests__.factories import criar_unidade
from apps.gestao.models.unidade import Unidade, normalizar_codigo_ue


@pytest.mark.parametrize(
    ("codigo", "esperado"),
    [
        ("400232", "400232"),
        ("400232X", "400232"),
        ("110043x", "110043"),
        ("000191", "191"),
        (" 090450 ", "90450"),
        ("", ""),
    ],
)
def test_normalizar_codigo_ue(codigo, esperado):
    assert normalizar_codigo_ue(codigo) == esperado


@pytest.mark.django_db
class TestUnidade:
    """Comportamentos do modelo Unidade."""

    def test_save_grava_codigo_normalizado(self):
        unidade = criar_unidade(codigo_ue="0400232X")

        unidade.refresh_from_db()
        assert unidade.codigo_ue == "0400232X"
        assert unidade.codigo_ue_normalizado == "400232"

    def test_save_com_update_fields_atualiza_normalizado(self):
        unidade = criar_unidade(codigo_ue="999001")

        unidade.codigo_ue = "999002x"
        unidade.save(update_fields=["codigo_ue"])

        unidade.refresh_from_db()
        assert unidade.codigo_ue_normalizado == "999002"

    def test_codigo_ue_antigo(self):
        assert criar_unidade(codigo_ue="999001X").codigo_ue_antigo is True
        assert (
            criar_unidade(
                codigo_hierarquico="999900000020000", codigo_ue="999002"
            ).codigo_ue_antigo
            is False
        )

    @pytest.mark.parametrize(
        ("artigo", "esperado"),
        [(Unidade.Artigo.A, "na EMEF X"), (Unidade.Artigo.O, "no EMEF X")],
    )
    def test_na_unidade_usa_artigo(self, artigo, esperado):
        unidade = criar_unidade(nome="EMEF X", artigo=artigo)

        assert unidade.na_unidade == esperado

    def test_codigo_ue_vazio_pode_repetir(self):
        criar_unidade(codigo_hierarquico="999900000010000", codigo_ue="")
        criar_unidade(codigo_hierarquico="999900000020000", codigo_ue="")

        assert Unidade.objects.filter(codigo_ue="").count() >= 2

    def test_codigo_ue_preenchido_e_unico(self):
        criar_unidade(codigo_hierarquico="999900000010000")

        with pytest.raises(IntegrityError):
            criar_unidade(codigo_hierarquico="999900000020000")

    def test_str(self):
        unidade = criar_unidade()

        assert str(unidade) == (
            "999900000010000 - EMEF Professora Unidade de Teste"
        )
