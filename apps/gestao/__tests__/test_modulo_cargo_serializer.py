"""Testes das validações do módulo do cargo (ModuloCargoSerializer)."""

import pytest

from apps.gestao.__tests__.factories import criar_cargo_base, payload_modulo
from apps.gestao.api.serializers.cargo_base_serializer import (
    CargoBaseUpdateSerializer,
)
from apps.gestao.api.serializers.modulo_cargo_serializer import (
    CODIGO_FAIXA_INVALIDA,
    CODIGO_FAIXA_SOBREPOSTA,
    CODIGO_MODULO_OBRIGATORIO,
    CODIGO_TIPO_UE_REPETIDO,
    MSG_ATE_MENOR_QUE_DE,
    MSG_CAMPO_OBRIGATORIO,
    MSG_MODULO_OBRIGATORIO,
    MSG_TIPOS_UE_OBRIGATORIO,
    MSG_VALOR_INVALIDO,
    MSG_VALOR_MAXIMO,
    MSG_VALOR_NEGATIVO,
    ModuloCargoField,
    ModuloCargoSerializer,
)
from apps.gestao.services.modulo_cargo_service import ModuloCargoService


def _faixa(de=1, ate=10, modulo=2) -> dict:
    return {"valor_inicial": de, "valor_final": ate, "valor_modulo": modulo}


def _validar(dados: dict) -> ModuloCargoSerializer:
    serializer = ModuloCargoSerializer(data=dados)
    serializer.is_valid()
    return serializer


@pytest.mark.django_db
def test_modulo_valido():
    serializer = _validar(payload_modulo())

    assert not serializer.errors
    tipos = serializer.validated_data["tipos_unidade_educacional"][0]
    assert tipos["tipos_ue"] == ["EMEF", "EMEI"]


@pytest.mark.django_db
@pytest.mark.parametrize(
    "campo",
    ["turmas", "turnos_diurnos", "turnos_vespertinos", "turnos_noturnos"]
    + ["dre"],
)
def test_aceita_faixas_de_qualquer_criterio(campo):
    serializer = _validar({campo: [_faixa()]})

    assert not serializer.errors


@pytest.mark.django_db
def test_aceita_so_tipos_de_ue():
    serializer = _validar(
        {
            "tipos_unidade_educacional": [
                {"tipos_ue": ["CEI DIRET"], "valor_modulo": 1}
            ]
        }
    )

    assert not serializer.errors


@pytest.mark.django_db
@pytest.mark.parametrize(
    "dados",
    [
        {},
        {"turmas": []},
        payload_modulo(turmas=[], tipos_unidade_educacional=[]),
    ],
)
def test_rejeita_modulo_vazio(dados):
    serializer = _validar(dados)

    assert serializer.errors["non_field_errors"] == [MSG_MODULO_OBRIGATORIO]
    assert (
        serializer.errors["non_field_errors"][0].code
        == CODIGO_MODULO_OBRIGATORIO
    )


@pytest.mark.django_db
@pytest.mark.parametrize("campo", ["valor_inicial", "valor_final"])
def test_rejeita_faixa_sem_campo(campo):
    faixa = _faixa()
    del faixa[campo]

    serializer = _validar({"turmas": [_faixa(20, 30), faixa]})

    assert serializer.errors["turmas"][0] == {}
    assert serializer.errors["turmas"][1][campo] == [MSG_CAMPO_OBRIGATORIO]


@pytest.mark.django_db
def test_rejeita_faixa_sem_valor_do_modulo():
    serializer = _validar({"dre": [_faixa(modulo=None)]})

    assert serializer.errors["dre"][0]["valor_modulo"] == [
        MSG_CAMPO_OBRIGATORIO
    ]


@pytest.mark.django_db
@pytest.mark.parametrize("valor", ["abc", "1.5", 2.5, True, ""])
def test_rejeita_valor_nao_numerico(valor):
    serializer = _validar({"turmas": [_faixa(de=valor)]})

    erro = serializer.errors["turmas"][0]["valor_inicial"]
    assert erro in ([MSG_VALOR_INVALIDO], [MSG_CAMPO_OBRIGATORIO])


