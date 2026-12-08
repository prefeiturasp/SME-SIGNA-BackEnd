"""Serializadores de cargo base.

Define os payloads de leitura e escrita para o cadastro e a consulta de
cargos base.
"""

import logging
from typing import Any

import environ
from rest_framework import serializers

from apps.gestao.api.serializers.modulo_cargo_serializer import (
    ModuloCargoField,
    ModuloCargoSerializer,
)
from apps.gestao.models.cargo_base import CargoBase
from apps.gestao.services.cargo_base_service import CargoBaseService
from apps.gestao.services.modulo_cargo_service import ModuloCargoService

env = environ.Env()


MSG_LICENCA_OBRIGATORIO = (
    "É necessário informar uma quantidade máxima de dias de licença válida."
)
MSG_LICENCA_INVALIDO = (
    "Quantidade máxima de dias de licença não informada ou inválida"
)
MSG_LICENCA_ZERADA = (
    "Quantidade máxima de dias de licença deve ser maior que zero"
)

MSG_DATA_FINAL_DO_PERIODO_OBRIGATORIO = (
    "É necessário informar uma data final do período válida "
    "quando o período de fechamento estiver ativo."
)
MSG_DATA_FINAL_DO_PERIODO_INVALIDO = (
    "Data final do período não informada ou inválida"
)

MSG_QUANTIDADE_MAXIMA_DE_DIAS_OBRIGATORIO = (
    "É necessário informar o valor de pesquisar licenças no SIGPEC "
    "quando a quantidade máxima de dias de licença for informada."
)

MSG_PERIODO_FECHADO_OBRIGATORIO = (
    "É necessário informar o valor do período fechado "
    "quando a data final do período for informada."
)
MSG_PERIODO_FECHADO_INVALIDO = (
    "Valor do período fechado não informado ou inválido"
)
logger = logging.getLogger(__name__)


def validate_quantidade_maxima_de_dias_de_licenca(
    attrs: dict, instance: CargoBase | None = None
) -> dict:
    """Valida quantidade máxima de dias de licença.

    Args:
        attrs: Dicionário com os dados validados do cargo base.
        instance: Instância existente do cargo base, quando em atualização.

    Returns:
        True: Se os dados são válidos.
        Exception: Se os dados não são válidos.

    """
    pesquisar_licencas_no_sigpec = attrs.get(
        "pesquisar_licencas_no_sigpec",
        getattr(instance, "pesquisar_licencas_no_sigpec", None),
    )
    quantidade_maxima_de_dias_de_licenca = attrs.get(
        "quantidade_maxima_de_dias_de_licenca",
        getattr(instance, "quantidade_maxima_de_dias_de_licenca", None),
    )

    if (
        pesquisar_licencas_no_sigpec
        and quantidade_maxima_de_dias_de_licenca == 0
    ):
        logger.warning(MSG_LICENCA_INVALIDO)
        raise serializers.ValidationError(
            {"quantidade_maxima_de_dias_de_licenca": MSG_LICENCA_ZERADA}
        )

    if (
        pesquisar_licencas_no_sigpec
        and not quantidade_maxima_de_dias_de_licenca
    ):
        logger.warning(MSG_LICENCA_INVALIDO)
        raise serializers.ValidationError(
            {"quantidade_maxima_de_dias_de_licenca": MSG_LICENCA_OBRIGATORIO}
        )

    if (
        quantidade_maxima_de_dias_de_licenca
        and not pesquisar_licencas_no_sigpec
    ):
        logger.warning(MSG_LICENCA_INVALIDO)
        raise serializers.ValidationError(
            {
                "quantidade_maxima_de_dias_de_licenca": (
                    MSG_QUANTIDADE_MAXIMA_DE_DIAS_OBRIGATORIO
                )
            }
        )

    return attrs


