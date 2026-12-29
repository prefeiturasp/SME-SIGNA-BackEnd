"""Serializers das linhas dos relatórios de designação e de cessação.

Cada linha traz as colunas obrigatórias e as opcionais do protótipo; a tela
decide quais opcionais exibir ("Configurar exibição"). ``provimento_cargo``
sai sempre nulo: o título para provimento do cargo ainda não é gravado na
designação.
"""

from collections.abc import Collection
from typing import Any

from django.http import QueryDict
from rest_framework import serializers

from apps.designacao.constants.relatorio import (
    COLUNAS_RELATORIO,
    TipoRelatorio,
    colunas_do_tipo,
)
from apps.designacao.models.ato_administrativo import AtoAdministrativo
from apps.designacao.models.designacao_detalhe import DesignacaoDetalhe


class RelatorioDesignacaoSerializer(serializers.Serializer):
    """Linha do relatório de designações de cargo."""

    id = serializers.IntegerField(read_only=True)
    dre = serializers.SerializerMethodField()
    tipo_unidade = serializers.CharField(read_only=True)
    unidade_educacional = serializers.SerializerMethodField()
    codigo_ue = serializers.SerializerMethodField()
    nome_substituto = serializers.SerializerMethodField()
    rf_substituto = serializers.SerializerMethodField()
    nome_titular = serializers.SerializerMethodField()
    rf_titular = serializers.SerializerMethodField()
    cargo_codigo = serializers.SerializerMethodField()
    cargo = serializers.SerializerMethodField()
    doc = serializers.DateField(read_only=True)
    situacao_doc = serializers.CharField(
        source="status_publicacao", read_only=True
    )
    situacao_doc_display = serializers.CharField(
        source="get_status_publicacao_display", read_only=True
    )
    numero_portaria = serializers.IntegerField(read_only=True)
    ano_portaria = serializers.CharField(source="ano_vigente", read_only=True)
    numero_sei = serializers.CharField(source="sei_numero", read_only=True)
    data_inicio = serializers.SerializerMethodField()
    data_fim = serializers.SerializerMethodField()
    tipo_impedimento = serializers.SerializerMethodField()
    provimento_cargo = serializers.SerializerMethodField()

    def _detalhe(self, obj: AtoAdministrativo) -> DesignacaoDetalhe:
        """Detalhe da designação mostrada na linha.

        Args:
            obj: Ato do relatório.

        Returns:
            DesignacaoDetalhe: Detalhe da própria designação.

        """
        return obj.designacao_detalhe

    def get_dre(self, obj: AtoAdministrativo) -> str:
        """Nome da DRE."""
        return self._detalhe(obj).dre_nome

    def get_unidade_educacional(self, obj: AtoAdministrativo) -> str:
        """Nome da unidade proponente."""
        return self._detalhe(obj).unidade_proponente

    def get_codigo_ue(self, obj: AtoAdministrativo) -> str:
        """Código EOL da unidade."""
        return self._detalhe(obj).ue

    def get_nome_substituto(self, obj: AtoAdministrativo) -> str:
        """Nome do substituto (indicado), preferindo o nome civil."""
        detalhe = self._detalhe(obj)
        return detalhe.indicado_nome_civil or detalhe.indicado_nome_servidor

    def get_rf_substituto(self, obj: AtoAdministrativo) -> str:
        """RF do substituto (indicado)."""
        return self._detalhe(obj).indicado_rf

    def get_nome_titular(self, obj: AtoAdministrativo) -> str:
        """Nome do titular, preferindo o nome civil."""
        detalhe = self._detalhe(obj)
        return detalhe.titular_nome_civil or detalhe.titular_nome_servidor

    def get_rf_titular(self, obj: AtoAdministrativo) -> str:
        """RF do titular."""
        return self._detalhe(obj).titular_rf

    def get_cargo_codigo(self, obj: AtoAdministrativo) -> int | None:
        """Código do cargo da vaga."""
        return self._detalhe(obj).cargo_vaga

    def get_cargo(self, obj: AtoAdministrativo) -> str | None:
        """Descrição do cargo da vaga no cadastro de cargos base."""
        return getattr(obj, "cargo_descricao", None)

    def get_data_inicio(self, obj: AtoAdministrativo) -> str | None:
        """Início do período da designação (ISO)."""
        data = self._detalhe(obj).data_inicio
        return data.isoformat() if data else None

    def get_data_fim(self, obj: AtoAdministrativo) -> str | None:
        """Fim do período da designação (ISO), quando houver."""
        data = self._detalhe(obj).data_fim
        return data.isoformat() if data else None

    def get_tipo_impedimento(self, obj: AtoAdministrativo) -> str | None:
        """Descrição do tipo de impedimento do titular."""
        impedimento = self._detalhe(obj).impedimento_substituicao
        return impedimento.descricao if impedimento else None

    def get_provimento_cargo(self, obj: AtoAdministrativo) -> Any:
        """Título para provimento do cargo (ainda não gravado)."""
        return None


