"""Modelo de unidade (escolar ou administrativa) com o nome oficial.

O EOL devolve o nome das unidades abreviado e em caixa alta. Este cadastro
guarda o nome oficial de cada unidade, usado nos textos publicados (lauda
e texto SEI), junto com os demais dados da tabela de unidades da Gestão.
"""

from typing import Any

from django.db import models


def normalizar_codigo_ue(codigo: str) -> str:
    """Código da UE no formato usado nas comparações.

    Ignora espaços, zeros à esquerda (o EOL devolve ``90450`` ou
    ``090450``) e o ``X`` final. Na tabela da Gestão, o ``X`` marca a
    unidade antiga (extinta ou transferida) cujo código foi reaproveitado
    por outra; o código gravado continua com o ``X``.

    Args:
        codigo: Código da UE como veio do EOL ou da tabela.

    Returns:
        str: Código normalizado; vazio quando não há código.

    """
    return codigo.strip().lower().rstrip("x").lstrip("0")


class Unidade(models.Model):
    """Unidade escolar ou administrativa com o nome oficial."""

    class Artigo(models.TextChoices):
        A = "a", "a"
        O = "o", "o"  # noqa: E741

    nome = models.CharField("Nome oficial da unidade", max_length=255)
    codigo_hierarquico = models.CharField(
        "Código hierárquico (EH)", max_length=15, unique=True
    )
    dre = models.CharField("DRE", max_length=255)
    tipo_ue = models.CharField("Tipo UE", max_length=20)
    # Algumas unidades não têm código no EOL; outras têm ``X`` no fim
    # (ver ``normalizar_codigo_ue``).
    codigo_ue = models.CharField(
        "Código UE no EOL", max_length=20, blank=True, default=""
    )
    codigo_ue_normalizado = models.CharField(
        max_length=20, blank=True, default="", db_index=True, editable=False
    )
    distrito = models.CharField(max_length=100, blank=True, default="")
    artigo = models.CharField(max_length=1, choices=Artigo.choices)
    observacoes = models.TextField("Observações", blank=True, default="")
    codigo_hierarquico_ate_2018 = models.CharField(
        "EH até maio de 2018", max_length=50, blank=True, default=""
    )

    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "unidade"
        ordering = ["nome"]
        constraints = [
            models.UniqueConstraint(
                fields=["codigo_ue"],
                condition=~models.Q(codigo_ue=""),
                name="unidade_codigo_ue_unico",
            ),
        ]

    def __str__(self) -> str:
        """Retorna a representação textual da unidade.

        Returns:
            str: Código hierárquico e nome oficial.

        """
        return f"{self.codigo_hierarquico} - {self.nome}"

    def save(self, *args: Any, **kwargs: Any) -> None:
        """Mantém ``codigo_ue_normalizado`` em sincronia com o código."""
        self.codigo_ue_normalizado = normalizar_codigo_ue(self.codigo_ue)
        update_fields = kwargs.get("update_fields")
        if update_fields is not None and "codigo_ue" in update_fields:
            kwargs["update_fields"] = {*update_fields, "codigo_ue_normalizado"}
        super().save(*args, **kwargs)

    @property
    def codigo_ue_antigo(self) -> bool:
        """Se o código tem ``X``: unidade antiga com código reaproveitado."""
        return self.codigo_ue.strip().lower().endswith("x")

    @property
    def na_unidade(self) -> str:
        """Nome precedido da preposição: ``na EMEF X``, ``no CEI Y``."""
        preposicao = "na" if self.artigo == self.Artigo.A else "no"
        return f"{preposicao} {self.nome}"