@pytest.mark.django_db
def test_aceita_numero_em_texto():
    serializer = _validar({"turmas": [_faixa(de="1", ate="10")]})

    assert not serializer.errors
    assert serializer.validated_data["turmas"][0]["valor_final"] == 10


@pytest.mark.django_db
@pytest.mark.parametrize(
    "campo", ["valor_inicial", "valor_final", "valor_modulo"]
)
def test_rejeita_valor_negativo(campo):
    faixa = _faixa(de=0)
    faixa[campo] = -1

    serializer = _validar({"turmas": [faixa]})

    assert serializer.errors["turmas"][0][campo] == [MSG_VALOR_NEGATIVO]


@pytest.mark.django_db
def test_aceita_zero():
    serializer = _validar({"turnos_noturnos": [_faixa(0, 0, 0)]})

    assert not serializer.errors


@pytest.mark.django_db
def test_rejeita_valor_acima_do_limite():
    serializer = _validar({"turmas": [_faixa(ate=40000)]})

    assert serializer.errors["turmas"][0]["valor_final"] == [MSG_VALOR_MAXIMO]


@pytest.mark.django_db
def test_rejeita_ate_menor_que_de():
    serializer = _validar({"turmas": [_faixa(de=10, ate=5)]})

    erro = serializer.errors["turmas"][0]["valor_final"]
    assert erro == [MSG_ATE_MENOR_QUE_DE]
    assert erro[0].code == CODIGO_FAIXA_INVALIDA


@pytest.mark.django_db
def test_aceita_ate_igual_a_de():
    serializer = _validar({"turmas": [_faixa(de=5, ate=5)]})

    assert not serializer.errors


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("faixas", "indice_com_erro"),
    [
        # Limite inclusivo: o 10 está nas duas faixas.
        ([_faixa(1, 10), _faixa(10, 20)], 1),
        # Faixa contida em outra.
        ([_faixa(1, 30), _faixa(5, 10)], 1),
        # Enviadas fora de ordem: o erro fica na que começa depois.
        ([_faixa(15, 25), _faixa(1, 20)], 0),
        # Iguais.
        ([_faixa(1, 10), _faixa(1, 10)], 1),
    ],
)
def test_rejeita_faixas_sobrepostas(faixas, indice_com_erro):
    serializer = _validar({"turmas": faixas})

    erros = serializer.errors["turmas"]
    assert erros[1 - indice_com_erro] == {}
    erro = erros[indice_com_erro]["valor_inicial"][0]
    assert erro.code == CODIGO_FAIXA_SOBREPOSTA
    assert "se sobrepõe" in erro


@pytest.mark.django_db
def test_sobreposicao_aponta_a_faixa_mais_longa_anterior():
    serializer = _validar(
        {"turmas": [_faixa(1, 30), _faixa(5, 10), _faixa(20, 40)]}
    )

    erros = serializer.errors["turmas"]
    assert erros[0] == {}
    assert erros[1]["valor_inicial"] == [
        "A faixa de 5 a 10 se sobrepõe à faixa de 1 a 30."
    ]
    assert erros[2]["valor_inicial"] == [
        "A faixa de 20 a 40 se sobrepõe à faixa de 1 a 30."
    ]


@pytest.mark.django_db
def test_aceita_faixas_vizinhas_e_com_intervalo():
    serializer = _validar(
        {"turmas": [_faixa(1, 10), _faixa(11, 20), _faixa(30, 40)]}
    )

    assert not serializer.errors


@pytest.mark.django_db
def test_aceita_mesma_faixa_em_criterios_diferentes():
    serializer = _validar(
        {"turmas": [_faixa(1, 10)], "turnos_diurnos": [_faixa(1, 10)]}
    )

    assert not serializer.errors


