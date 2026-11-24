"""Testes dos modelos do módulo do cargo."""

import pytest
from django.db import IntegrityError

from apps.gestao.__tests__.factories import criar_cargo_base
from apps.gestao.models.modulo_cargo import ModuloFaixa, ModuloTipoUe


@pytest.mark.django_db
def test_cargo_aceita_varias_faixas_por_criterio():
    cargo = criar_cargo_base()

    ModuloFaixa.objects.create(
        cargo_base=cargo,
        criterio=ModuloFaixa.Criterio.TURMAS,
        valor_inicial=1,
        valor_final=10,
        valor_modulo=2,
    )
    ModuloFaixa.objects.create(
        cargo_base=cargo,
        criterio=ModuloFaixa.Criterio.TURMAS,
        valor_inicial=11,
        valor_final=20,
        valor_modulo=3,
    )

    assert cargo.modulo_faixas.count() == 2


@pytest.mark.django_db
def test_faixa_str_descreve_criterio_limites_e_valor():
    faixa = ModuloFaixa(
        criterio=ModuloFaixa.Criterio.TURNOS_NOTURNOS,
        valor_inicial=1,
        valor_final=10,
        valor_modulo=2,
    )

    assert str(faixa) == "Turnos noturnos: 1 a 10 = 2"


@pytest.mark.django_db
def test_banco_rejeita_faixa_com_final_menor_que_inicial():
    with pytest.raises(IntegrityError):
        ModuloFaixa.objects.create(
            cargo_base=criar_cargo_base(),
            criterio=ModuloFaixa.Criterio.TURMAS,
            valor_inicial=10,
            valor_final=5,
            valor_modulo=2,
        )


@pytest.mark.django_db
def test_cargo_aceita_varias_configuracoes_por_tipo_de_ue():
    cargo = criar_cargo_base()

    primeira = ModuloTipoUe.objects.create(
        cargo_base=cargo, tipos_ue=["EMEF", "EMEI"], valor_modulo=2
    )
    ModuloTipoUe.objects.create(
        cargo_base=cargo, tipos_ue=["CEI DIRET"], valor_modulo=1
    )

    assert cargo.modulo_tipos_ue.count() == 2
    primeira.refresh_from_db()
    assert primeira.tipos_ue == ["EMEF", "EMEI"]
    assert str(primeira) == f"{cargo.pk} - módulo 2"


@pytest.mark.django_db
def test_excluir_cargo_exclui_o_modulo():
    cargo = criar_cargo_base()
    ModuloFaixa.objects.create(
        cargo_base=cargo,
        criterio=ModuloFaixa.Criterio.DRE,
        valor_inicial=1,
        valor_final=2,
        valor_modulo=1,
    )
    ModuloTipoUe.objects.create(
        cargo_base=cargo, tipos_ue=["EMEF"], valor_modulo=1
    )

    cargo.delete()

    assert not ModuloFaixa.objects.exists()
    assert not ModuloTipoUe.objects.exists()
