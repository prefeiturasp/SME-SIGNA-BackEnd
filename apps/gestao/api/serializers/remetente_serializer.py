"""Serializadores de remetente.

Define o payload de leitura da listagem e da consulta de remetentes.
"""

from rest_framework import serializers

from apps.gestao.models.remetente import Remetente


class RemetenteReadSerializer(serializers.ModelSerializer):
    """Serializador de leitura para remetente."""

    tipo_display = serializers.CharField(
        source="get_tipo_display", read_only=True
    )

    class Meta:
        model = Remetente
        fields = [
            "id",
            "tipo",
            "tipo_display",
            "cargo",
            "orgao",
            "nome_assinante",
            "criado_em",
            "atualizado_em",
        ]
