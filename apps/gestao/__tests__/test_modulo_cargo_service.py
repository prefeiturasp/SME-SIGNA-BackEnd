"""Testes do ModuloCargoService e da gravação do módulo com o cargo."""

import pytest

from apps.gestao.__tests__.factories import criar_cargo_base
from apps.gestao.models.cargo_base import CargoBase
from apps.gestao.models.modulo_cargo import ModuloFaixa, ModuloTipoUe
from apps.gestao.services.cargo_base_service import CargoBaseService
from apps.gestao.services.modulo_cargo_service import ModuloCargoService
from apps.unidades.constants.utils import TIPOS_UE_DESIGNACAO


def _faixa(de: int, ate: int, modulo: int) -> dict:
    return {"valor_inicial": de, "valor_final": ate, "valor_modulo": modulo}


@pytest.mark.django_db
def test_salvar_grava_faixas_e_tipos_de_ue():
    cargo = criar_cargo_base()

    ModuloCargoService.salvar(
        cargo,
        {
            "turmas": [_faixa(1, 10, 2), _faixa(11, 20, 3)],
            "dre": [_faixa(1, 5, 1)],
            "tipos_unidade_educacional": [
                {"tipos_ue": ["EMEF", "EMEI"], "valor_modulo": 2},
                {"tipos_ue": ["CEMEI"], "valor_modulo": 1},
            ],
        },
    )

    faixas = ModuloFaixa.objects.filter(cargo_base=cargo)
    assert faixas.filter(criterio=ModuloFaixa.Criterio.TURMAS).count() == 2
    assert faixas.get(criterio=ModuloFaixa.Criterio.DRE).valor_final == 5
    configuracoes = ModuloTipoUe.objects.filter(cargo_base=cargo)
    assert configuracoes.count() == 2
    assert configuracoes.get(valor_modulo=2).tipos_ue == ["EMEF", "EMEI"]


@pytest.mark.django_db
def test_salvar_substitui_o_modulo_anterior():
    cargo = criar_cargo_base()
    ModuloCargoService.salvar(
        cargo,
        {
            "turmas": [_faixa(1, 10, 2)],
            "tipos_unidade_educacional": [
                {"tipos_ue": ["EMEF"], "valor_modulo": 2}
            ],
        },
    )

    ModuloCargoService.salvar(cargo, {"turnos_noturnos": [_faixa(1, 3, 1)]})

    faixas = ModuloFaixa.objects.filter(cargo_base=cargo)
    assert list(faixas.values_list("criterio", flat=True)) == [
        ModuloFaixa.Criterio.TURNOS_NOTURNOS
    ]
    assert not ModuloTipoUe.objects.filter(cargo_base=cargo).exists()


@pytest.mark.django_db
def test_salvar_nao_mexe_no_modulo_de_outro_cargo():
    cargo = criar_cargo_base(codigo_cargo="1")
    outro = criar_cargo_base(codigo_cargo="2")
    ModuloCargoService.salvar(outro, {"turmas": [_faixa(1, 10, 2)]})

    ModuloCargoService.salvar(cargo, {"dre": [_faixa(1, 2, 1)]})

    assert ModuloFaixa.objects.filter(cargo_base=outro).count() == 1


def test_listar_tipos_ue_usa_a_constante_em_ordem_alfabetica():
    tipos = ModuloCargoService.listar_tipos_ue()

    assert {tipo["codigo"] for tipo in tipos} == TIPOS_UE_DESIGNACAO
    assert [tipo["codigo"] for tipo in tipos] == sorted(TIPOS_UE_DESIGNACAO)
    assert all(tipo["descricao"] == tipo["codigo"] for tipo in tipos)


@pytest.mark.django_db
def test_obter_agrupa_por_criterio_em_ordem():
    cargo = criar_cargo_base()
    ModuloCargoService.salvar(
        cargo,
        {
            "turmas": [_faixa(11, 20, 3), _faixa(1, 10, 2)],
            "tipos_unidade_educacional": [
                {"tipos_ue": ["EMEF"], "valor_modulo": 2}
            ],
        },
    )

    modulo = ModuloCargoService.obter(cargo)

    assert list(modulo) == [
        "turmas",
        "turnos_diurnos",
        "turnos_vespertinos",
        "turnos_noturnos",
        "dre",
        "tipos_unidade_educacional",
    ]
    assert [f.valor_inicial for f in modulo["turmas"]] == [1, 11]
    assert modulo["turnos_diurnos"] == []
    assert modulo["tipos_unidade_educacional"][0].valor_modulo == 2


@pytest.mark.django_db
def test_criar_grava_cargo_e_modulo():
    cargo = CargoBaseService.criar(
        {
            "codigo_cargo": "9352",
            "descricao_completa": "SUPERVISOR ESCOLAR",
            "descricao_eol": "SUPERVISOR ESCOLAR",
            "descricao_resumida": "Supervisor Escolar",
            "grupamento": CargoBase.Grupamento.GESTORES_EDUCACAO,
            "situacao_funcional": CargoBase.SituacaoFuncional.EFETIVO,
            "modulo": {"turmas": [_faixa(1, 10, 2)]},
        }
    )

    assert ModuloFaixa.objects.filter(cargo_base=cargo).count() == 1


@pytest.mark.django_db
def test_criar_nao_grava_cargo_quando_o_modulo_falha(monkeypatch):
    def falhar(*_args, **_kwargs):
        raise RuntimeError("falha ao gravar o módulo")

    monkeypatch.setattr(ModuloCargoService, "salvar", falhar)

    with pytest.raises(RuntimeError):
        CargoBaseService.criar(
            {
                "codigo_cargo": "9352",
                "descricao_completa": "SUPERVISOR ESCOLAR",
                "descricao_eol": "SUPERVISOR ESCOLAR",
                "descricao_resumida": "Supervisor Escolar",
                "grupamento": CargoBase.Grupamento.GESTORES_EDUCACAO,
                "situacao_funcional": CargoBase.SituacaoFuncional.EFETIVO,
                "modulo": {"turmas": [_faixa(1, 10, 2)]},
            }
        )

    assert not CargoBase.objects.filter(codigo_cargo="9352").exists()


@pytest.mark.django_db
def test_atualizar_sem_modulo_mantem_o_modulo():
    cargo = criar_cargo_base()
    ModuloCargoService.salvar(cargo, {"turmas": [_faixa(1, 10, 2)]})

    CargoBaseService.atualizar(cargo, {"descricao_resumida": "Outra"})

    assert ModuloFaixa.objects.filter(cargo_base=cargo).count() == 1


@pytest.mark.django_db
def test_atualizar_nao_altera_cargo_quando_o_modulo_falha(monkeypatch):
    cargo = criar_cargo_base(descricao_resumida="Original")

    def falhar(*_args, **_kwargs):
        raise RuntimeError("falha ao gravar o módulo")

    monkeypatch.setattr(ModuloCargoService, "salvar", falhar)

    with pytest.raises(RuntimeError):
        CargoBaseService.atualizar(
            cargo,
            {
                "descricao_resumida": "Alterada",
                "modulo": {"turmas": [_faixa(1, 10, 2)]},
            },
        )

    cargo.refresh_from_db()
    assert cargo.descricao_resumida == "Original"
