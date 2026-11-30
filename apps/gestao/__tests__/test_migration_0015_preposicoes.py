"""Testes da correção de preposições no nome das unidades (0015)."""

import importlib
import re

import pytest
from django.apps import apps as django_apps

from apps.gestao.models.unidade import Unidade

seed = importlib.import_module("apps.gestao.migrations.0014_popular_unidades")
correcao = importlib.import_module(
    "apps.gestao.migrations.0015_corrigir_preposicoes_unidades"
)

EH = "163300000720000"
ERRADO, CORRIGIDO = correcao.CORRECOES[EH]


def test_nomes_de_origem_sao_os_do_arquivo_da_0014():
    """Garante que cada correção encontra o nome que a 0014 grava."""
    nomes = {
        u["codigo_hierarquico"]: u["nome"] for u in seed.ler_unidades(Unidade)
    }

    for eh, (errado, _) in correcao.CORRECOES.items():
        assert nomes[eh] == errado


def test_correcao_so_troca_a_preposicao():
    for errado, corrigido in correcao.CORRECOES.values():
        assert errado.lower() == corrigido.lower()
        assert re.search(r" (da|de|das|dos) ", corrigido)


@pytest.mark.django_db
def test_banco_tem_os_nomes_corrigidos():
    for eh, (_, corrigido) in correcao.CORRECOES.items():
        assert Unidade.objects.get(codigo_hierarquico=eh).nome == corrigido


@pytest.mark.django_db
def test_nao_sobrescreve_nome_editado_pela_tela():
    Unidade.objects.filter(codigo_hierarquico=EH).update(nome="Editado")

    correcao.corrigir(django_apps, None)
    correcao.desfazer(django_apps, None)

    assert Unidade.objects.get(codigo_hierarquico=EH).nome == "Editado"


@pytest.mark.django_db
def test_desfazer_volta_o_nome_da_0014():
    correcao.desfazer(django_apps, None)
    assert Unidade.objects.get(codigo_hierarquico=EH).nome == ERRADO

    correcao.corrigir(django_apps, None)
    assert Unidade.objects.get(codigo_hierarquico=EH).nome == CORRIGIDO
