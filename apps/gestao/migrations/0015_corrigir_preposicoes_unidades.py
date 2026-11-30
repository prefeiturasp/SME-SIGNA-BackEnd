"""Corrige preposições com inicial maiúscula no nome de unidades.

A tabela de unidades da Gestão (migration 0014) trouxe alguns nomes com
"Da", "De", "Das" e "Dos" maiúsculos no meio do nome. Ficaram de fora os
casos em que a maiúscula está certa: artigo que faz parte do nome ("CEI O
Pequeno Seareiro", "EMEF A Hebraica"), sobrenomes ("Di Cavalcanti", "Van
Acker") e iniciais ("Cidade A E Carvalho").

Só troca o nome que ainda está como veio da 0014: um nome já editado pela
tela de unidades não é sobrescrito.
"""

from django.db import migrations

# Código hierárquico (EH) → (nome da 0014, nome corrigido).
CORRECOES = {
    "163000000300000": (
        "CEI Jardim Das Orquídeas",
        "CEI Jardim das Orquídeas",
    ),
    "162800000220000": ("CEI Jardim Das Pedras", "CEI Jardim das Pedras"),
    "162100000610000": (
        "CEI Jardim Das Vertentes",
        "CEI Jardim das Vertentes",
    ),
    "162900000090000": (
        "CEI Parque Das Paineiras",
        "CEI Parque das Paineiras",
    ),
    "162600000920000": (
        "EMEI Quinta Das Paineiras",
        "EMEI Quinta das Paineiras",
    ),
    "163300000720000": (
        "CEI Maria Aparecida Dos Santos",
        "CEI Maria Aparecida dos Santos",
    ),
    "163100000350000": (
        "CEI Palmira Dos Santos Abrante",
        "CEI Palmira dos Santos Abrante",
    ),
    "163000001000000": (
        "CEI Recanto Dos Humildes",
        "CEI Recanto dos Humildes",
    ),
    "163200000940000": (
        "EMEI Aparecida Cândida Dos Santos de Jesus - Dona Cidica",
        "EMEI Aparecida Cândida dos Santos de Jesus - Dona Cidica",
    ),
    "163100000130000": (
        "EMEI Doutor João de Deus Bueno Dos Reis",
        "EMEI Doutor João de Deus Bueno dos Reis",
    ),
    "162800000310000": (
        "EMEI Professora Cleide Moreira Dos Santos",
        "EMEI Professora Cleide Moreira dos Santos",
    ),
    "163000000440000": (
        "EMEI Professora Eunice Dos Santos",
        "EMEI Professora Eunice dos Santos",
    ),
    "162400000460000": (
        "EMEI Professor Arlindo Veiga Dos Santos",
        "EMEI Professor Arlindo Veiga dos Santos",
    ),
    "162300000440000": (
        "EMEI Zumbi Dos Palmares",
        "EMEI Zumbi dos Palmares",
    ),
    "162100000970000": (
        "EMEF Bibliotecária Maria Luisa Monteiro Da Cunha",
        "EMEF Bibliotecária Maria Luisa Monteiro da Cunha",
    ),
    "162300001210000": (
        "EMEF Professor Ernestino Lopes Da Silva",
        "EMEF Professor Ernestino Lopes da Silva",
    ),
    "163100000880000": (
        "EMEF Professor João Ernesto De Souza Campos",
        "EMEF Professor João Ernesto de Souza Campos",
    ),
}


def _trocar(apps, de: int, para: int) -> None:
    unidade_model = apps.get_model("gestao", "Unidade")
    for eh, nomes in CORRECOES.items():
        unidade_model.objects.filter(
            codigo_hierarquico=eh, nome=nomes[de]
        ).update(nome=nomes[para])


def corrigir(apps, schema_editor):
    """Troca o nome da 0014 pelo corrigido."""
    _trocar(apps, de=0, para=1)


def desfazer(apps, schema_editor):
    """Volta o nome da 0014, se o corrigido não foi editado depois."""
    _trocar(apps, de=1, para=0)


class Migration(migrations.Migration):
    dependencies = [
        ("gestao", "0014_popular_unidades"),
    ]

    operations = [
        migrations.RunPython(corrigir, desfazer),
    ]