class RelatorioCessacaoSerializer(RelatorioDesignacaoSerializer):
    """Linha do relatório de cessações de cargo.

    Os dados de unidade, servidores, cargo e período vêm da designação
    cessada; DOC, portaria e SEI são os da própria cessação.
    """

    designacao_id = serializers.IntegerField(
        source="ato_pai_id", read_only=True
    )
    data_cessacao = serializers.DateField(
        source="cessacao_detalhe.data_cessacao", read_only=True
    )
    remocao = serializers.BooleanField(
        source="cessacao_detalhe.remocao", read_only=True
    )

    def _detalhe(self, obj: AtoAdministrativo) -> DesignacaoDetalhe:
        """Detalhe da designação cessada.

        Args:
            obj: Cessação do relatório.

        Returns:
            DesignacaoDetalhe: Detalhe da designação pai.

        """
        assert obj.ato_pai is not None
        return obj.ato_pai.designacao_detalhe


def filtros_do_corpo(dados: Any, ignorar: Collection[str] = ()) -> QueryDict:
    """Converte os filtros enviados num corpo JSON para o formato da consulta.

    Listas podem vir separadas por vírgula (como na query string) ou como
    lista JSON. Usado pela consulta via POST e pela exportação, que recebem
    os filtros no corpo para não estourar o tamanho da URL.

    Args:
        dados: Corpo da requisição.
        ignorar: Campos do corpo que não são filtros.

    Returns:
        QueryDict: Filtros no formato lido por ``RelatorioService``.

    Raises:
        ValidationError: Corpo que não é um objeto JSON.

    """
    if not hasattr(dados, "items"):
        raise serializers.ValidationError(
            {"detail": "Envie os filtros como um objeto JSON."}
        )
    filtros = QueryDict(mutable=True)
    for nome, valor in dados.items():
        if nome in ignorar or valor is None:
            continue
        if isinstance(valor, list):
            valor = ",".join(str(item) for item in valor)
        filtros[nome] = str(valor)
    return filtros


class RelatorioExportarSerializer(serializers.Serializer):
    """Corpo da exportação do relatório para Excel.

    Além de ``tipo`` e ``colunas``, o corpo traz os mesmos filtros da
    consulta do relatório (lidos à parte, em ``filtros``).
    """

    tipo = serializers.ChoiceField(choices=TipoRelatorio.choices)
    colunas = serializers.ListField(
        child=serializers.ChoiceField(
            choices=[coluna.chave for coluna in COLUNAS_RELATORIO]
        ),
        allow_empty=False,
    )

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        """Barra colunas que não existem no relatório do tipo pedido.

        Args:
            attrs: Dados validados campo a campo.

        Returns:
            dict[str, Any]: Os mesmos dados.

        Raises:
            ValidationError: Coluna exclusiva da cessação no relatório de
                designações.

        """
        disponiveis = {c.chave for c in colunas_do_tipo(attrs["tipo"])}
        invalidas = [c for c in attrs["colunas"] if c not in disponiveis]
        if invalidas:
            raise serializers.ValidationError(
                {
                    "colunas": "Colunas indisponíveis neste relatório: "
                    + ", ".join(invalidas)
                    + "."
                }
            )
        return attrs

    def filtros(self) -> QueryDict:
        """Filtros do relatório enviados no corpo, sem ``tipo`` e ``colunas``.

        Returns:
            QueryDict: Filtros no formato lido por ``RelatorioService``.

        """
        return filtros_do_corpo(self.initial_data, ignorar=self.fields)
