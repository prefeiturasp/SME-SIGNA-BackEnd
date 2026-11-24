"""Serializadores do módulo do cargo base.

O mesmo formato é usado para gravar (cadastro e edição do cargo base) e
para consultar o módulo:

    {
        "turmas": [{"valor_inicial": 1, "valor_final": 10,
                    "valor_modulo": 2}],
        "turnos_diurnos": [...],
        "turnos_vespertinos": [...],
        "turnos_noturnos": [...],
        "dre": [...],
        "tipos_unidade_educacional": [
            {"tipos_ue": ["EMEF", "CEI DIRET"], "valor_modulo": 2}
        ]
    }

Os erros de uma linha vêm na posição dela, por exemplo
``modulo.turmas[1].valor_final``, para o front destacar o campo certo.
"""

from typing import Any

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers
from rest_framework.exceptions import ErrorDetail

from apps.gestao.services.modulo_cargo_service import (
    CAMPO_TIPOS_UE,
    CAMPOS_FAIXA_POR_CRITERIO,
    TIPOS_UE,
)

# Limite do PositiveSmallIntegerField usado no banco.
VALOR_MAXIMO = 32767

MSG_CAMPO_OBRIGATORIO = "Este campo é obrigatório."
MSG_VALOR_INVALIDO = "Informe um número inteiro."
MSG_VALOR_NEGATIVO = "O valor não pode ser negativo."
MSG_VALOR_MAXIMO = f"O valor deve ser no máximo {VALOR_MAXIMO}."
MSG_ATE_MENOR_QUE_DE = 'O valor "Até" deve ser maior ou igual ao valor "De".'
MSG_FAIXA_SOBREPOSTA = (
    "A faixa de {de} a {ate} se sobrepõe à faixa de {outro_de} a "
    "{outro_ate}."
)
MSG_TIPOS_UE_OBRIGATORIO = "Selecione ao menos um tipo de UE."
MSG_TIPO_UE_INEXISTENTE = 'O tipo de UE "{input}" não existe.'
MSG_TIPO_UE_REPETIDO = (
    'O tipo de UE "{codigo}" já foi informado em outra configuração.'
)
MSG_MODULO_OBRIGATORIO = (
    "Informe ao menos uma faixa ou uma configuração por tipo de UE no "
    "módulo do cargo."
)

CODIGO_FAIXA_INVALIDA = "faixa_invalida"
CODIGO_FAIXA_SOBREPOSTA = "faixa_sobreposta"
CODIGO_TIPO_UE_REPETIDO = "tipo_ue_repetido"
CODIGO_MODULO_OBRIGATORIO = "modulo_obrigatorio"


def _campo_inteiro() -> serializers.IntegerField:
    """Cria o campo inteiro não negativo usado em De, Até e módulo."""
    return serializers.IntegerField(
        min_value=0,
        max_value=VALOR_MAXIMO,
        error_messages={
            "required": MSG_CAMPO_OBRIGATORIO,
            "null": MSG_CAMPO_OBRIGATORIO,
            "invalid": MSG_VALOR_INVALIDO,
            "max_string_length": MSG_VALOR_MAXIMO,
            "min_value": MSG_VALOR_NEGATIVO,
            "max_value": MSG_VALOR_MAXIMO,
        },
    )


class FaixaModuloSerializer(serializers.Serializer):
    """Uma faixa ("De", "Até" e "Valor do módulo") de um critério."""

    valor_inicial = _campo_inteiro()
    valor_final = _campo_inteiro()
    valor_modulo = _campo_inteiro()

    def validate(self, attrs: dict) -> dict:
        """Garante que "Até" não seja menor que "De".

        Args:
            attrs: Dados validados da faixa.

        Returns:
            dict: Os mesmos dados.

        Raises:
            ValidationError: Se ``valor_final`` for menor que
            ``valor_inicial``.

        """
        if attrs["valor_final"] < attrs["valor_inicial"]:
            raise serializers.ValidationError(
                {"valor_final": [MSG_ATE_MENOR_QUE_DE]},
                code=CODIGO_FAIXA_INVALIDA,
            )
        return attrs


class ModuloTipoUeSerializer(serializers.Serializer):
    """Configuração que agrupa tipos de UE com o mesmo valor do módulo."""

    tipos_ue = serializers.ListField(
        child=serializers.ChoiceField(
            choices=TIPOS_UE,
            error_messages={"invalid_choice": MSG_TIPO_UE_INEXISTENTE},
        ),
        allow_empty=False,
        error_messages={
            "required": MSG_TIPOS_UE_OBRIGATORIO,
            "null": MSG_TIPOS_UE_OBRIGATORIO,
            "empty": MSG_TIPOS_UE_OBRIGATORIO,
            "not_a_list": MSG_TIPOS_UE_OBRIGATORIO,
        },
    )
    valor_modulo = _campo_inteiro()