def validate_data_final_do_periodo(
    attrs: dict, instance: CargoBase | None = None
) -> dict:
    """Valida data final do período.

    Args:
        attrs: Dicionário com os dados validados do cargo base.
        instance: Instância existente do cargo base, quando em atualização.

    Returns:
        True: Se os dados são válidos.
        Exception: Se os dados não são válidos.

    """
    possui_periodo_fechado = attrs.get(
        "possui_periodo_fechado",
        getattr(instance, "possui_periodo_fechado", None),
    )
    data_fim_periodo = attrs.get(
        "data_fim_periodo",
        getattr(instance, "data_fim_periodo", None),
    )

    if possui_periodo_fechado and not data_fim_periodo:
        logger.warning(MSG_DATA_FINAL_DO_PERIODO_INVALIDO)
        raise serializers.ValidationError(
            {"data_fim_periodo": MSG_DATA_FINAL_DO_PERIODO_OBRIGATORIO}
        )

    if data_fim_periodo and not possui_periodo_fechado:
        logger.warning(MSG_PERIODO_FECHADO_INVALIDO)
        raise serializers.ValidationError(
            {"possui_periodo_fechado": MSG_PERIODO_FECHADO_OBRIGATORIO}
        )

    return attrs


class CargoBaseReadSerializer(serializers.ModelSerializer):
    """Serializador de leitura para cargo base."""

    grupamento_display = serializers.CharField(
        source="get_grupamento_display", read_only=True
    )
    situacao_funcional_display = serializers.CharField(
        source="get_situacao_funcional_display", read_only=True
    )
    status_display = serializers.CharField(
        source="get_status_display", read_only=True
    )

    class Meta:
        model = CargoBase
        fields = [
            "id",
            "codigo_cargo",
            "descricao_completa",
            "descricao_eol",
            "descricao_resumida",
            "provimento",
            "grupamento",
            "grupamento_display",
            "situacao_funcional",
            "situacao_funcional_display",
            "status",
            "status_display",
            "utilizado_para_funcoes",
            "utilizado_para_designacoes",
            "utilizado_para_ste",
            "utilizado_para_permutas",
            "cargo_base_ficticio",
            "testar_laudo",
            "pesquisar_licencas_no_sigpec",
            "quantidade_maxima_de_dias_de_licenca",
            "permite_substituicao",
            "possui_periodo_fechado",
            "data_fim_periodo",
            "criado_em",
        ]


class CargoBaseDetailSerializer(CargoBaseReadSerializer):
    """Serializador de leitura do cargo base com o módulo do cargo.

    Usado na consulta individual e nas respostas de cadastro e edição. A
    listagem continua com ``CargoBaseReadSerializer``, sem o módulo.
    """

    modulo = serializers.SerializerMethodField()

    class Meta(CargoBaseReadSerializer.Meta):
        fields = [*CargoBaseReadSerializer.Meta.fields, "modulo"]

    def get_modulo(self, obj: CargoBase) -> dict[str, Any]:
        """Retorna o módulo do cargo no formato da API.

        Args:
            obj: Cargo base serializado.

        Returns:
            dict: Faixas agrupadas por critério e configurações por tipo
            de UE.

        """
        return ModuloCargoSerializer(ModuloCargoService.obter(obj)).data


