"""Testes do modelo de remetente e do seed (migration 0017)."""

import pytest
from django.db import IntegrityError

from apps.gestao.models.remetente import Remetente


@pytest.mark.django_db
class TestSeed:
    """Remetentes cadastrados pela migration 0017."""

    def test_cadastra_os_tres_remetentes_na_ordem(self):
        dados = list(
            Remetente.objects.values_list(
                "tipo", "cargo", "orgao", "nome_assinante"
            )
        )

        assert dados == [
            (
                Remetente.Tipo.CHEFE_GABINETE,
                "Chefe de Gabinete",
                "Secretaria Municipal de Educação",
                "Ana Paula de Oliveira",
            ),
            (
                Remetente.Tipo.COORDENADOR_COGEP,
                "Diretor de divisão",
                "Núcleo de Movimentação de Pessoal",
                "Carlos Eduardo Martins",
            ),
            (
                Remetente.Tipo.SECRETARIO_MUNICIPAL,
                "Secretário Municipal de Educação",
                "",
                "Mariana Lopes Ferreira",
            ),
        ]


@pytest.mark.django_db
class TestRemetente:
    """Regras do modelo."""

    def test_str_com_remetente_e_nome(self):
        remetente = Remetente.objects.get(tipo=Remetente.Tipo.CHEFE_GABINETE)

        assert str(remetente) == "Chefe de Gabinete - Ana Paula de Oliveira"

    def test_rotulos_dos_tipos(self):
        assert Remetente.Tipo.labels == [
            "Chefe de Gabinete",
            "Coordenador COGEP",
            "Secretário(a) Municipal",
        ]

    def test_tipo_e_unico(self):
        with pytest.raises(IntegrityError):
            Remetente.objects.create(
                tipo=Remetente.Tipo.CHEFE_GABINETE,
                cargo="Outro cargo",
                nome_assinante="Outra pessoa",
            )
