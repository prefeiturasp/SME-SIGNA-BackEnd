"""Modelos do módulo do cargo base.

Guardam os valores usados no cálculo do módulo de cada cargo base, de duas
formas: por faixa de quantidade (turmas, turnos ou DREs) e por tipo de
unidade educacional.
"""

from django.db import models

from apps.gestao.models.cargo_base import CargoBase


class ModuloFaixa(models.Model):
    """Faixa de quantidade com o valor do módulo correspondente.

    Os limites são inclusivos: a faixa de 1 a 10 vale para 1 e para 10.
    Um mesmo cargo base pode ter várias faixas por critério, desde que não
    se sobreponham (regra validada na API).
    """

    class Criterio(models.TextChoices):
        TURMAS = "TURMAS", "Turmas"
        TURNOS_DIURNOS = "TURNOS_DIURNOS", "Turnos diurnos"
        TURNOS_VESPERTINOS = "TURNOS_VESPERTINOS", "Turnos vespertinos"
        TURNOS_NOTURNOS = "TURNOS_NOTURNOS", "Turnos noturnos"
        DRE = "DRE", "Diretoria Regional de Educação"

    cargo_base = models.ForeignKey(
        CargoBase,
        on_delete=models.CASCADE,
        related_name="modulo_faixas",
        verbose_name="Cargo base",
    )
    criterio = models.CharField(
        "Critério", max_length=20, choices=Criterio.choices
    )
    valor_inicial = models.PositiveSmallIntegerField("De")
    valor_final = models.PositiveSmallIntegerField("Até")
    valor_modulo = models.PositiveSmallIntegerField("Valor do módulo")

    class Meta:
        db_table = "modulo_faixa"
        ordering = ["cargo_base", "criterio", "valor_inicial"]
        verbose_name = "Faixa do módulo"
        verbose_name_plural = "Faixas do módulo"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(valor_final__gte=models.F("valor_inicial")),
                name="modulo_faixa_final_maior_ou_igual_inicial",
            ),
        ]

    def __str__(self) -> str:
        """Retorna a representação textual da faixa.

        Returns:
            str: Critério, limites e valor do módulo.

        """
        return (
            f"{self.get_criterio_display()}: {self.valor_inicial} a "
            f"{self.valor_final} = {self.valor_modulo}"
        )


class ModuloTipoUe(models.Model):
    """Valor do módulo compartilhado por um grupo de tipos de UE.

    Os tipos de UE são siglas de ``TIPOS_UE_DESIGNACAO``
    (``apps.unidades.constants.utils``). Um tipo de UE não pode aparecer em
    mais de uma configuração do mesmo cargo base (regras validadas na API).
    """

    cargo_base = models.ForeignKey(
        CargoBase,
        on_delete=models.CASCADE,
        related_name="modulo_tipos_ue",
        verbose_name="Cargo base",
    )
    valor_modulo = models.PositiveSmallIntegerField("Valor do módulo")
    tipos_ue = models.JSONField("Tipos de UE", default=list)

    class Meta:
        db_table = "modulo_tipo_ue"
        ordering = ["cargo_base", "id"]
        verbose_name = "Módulo por tipo de UE"
        verbose_name_plural = "Módulos por tipo de UE"

    def __str__(self) -> str:
        """Retorna a representação textual da configuração.

        Returns:
            str: Cargo base e valor do módulo.

        """
        return f"{self.cargo_base_id} - módulo {self.valor_modulo}"