class CargoBaseWriteSerializer(serializers.ModelSerializer):
    """Serializador de escrita para cadastro de cargo base.

    O módulo do cargo (passo 3 do cadastro) é obrigatório e é gravado na
    mesma transação do cargo base.
    """

    modulo = ModuloCargoField()

    class Meta:
        model = CargoBase
        fields = [
            "codigo_cargo",
            "descricao_completa",
            "descricao_eol",
            "descricao_resumida",
            "provimento",
            "grupamento",
            "situacao_funcional",
            "status",
            "utilizado_para_funcoes",
            "utilizado_para_designacoes",
            "utilizado_para_ste",
            "utilizado_para_permutas",
            "cargo_base_ficticio",
            "testar_laudo",
            "pesquisar_licencas_no_sigpec",
            "quantidade_maxima_de_dias_de_licenca",
            "permite_substituicao",
            "possui_periodo_fechado",
            "data_fim_periodo",
            "modulo",
        ]
        extra_kwargs = {
            "status": {"required": False},
            "utilizado_para_funcoes": {"required": False},
            "utilizado_para_designacoes": {"required": False},
            "utilizado_para_ste": {"required": False},
            "utilizado_para_permutas": {"required": False},
            "cargo_base_ficticio": {"required": False},
            "testar_laudo": {"required": False},
            "pesquisar_licencas_no_sigpec": {"required": False},
            "quantidade_maxima_de_dias_de_licenca": {"required": False},
            "permite_substituicao": {"required": False},
            "possui_periodo_fechado": {"required": False},
            "data_fim_periodo": {"required": False},
        }

    def validate(self, attrs: dict) -> dict:
        """Valida os dados de um cargo base.

        Args:
            attrs: Dicionário com os dados validados do cargo base.

        Returns:
            True: Se os dados são válidos.
            Exception: Se os dados não são válidos.

        """
        response_quantidade_maxima_de_dias_de_licenca = (
            validate_quantidade_maxima_de_dias_de_licenca(attrs, self.instance)
        )
        response_data_final_do_periodo = validate_data_final_do_periodo(
            attrs, self.instance
        )

        return (
            response_quantidade_maxima_de_dias_de_licenca
            and response_data_final_do_periodo
        )

    def create(self, validated_data: dict) -> CargoBase:
        """Cria o cargo base e o módulo pelo serviço, em uma transação.

        Args:
            validated_data: Dados validados, incluindo ``modulo``.

        Returns:
            CargoBase: Cargo base criado.

        """
        return CargoBaseService.criar(validated_data)


class CargoBaseUpdateSerializer(serializers.ModelSerializer):
    """Serializador de atualização para cargo base.

    Não expõe `codigo_cargo` e `descricao_eol`, pois são dados de origem
    vindos do EOL e não podem ser alterados após o cadastro.

    O módulo é opcional na edição: quando enviado, substitui todo o módulo
    do cargo; quando omitido, o módulo atual é mantido.
    """

    modulo = ModuloCargoField(required=False)

    class Meta:
        model = CargoBase
        fields = [
            "descricao_completa",
            "descricao_resumida",
            "provimento",
            "grupamento",
            "situacao_funcional",
            "status",
            "utilizado_para_funcoes",
            "utilizado_para_designacoes",
            "utilizado_para_ste",
            "utilizado_para_permutas",
            "cargo_base_ficticio",
            "testar_laudo",
            "pesquisar_licencas_no_sigpec",
            "quantidade_maxima_de_dias_de_licenca",
            "permite_substituicao",
            "possui_periodo_fechado",
            "data_fim_periodo",
            "modulo",
        ]

    def validate(self, attrs: dict) -> dict:
        """Valida os dados de um cargo base.

        Args:
            attrs: Dicionário com os dados validados do cargo base.

        Returns:
            True: Se os dados são válidos.
            Exception: Se os dados não são válidos.

        """
        response_quantidade_maxima_de_dias_de_licenca = (
            validate_quantidade_maxima_de_dias_de_licenca(attrs, self.instance)
        )
        response_data_final_do_periodo = validate_data_final_do_periodo(
            attrs, self.instance
        )

        return (
            response_quantidade_maxima_de_dias_de_licenca
            and response_data_final_do_periodo
        )

    def update(self, instance: CargoBase, validated_data: dict) -> CargoBase:
        """Atualiza o cargo base e, se enviado, o módulo pelo serviço.

        Args:
            instance: Cargo base a ser atualizado.
            validated_data: Dados validados, opcionalmente com ``modulo``.

        Returns:
            CargoBase: Cargo base atualizado.

        """
        return CargoBaseService.atualizar(instance, validated_data)
