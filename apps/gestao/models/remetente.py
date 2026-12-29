"""Modelos de remetente das portarias.

O remetente guarda os dados de quem assina as portarias e os textos
institucionais usados nos documentos (laudas, folhas info e ofícios). O
conjunto de remetentes é fixo, um por `tipo`; a Gestão só altera os dados
de cada um, por exemplo na troca do chefe de gabinete ou do secretário.

Cada alteração feita pela tela "Edição de remetentes" vira uma
`RemetenteVersao`, com período de vigência opcional. Os dados vigentes
numa data são os da versão mais recente que cobre essa data; sem versão,
valem os dados do próprio remetente. Assim, ao fim de um período
temporário, os dados voltam sozinhos aos que valiam antes. O período pode
ter um motivo (férias, licença...), da mesma lista de impedimentos usada
na designação.
"""

from datetime import date

from django.conf import settings
from django.db import models


class DadosDoRemetente(models.Model):
    """Campos editáveis do remetente, comuns ao remetente e às versões."""

    nome_assinante = models.CharField("Nome de quem assina", max_length=255)
    cargo = models.CharField(max_length=255)
    orgao = models.CharField(
        "Órgão ou unidade", max_length=255, blank=True, default=""
    )
    descricao_introducao = models.CharField(
        "Descrição do cargo para introduções",
        max_length=255,
        blank=True,
        default="",
    )
    setor_responsavel = models.CharField(
        "Setor responsável", max_length=255, blank=True, default=""
    )
    cabecalho_laudas = models.TextField(
        "Cabeçalho para laudas", blank=True, default=""
    )
    cabecalho_laudas_2 = models.TextField(
        "Cabeçalho 2 para laudas", blank=True, default=""
    )
    cabecalho_folhas_info = models.TextField(
        "Cabeçalho para folhas info", blank=True, default=""
    )
    cabecalho_oficios = models.TextField(
        "Cabeçalho para ofícios", blank=True, default=""
    )
    rodape_oficios = models.TextField(
        "Rodapé para ofícios", blank=True, default=""
    )

    CAMPOS_EDITAVEIS = (
        "nome_assinante",
        "cargo",
        "orgao",
        "descricao_introducao",
        "setor_responsavel",
        "cabecalho_laudas",
        "cabecalho_laudas_2",
        "cabecalho_folhas_info",
        "cabecalho_oficios",
        "rodape_oficios",
    )

    class Meta:
        abstract = True

    def dados(self) -> dict[str, str]:
        """Retorna os campos editáveis.

        Returns:
            dict: Valor de cada campo de `CAMPOS_EDITAVEIS`.

        """
        return {campo: getattr(self, campo) for campo in self.CAMPOS_EDITAVEIS}


class Remetente(DadosDoRemetente):
    """Remetente (quem assina) das portarias emitidas pelo SIGNA.

    Os campos de dados são os valores de base, usados enquanto não houver
    versão vigente.
    """

    class Tipo(models.TextChoices):
        CHEFE_GABINETE = "CHEFE_GABINETE", "Chefe de Gabinete"
        COORDENADOR_COGEP = "COORDENADOR_COGEP", "Coordenador COGEP"
        SECRETARIO_MUNICIPAL = (
            "SECRETARIO_MUNICIPAL",
            "Secretário(a) Municipal",
        )

    tipo = models.CharField(
        "Remetente", max_length=30, choices=Tipo.choices, unique=True
    )

    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "remetente"
        ordering = ["tipo"]

    def __str__(self) -> str:
        """Retorna a representação textual do remetente.

        Returns:
            str: Remetente e nome de quem assina.

        """
        return f"{self.get_tipo_display()} - {self.nome_assinante}"


class RemetenteVersao(DadosDoRemetente):
    """Versão dos dados de um remetente, gravada a cada edição.

    Vale de `data_inicio` até `data_fim`; sem `data_fim`, vale por tempo
    indeterminado. Entre versões que cobrem a mesma data, vale a mais
    recente.
    """

    remetente = models.ForeignKey(
        Remetente, on_delete=models.CASCADE, related_name="versoes"
    )
    data_inicio = models.DateField("Início da vigência")
    data_fim = models.DateField("Fim da vigência", null=True, blank=True)
    motivo = models.ForeignKey(
        "designacao.ImpedimentoSubstituicao",
        verbose_name="Motivo do período",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    responsavel = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )

    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "remetente_versao"
        ordering = ["-criado_em", "-id"]

    def __str__(self) -> str:
        """Retorna a representação textual da versão.

        Returns:
            str: Remetente e período de vigência.

        """
        fim = self.data_fim.isoformat() if self.data_fim else "indeterminado"
        return f"{self.remetente} ({self.data_inicio.isoformat()} a {fim})"

    def vale_em(self, data: date) -> bool:
        """Indica se a versão está vigente na data.

        Args:
            data: Data consultada.

        Returns:
            bool: Se `data_inicio <= data <= data_fim` (sem fim, aberto).

        """
        return self.data_inicio <= data and (
            self.data_fim is None or data <= self.data_fim
        )
