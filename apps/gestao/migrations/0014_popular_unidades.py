"""Popula as unidades a partir da tabela de unidades da Gestão.

Os dados estão em ``data/0014_unidades.csv``, convertido da planilha
"TABELA UNIDADES - CÓDIGO.xlsx" apenas normalizando espaços. O arquivo
pertence a esta migration e não deve ser editado: correções entram pela
tela de unidades ou em uma migration nova.

Regras:
- o código hierárquico (EH) é a referência: unidades existentes são
  atualizadas e as demais são criadas;
- o código da UE é gravado como veio, inclusive com ``X`` no fim;
- o artigo é gravado em minúsculas;
- o arquivo é validado por inteiro antes de gravar; qualquer erro
  interrompe a migration sem gravar nada.
"""

import csv
import re
from pathlib import Path

from django.db import migrations

ARQUIVO = Path(__file__).resolve().parent / "data" / "0014_unidades.csv"

CAMPOS_OBRIGATORIOS = ("nome", "dre", "tipo_ue")
CAMPOS_OPCIONAIS = (
    "distrito",
    "observacoes",
    "codigo_hierarquico_ate_2018",
)
ARTIGOS = {"a", "o"}
_CODIGO_UE = re.compile(r"^\d+[xX]?$")


def normalizar_codigo_ue(codigo: str) -> str:
    """Cópia congelada de ``apps.gestao.models.unidade``."""
    return codigo.strip().lower().rstrip("x").lstrip("0")


def ler_unidades(unidade_model) -> list[dict]:
    """Lê e valida o arquivo, devolvendo os dados prontos para gravar.

    Args:
        unidade_model: Modelo histórico de ``Unidade``.

    Returns:
        list[dict]: Um dicionário por unidade, com os valores do modelo.

    Raises:
        ValueError: Com todos os erros encontrados no arquivo.

    """
    tamanhos = {
        campo: unidade_model._meta.get_field(campo).max_length
        for campo in (*CAMPOS_OBRIGATORIOS, "distrito", "codigo_ue")
    }
    tamanhos["codigo_hierarquico_ate_2018"] = unidade_model._meta.get_field(
        "codigo_hierarquico_ate_2018"
    ).max_length

    with ARQUIVO.open(encoding="utf-8", newline="") as arquivo:
        linhas = list(csv.DictReader(arquivo))

    erros: list[str] = []
    unidades: list[dict] = []
    ehs: set[str] = set()
    codigos_ue: set[str] = set()
    for numero, linha in enumerate(linhas, start=2):
        dados = {campo: linha[campo].strip() for campo in linha}
        dados["artigo"] = dados["artigo"].lower()
        eh = dados["codigo_hierarquico"]
        mensagens = [
            *_validar_eh(eh, ehs),
            *_validar_codigo_ue(dados["codigo_ue"], codigos_ue),
            *_validar_textos(dados, tamanhos),
        ]
        if dados["artigo"] not in ARTIGOS:
            mensagens.append(f"artigo inválido: {dados['artigo']!r}")
        ehs.add(eh)
        codigos_ue.add(dados["codigo_ue"])
        erros.extend(
            f"linha {numero} (EH {eh or '?'}): {mensagem}"
            for mensagem in mensagens
        )
        dados["codigo_ue_normalizado"] = normalizar_codigo_ue(
            dados["codigo_ue"]
        )
        unidades.append(dados)

    if erros:
        raise ValueError("Arquivo de unidades inválido:\n" + "\n".join(erros))
    return unidades


def _validar_eh(eh: str, vistos: set[str]) -> list[str]:
    if not (eh.isdecimal() and len(eh) == 15):
        return ["código hierárquico deve ter 15 dígitos"]
    if eh in vistos:
        return ["código hierárquico repetido"]
    return []


def _validar_codigo_ue(codigo: str, vistos: set[str]) -> list[str]:
    if not codigo:
        return []
    if not _CODIGO_UE.match(codigo):
        return [f"código da UE inválido: {codigo!r}"]
    if codigo in vistos:
        return ["código da UE repetido"]
    return []


def _validar_textos(dados: dict, tamanhos: dict[str, int]) -> list[str]:
    erros = []
    for campo in CAMPOS_OBRIGATORIOS:
        if not dados[campo]:
            erros.append(f"{campo} vazio")
    for campo, limite in tamanhos.items():
        if len(dados[campo]) > limite:
            erros.append(f"{campo} com mais de {limite} caracteres")
    return erros


def popular_unidades(apps, schema_editor):
    """Cria ou atualiza as unidades pelo código hierárquico."""
    unidade_model = apps.get_model("gestao", "Unidade")
    for dados in ler_unidades(unidade_model):
        eh = dados.pop("codigo_hierarquico")
        unidade_model.objects.update_or_create(
            codigo_hierarquico=eh, defaults=dados
        )


class Migration(migrations.Migration):
    dependencies = [
        ("gestao", "0013_unidade"),
    ]

    # Desfazer não apaga unidades: podem ter sido editadas pela tela.
    operations = [
        migrations.RunPython(popular_unidades, migrations.RunPython.noop),
    ]
