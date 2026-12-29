"""Serializadores de remetente.

Define o payload de leitura da listagem e da consulta de remetentes, com
os dados vigentes hoje, o payload da edição e as linhas do histórico de
alterações.
"""

from typing import Any

from django.utils import timezone
from rest_framework import serializers

from apps.gestao.models.remetente import Remetente, RemetenteVersao
from apps.gestao.services.remetente_service import RemetenteService


class RemetenteReadSerializer(serializers.ModelSerializer):
    """Serializador de leitura para remetente.

    Os campos editáveis trazem os valores vigentes hoje, que podem vir de
    uma versão gravada na edição.
    """

    tipo_display = serializers.CharField(
        source="get_tipo_display", read_only=True
    )

    class Meta:
        model = Remetente
        fields = [
            "id",
            "tipo",
            "tipo_display",
            *Remetente.CAMPOS_EDITAVEIS,
            "criado_em",
            "atualizado_em",
        ]

    def to_representation(self, instance: Remetente) -> dict[str, Any]:
        """Substitui os campos editáveis pelos valores vigentes hoje.

        Args:
            instance: Remetente serializado.

        Returns:
            dict: Payload do remetente.

        """
        data = super().to_representation(instance)
        data.update(RemetenteService.dados_vigentes(instance))
        return data


class RemetenteWriteSerializer(serializers.ModelSerializer):
    """Serializador da edição de remetente.

    O período de vigência é opcional: sem ele, a alteração vale por tempo
    indeterminado; com ele, os dados voltam aos anteriores após a data
    final. O motivo (lista de impedimentos da designação) só é aceito junto
    com o período.
    """

    data_inicio = serializers.DateField(required=False, allow_null=True)
    data_fim = serializers.DateField(required=False, allow_null=True)

    class Meta:
        model = RemetenteVersao
        fields = [
            *Remetente.CAMPOS_EDITAVEIS,
            "data_inicio",
            "data_fim",
            "motivo",
        ]

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        """Valida o período de vigência.

        Args:
            attrs: Dados enviados.

        Returns:
            dict: Dados validados.

        Raises:
            ValidationError: Período incompleto, invertido ou já encerrado,
                ou motivo sem período.

        """
        data_inicio = attrs.get("data_inicio")
        data_fim = attrs.get("data_fim")

        if attrs.get("motivo") and not (data_inicio or data_fim):
            raise serializers.ValidationError(
                {"motivo": "Informe o período de vigência do motivo."}
            )

        if bool(data_inicio) != bool(data_fim):
            raise serializers.ValidationError(
                {
                    "data_fim" if data_inicio else "data_inicio": (
                        "Informe a data inicial e a data final do período "
                        "de vigência."
                    )
                }
            )

        if data_inicio and data_fim:
            if data_fim < data_inicio:
                raise serializers.ValidationError(
                    {
                        "data_fim": (
                            "A data final deve ser igual ou posterior à "
                            "data inicial."
                        )
                    }
                )
            if data_fim < timezone.localdate():
                raise serializers.ValidationError(
                    {"data_fim": "A data final não pode estar no passado."}
                )

        return attrs


class AlteracaoRemetenteSerializer(serializers.Serializer):
    """Linha do histórico de alterações do remetente."""

    data_alteracao = serializers.DateTimeField(read_only=True)
    alteracao = serializers.CharField(read_only=True)
    detalhe = serializers.CharField(read_only=True, allow_null=True)
    responsavel = serializers.CharField(read_only=True, allow_null=True)
