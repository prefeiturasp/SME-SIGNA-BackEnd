"""Serviço de unidades.

Contém o cadastro de unidades (listagem, criação e edição) e a busca do
nome oficial das unidades usada nos textos publicados (lauda e SEI).
"""

from collections.abc import Iterable
from dataclasses import dataclass, field

from django.db.models import Q, QuerySet

from apps.gestao.models.unidade import Unidade, normalizar_codigo_ue

# Tipos de unidade femininos ("na EMEF", "na DRE"); os demais levam "no"
# ("no CEI", "no CEU EMEI"). Só vale para unidade fora do cadastro: no
# cadastro, o artigo vem da tabela.
_TIPOS_FEMININOS = frozenset(
    {"EMEF", "EMEFM", "EMEI", "EMEBS", "ESCOLA", "DRE", "DIRETORIA"}
)


def na_unidade(nome: str, oficial: Unidade | None = None) -> str:
    """Nome da unidade precedido de ``na``/``no``.

    Com a unidade no cadastro, usa o nome oficial e o artigo de lá. Sem
    cadastro, usa ``nome`` (do EOL) e deduz o artigo pelo tipo, que é a
    primeira palavra do nome.

    Args:
        nome: Nome da unidade como veio do EOL.
        oficial: Unidade do cadastro, quando encontrada.

    Returns:
        str: ``na EMEF X`` / ``no CEI Y``; vazio sem nome nem cadastro.

    """
    if oficial is not None:
        return oficial.na_unidade
    nome = " ".join(nome.split())
    if not nome:
        return ""
    tipo = nome.split(maxsplit=1)[0].upper()
    preposicao = "na" if tipo in _TIPOS_FEMININOS else "no"
    return f"{preposicao} {nome}"


def codigo_ue_cargo_base_indicado(
    codigo_ue_cargo_base: str,
    codigo_ue_lotacao: str,
    possui_cargo_sobreposto: bool,
) -> str:
    """Código da UE do cargo base do indicado, sem zeros nem ``X``.

    É a UE do nome impresso em "lotado(a) no ...". Com cargo sobreposto,
    ``codigo_ue_lotacao`` é a UE do sobreposto, não a do cargo base.
    Designações anteriores a ``indicado_codigo_ue_cargo_base`` só têm
    ``codigo_ue_lotacao``; com sobreposto, não há como saber a UE do
    cargo base e o retorno é vazio.

    Args:
        codigo_ue_cargo_base: Código da UE do cargo base.
        codigo_ue_lotacao: Código da UE do sobreposto ou, sem ele, do
            cargo base.
        possui_cargo_sobreposto: Se o indicado tem cargo sobreposto.

    Returns:
        str: Código normalizado; vazio quando não há como saber.

    """
    if codigo_ue_cargo_base and codigo_ue_cargo_base.strip():
        return normalizar_codigo_ue(codigo_ue_cargo_base)
    if possui_cargo_sobreposto:
        return ""
    return normalizar_codigo_ue(codigo_ue_lotacao or "")


class UnidadeService:
    """Serviço de negócio para manipular unidades."""

    @staticmethod
    def listar() -> QuerySet[Unidade]:
        """Retorna o queryset de unidades cadastradas."""
        return Unidade.objects.all()

    @staticmethod
    def listar_opcoes_filtro() -> dict[str, list[str]]:
        """Valores distintos de DRE e tipo da UE para o filtro do front.

        Returns:
            dict: ``dres`` e ``tipos_ue``, sem vazios e em ordem
            alfabética.

        """
        return {
            "dres": _valores_distintos("dre"),
            "tipos_ue": _valores_distintos("tipo_ue"),
        }

    @staticmethod
    def criar(data: dict) -> Unidade:
        """Cria uma unidade.

        Args:
            data: Dicionário com os dados validados da unidade.

        Returns:
            Unidade: Unidade criada.

        """
        return Unidade.objects.create(**data)

    @staticmethod
    def atualizar(unidade: Unidade, data: dict) -> Unidade:
        """Atualiza os dados de uma unidade existente.

        Args:
            unidade: Unidade a ser atualizada.
            data: Dicionário com os dados validados para atualização.

        Returns:
            Unidade: Unidade atualizada.

        """
        for campo, valor in data.items():
            setattr(unidade, campo, valor)
        unidade.save()
        return unidade


def _valores_distintos(campo: str) -> list[str]:
    """Valores distintos e não vazios de ``campo``, em ordem alfabética."""
    return list(
        Unidade.objects.exclude(**{campo: ""})
        .values_list(campo, flat=True)
        .distinct()
        .order_by(campo)
    )


@dataclass
class UnidadesOficiais:
    """Unidades cadastradas, indexadas pelos códigos vindos do EOL.

    Carregada uma vez por geração de texto (``carregar``) para não
    consultar o banco a cada unidade.
    """

    por_eh: dict[str, Unidade] = field(default_factory=dict)
    por_codigo_ue: dict[str, Unidade] = field(default_factory=dict)

    @classmethod
    def carregar(
        cls, ehs: Iterable[str] = (), codigos_ue: Iterable[str] = ()
    ) -> "UnidadesOficiais":
        """Busca as unidades dos códigos informados.

        Args:
            ehs: Códigos hierárquicos (EH).
            codigos_ue: Códigos de UE do EOL, em qualquer formato
                (com ou sem zeros à esquerda ou ``X``).

        Returns:
            UnidadesOficiais: Unidades encontradas, indexadas.

        """
        ehs = {eh.strip() for eh in ehs if eh and eh.strip()}
        codigos = {
            normalizado
            for codigo in codigos_ue
            if codigo and (normalizado := normalizar_codigo_ue(codigo))
        }
        unidades = cls()
        if not ehs and not codigos:
            return unidades
        filtro = Q(codigo_hierarquico__in=ehs) | Q(
            codigo_ue_normalizado__in=codigos
        )
        for unidade in Unidade.objects.filter(filtro):
            unidades.adicionar(unidade)
        return unidades

    def adicionar(self, unidade: Unidade) -> None:
        """Indexa a unidade pelo EH e pelo código da UE.

        Quando dois códigos de UE só diferem pelo ``X`` final, fica a
        unidade sem ``X``: o ``X`` marca a unidade antiga, cujo código
        foi reaproveitado pela atual.
        """
        self.por_eh[unidade.codigo_hierarquico] = unidade
        chave = unidade.codigo_ue_normalizado
        if not chave:
            return
        atual = self.por_codigo_ue.get(chave)
        if atual is None or (
            atual.codigo_ue_antigo and not unidade.codigo_ue_antigo
        ):
            self.por_codigo_ue[chave] = unidade

    def pelo_codigo_ue(self, codigo_ue: str) -> Unidade | None:
        """Unidade do código de UE do EOL, ignorando zeros e ``X``."""
        return self.por_codigo_ue.get(normalizar_codigo_ue(codigo_ue or ""))

    def pelo_eh_ou_codigo_ue(
        self, eh: str, codigo_ue: str = ""
    ) -> Unidade | None:
        """Unidade pelo EH; sem cadastro para o EH, pelo código da UE."""
        unidade = self.por_eh.get((eh or "").strip())
        return unidade or self.pelo_codigo_ue(codigo_ue)