def _validar_sobreposicao(faixas: list[dict]) -> list[dict]:
    """Aponta as faixas que se sobrepõem a outra do mesmo critério.

    Os limites são inclusivos: 1 a 10 e 11 a 20 não se sobrepõem, mas
    1 a 10 e 10 a 20 sim. O erro fica na faixa que começa depois.

    Args:
        faixas: Faixas validadas de um critério, na ordem enviada.

    Returns:
        list[dict]: Erros por posição (``{}`` para faixa sem erro), ou
        lista vazia se não houver sobreposição.

    """
    erros: list[dict] = [{} for _ in faixas]
    ordem = sorted(
        range(len(faixas)),
        key=lambda i: (faixas[i]["valor_inicial"], faixas[i]["valor_final"]),
    )

    anterior: int | None = None
    for indice in ordem:
        faixa = faixas[indice]
        if (
            anterior is not None
            and faixa["valor_inicial"] <= faixas[anterior]["valor_final"]
        ):
            erros[indice] = {
                "valor_inicial": [
                    ErrorDetail(
                        MSG_FAIXA_SOBREPOSTA.format(
                            de=faixa["valor_inicial"],
                            ate=faixa["valor_final"],
                            outro_de=faixas[anterior]["valor_inicial"],
                            outro_ate=faixas[anterior]["valor_final"],
                        ),
                        code=CODIGO_FAIXA_SOBREPOSTA,
                    )
                ]
            }
        if (
            anterior is None
            or faixa["valor_final"] > faixas[anterior]["valor_final"]
        ):
            anterior = indice

    return erros if any(erros) else []


def _validar_tipos_ue_repetidos(configuracoes: list[dict]) -> list[dict]:
    """Aponta tipos de UE presentes em mais de uma configuração.

    A primeira ocorrência é mantida; o erro fica nas seguintes.

    Args:
        configuracoes: Configurações por tipo de UE validadas.

    Returns:
        list[dict]: Erros por posição (``{}`` para configuração sem erro),
        ou lista vazia se não houver repetição.

    """
    erros: list[dict] = [{} for _ in configuracoes]
    vistos: set[str] = set()

    for indice, configuracao in enumerate(configuracoes):
        repetidos: list[str] = []
        for tipo in configuracao["tipos_ue"]:
            if tipo in vistos:
                repetidos.append(tipo)
            vistos.add(tipo)
        if repetidos:
            erros[indice] = {
                "tipos_ue": [
                    ErrorDetail(
                        MSG_TIPO_UE_REPETIDO.format(codigo=codigo),
                        code=CODIGO_TIPO_UE_REPETIDO,
                    )
                    for codigo in dict.fromkeys(repetidos)
                ]
            }

    return erros if any(erros) else []


class ModuloCargoSerializer(serializers.Serializer):
    """Módulo completo do cargo base: faixas por critério e tipos de UE."""

    turmas = FaixaModuloSerializer(many=True, required=False)
    turnos_diurnos = FaixaModuloSerializer(many=True, required=False)
    turnos_vespertinos = FaixaModuloSerializer(many=True, required=False)
    turnos_noturnos = FaixaModuloSerializer(many=True, required=False)
    dre = FaixaModuloSerializer(many=True, required=False)
    tipos_unidade_educacional = ModuloTipoUeSerializer(
        many=True, required=False
    )

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        """Valida as regras que envolvem mais de uma linha do módulo.

        Args:
            attrs: Dados validados do módulo.

        Returns:
            dict: Os mesmos dados.

        Raises:
            ValidationError: Se o módulo estiver vazio, se houver faixas
            sobrepostas no mesmo critério ou tipo de UE repetido.

        """
        if not any(attrs.values()):
            raise serializers.ValidationError(
                MSG_MODULO_OBRIGATORIO, code=CODIGO_MODULO_OBRIGATORIO
            )

        erros: dict[str, list[dict]] = {}

        for campo in CAMPOS_FAIXA_POR_CRITERIO:
            erros_faixas = _validar_sobreposicao(attrs.get(campo, []))
            if erros_faixas:
                erros[campo] = erros_faixas

        erros_tipos = _validar_tipos_ue_repetidos(
            attrs.get(CAMPO_TIPOS_UE, [])
        )
        if erros_tipos:
            erros[CAMPO_TIPOS_UE] = erros_tipos

        if erros:
            raise serializers.ValidationError(erros)

        return attrs


@extend_schema_field(ModuloCargoSerializer)
class ModuloCargoField(serializers.Field):
    """Campo ``modulo`` do cadastro e da edição do cargo base.

    Valida o módulo com um ``ModuloCargoSerializer`` próprio, que é o root
    da sua validação. Assim o ``partial=True`` do PATCH do cargo base não
    chega às linhas do módulo: como o módulo enviado substitui o anterior
    por inteiro, cada linha precisa vir completa, inclusive no PATCH.
    """

    def to_internal_value(self, data: Any) -> dict[str, Any]:
        """Valida o módulo completo, sem herdar o ``partial`` do pai.

        Args:
            data: Módulo enviado na requisição.

        Returns:
            dict: Dados validados do módulo.

        Raises:
            ValidationError: Com os erros do módulo, na mesma estrutura
            de ``ModuloCargoSerializer``.

        """
        serializer = ModuloCargoSerializer(data=data)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data

    def to_representation(self, value: dict[str, Any]) -> dict[str, Any]:
        """Representa o módulo no formato da API.

        Args:
            value: Módulo no formato de ``ModuloCargoService.obter``.

        Returns:
            dict: Módulo serializado.

        """
        return ModuloCargoSerializer(value).data
