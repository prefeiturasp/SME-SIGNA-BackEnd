from django.db import migrations

# Remetentes iniciais (tipo, cargo, órgão, nome de quem assina). A Gestão
# altera esses dados pela tela "Gestão de remetentes".
REMETENTES = [
    (
        "CHEFE_GABINETE",
        "Chefe de Gabinete",
        "Secretaria Municipal de Educação",
        "Ana Paula de Oliveira",
    ),
    (
        "COORDENADOR_COGEP",
        "Diretor de divisão",
        "Núcleo de Movimentação de Pessoal",
        "Carlos Eduardo Martins",
    ),
    (
        "SECRETARIO_MUNICIPAL",
        "Secretário Municipal de Educação",
        "",
        "Mariana Lopes Ferreira",
    ),
]


def popular_remetentes(apps, schema_editor):
    remetente_model = apps.get_model("gestao", "Remetente")

    for tipo, cargo, orgao, nome_assinante in REMETENTES:
        remetente_model.objects.get_or_create(
            tipo=tipo,
            defaults={
                "cargo": cargo,
                "orgao": orgao,
                "nome_assinante": nome_assinante,
            },
        )


def reverse_func(apps, schema_editor):
    remetente_model = apps.get_model("gestao", "Remetente")
    tipos = [tipo for tipo, _, _, _ in REMETENTES]
    remetente_model.objects.filter(tipo__in=tipos).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("gestao", "0016_remetente"),
    ]

    operations = [
        migrations.RunPython(popular_remetentes, reverse_func),
    ]
