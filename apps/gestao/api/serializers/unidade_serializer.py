"""Serializadores de unidade.

Define os payloads de leitura e escrita para a consulta e a edição do
cadastro de unidades com nome oficial.
"""

import re

from rest_framework import serializers
from rest_framework.validators import UniqueValidator

from apps.gestao.models.unidade import Unidade

MSG_EH_INVALIDO = "O código hierárquico (EH) deve ter 15 dígitos."
MSG_EH_REPETIDO = "Já existe uma unidade com este código hierárquico (EH)."
MSG_CODIGO_UE_INVALIDO = (
    "O código da UE deve ter apenas dígitos, opcionalmente com X no fim."
)
MSG_CODIGO_UE_REPETIDO = "Já existe uma unidade com este código da UE."

_CODIGO_UE = re.compile(r"^\d+[xX]?$")

CAMPOS_EDITAVEIS = [
    "nome",
    "codigo_hierarquico",
    "dre",
    "tipo_ue",
    "codigo_ue",
    "distrito",
    "artigo",
    "observacoes",
    "codigo_hierarquico_ate_2018",
]


class UnidadeReadSerializer(serializers.ModelSerializer):
    """Serializador de leitura para unidade."""

    class Meta:
        model = Unidade
        fields = ["id", *CAMPOS_EDITAVEIS, "criado_em", "atualizado_em"]


class UnidadeOpcoesFiltroSerializer(serializers.Serializer):
    """Opções de DRE e tipo da UE para o filtro da listagem."""

    dres = serializers.ListField(child=serializers.CharField())
    tipos_ue = serializers.ListField(child=serializers.CharField())


class UnidadeWriteSerializer(serializers.ModelSerializer):
    """Serializador de escrita para cadastro e edição de unidade."""

    class Meta:
        model = Unidade
        fields = CAMPOS_EDITAVEIS
        extra_kwargs = {
            "codigo_hierarquico": {
                "validators": [
                    UniqueValidator(
                        queryset=Unidade.objects.all(),
                        message=MSG_EH_REPETIDO,
                    )
                ]
            },
            # A unicidade (só quando preenchido) é checada em
            # `validate_codigo_ue`, com mensagem própria.
            "codigo_ue": {"required": False, "validators": []},
            "distrito": {"required": False},
            "observacoes": {"required": False},
            "codigo_hierarquico_ate_2018": {"required": False},
        }

    def validate_nome(self, valor: str) -> str:
        """Nome sem espaços repetidos."""
        return _sem_espacos_repetidos(valor)

    def validate_dre(self, valor: str) -> str:
        """DRE sem espaços repetidos."""
        return _sem_espacos_repetidos(valor)

    def validate_tipo_ue(self, valor: str) -> str:
        """Tipo da UE sem espaços repetidos."""
        return _sem_espacos_repetidos(valor)

    def validate_codigo_hierarquico(self, valor: str) -> str:
        """EH com exatamente 15 dígitos."""
        valor = valor.strip()
        if not (valor.isdecimal() and len(valor) == 15):
            raise serializers.ValidationError(MSG_EH_INVALIDO)
        return valor

    def validate_codigo_ue(self, valor: str) -> str:
        """Código da UE com dígitos e ``X`` opcional; único quando há."""
        valor = valor.strip()
        if not valor:
            return valor
        if not _CODIGO_UE.match(valor):
            raise serializers.ValidationError(MSG_CODIGO_UE_INVALIDO)
        repetidos = Unidade.objects.filter(codigo_ue=valor)
        if self.instance is not None:
            repetidos = repetidos.exclude(pk=self.instance.pk)
        if repetidos.exists():
            raise serializers.ValidationError(MSG_CODIGO_UE_REPETIDO)
        return valor


def _sem_espacos_repetidos(valor: str) -> str:
    return " ".join(valor.split())
