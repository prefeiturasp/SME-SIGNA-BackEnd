"""Modelo de remetente das portarias.

Guarda os dados de quem assina as portarias (cargo, órgão e nome). O
conjunto de remetentes é fixo, um por `tipo`; a Gestão só altera os dados
de cada um, por exemplo na troca do chefe de gabinete ou do secretário.
"""

from django.db import models


class Remetente(models.Model):
    """Remetente (quem assina) das portarias emitidas pelo SIGNA."""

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
    cargo = models.CharField(max_length=255)
    orgao = models.CharField(
        "Órgão ou unidade", max_length=255, blank=True, default=""
    )
    nome_assinante = models.CharField("Nome de quem assina", max_length=255)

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