@pytest.mark.django_db
@pytest.mark.parametrize("tipos", [[], None])
def test_rejeita_configuracao_sem_tipo_de_ue(tipos):
    serializer = _validar(
        {"tipos_unidade_educacional": [{"tipos_ue": tipos, "valor_modulo": 2}]}
    )

    assert serializer.errors["tipos_unidade_educacional"][0]["tipos_ue"] == [
        MSG_TIPOS_UE_OBRIGATORIO
    ]


@pytest.mark.django_db
def test_rejeita_configuracao_sem_valor_do_modulo():
    serializer = _validar(
        {"tipos_unidade_educacional": [{"tipos_ue": ["EMEF"]}]}
    )

    assert serializer.errors["tipos_unidade_educacional"][0][
        "valor_modulo"
    ] == [MSG_CAMPO_OBRIGATORIO]


@pytest.mark.django_db
def test_rejeita_tipo_de_ue_inexistente():
    serializer = _validar(
        {
            "tipos_unidade_educacional": [
                {"tipos_ue": ["EMEF", "XPTO"], "valor_modulo": 2}
            ]
        }
    )

    assert serializer.errors["tipos_unidade_educacional"][0]["tipos_ue"] == {
        1: ['O tipo de UE "XPTO" não existe.']
    }


@pytest.mark.django_db
def test_rejeita_tipo_de_ue_em_mais_de_uma_configuracao():
    serializer = _validar(
        {
            "tipos_unidade_educacional": [
                {"tipos_ue": ["EMEF", "EMEI"], "valor_modulo": 2},
                {"tipos_ue": ["CEMEI"], "valor_modulo": 1},
                {"tipos_ue": ["EMEI", "CIEJA", "EMEF"], "valor_modulo": 3},
            ]
        }
    )

    erros = serializer.errors["tipos_unidade_educacional"]
    assert erros[0] == {}
    assert erros[1] == {}
    assert erros[2]["tipos_ue"] == [
        'O tipo de UE "EMEI" já foi informado em outra configuração.',
        'O tipo de UE "EMEF" já foi informado em outra configuração.',
    ]
    assert erros[2]["tipos_ue"][0].code == CODIGO_TIPO_UE_REPETIDO


@pytest.mark.django_db
def test_rejeita_tipo_de_ue_repetido_na_mesma_configuracao():
    serializer = _validar(
        {
            "tipos_unidade_educacional": [
                {"tipos_ue": ["EMEF", "EMEF"], "valor_modulo": 2}
            ]
        }
    )

    assert serializer.errors["tipos_unidade_educacional"][0]["tipos_ue"]


@pytest.mark.django_db
def test_retorna_sobreposicao_e_tipo_repetido_juntos():
    serializer = _validar(
        {
            "turmas": [_faixa(1, 10), _faixa(5, 15)],
            "dre": [_faixa(1, 2), _faixa(2, 3)],
            "tipos_unidade_educacional": [
                {"tipos_ue": ["EMEF"], "valor_modulo": 2},
                {"tipos_ue": ["EMEF"], "valor_modulo": 3},
            ],
        }
    )

    assert set(serializer.errors) == {
        "turmas",
        "dre",
        "tipos_unidade_educacional",
    }


@pytest.mark.django_db
def test_campo_modulo_ignora_partial_do_serializer_pai():
    cargo = criar_cargo_base()
    serializer = CargoBaseUpdateSerializer(
        cargo,
        data={"modulo": {"turmas": [{"valor_inicial": 1, "valor_final": 10}]}},
        partial=True,
    )

    assert not serializer.is_valid()
    assert serializer.errors["modulo"]["turmas"][0]["valor_modulo"] == [
        MSG_CAMPO_OBRIGATORIO
    ]


@pytest.mark.django_db
def test_campo_modulo_representa_no_formato_da_api():
    cargo = criar_cargo_base()
    ModuloCargoService.salvar(
        cargo, {"dre": [_faixa(1, 2, 1)], "tipos_unidade_educacional": []}
    )

    dados = ModuloCargoField().to_representation(
        ModuloCargoService.obter(cargo)
    )

    assert dados["dre"] == [_faixa(1, 2, 1)]
    assert dados["turmas"] == []
