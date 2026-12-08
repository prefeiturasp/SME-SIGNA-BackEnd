"""Testes do seed de unidades (migration 0014)."""

import importlib

import pytest

from apps.gestao.models.unidade import Unidade

seed = importlib.import_module("apps.gestao.migrations.0014_popular_unidades")


def test_arquivo_versionado_e_valido():
    unidades = seed.ler_unidades(Unidade)

    assert len(unidades) == 1896
    assert all(u["artigo"] in {"a", "o"} for u in unidades)


@pytest.mark.django_db
def test_banco_tem_todas_as_unidades_do_arquivo():
    ehs = {u["codigo_hierarquico"] for u in seed.ler_unidades(Unidade)}

    assert ehs <= set(
        Unidade.objects.values_list("codigo_hierarquico", flat=True)
    )


@pytest.mark.django_db
def test_unidade_com_todos_os_campos():
    unidade = Unidade.objects.get(codigo_hierarquico="162100000160000")

    assert unidade.nome == "CEI Cidade de Genebra"
    assert unidade.dre == "Diretoria Regional de Educação Butantã"
    assert unidade.tipo_ue == "CEI DIRET"
    assert unidade.codigo_ue == "400274"
    assert unidade.codigo_ue_normalizado == "400274"
    assert unidade.distrito == "RAPOSO TAVARES"
    assert unidade.artigo == Unidade.Artigo.O
    assert unidade.codigo_hierarquico_ate_2018 == "161079114000000"


@pytest.mark.django_db
def test_codigo_com_x_e_gravado_como_veio():
    unidade = Unidade.objects.get(codigo_hierarquico="162600000690000")

    assert unidade.nome == "CEI Suzana Campos Tauil"
    assert unidade.codigo_ue == "400232X"
    assert unidade.codigo_ue_normalizado == "400232"


@pytest.mark.django_db
def test_artigo_maiusculo_e_gravado_em_minusculas():
    assert Unidade.objects.get(nome="CEMEI Morumbi").artigo == "o"


@pytest.mark.django_db
def test_espacos_sobrando_sao_removidos():
    assert Unidade.objects.filter(nome="EMEI Professora Dinah Galvão").exists()


def test_arquivo_invalido_lista_todos_os_erros(tmp_path, monkeypatch):
    arquivo = tmp_path / "unidades.csv"
    arquivo.write_text(
        "nome,codigo_hierarquico,dre,tipo_ue,codigo_ue,distrito,artigo,"
        "observacoes,codigo_hierarquico_ate_2018\n"
        "EMEF A,123,DRE X,EMEF,1A2,,a,,\n"
        ",162100000160000,DRE X,EMEF,100,,e,,\n"
        "EMEF C,162100000160000,DRE X,EMEF,100,,a,,\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(seed, "ARQUIVO", arquivo)

    with pytest.raises(ValueError, match="inválido") as erro:
        seed.ler_unidades(Unidade)

    mensagem = str(erro.value)
    assert "linha 2 (EH 123): código hierárquico deve ter 15 dígitos" in (
        mensagem
    )
    assert "código da UE inválido: '1A2'" in mensagem
    assert "linha 3 (EH 162100000160000): nome vazio" in mensagem
    assert "artigo inválido: 'e'" in mensagem
    assert "linha 4 (EH 162100000160000): código hierárquico repetido" in (
        mensagem
    )
    assert "código da UE repetido" in mensagem
