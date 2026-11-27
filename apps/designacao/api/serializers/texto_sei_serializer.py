"""Serializadores para pré-visualização do texto SEI.

Define o payload de entrada para gerar o texto de um ato a partir do
modelo de portaria vigente, e o payload de saída com o texto gerado.
"""

from rest_framework import serializers

from apps.designacao.models.ato_administrativo import AtoAdministrativo
from apps.gestao.models.modelo_portaria import ModeloPortaria


class TextoSeiPreviewRequestSerializer(serializers.Serializer):
    """Dados necessários para gerar a prévia do texto SEI de um ato."""

    tipo_portaria = serializers.ChoiceField(
        choices=AtoAdministrativo.Tipo.choices
    )
    tipo_ato_pai = serializers.ChoiceField(
        choices=AtoAdministrativo.Tipo.choices,
        required=False,
        allow_blank=True,
        default="",
    )
    tipo_cargo = serializers.ChoiceField(
        choices=ModeloPortaria.TipoCargo.choices
    )
    dados = serializers.DictField(
        child=serializers.CharField(allow_blank=True, allow_null=True),
        required=False,
        default=dict,
    )
    # Códigos das unidades, para trocar `UNIDADE_PROPONENTE` e `UNIDADE`
    # pelo nome oficial do cadastro de unidades. Opcionais: sem eles, ou
    # sem cadastro para o código, o texto usa o nome enviado em `dados`.
    codigo_hierarquico = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        help_text="EH da unidade proponente.",
    )
    ue = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        help_text=(
            "Código EOL da unidade proponente; usado quando o EH não "
            "está no cadastro."
        ),
    )
    # `UNIDADE` é o nome da UE do cargo base do indicado. Sem
    # `indicado_codigo_ue_cargo_base`, usa `indicado_codigo_ue_lotacao`,
    # mas só sem cargo sobreposto: com ele, a lotação é a do sobreposto.
    indicado_codigo_ue_cargo_base = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        help_text="Código EOL da UE do cargo base do indicado.",
    )
    indicado_codigo_ue_lotacao = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        help_text=(
            "Código EOL da UE de lotação do indicado (do cargo sobreposto, "
            "quando houver)."
        ),
    )
    indicado_possui_cargo_sobreposto = serializers.BooleanField(
        required=False, default=False
    )
    codigo_cargo = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        help_text=(
            "Código EOL do cargo a ser ocupado, para o `PROVIMENTO` do "
            "cadastro de cargos base."
        ),
    )


class TextoSeiPreviewResponseSerializer(serializers.Serializer):
    """Resposta com o modelo usado e o texto SEI gerado."""

    modelo_portaria_id = serializers.IntegerField()
    texto = serializers.CharField()
